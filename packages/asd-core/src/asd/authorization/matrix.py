"""Authorization matrix builder for controlled test identities."""

from __future__ import annotations

from asd.models import (
    AccessExpectation,
    ApiSpecification,
    AuthorizationPolicyRule,
    HttpMethod,
    IdentityRole,
    TestIdentityConfig,
)


def build_authorization_matrix(
    spec: ApiSpecification,
    identities: list[TestIdentityConfig],
    *,
    explicit_rules: list[AuthorizationPolicyRule] | None = None,
) -> list[AuthorizationPolicyRule]:
    """Build an expected authorization policy matrix for identities and endpoints."""
    overrides: dict[tuple[str, str, HttpMethod], AuthorizationPolicyRule] = {}
    if explicit_rules:
        for rule in explicit_rules:
            overrides[(rule.identity_label, rule.endpoint_path, rule.method)] = rule

    matrix: list[AuthorizationPolicyRule] = []
    for endpoint in spec.endpoints:
        requires_auth = bool(endpoint.security_requirements)
        is_admin_path = "/admin" in endpoint.path.lower()

        for identity in identities:
            key = (identity.label, endpoint.path, endpoint.method)
            if key in overrides:
                matrix.append(overrides[key])
                continue

            if identity.role == IdentityRole.ANONYMOUS:
                expected = AccessExpectation.DENY if requires_auth else AccessExpectation.ALLOW
            elif identity.role == IdentityRole.ADMIN:
                expected = AccessExpectation.ALLOW
            elif is_admin_path:
                expected = AccessExpectation.DENY
            else:
                expected = AccessExpectation.ALLOW

            matrix.append(
                AuthorizationPolicyRule(
                    identity_label=identity.label,
                    role=identity.role,
                    endpoint_path=endpoint.path,
                    method=endpoint.method,
                    expected_outcome=expected,
                )
            )
    return matrix
