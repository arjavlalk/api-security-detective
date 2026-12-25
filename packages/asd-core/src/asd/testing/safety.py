"""Safety limits and credential/secret redaction helpers."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

_SENSITIVE_HEADER_NAMES = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-auth-token",
}

_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*")
_BASIC_RE = re.compile(r"(?i)(basic\s+)[A-Za-z0-9+/]+=*")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|secret|token|api_key|apikey|access_token|refresh_token)"
    r"(\s*[:=]\s*[\"']?)([^\"'\s,&;]+)"
)


class SafetyLimits(BaseModel):
    """Execution guardrails for controlled authorization testing."""

    model_config = ConfigDict(extra="forbid")

    max_requests: int = Field(default=50, ge=1, le=500)
    max_concurrency: int = Field(default=2, ge=1, le=10)
    timeout_seconds: float = Field(default=5.0, gt=0.1, le=30.0)
    max_response_bytes: int = Field(default=65536, ge=256, le=1_048_576)
    allow_mutating_methods: bool = False


def redact_secrets(text: str, extra_secrets: Sequence[str] = ()) -> str:
    """Redact credentials, tokens, and caller-supplied secrets from text."""
    redacted = text
    for secret in extra_secrets:
        if secret and len(secret) >= 4:
            redacted = redacted.replace(secret, "[REDACTED]")
    redacted = _BEARER_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _BASIC_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _KV_SECRET_RE.sub(r"\1\2[REDACTED]", redacted)
    return redacted


def redact_headers(
    headers: Mapping[str, str],
    extra_secrets: Sequence[str] = (),
) -> dict[str, str]:
    """Return a copy of headers with sensitive header values masked."""
    result: dict[str, str] = {}
    for key, val in headers.items():
        if key.lower() in _SENSITIVE_HEADER_NAMES:
            result[key] = "[REDACTED]"
        else:
            result[key] = redact_secrets(val, extra_secrets=extra_secrets)
    return result
