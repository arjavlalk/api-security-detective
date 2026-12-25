"""Static input validation and schema constraint analyzer (ASD010)."""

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
    Severity,
    VerificationState,
)


def analyze_schema_constraints(spec: ApiSpecification) -> list[Finding]:
    """Run ASD010 across all endpoint parameters and request bodies."""
    findings: list[Finding] = []
    for endpoint in spec.endpoints:
        finding = _check_asd010_missing_constraints(endpoint)
        if finding is not None:
            findings.append(finding)
    return findings


def _check_asd010_missing_constraints(endpoint: EndpointSpec) -> Finding | None:
    unconstrained: list[str] = []

    for param in endpoint.parameters:
        if _is_unconstrained_schema(
            {"type": param.schema_type, **param.constraints} if param.schema_type else {}
        ):
            unconstrained.append(f"param:{param.location}:{param.name}")

    if isinstance(endpoint.request_body_schema, dict):
        _collect_unconstrained_body_fields(
            endpoint.request_body_schema, prefix="body", out=unconstrained
        )

    if not unconstrained:
        return None

    return Finding(
        rule_id="ASD010",
        title="Missing input constraints",
        description=(
            f"{endpoint.method.value} {endpoint.path} defines input field(s) or parameter(s) "
            f"without validation bounds: {', '.join(unconstrained[:10])}"
            + ("..." if len(unconstrained) > 10 else ".")
        ),
        severity=Severity.LOW,
        confidence=Confidence.HIGH,
        status=FindingStatus.DETECTED,
        verification_state=VerificationState.UNVERIFIED,
        affected_endpoint=AffectedEndpoint(
            method=endpoint.method,
            path=endpoint.path,
            operation_id=endpoint.operation_id,
        ),
        evidence=[
            EvidenceItem(
                kind="spec_fragment",
                summary=(
                    f"{len(unconstrained)} input(s) lack type bounds "
                    "(maxLength/pattern/min/max/maxItems)."
                ),
                location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}",
                metadata={"unconstrained_inputs": unconstrained},
            )
        ],
        recommendation=(
            "Add explicit validation constraints such as maxLength, pattern, enum, or format "
            "for strings, minimum/maximum for numbers, and maxItems for arrays."
        ),
    )


def _is_unconstrained_schema(schema: dict[str, Any]) -> bool:
    schema_type = schema.get("type")
    if schema_type == "string":
        return not any(k in schema for k in ("maxLength", "pattern", "enum", "format", "const"))
    if schema_type in {"integer", "number"}:
        return not any(k in schema for k in ("minimum", "maximum", "enum", "const"))
    if schema_type == "array":
        return "maxItems" not in schema
    return False


def _collect_unconstrained_body_fields(
    schema: dict[str, Any],
    *,
    prefix: str,
    out: list[str],
    depth: int = 0,
) -> None:
    if depth > 6:
        return
    props = schema.get("properties")
    if isinstance(props, dict):
        for name, subschema in props.items():
            if not isinstance(subschema, dict):
                continue
            field_path = f"{prefix}.{name}"
            if _is_unconstrained_schema(subschema):
                out.append(field_path)
            if subschema.get("type") == "object":
                _collect_unconstrained_body_fields(
                    subschema, prefix=field_path, out=out, depth=depth + 1
                )
