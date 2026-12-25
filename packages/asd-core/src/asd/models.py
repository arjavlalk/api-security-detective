"""Core Pydantic data models for API Security Detective."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    """Impact severity of a security finding."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Confidence(StrEnum):
    """Confidence level that a finding represents a real issue."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingStatus(StrEnum):
    """Lifecycle status of a security finding."""

    DETECTED = "detected"
    NEEDS_VERIFICATION = "needs_verification"
    CONFIRMED = "confirmed"
    FALSE_POSITIVE = "false_positive"
    INCONCLUSIVE = "inconclusive"


class VerificationState(StrEnum):
    """Verification state for a finding."""

    UNVERIFIED = "unverified"
    PENDING = "pending"
    VERIFIED = "verified"
    NOT_APPLICABLE = "not_applicable"


class HttpMethod(StrEnum):
    """Supported HTTP methods in OpenAPI specifications."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"
    TRACE = "TRACE"


class IdentityRole(StrEnum):
    """Standard test identity roles for controlled authorization testing."""

    ANONYMOUS = "anonymous"
    STANDARD_USER = "standard_user"
    SECONDARY_USER = "secondary_user"
    ADMIN = "admin"


class AccessExpectation(StrEnum):
    """Expected authorization outcome for an identity on an operation."""

    ALLOW = "allow"
    DENY = "deny"


class AuthTestOutcome(StrEnum):
    """Observed evaluation outcome of an authorization test."""

    PASSED = "passed"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"
    SKIPPED = "skipped"


class ParameterSpec(BaseModel):
    """Normalized OpenAPI operation parameter."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    location: str = Field(description="Parameter location: path, query, header, or cookie.")
    required: bool = False
    schema_type: str | None = None
    constraints: dict[str, Any] = Field(default_factory=dict)


class SecuritySchemeSpec(BaseModel):
    """Normalized OpenAPI security scheme definition."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    scheme_type: str = Field(
        description="OpenAPI security scheme type (http, apiKey, oauth2, etc.)."
    )
    scheme: str | None = None
    bearer_format: str | None = None
    in_location: str | None = None


class EndpointSpec(BaseModel):
    """Normalized API endpoint operation."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)
    method: HttpMethod
    operation_id: str | None = None
    summary: str | None = None
    tags: list[str] = Field(default_factory=list)
    parameters: list[ParameterSpec] = Field(default_factory=list)
    request_body_schema: dict[str, Any] | None = None
    response_schemas: dict[str, dict[str, Any]] = Field(default_factory=dict)
    response_status_codes: list[str] = Field(default_factory=list)
    response_headers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    security_requirements: list[dict[str, list[str]]] = Field(default_factory=list)
    deprecated: bool = False


class ApiSpecification(BaseModel):
    """Normalized representation of an OpenAPI 3.x specification."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    version: str = Field(min_length=1)
    openapi_version: str = Field(min_length=1)
    servers: list[str] = Field(default_factory=list)
    security_schemes: dict[str, SecuritySchemeSpec] = Field(default_factory=dict)
    global_security: list[dict[str, list[str]]] = Field(default_factory=list)
    endpoints: list[EndpointSpec] = Field(default_factory=list)


class AffectedEndpoint(BaseModel):
    """Reference to an endpoint affected by a finding."""

    model_config = ConfigDict(extra="forbid")

    method: HttpMethod
    path: str = Field(min_length=1)
    operation_id: str | None = None


class EvidenceItem(BaseModel):
    """Minimal, redacted evidence supporting a finding."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(
        min_length=1,
        description="Evidence category, e.g. spec_fragment or http_trace.",
    )
    summary: str = Field(min_length=1)
    location: str | None = None
    redacted_excerpt: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Finding(BaseModel):
    """A security finding produced by a deterministic rule or authorized test."""

    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    rule_id: str = Field(pattern=r"^ASD\d{3}$")
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    severity: Severity
    confidence: Confidence
    status: FindingStatus
    verification_state: VerificationState
    affected_endpoint: AffectedEndpoint | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)
    recommendation: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestIdentityConfig(BaseModel):
    """Non-secret metadata for a controlled authorization test identity."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1)
    role: IdentityRole
    has_credentials: bool = False


class AuthorizationPolicyRule(BaseModel):
    """Expected authorization policy for an identity on an endpoint and method."""

    model_config = ConfigDict(extra="forbid")

    identity_label: str = Field(min_length=1)
    role: IdentityRole
    endpoint_path: str = Field(min_length=1)
    method: HttpMethod
    expected_outcome: AccessExpectation


class AuthorizationTestRecord(BaseModel):
    """Recorded result of a single controlled authorization check."""

    model_config = ConfigDict(extra="forbid")

    identity_label: str = Field(min_length=1)
    endpoint_path: str = Field(min_length=1)
    method: HttpMethod
    expected_outcome: AccessExpectation
    actual_status_code: int | None = Field(default=None, ge=100, le=599)
    actual_outcome: AuthTestOutcome
    redacted_evidence: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    verification_status: VerificationState = VerificationState.UNVERIFIED


class AnalysisSummary(BaseModel):
    """Aggregated counts for an analysis run."""

    model_config = ConfigDict(extra="forbid")

    total_endpoints: int = Field(ge=0)
    total_findings: int = Field(ge=0)
    severity_counts: dict[Severity, int] = Field(default_factory=dict)
    status_counts: dict[FindingStatus, int] = Field(default_factory=dict)


class AnalysisResult(BaseModel):
    """Complete output of a specification or authorization analysis."""

    model_config = ConfigDict(extra="forbid")

    assessment_id: UUID = Field(default_factory=uuid4)
    engine_version: str = Field(default="0.1.0")
    specification: ApiSpecification
    findings: list[Finding] = Field(default_factory=list)
    authorization_records: list[AuthorizationTestRecord] = Field(default_factory=list)
    summary: AnalysisSummary
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
