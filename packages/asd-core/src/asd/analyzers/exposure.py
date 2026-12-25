"""Static data exposure, CORS, and rate-limit analyzers (ASD002, ASD003, ASD004, ASD005)."""

from __future__ import annotations

from typing import Any

from asd.models import (
    AffectedEndpoint,
    ApiSpecification,
    Confidence,
    EndpointSpec,
    EvidenceItem,
    Finding,
    FindingStatus,
    HttpMethod,
    Severity,
    VerificationState,
)

_SECRET_FIELD_NAMES = {
    "password",
    "passwd",
    "password_hash",
    "secret",
    "client_secret",
    "api_key",
    "apikey",
    "private_key",
    "access_token",
    "refresh_token",
    "pin",
    "cvv",
    "salt",
}

_PII_FIELD_NAMES = {
    "ssn",
    "social_security_number",
    "credit_card",
    "card_number",
    "iban",
}

_DEBUG_FIELD_NAMES = {
    "stack_trace",
    "traceback",
    "internal_id",
    "db_id",
    "debug_info",
    "raw_sql",
}

_PAGINATION_KEYS = {
    "limit",
    "offset",
    "cursor",
    "next_cursor",
    "page",
    "per_page",
    "total",
    "total_count",
    "has_more",
}

_RATE_LIMIT_HEADERS = {
    "x-ratelimit-limit",
    "ratelimit-limit",
    "x-rate-limit-limit",
    "retry-after",
}

_HIGH_RISK_RATE_LIMIT_KEYWORDS = (
    "login",
    "auth",
    "token",
    "password",
    "reset",
    "register",
    "signup",
    "otp",
    "verify",
)


def analyze_exposure(spec: ApiSpecification) -> list[Finding]:
    """Run ASD002, ASD003, ASD004, and ASD005 across all endpoints."""
    findings: list[Finding] = []
    for endpoint in spec.endpoints:
        findings.extend(_check_asd002_sensitive_data(endpoint))
        findings.extend(_check_asd003_excessive_exposure(endpoint))
        findings.extend(_check_asd004_unrestricted_cors(endpoint))
        findings.extend(_check_asd005_missing_rate_limit(endpoint))
    return findings


def _check_asd002_sensitive_data(endpoint: EndpointSpec) -> list[Finding]:
    affected = AffectedEndpoint(
        method=endpoint.method,
        path=endpoint.path,
        operation_id=endpoint.operation_id,
    )
    findings: list[Finding] = []

    # 1. Sensitive query/path parameters (secrets/PII in URL)
    url_sensitive = [
        p.name
        for p in endpoint.parameters
        if p.location in {"query", "path"}
        and p.name.lower() in (_SECRET_FIELD_NAMES | _PII_FIELD_NAMES | {"token"})
    ]
    if url_sensitive:
        findings.append(
            Finding(
                rule_id="ASD002",
                title="Sensitive data in URL parameters",
                description=(
                    f"{endpoint.method.value} {endpoint.path} accepts sensitive parameter(s) "
                    f"in the URL ({', '.join(url_sensitive)}), which may be logged in proxies "
                    "and browser history."
                ),
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                status=FindingStatus.DETECTED,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary="Sensitive parameter name documented in query or path.",
                        location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.parameters",
                        metadata={"parameters": url_sensitive},
                    )
                ],
                recommendation=(
                    "Transmit credentials, tokens, and PII in Authorization headers or "
                    "encrypted request bodies rather than URL parameters."
                ),
            )
        )

    # 2. Sensitive fields in response schemas
    matched_secrets: list[str] = []
    matched_pii: list[str] = []
    for status_code, schema in endpoint.response_schemas.items():
        if not status_code.startswith("2"):
            continue
        field_names = _collect_schema_property_names(schema)
        for name in field_names:
            lowered = name.lower()
            if lowered in _SECRET_FIELD_NAMES:
                matched_secrets.append(name)
            elif lowered in _PII_FIELD_NAMES:
                matched_pii.append(name)

    if matched_secrets or matched_pii:
        unique_fields = sorted(set(matched_secrets + matched_pii))
        severity = Severity.HIGH if matched_secrets else Severity.MEDIUM
        findings.append(
            Finding(
                rule_id="ASD002",
                title="Sensitive data in response schema",
                description=(
                    f"{endpoint.method.value} {endpoint.path} documents sensitive field(s) "
                    f"in response schema: {', '.join(unique_fields)}."
                ),
                severity=severity,
                confidence=Confidence.MEDIUM,
                status=FindingStatus.NEEDS_VERIFICATION,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary="Sensitive property names found in 2xx response schema.",
                        location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.responses",
                        metadata={"fields": unique_fields},
                    )
                ],
                recommendation=(
                    "Remove secret/credential fields from API responses and mask or minimize "
                    "sensitive PII fields."
                ),
            )
        )

    return findings


