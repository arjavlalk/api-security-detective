"""Static authentication and HTTP method security analyzers (ASD001, ASD006)."""

from __future__ import annotations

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

_PUBLIC_UTILITY_PATHS = {"/health", "/healthz", "/ready", "/readyz", "/live", "/ping", "/status"}
_MUTATING_METHODS = {HttpMethod.POST, HttpMethod.PUT, HttpMethod.PATCH, HttpMethod.DELETE}


def analyze_authentication(spec: ApiSpecification) -> list[Finding]:
    """Run ASD001 and ASD006 across all endpoints in a specification."""
    findings: list[Finding] = []
    for endpoint in spec.endpoints:
        findings.extend(_check_asd001_missing_auth(endpoint, spec))
        findings.extend(_check_asd006_dangerous_methods(endpoint))
    return findings


def _check_asd001_missing_auth(
    endpoint: EndpointSpec,
    spec: ApiSpecification,
) -> list[Finding]:
    affected = AffectedEndpoint(
        method=endpoint.method,
        path=endpoint.path,
        operation_id=endpoint.operation_id,
    )

    if not endpoint.security_requirements:
        normalized_path = endpoint.path.rstrip("/").lower() or "/"
        is_utility = endpoint.method == HttpMethod.GET and normalized_path in _PUBLIC_UTILITY_PATHS
        if is_utility:
            severity = Severity.LOW
            confidence = Confidence.LOW
            status = FindingStatus.NEEDS_VERIFICATION
        elif endpoint.method in _MUTATING_METHODS:
            severity = Severity.HIGH
            confidence = Confidence.HIGH
            status = FindingStatus.DETECTED
        else:
            severity = Severity.MEDIUM
            confidence = Confidence.MEDIUM
            status = FindingStatus.DETECTED

        return [
            Finding(
                rule_id="ASD001",
                title="Missing documented authentication",
                description=(
                    f"{endpoint.method.value} {endpoint.path} does not declare any operation-level "
                    "or inherited global security requirement."
                ),
                severity=severity,
                confidence=confidence,
                status=status,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary="Operation has empty security_requirements and no global fallback.",
                        location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}",
                    )
                ],
                recommendation=(
                    "Define an explicit security requirement referencing a scheme in "
                    "components.securitySchemes, or confirm the endpoint is intentionally public."
                ),
            )
        ]

    # Check if any referenced security scheme is missing from components.securitySchemes
    unknown_schemes: list[str] = []
    for req in endpoint.security_requirements:
        for scheme_name in req:
            if scheme_name not in spec.security_schemes:
                unknown_schemes.append(scheme_name)

    if unknown_schemes:
        return [
            Finding(
                rule_id="ASD001",
                title="Undefined security scheme reference",
                description=(
                    f"{endpoint.method.value} {endpoint.path} references undefined security "
                    f"scheme(s): {', '.join(sorted(set(unknown_schemes)))}."
                ),
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                status=FindingStatus.DETECTED,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary=(
                            "Referenced security scheme missing from components.securitySchemes."
                        ),
                        location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}.security",
                        metadata={"unknown_schemes": sorted(set(unknown_schemes))},
                    )
                ],
                recommendation=(
                    "Define all referenced security schemes under components.securitySchemes."
                ),
            )
        ]

    return []


def _check_asd006_dangerous_methods(endpoint: EndpointSpec) -> list[Finding]:
    affected = AffectedEndpoint(
        method=endpoint.method,
        path=endpoint.path,
        operation_id=endpoint.operation_id,
    )

    if endpoint.method == HttpMethod.TRACE:
        return [
            Finding(
                rule_id="ASD006",
                title="Potentially dangerous HTTP method (TRACE)",
                description=(
                    f"TRACE {endpoint.path} is documented. HTTP TRACE can reflect request "
                    "headers and enable Cross-Site Tracing (XST) or credential leakage."
                ),
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                status=FindingStatus.DETECTED,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary="HTTP TRACE operation is defined in the OpenAPI specification.",
                        location=f"paths.{endpoint.path}.trace",
                    )
                ],
                recommendation=(
                    "Disable HTTP TRACE at the server/gateway and remove it from the API."
                ),
            )
        ]

    if (
        endpoint.method in {HttpMethod.DELETE, HttpMethod.PUT, HttpMethod.PATCH}
        and not endpoint.security_requirements
    ):
        return [
            Finding(
                rule_id="ASD006",
                title="Unauthenticated state-changing HTTP method",
                description=(
                    f"{endpoint.method.value} {endpoint.path} is a state-changing method "
                    "without documented authentication."
                ),
                severity=Severity.HIGH,
                confidence=Confidence.MEDIUM,
                status=FindingStatus.NEEDS_VERIFICATION,
                verification_state=VerificationState.UNVERIFIED,
                affected_endpoint=affected,
                evidence=[
                    EvidenceItem(
                        kind="spec_fragment",
                        summary=(
                            f"State-changing {endpoint.method.value} lacks security_requirements."
                        ),
                        location=f"paths.{endpoint.path}.{endpoint.method.value.lower()}",
                    )
                ],
                recommendation=(
                    "Require authentication and strict authorization checks for all "
                    "state-changing HTTP methods."
                ),
            )
        ]

    return []
