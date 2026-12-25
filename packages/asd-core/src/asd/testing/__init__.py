"""Scope enforcement, SSRF protection, and controlled test execution."""

from asd.testing.executor import ControlledTestExecutor
from asd.testing.safety import SafetyLimits, redact_headers, redact_secrets
from asd.testing.scope import (
    TargetScope,
    is_blocked_ip,
    validate_redirect_url,
    validate_target_url,
)

__all__ = [
    "ControlledTestExecutor",
    "SafetyLimits",
    "TargetScope",
    "is_blocked_ip",
    "redact_headers",
    "redact_secrets",
    "validate_redirect_url",
    "validate_target_url",
]
