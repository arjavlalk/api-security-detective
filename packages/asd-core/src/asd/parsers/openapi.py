"""Safe OpenAPI 3.x JSON and YAML loader with size, depth, and $ref restrictions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from asd.exceptions import SpecParseError, SpecSizeLimitError, SpecValidationError

DEFAULT_MAX_SPEC_BYTES = 5 * 1024 * 1024  # 5 MiB
DEFAULT_MAX_DEPTH = 64


def load_openapi_file(
    spec_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_SPEC_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> dict[str, Any]:
    """Load and validate an OpenAPI 3.x document from a local file path."""
    path = Path(spec_path)
    if not path.is_file():
        raise SpecParseError(f"Specification file not found: {path}")

    size = path.stat().st_size
    if size > max_bytes:
        raise SpecSizeLimitError(
            f"Specification size ({size} bytes) exceeds limit ({max_bytes} bytes)."
        )

    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecParseError(f"Unable to read specification file: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise SpecParseError(f"Specification file is not valid UTF-8: {exc}") from exc

    return parse_openapi_text(raw_text, max_bytes=max_bytes, max_depth=max_depth)


def parse_openapi_text(
    raw_text: str,
    *,
    max_bytes: int = DEFAULT_MAX_SPEC_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> dict[str, Any]:
    """Parse and validate an OpenAPI 3.x JSON or YAML string without network access."""
    encoded_size = len(raw_text.encode("utf-8"))
    if encoded_size > max_bytes:
        raise SpecSizeLimitError(
            f"Specification size ({encoded_size} bytes) exceeds limit ({max_bytes} bytes)."
        )

    if not raw_text.strip():
        raise SpecParseError("Specification content is empty.")

    data = _parse_raw(raw_text)
    if not isinstance(data, dict):
        raise SpecValidationError("OpenAPI document root must be a mapping/object.")

    _validate_structure_and_limits(data, max_depth=max_depth)
    return data


def _parse_raw(raw_text: str) -> Any:
    stripped = raw_text.lstrip()
    if stripped.startswith("{"):
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise SpecParseError(f"Malformed JSON specification: {exc}") from exc

    try:
        return yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise SpecParseError(f"Malformed YAML specification: {exc}") from exc


def _validate_structure_and_limits(doc: dict[str, Any], *, max_depth: int) -> None:
    _check_depth_and_refs(doc, max_depth=max_depth)

    openapi_version = doc.get("openapi")
    if not isinstance(openapi_version, str) or not openapi_version.startswith("3."):
        raise SpecValidationError(
            f"Unsupported or missing OpenAPI version: {openapi_version!r}. Expected 3.x."
        )

    info = doc.get("info")
    if not isinstance(info, dict):
        raise SpecValidationError("OpenAPI document must contain an 'info' object.")
    if not isinstance(info.get("title"), str) or not info["title"].strip():
        raise SpecValidationError("OpenAPI 'info.title' must be a non-empty string.")
    if not isinstance(info.get("version"), str) or not info["version"].strip():
        raise SpecValidationError("OpenAPI 'info.version' must be a non-empty string.")

    paths = doc.get("paths")
    if paths is not None and not isinstance(paths, dict):
        raise SpecValidationError("OpenAPI 'paths' must be an object when present.")


def _check_depth_and_refs(root: Any, *, max_depth: int) -> None:
    """Iteratively verify nesting depth and block all external $ref values."""
    stack: list[tuple[Any, int]] = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            raise SpecSizeLimitError(
                f"Specification nesting depth exceeds maximum allowed depth ({max_depth})."
            )

        if isinstance(node, dict):
            ref = node.get("$ref")
            if ref is not None and (not isinstance(ref, str) or not ref.startswith("#/")):
                raise SpecValidationError(
                    f"External or invalid $ref is not permitted: {ref!r}. "
                    "Only local '#/' JSON Pointer references are allowed."
                )
            for value in node.values():
                if isinstance(value, (dict, list)):
                    stack.append((value, depth + 1))
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, (dict, list)):
                    stack.append((item, depth + 1))
