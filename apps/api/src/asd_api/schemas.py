"""Pydantic request and response schemas for the FastAPI application."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PaginatedResponse[T](BaseModel):
    """Standard paginated list response."""

    items: list[T]
    total: int
    limit: int
    offset: int


class UserRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class GoogleAuthRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_token: str = Field(min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    user_id: UUID
    expires_at: datetime | None = None


class AssessmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    target_base_url: str | None = Field(default=None, max_length=512)
    authorized_hosts: list[str] = Field(default_factory=list)
    organization_id: UUID | None = None
    retention_days: int = Field(default=90, ge=1, le=3650)


class AssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    description: str | None
    target_base_url: str | None
    authorized_hosts: list[str]
    status: str
    owner_id: UUID
    organization_id: UUID | None
    retention_days: int
    created_at: datetime
    updated_at: datetime


class SpecUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1)


class SpecSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assessment_id: UUID
    title: str
    version: str
    openapi_version: str
    created_at: datetime


class EndpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assessment_id: UUID
    path: str
    method: str
    operation_id: str | None
    summary: str | None
    created_at: datetime


class EvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    kind: str
    summary: str
    location: str | None
    redacted_excerpt: str | None


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assessment_id: UUID
    rule_id: str
    title: str
    description: str
    severity: str
    confidence: str
    status: str
    verification_state: str
    affected_method: str | None
    affected_path: str | None
    recommendation: str
    created_at: datetime
    evidence_items: list[EvidenceResponse] = Field(default_factory=list)


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assessment_id: UUID
    job_type: str
    status: str
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class AuthorizationIdentityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=64)
    role: str = Field(min_length=1, max_length=32)
    headers: dict[str, str] = Field(default_factory=dict)


class AuthorizationTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_base_url: str = Field(min_length=1, max_length=512)
    identities: list[AuthorizationIdentityInput] = Field(min_length=1)
    path_substitutions: dict[str, str] = Field(default_factory=dict)
    allow_mutating_methods: bool = False


class ReportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_format: str = Field(default="json", pattern=r"^(json|html)$")


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    assessment_id: UUID
    report_format: str
    content: str
    created_at: datetime
