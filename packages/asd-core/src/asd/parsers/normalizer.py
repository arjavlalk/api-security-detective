"""Normalize validated OpenAPI 3.x documents into internal ASD models."""

from __future__ import annotations

from typing import Any

from asd.exceptions import SpecSizeLimitError, SpecValidationError
from asd.models import (
    ApiSpecification,
    EndpointSpec,
    HttpMethod,
    ParameterSpec,
    SecuritySchemeSpec,
)

DEFAULT_MAX_REF_DEPTH = 16
_SUPPORTED_METHODS = {m.value.lower(): m for m in HttpMethod}


def resolve_json_pointer(doc: dict[str, Any], ref: str) -> Any:
    """Resolve a local JSON Pointer (#/...) within an OpenAPI document."""
    if not ref.startswith("#/"):
        raise SpecValidationError(f"Unsupported $ref format: {ref!r}")

    parts = ref[2:].split("/")
    current: Any = doc
    for raw_part in parts:
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list):
            try:
                index = int(part)
                current = current[index]
            except (ValueError, IndexError) as exc:
                raise SpecValidationError(f"Unresolvable $ref pointer: {ref!r}") from exc
        else:
            raise SpecValidationError(f"Unresolvable $ref pointer: {ref!r}")
    return current


def resolve_local_refs(
    node: Any,
    root: dict[str, Any],
    *,
    max_ref_depth: int = DEFAULT_MAX_REF_DEPTH,
    _stack: tuple[str, ...] = (),
) -> Any:
    """Recursively expand local #/ $ref references with cycle and depth protection."""
    if isinstance(node, list):
        return [
            resolve_local_refs(item, root, max_ref_depth=max_ref_depth, _stack=_stack)
            for item in node
        ]

    if not isinstance(node, dict):
        return node

    ref = node.get("$ref")
    if isinstance(ref, str):
        if ref in _stack:
            return {"$circular_ref": ref}
        if len(_stack) >= max_ref_depth:
            raise SpecSizeLimitError(
                f"Reference resolution depth exceeded maximum ({max_ref_depth}) at {ref!r}."
            )
        target = resolve_json_pointer(root, ref)
        resolved_target = resolve_local_refs(
            target,
            root,
            max_ref_depth=max_ref_depth,
            _stack=(*_stack, ref),
        )
        if isinstance(resolved_target, dict) and len(node) > 1:
            merged = dict(resolved_target)
            for key, val in node.items():
                if key != "$ref":
                    merged[key] = resolve_local_refs(
                        val, root, max_ref_depth=max_ref_depth, _stack=_stack
                    )
            return merged
        return resolved_target

    return {
        key: resolve_local_refs(val, root, max_ref_depth=max_ref_depth, _stack=_stack)
        for key, val in node.items()
    }


def normalize_openapi(
    doc: dict[str, Any],
    *,
    max_ref_depth: int = DEFAULT_MAX_REF_DEPTH,
) -> ApiSpecification:
    """Convert a validated OpenAPI 3.x dictionary into an ApiSpecification."""
    info = doc["info"]
    servers = _extract_servers(doc.get("servers"))
    security_schemes = _extract_security_schemes(doc)
    global_security = _extract_security_requirements(doc.get("security"))
    endpoints = _extract_endpoints(
        doc, global_security=global_security, max_ref_depth=max_ref_depth
    )

    return ApiSpecification(
        title=info["title"].strip(),
        version=info["version"].strip(),
        openapi_version=doc["openapi"],
        servers=servers,
        security_schemes=security_schemes,
        global_security=global_security,
        endpoints=endpoints,
    )


def _extract_servers(raw_servers: Any) -> list[str]:
    if not isinstance(raw_servers, list):
        return []
    urls: list[str] = []
    for entry in raw_servers:
        if isinstance(entry, dict) and isinstance(entry.get("url"), str):
            urls.append(entry["url"])
    return urls


def _extract_security_schemes(doc: dict[str, Any]) -> dict[str, SecuritySchemeSpec]:
    components = doc.get("components")
    if not isinstance(components, dict):
        return {}
    raw_schemes = components.get("securitySchemes")
    if not isinstance(raw_schemes, dict):
        return {}

    schemes: dict[str, SecuritySchemeSpec] = {}
    for name, raw_scheme in raw_schemes.items():
        if not isinstance(raw_scheme, dict):
            continue
        scheme_type = raw_scheme.get("type")
        if not isinstance(scheme_type, str) or not scheme_type:
            continue
        schemes[str(name)] = SecuritySchemeSpec(
            name=str(name),
            scheme_type=scheme_type,
            scheme=raw_scheme.get("scheme") if isinstance(raw_scheme.get("scheme"), str) else None,
            bearer_format=(
                raw_scheme.get("bearerFormat")
                if isinstance(raw_scheme.get("bearerFormat"), str)
                else None
            ),
            in_location=raw_scheme.get("in") if isinstance(raw_scheme.get("in"), str) else None,
        )
    return schemes


def _extract_security_requirements(raw_security: Any) -> list[dict[str, list[str]]]:
    if not isinstance(raw_security, list):
        return []
    requirements: list[dict[str, list[str]]] = []
    for item in raw_security:
        if not isinstance(item, dict):
            continue
        parsed: dict[str, list[str]] = {}
        for scheme_name, scopes in item.items():
            if isinstance(scopes, list):
                parsed[str(scheme_name)] = [str(s) for s in scopes]
            else:
                parsed[str(scheme_name)] = []
        requirements.append(parsed)
    return requirements


