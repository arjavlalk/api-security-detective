"""RQ background worker tasks for API Security Detective."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from asd import (
    ApiSpecification,
    IdentityRole,
    SecurityAnalyzer,
    TestIdentityConfig,
)
from asd.authorization import build_authorization_matrix, findings_from_authorization_records
from asd.testing import ControlledTestExecutor, SafetyLimits, TargetScope
from asd_api.db.base import SessionLocal
from asd_api.db.models import (
    Assessment,
    Evidence,
    Finding,
    Job,
    Specification,
    TestIdentity,
    TestResult,
    TestRun,
)
from asd_api.security.crypto import decrypt_secret


def _worker_allow_private_ips() -> bool:
    return os.environ.get("ASD_WORKER_ALLOW_PRIVATE_IPS", "false").lower() == "true"


def run_static_analysis_job(job_id: str) -> None:
    """Execute static OpenAPI analysis for a queued Job."""
    with SessionLocal() as db:
        job = db.get(Job, UUID(job_id))
        if job is None:
            return
        spec_row = db.scalar(
            select(Specification)
            .where(Specification.assessment_id == job.assessment_id)
            .order_by(Specification.created_at.desc())
        )
        if spec_row is None:
            job.status = "failed"
            job.error_message = "No specification found."
            db.commit()
            return

        analyzer = SecurityAnalyzer()
        result = analyzer.analyze_specification(
            ApiSpecification.model_validate(spec_row.normalized_json)
        )
        for f in result.findings:
            db_finding = Finding(
                assessment_id=job.assessment_id,
                rule_id=f.rule_id,
                title=f.title,
                description=f.description,
                severity=f.severity.value,
                confidence=f.confidence.value,
                status=f.status.value,
                verification_state=f.verification_state.value,
                affected_method=f.affected_endpoint.method.value if f.affected_endpoint else None,
                affected_path=f.affected_endpoint.path if f.affected_endpoint else None,
                recommendation=f.recommendation,
            )
            db.add(db_finding)
            db.flush()
            for ev in f.evidence:
                db.add(
                    Evidence(
                        finding_id=db_finding.id,
                        kind=ev.kind,
                        summary=ev.summary,
                        location=ev.location,
                        redacted_excerpt=ev.redacted_excerpt,
                        metadata_json=ev.metadata,
                    )
                )
        job.status = "completed"
        job.completed_at = datetime.now(UTC)
        db.commit()


def run_authorization_test_job(
    job_id: str,
    *,
    target_base_url: str,
    allow_mutating_methods: bool = False,
) -> None:
    """Execute scope-enforced authorization tests in the isolated worker."""
    with SessionLocal() as db:
        job = db.get(Job, UUID(job_id))
        if job is None:
            return
        assessment = db.get(Assessment, job.assessment_id)
        spec_row = db.scalar(
            select(Specification)
            .where(Specification.assessment_id == job.assessment_id)
            .order_by(Specification.created_at.desc())
        )
        if assessment is None or spec_row is None:
            job.status = "failed"
            job.error_message = "Assessment or specification missing."
            db.commit()
            return

        identities_db = db.scalars(
            select(TestIdentity).where(TestIdentity.assessment_id == assessment.id)
        ).all()
        identities_cfg: list[TestIdentityConfig] = []
        identity_headers: dict[str, dict[str, str]] = {}
        for ident in identities_db:
            identities_cfg.append(
                TestIdentityConfig(
                    label=ident.label,
                    role=IdentityRole(ident.role),
                    has_credentials=ident.encrypted_credentials is not None,
                )
            )
            if ident.encrypted_credentials:
                identity_headers[ident.label] = json.loads(
                    decrypt_secret(ident.encrypted_credentials)
                )
            else:
                identity_headers[ident.label] = {}

        api_spec = ApiSpecification.model_validate(spec_row.normalized_json)
        rules = build_authorization_matrix(api_spec, identities_cfg)
        scope = TargetScope(
            allowed_hosts=assessment.authorized_hosts,
            allow_private_ips=_worker_allow_private_ips(),
        )
        executor = ControlledTestExecutor(
            scope=scope,
            limits=SafetyLimits(allow_mutating_methods=allow_mutating_methods),
        )
        records = executor.run_checks(
            target_base_url,
            rules,
            identity_headers=identity_headers,
        )

        run_row = TestRun(
            assessment_id=assessment.id,
            status="completed",
            total_checks=len(records),
            completed_at=datetime.now(UTC),
        )
        db.add(run_row)
        db.flush()
        for rec in records:
            db.add(
                TestResult(
                    test_run_id=run_row.id,
                    identity_label=rec.identity_label,
                    endpoint_path=rec.endpoint_path,
                    method=rec.method.value,
                    expected_outcome=rec.expected_outcome.value,
                    actual_status_code=rec.actual_status_code,
                    actual_outcome=rec.actual_outcome.value,
                    redacted_evidence=rec.redacted_evidence,
                    verification_status=rec.verification_status.value,
                )
            )

        for f in findings_from_authorization_records(records, rules):
            db.add(
                Finding(
                    assessment_id=assessment.id,
                    rule_id=f.rule_id,
                    title=f.title,
                    description=f.description,
                    severity=f.severity.value,
                    confidence=f.confidence.value,
                    status=f.status.value,
                    verification_state=f.verification_state.value,
                    affected_method=f.affected_endpoint.method.value
                    if f.affected_endpoint
                    else None,
                    affected_path=f.affected_endpoint.path if f.affected_endpoint else None,
                    recommendation=f.recommendation,
                )
            )

        job.status = "completed"
        job.completed_at = datetime.now(UTC)
        db.commit()
