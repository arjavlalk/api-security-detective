"""Phase 1 unit tests for core data models and engine skeleton."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from asd import (
    AccessExpectation,
    AffectedEndpoint,
    AnalysisResult,
    AnalysisSummary,
    ApiSpecification,
    AuthorizationTestRecord,
    AuthTestOutcome,
    Confidence,
    EndpointSpec,
    EvidenceItem,
    Finding,
    FindingStatus,
    HttpMethod,
    SecurityAnalyzer,
    Severity,
    SpecParseError,
    VerificationState,
    __version__,
)


def test_package_version() -> None:
    assert __version__ == "0.1.0"


def test_finding_separates_severity_and_confidence() -> None:
    finding = Finding(
        rule_id="ASD001",
        title="Missing documented authentication",
        description="Endpoint does not declare any security requirement.",
        severity=Severity.HIGH,
        confidence=Confidence.MEDIUM,
        status=FindingStatus.DETECTED,
        verification_state=VerificationState.UNVERIFIED,
        affected_endpoint=AffectedEndpoint(
            method=HttpMethod.GET,
            path="/api/v1/users",
            operation_id="listUsers",
        ),
        evidence=[
            EvidenceItem(
                kind="spec_fragment",
                summary="Operation has no security field and no global security fallback.",
                location="paths./api/v1/users.get",
            )
        ],
        recommendation="Require an explicit security scheme on this operation or globally.",
    )

    assert finding.severity == Severity.HIGH
    assert finding.confidence == Confidence.MEDIUM
    assert finding.status == FindingStatus.DETECTED
    assert finding.verification_state == VerificationState.UNVERIFIED


def test_finding_rejects_invalid_rule_id_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        Finding(
            rule_id="INVALID",
            title="Bad rule",
            description="Invalid rule id format",
            severity=Severity.LOW,
            confidence=Confidence.LOW,
            status=FindingStatus.DETECTED,
            verification_state=VerificationState.UNVERIFIED,
            recommendation="Fix rule id",
        )

    with pytest.raises(ValidationError):
        Finding(
            rule_id="ASD001",
            title="Extra field",
            description="Should reject unknown fields",
            severity=Severity.LOW,
            confidence=Confidence.LOW,
            status=FindingStatus.DETECTED,
            verification_state=VerificationState.UNVERIFIED,
            recommendation="None",
            unexpected_field="nope",  # type: ignore[call-arg]
        )


def test_analysis_result_serialization_round_trip() -> None:
    spec = ApiSpecification(
        title="Sample API",
        version="1.0.0",
        openapi_version="3.1.0",
        servers=["https://api.example.test"],
        endpoints=[
            EndpointSpec(
                path="/health",
                method=HttpMethod.GET,
                operation_id="getHealth",
            )
        ],
    )
    record = AuthorizationTestRecord(
        identity_label="anon",
        endpoint_path="/health",
        method=HttpMethod.GET,
        expected_outcome=AccessExpectation.ALLOW,
        actual_status_code=200,
        actual_outcome=AuthTestOutcome.PASSED,
        redacted_evidence="HTTP 200 OK (body omitted)",
        verification_status=VerificationState.VERIFIED,
    )
    result = AnalysisResult(
        specification=spec,
        findings=[],
        authorization_records=[record],
        summary=AnalysisSummary(
            total_endpoints=1,
            total_findings=0,
            severity_counts={},
            status_counts={},
        ),
    )

    payload = result.model_dump_json()
    restored = AnalysisResult.model_validate_json(payload)
    assert restored.specification.title == "Sample API"
    assert len(restored.authorization_records) == 1
    assert restored.authorization_records[0].actual_status_code == 200


def test_security_analyzer_missing_file_raises_spec_parse_error() -> None:
    analyzer = SecurityAnalyzer()
    with pytest.raises(SpecParseError):
        analyzer.analyze_spec("missing.yaml")