def _extract_endpoints(
    doc: dict[str, Any],
    *,
    global_security: list[dict[str, list[str]]],
    max_ref_depth: int,
) -> list[EndpointSpec]:
    raw_paths = doc.get("paths")
    if not isinstance(raw_paths, dict):
        return []

    endpoints: list[EndpointSpec] = []
    for path, path_item in raw_paths.items():
        if not isinstance(path_item, dict):
            continue
        path_params = _normalize_parameters(
            path_item.get("parameters"), doc, max_ref_depth=max_ref_depth
        )

        for method_key, operation in path_item.items():
            http_method = _SUPPORTED_METHODS.get(str(method_key).lower())
            if http_method is None or not isinstance(operation, dict):
                continue

            op_params = _normalize_parameters(
                operation.get("parameters"), doc, max_ref_depth=max_ref_depth
            )
            merged_params = _merge_parameters(path_params, op_params)

            request_body_schema = _extract_request_body_schema(
                operation.get("requestBody"), doc, max_ref_depth=max_ref_depth
            )
            response_schemas, response_status_codes, response_headers = _extract_responses(
                operation.get("responses"), doc, max_ref_depth=max_ref_depth
            )

            if "security" in operation:
                security_reqs = _extract_security_requirements(operation.get("security"))
            else:
                security_reqs = list(global_security)

            tags = (
                [str(t) for t in operation["tags"]]
                if isinstance(operation.get("tags"), list)
                else []
            )

            endpoints.append(
                EndpointSpec(
                    path=str(path),
                    method=http_method,
                    operation_id=(
                        operation.get("operationId")
                        if isinstance(operation.get("operationId"), str)
                        else None
                    ),
                    summary=(
                        operation.get("summary")
                        if isinstance(operation.get("summary"), str)
                        else None
                    ),
                    tags=tags,
                    parameters=merged_params,
                    request_body_schema=request_body_schema,
                    response_schemas=response_schemas,
                    response_status_codes=response_status_codes,
                    response_headers=response_headers,
                    security_requirements=security_reqs,
                    deprecated=bool(operation.get("deprecated", False)),
                )
            )
    return endpoints


def _normalize_parameters(
    raw_params: Any,
    root: dict[str, Any],
    *,
    max_ref_depth: int,
) -> list[ParameterSpec]:
    if not isinstance(raw_params, list):
        return []

    params: list[ParameterSpec] = []
    for raw_param in raw_params:
        resolved = resolve_local_refs(raw_param, root, max_ref_depth=max_ref_depth)
        if not isinstance(resolved, dict):
            continue
        name = resolved.get("name")
        location = resolved.get("in")
        if not isinstance(name, str) or not name or not isinstance(location, str) or not location:
            continue

        schema = resolved.get("schema")
        schema_type: str | None = None
        constraints: dict[str, Any] = {}
        if isinstance(schema, dict):
            raw_type = schema.get("type")
            if isinstance(raw_type, str):
                schema_type = raw_type
            for key in (
                "minimum",
                "maximum",
                "minLength",
                "maxLength",
                "pattern",
                "enum",
                "format",
            ):
                if key in schema:
                    constraints[key] = schema[key]

        params.append(
            ParameterSpec(
                name=name,
                location=location,
                required=bool(resolved.get("required", False)),
                schema_type=schema_type,
                constraints=constraints,
            )
        )
    return params


def _merge_parameters(
    path_params: list[ParameterSpec],
    op_params: list[ParameterSpec],
) -> list[ParameterSpec]:
    merged: dict[tuple[str, str], ParameterSpec] = {(p.name, p.location): p for p in path_params}
    for p in op_params:
        merged[(p.name, p.location)] = p
    return list(merged.values())


def _extract_media_schema(
    content: Any,
    root: dict[str, Any],
    *,
    max_ref_depth: int,
) -> dict[str, Any] | None:
    if not isinstance(content, dict):
        return None
    media_obj = content.get("application/json")
    if not isinstance(media_obj, dict):
        for candidate in content.values():
            if isinstance(candidate, dict):
                media_obj = candidate
                break
    if not isinstance(media_obj, dict):
        return None
    schema = media_obj.get("schema")
    if not isinstance(schema, dict):
        return None
    resolved = resolve_local_refs(schema, root, max_ref_depth=max_ref_depth)
    return resolved if isinstance(resolved, dict) else None


def _extract_request_body_schema(
    raw_body: Any,
    root: dict[str, Any],
    *,
    max_ref_depth: int,
) -> dict[str, Any] | None:
    if not isinstance(raw_body, dict):
        return None
    resolved = resolve_local_refs(raw_body, root, max_ref_depth=max_ref_depth)
    if not isinstance(resolved, dict):
        return None
    return _extract_media_schema(resolved.get("content"), root, max_ref_depth=max_ref_depth)


def _extract_responses(
    raw_responses: Any,
    root: dict[str, Any],
    *,
    max_ref_depth: int,
) -> tuple[dict[str, dict[str, Any]], list[str], dict[str, dict[str, Any]]]:
    if not isinstance(raw_responses, dict):
        return {}, [], {}
    schemas: dict[str, dict[str, Any]] = {}
    status_codes: list[str] = []
    headers_by_status: dict[str, dict[str, Any]] = {}
    for status_code, raw_resp in raw_responses.items():
        code_str = str(status_code)
        status_codes.append(code_str)
        resolved = resolve_local_refs(raw_resp, root, max_ref_depth=max_ref_depth)
        if not isinstance(resolved, dict):
            continue
        schema = _extract_media_schema(resolved.get("content"), root, max_ref_depth=max_ref_depth)
        if schema is not None:
            schemas[code_str] = schema
        raw_headers = resolved.get("headers")
        if isinstance(raw_headers, dict) and raw_headers:
            headers_by_status[code_str] = {
                str(h_name): h_val
                for h_name, h_val in raw_headers.items()
                if isinstance(h_val, dict)
            }
    return schemas, status_codes, headers_by_status
