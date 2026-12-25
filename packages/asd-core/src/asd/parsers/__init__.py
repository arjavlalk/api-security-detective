"""OpenAPI specification parsers and normalizers."""

from asd.parsers.normalizer import (
    DEFAULT_MAX_REF_DEPTH,
    normalize_openapi,
    resolve_json_pointer,
    resolve_local_refs,
)
from asd.parsers.openapi import (
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_SPEC_BYTES,
    load_openapi_file,
    parse_openapi_text,
)

__all__ = [
    "DEFAULT_MAX_DEPTH",
    "DEFAULT_MAX_REF_DEPTH",
    "DEFAULT_MAX_SPEC_BYTES",
    "load_openapi_file",
    "normalize_openapi",
    "parse_openapi_text",
    "resolve_json_pointer",
    "resolve_local_refs",
]
