"""Versioned /api/v1 FastAPI routes."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from asd import (
    AffectedEndpoint,
    AnalysisResult,
    AnalysisSummary,
    ApiSpecification,
    ASDError,
    Confidence,
    EvidenceItem,
    FindingStatus,
    HttpMethod,
    IdentityRole,
    SecurityAnalyzer,
    Severity,
    TestIdentityConfig,
    VerificationState,
)
from asd import Finding as CoreFinding
from asd.authorization import build_authorization_matrix
from asd.reporting import render_html_report, render_json_report
from asd.testing import SafetyLimits, TargetScope
from asd_api.config import settings
from asd_api.db.base import get_db
from asd_api.db.models import (
    Assessment,
    AuditLog,
    Endpoint,
    Evidence,
    Finding,
    Job,
    OrganizationMember,
    Report,
    Specification,
    TestIdentity,
    User,
)
from asd_api.schemas import (
    AssessmentCreateRequest,
    AssessmentResponse,
    AuthorizationTestRequest,
    EndpointResponse,
    FindingResponse,
    GoogleAuthRequest,
    JobResponse,
    PaginatedResponse,
    ReportCreateRequest,
    ReportResponse,
    SpecSummaryResponse,
    SpecUploadRequest,
    TokenResponse,
    UserRegisterRequest,
)
from asd_api.security.auth import get_authorized_assessment, get_current_user
from asd_api.security.crypto import (
    encrypt_secret,
    hash_api_token,
    hash_password,
    verify_password,
)
from asd_api.security.rate_limit import auth_rate_limiter, client_rate_limit_key

router = APIRouter(prefix="/api/v1")


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not settings.allow_password_auth:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email/password sign-up is disabled. Please sign in with Google.",
        )
    auth_rate_limiter.check(client_rate_limit_key(request, "register"))
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered."
        )

    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        api_token_hash=hash_api_token(raw_token),
        api_token_expires_at=expires_at,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=raw_token, user_id=user.id, expires_at=expires_at)


@router.post("/auth/token", response_model=TokenResponse)
def issue_token(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not settings.allow_password_auth:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email/password sign-in is disabled. Please sign in with Google.",
        )
    auth_rate_limiter.check(client_rate_limit_key(request, "login"))
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)
    user.api_token_hash = hash_api_token(raw_token)
    user.api_token_expires_at = expires_at
    db.commit()
    return TokenResponse(access_token=raw_token, user_id=user.id, expires_at=expires_at)


@router.post("/auth/google", response_model=TokenResponse)
def google_sign_in(
    payload: GoogleAuthRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    auth_rate_limiter.check(client_rate_limit_key(request, "google"))
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Sign-In is not configured on the server.",
        )

    try:
        id_info = google_id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
            payload.id_token,
            google_requests.Request(),
            settings.google_client_id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google ID token.",
        ) from exc

    email = id_info.get("email")
    if not isinstance(email, str) or not id_info.get("email_verified"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account email is missing or not verified.",
        )

    normalized_email = email.lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)

    if user is None:
        user = User(
            email=normalized_email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            api_token_hash=hash_api_token(raw_token),
            api_token_expires_at=expires_at,
        )
        db.add(user)
    else:
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is inactive.",
            )
        user.api_token_hash = hash_api_token(raw_token)
        user.api_token_expires_at = expires_at

    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=raw_token, user_id=user.id, expires_at=expires_at)


@router.post(
    "/assessments",
    response_model=AssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    payload: AssessmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Assessment:
    if payload.organization_id is not None:
        member = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == payload.organization_id,
                OrganizationMember.user_id == current_user.id,
            )
        )
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of the specified organization.",
            )

    assessment = Assessment(
        name=payload.name,
        description=payload.description,
        target_base_url=payload.target_base_url,
        authorized_hosts=payload.authorized_hosts,
        owner_id=current_user.id,
        organization_id=payload.organization_id,
        retention_days=payload.retention_days,
    )
    db.add(assessment)
    db.flush()
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            assessment_id=assessment.id,
            action="assessment.created",
            details_json={"name": payload.name},
        )
    )
    db.commit()
    db.refresh(assessment)
    return assessment


@router.get("/assessments", response_model=PaginatedResponse[AssessmentResponse])
def list_assessments(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[AssessmentResponse]:
    org_ids = db.scalars(
        select(OrganizationMember.organization_id).where(
            OrganizationMember.user_id == current_user.id
        )
    ).all()

    ownership_filter = (
        or_(
            Assessment.owner_id == current_user.id,
            Assessment.organization_id.in_(org_ids),
        )
        if org_ids
        else Assessment.owner_id == current_user.id
    )

    total = db.scalar(select(func.count()).select_from(Assessment).where(ownership_filter)) or 0
    rows = db.scalars(
        select(Assessment)
        .where(ownership_filter)
        .order_by(Assessment.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return PaginatedResponse(
        items=[AssessmentResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/assessments/{assessment_id}", response_model=AssessmentResponse)
def get_assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Assessment:
    return get_authorized_assessment(db, assessment_id, current_user)


@router.delete("/assessments/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            assessment_id=None,
            action="assessment.deleted",
            details_json={"deleted_assessment_id": str(assessment_id)},
        )
    )
    db.delete(assessment)
    db.commit()


@router.post(
    "/assessments/{assessment_id}/spec",
    response_model=SpecSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_spec(
    assessment_id: UUID,
    payload: SpecUploadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Specification:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    analyzer = SecurityAnalyzer()
    try:
        normalized = analyzer.parse_spec_text(payload.content)
    except ASDError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    spec_row = Specification(
        assessment_id=assessment.id,
        title=normalized.title,
        version=normalized.version,
        openapi_version=normalized.openapi_version,
        raw_content=payload.content,
        normalized_json=normalized.model_dump(mode="json"),
    )
    db.add(spec_row)

    # Refresh endpoint inventory for this assessment
    db.query(Endpoint).filter(Endpoint.assessment_id == assessment.id).delete()
    for ep in normalized.endpoints:
        db.add(
            Endpoint(
                assessment_id=assessment.id,
                path=ep.path,
                method=ep.method.value,
                operation_id=ep.operation_id,
                summary=ep.summary,
                parameters_json=[p.model_dump(mode="json") for p in ep.parameters],
                security_json=ep.security_requirements,
            )
        )

    assessment.status = "spec_uploaded"
    db.commit()
    db.refresh(spec_row)
    return spec_row


@router.post(
    "/assessments/{assessment_id}/analyze",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def analyze_assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    _enforce_user_job_quota(db, current_user.id)

    spec_row = db.scalar(
        select(Specification)
        .where(Specification.assessment_id == assessment.id)
        .order_by(Specification.created_at.desc())
    )
    if spec_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OpenAPI specification uploaded for this assessment.",
        )

    job = Job(
        assessment_id=assessment.id,
        created_by=current_user.id,
        job_type="static_analysis",
        status="running",
    )
    db.add(job)
    db.flush()

    analyzer = SecurityAnalyzer()
    api_spec = ApiSpecification.model_validate(spec_row.normalized_json)
    result = analyzer.analyze_specification(api_spec)

    # Persist findings and minimal evidence
    db.query(Finding).filter(Finding.assessment_id == assessment.id).delete()
    for f in result.findings:
        db_finding = Finding(
            assessment_id=assessment.id,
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

    assessment.status = "analyzed"
    job.status = "completed"
    job.completed_at = datetime.now(UTC)
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            assessment_id=assessment.id,
            action="assessment.analyzed",
            details_json={"findings_count": len(result.findings)},
        )
    )
    db.commit()
    db.refresh(job)
    return job


@router.get(
    "/assessments/{assessment_id}/endpoints",
    response_model=PaginatedResponse[EndpointResponse],
)
def list_endpoints(
    assessment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[EndpointResponse]:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    total = (
        db.scalar(
            select(func.count())
            .select_from(Endpoint)
            .where(Endpoint.assessment_id == assessment.id)
        )
        or 0
    )
    rows = db.scalars(
        select(Endpoint)
        .where(Endpoint.assessment_id == assessment.id)
        .order_by(Endpoint.path.asc(), Endpoint.method.asc())
        .offset(offset)
        .limit(limit)
    ).all()
    return PaginatedResponse(
        items=[EndpointResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/assessments/{assessment_id}/findings",
    response_model=PaginatedResponse[FindingResponse],
)
def list_findings(
    assessment_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[FindingResponse]:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    total = (
        db.scalar(
            select(func.count()).select_from(Finding).where(Finding.assessment_id == assessment.id)
        )
        or 0
    )
    rows = db.scalars(
        select(Finding)
        .where(Finding.assessment_id == assessment.id)
        .order_by(Finding.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return PaginatedResponse(
        items=[FindingResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/findings/{finding_id}", response_model=FindingResponse)
def get_finding(
    finding_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Finding:
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")
    get_authorized_assessment(db, finding.assessment_id, current_user)
    return finding


@router.post(
    "/assessments/{assessment_id}/authorization-tests",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_authorization_tests(
    assessment_id: UUID,
    payload: AuthorizationTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    _enforce_user_job_quota(db, current_user.id)

    parsed_url = urlparse(payload.target_base_url)
    target_host = (parsed_url.hostname or "").lower()
    if not target_host or target_host not in {h.lower() for h in assessment.authorized_hosts}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Target host is not registered in the assessment's authorized_hosts allowlist.",
        )

    spec_row = db.scalar(
        select(Specification)
        .where(Specification.assessment_id == assessment.id)
        .order_by(Specification.created_at.desc())
    )
    if spec_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload an OpenAPI specification before running authorization tests.",
        )

    # Store encrypted credentials (never plaintext)
    identities_cfg: list[TestIdentityConfig] = []
    for ident in payload.identities:
        encrypted = encrypt_secret(json.dumps(ident.headers)) if ident.headers else None
        db.add(
            TestIdentity(
                assessment_id=assessment.id,
                label=ident.label,
                role=ident.role,
                encrypted_credentials=encrypted,
            )
        )
        identities_cfg.append(
            TestIdentityConfig(
                label=ident.label,
                role=IdentityRole(ident.role),
                has_credentials=bool(ident.headers),
            )
        )

    api_spec = ApiSpecification.model_validate(spec_row.normalized_json)
    matrix = build_authorization_matrix(api_spec, identities_cfg)
    _scope = TargetScope(
        allowed_hosts=assessment.authorized_hosts,
        allow_private_ips=settings.allow_private_targets,
    )
    _limits = SafetyLimits(allow_mutating_methods=payload.allow_mutating_methods)

    job = Job(
        assessment_id=assessment.id,
        created_by=current_user.id,
        job_type="authorization_test",
        status="queued",
    )
    db.add(job)
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            assessment_id=assessment.id,
            action="authorization_test.queued",
            details_json={
                "target_host": target_host,
                "planned_checks": len(matrix),
                "allow_mutating_methods": _limits.allow_mutating_methods,
                "allowed_hosts": _scope.allowed_hosts,
            },
        )
    )
    db.commit()
    db.refresh(job)
    return job


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    get_authorized_assessment(db, job.assessment_id, current_user)
    return job


@router.get(
    "/assessments/{assessment_id}/reports",
    response_model=PaginatedResponse[ReportResponse],
)
def list_reports(
    assessment_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[ReportResponse]:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    total = (
        db.scalar(
            select(func.count()).select_from(Report).where(Report.assessment_id == assessment.id)
        )
        or 0
    )
    rows = db.scalars(
        select(Report)
        .where(Report.assessment_id == assessment.id)
        .order_by(Report.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return PaginatedResponse(
        items=[ReportResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/assessments/{assessment_id}/reports",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_report(
    assessment_id: UUID,
    payload: ReportCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Report:
    assessment = get_authorized_assessment(db, assessment_id, current_user)
    spec_row = db.scalar(
        select(Specification)
        .where(Specification.assessment_id == assessment.id)
        .order_by(Specification.created_at.desc())
    )
    if spec_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a specification before generating a report.",
        )

    api_spec = ApiSpecification.model_validate(spec_row.normalized_json)
    db_findings = db.scalars(select(Finding).where(Finding.assessment_id == assessment.id)).all()
    core_findings = [_db_finding_to_core(f) for f in db_findings]

    sev_counts: dict[Severity, int] = {}
    status_counts: dict[FindingStatus, int] = {}
    for cf in core_findings:
        sev_counts[cf.severity] = sev_counts.get(cf.severity, 0) + 1
        status_counts[cf.status] = status_counts.get(cf.status, 0) + 1

    result = AnalysisResult(
        assessment_id=assessment.id,
        specification=api_spec,
        findings=core_findings,
        summary=AnalysisSummary(
            total_endpoints=len(api_spec.endpoints),
            total_findings=len(core_findings),
            severity_counts=sev_counts,
            status_counts=status_counts,
        ),
    )

    rendered = (
        render_html_report(result)
        if payload.report_format == "html"
        else render_json_report(result)
    )
    report_row = Report(
        assessment_id=assessment.id,
        report_format=payload.report_format,
        content=rendered,
    )
    db.add(report_row)
    db.commit()
    db.refresh(report_row)
    return report_row


def _enforce_user_job_quota(db: Session, user_id: UUID) -> None:
    since = datetime.now(UTC) - timedelta(days=1)
    count = (
        db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.created_by == user_id, Job.created_at >= since)
        )
        or 0
    )
    if count >= settings.max_jobs_per_user_daily:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily job quota exceeded.",
        )


def _db_finding_to_core(f: Finding) -> CoreFinding:
    affected = (
        AffectedEndpoint(method=HttpMethod(f.affected_method), path=f.affected_path)
        if f.affected_method and f.affected_path
        else None
    )
    return CoreFinding(
        id=f.id,
        rule_id=f.rule_id,
        title=f.title,
        description=f.description,
        severity=Severity(f.severity),
        confidence=Confidence(f.confidence),
        status=FindingStatus(f.status),
        verification_state=VerificationState(f.verification_state),
        affected_endpoint=affected,
        evidence=[
            EvidenceItem(
                kind=e.kind,
                summary=e.summary,
                location=e.location,
                redacted_excerpt=e.redacted_excerpt,
                metadata=e.metadata_json,
            )
            for e in f.evidence_items
        ],
        recommendation=f.recommendation,
        created_at=f.created_at,
    )
