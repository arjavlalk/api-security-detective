"""Domain exceptions for API Security Detective."""


class ASDError(Exception):
    """Base exception for all API Security Detective errors."""


class SpecParseError(ASDError):
    """Raised when an OpenAPI document cannot be parsed as JSON or YAML."""


class SpecValidationError(ASDError):
    """Raised when an OpenAPI document fails structural or version validation."""


class SpecSizeLimitError(ASDError):
    """Raised when an OpenAPI document exceeds allowed size or complexity limits."""


class ScopeViolationError(ASDError):
    """Raised when a target host, IP, or path violates scope or SSRF safety rules."""


class AuthorizationTestError(ASDError):
    """Raised when controlled authorization testing encounters an execution error."""