def _check_asd003_excessive_exposure(endpoint: EndpointSpec) -> list[Finding]:
    affected = AffectedEndpoint(
        method=endpoint.method,
        path=endpoint.path,
        operation_id=endpoint.operation_id,
    )
    indicators: list[str] = []
    param_names = {p.name.lower() for p in endpoint.parameters}

    for status_code, schema in endpoint.response_schemas.items():
        if not status_code.startswith("2"):
            continue

        if schema.get("additionalProperties") is True:
            indicators.append(f"Response {status_code} allows arbitrary additionalProperties.")

        if schema.get("type") == "array" and not (param_names & _PAGINATION_KEYS):
            indicators.append(
                f"Response {status_code} returns an array without pagination parameters."
            )

        prop_names = {name.lower() for name in _collect_schema_property_names(schema)}
        debug_hits = sorted(prop_names & _DEBUG_FIELD_NAMES)
        if debug_hits:
            indicators.append(
                f"Response {status_code} includes internal/debug fields: {', '.join(debug_hits)}."
            )

    if not indicators:
        return []

    return [
        Finding(
            rule_id="ASD003",
            title="Excessive data exposure indicators",
            description=(
                f"{endpoint.method.value} {endpoint.path} shows response schema indicators "
                "of potential excessive data exposure."
            ),
            severity=Severity.MEDIUM,
            confidence=Confidence.LOW,
            status=FindingStatus.NEEDS_VERIFICATION,
            verification_state=VerificationState.UNVERIFIED,
            affected_endpoint=affected,
            evidence=[
                EvidenceItem(
                    kind="spec_fragment",
                    summary="; ".join(indicators),
                    location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.responses",
                    metadata={"indicators": indicators},
                )
            ],
            recommendation=(
                "Define explicit response DTO schemas with additionalProperties: false, "
                "enforce pagination on collection endpoints, and strip internal/debug fields."
            ),
        )
    ]


def _check_asd004_unrestricted_cors(endpoint: EndpointSpec) -> list[Finding]:
    affected = AffectedEndpoint(
        method=endpoint.method,
        path=endpoint.path,
        operation_id=endpoint.operation_id,
    )
    wildcard_origin = False
    allow_credentials = False

    for headers in endpoint.response_headers.values():
        lowered_headers = {k.lower(): v for k, v in headers.items()}
        acao = lowered_headers.get("access-control-allow-origin")
        if isinstance(acao, dict) and _header_indicates_wildcard(acao):
            wildcard_origin = True
        acac = lowered_headers.get("access-control-allow-credentials")
        if isinstance(acac, dict) and _header_indicates_true(acac):
            allow_credentials = True

    if not wildcard_origin:
        return []

    severity = Severity.HIGH if allow_credentials else Severity.MEDIUM
    return [
        Finding(
            rule_id="ASD004",
            title="Unrestricted CORS indicators",
            description=(
                f"{endpoint.method.value} {endpoint.path} documents a wildcard "
                "Access-Control-Allow-Origin ('*') response header"
                + (" alongside Access-Control-Allow-Credentials." if allow_credentials else ".")
            ),
            severity=severity,
            confidence=Confidence.HIGH,
            status=FindingStatus.NEEDS_VERIFICATION,
            verification_state=VerificationState.UNVERIFIED,
            affected_endpoint=affected,
            evidence=[
                EvidenceItem(
                    kind="spec_fragment",
                    summary="Wildcard Access-Control-Allow-Origin documented in response headers.",
                    location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.responses",
                    metadata={"allow_credentials": allow_credentials},
                )
            ],
            recommendation=(
                "Restrict Access-Control-Allow-Origin to an explicit allowlist of trusted origins "
                "and avoid wildcard origins on authenticated or sensitive endpoints."
            ),
        )
    ]


def _check_asd005_missing_rate_limit(endpoint: EndpointSpec) -> list[Finding]:
    has_429 = "429" in endpoint.response_status_codes
    has_rate_header = any(
        header_name.lower() in _RATE_LIMIT_HEADERS
        for headers in endpoint.response_headers.values()
        for header_name in headers
    )
    if has_429 or has_rate_header:
        return []

    path_lower = endpoint.path.lower()
    is_sensitive_action = any(kw in path_lower for kw in _HIGH_RISK_RATE_LIMIT_KEYWORDS)
    is_mutating = endpoint.method in {
        HttpMethod.POST,
        HttpMethod.PUT,
        HttpMethod.PATCH,
        HttpMethod.DELETE,
    }

    if not is_sensitive_action and not is_mutating:
        return []

    severity = Severity.MEDIUM if is_sensitive_action else Severity.LOW
    return [
        Finding(
            rule_id="ASD005",
            title="Missing rate-limit documentation",
            description=(
                f"{endpoint.method.value} {endpoint.path} does not document a 429 Too Many "
                "Requests response or rate-limit headers."
            ),
            severity=severity,
            confidence=Confidence.LOW,
            status=FindingStatus.NEEDS_VERIFICATION,
            verification_state=VerificationState.UNVERIFIED,
            affected_endpoint=AffectedEndpoint(
                method=endpoint.method,
                path=endpoint.path,
                operation_id=endpoint.operation_id,
            ),
            evidence=[
                EvidenceItem(
                    kind="spec_fragment",
                    summary="No 429 response or RateLimit/Retry-After headers documented.",
                    location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.responses",
                )
            ],
            recommendation=(
                "Enforce and document rate limiting (429 status and RateLimit/Retry-After "
                "headers), especially on authentication and state-changing endpoints."
            ),
        )
    ]


def _collect_schema_property_names(schema: dict[str, Any]) -> list[str]:
    names: list[str] = []
    stack: list[Any] = [schema]
    visited = 0
    while stack and visited < 500:
        visited += 1
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        props = node.get("properties")
        if isinstance(props, dict):
            for key, subschema in props.items():
                names.append(str(key))
                if isinstance(subschema, dict):
                    stack.append(subschema)
        items = node.get("items")
        if isinstance(items, dict):
            stack.append(items)
        for combiner in ("allOf", "oneOf", "anyOf"):
            sublist = node.get(combiner)
            if isinstance(sublist, list):
                stack.extend(sublist)
    return names


def _header_indicates_wildcard(header_spec: dict[str, Any]) -> bool:
    schema = header_spec.get("schema")
    if isinstance(schema, dict):
        if schema.get("default") == "*" or schema.get("example") == "*":
            return True
        enum_vals = schema.get("enum")
        if isinstance(enum_vals, list) and "*" in enum_vals:
            return True
    return header_spec.get("example") == "*"


def _header_indicates_true(header_spec: dict[str, Any]) -> bool:
    schema = header_spec.get("schema")
    if isinstance(schema, dict) and schema.get("default") is True:
        return True
    return header_spec.get("example") is True
