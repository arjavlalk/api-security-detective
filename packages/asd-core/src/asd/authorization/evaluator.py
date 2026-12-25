"""Authorization test outcome evaluator and finding mapper (ASD007-ASD009)."""

from __future__ import annotations

import re

from asd.models import (
    AccessExpectation,
    AffectedEndpoint,
    AuthorizationPolicyRule,
    AuthorizationTestRecord,
    AuthTestOutcome,
    Confidence,
    EvidenceItem,
    Finding,
    FindingStatus,
    IdentityRole,
    Severity,
    VerificationState,
)

_PATH_PARAM_RE = re.compile(r"\{[^}]+\}|/\d+(?:/|$)")


def evaluate_authorization_response(
    rule: AuthorizationPolicyRule,
    status_code: int | None,
    *,
    error: str | None = None,
) -> tuple[AuthTestOutcome, VerificationState, str]:
    """Evaluate an observed HTTP status against an expected authorization policy.

    Avoids naive assumptions: a 200 on an ALLOW check is verified, while a 403 on a
    DENY check is marked PENDING (consistent with denial, not proof of complete security),
    and unexpected 2xx on a DENY check is marked FAILED for review.
    """
    if error is not None or status_code is None:
        return (
            AuthTestOutcome.INCONCLUSIVE,
            VerificationState.UNVERIFIED,
            f"Request did not complete cleanly: {error or 'no status'}",
        )

    is_2xx = 200 <= status_code < 300
    is_denied = status_code in {401, 403}

    if rule.expected_outcome == AccessExpectation.DENY:
        if is_denied:
            return (
                AuthTestOutcome.PASSED,
                VerificationState.PENDING,
                f"Received {status_code} consistent with expected DENY.",
            )
        if is_2xx:
            return (
                AuthTestOutcome.FAILED,
                VerificationState.VERIFIED,
                f"Received {status_code} when policy expected DENY.",
            )
        return (
            AuthTestOutcome.INCONCLUSIVE,
            VerificationState.UNVERIFIED,
            f"Received {status_code}; cannot confirm authorization enforcement.",
        )

    # Expected ALLOW
    if is_2xx:
        return (
            AuthTestOutcome.PASSED,
            VerificationState.VERIFIED,
            f"Received {status_code} matching expected ALLOW.",
        )
    if is_denied:
        return (
            AuthTestOutcome.FAILED,
            VerificationState.VERIFIED,
            f"Received {status_code} when policy expected ALLOW.",
        )
    return (
        AuthTestOutcome.INCONCLUSIVE,
        VerificationState.UNVERIFIED,
        f"Received {status_code}; inconclusive for expected ALLOW.",
    )


def findings_from_authorization_records(
    records: list[AuthorizationTestRecord],
    rules: list[AuthorizationPolicyRule],
) -> list[Finding]:
    """Convert failed DENY authorization test records into ASD007/ASD008/ASD009 findings."""
    role_by_label = {r.identity_label: r.role for r in rules}
    findings: list[Finding] = []

    for rec in records:
        if rec.expected_outcome != AccessExpectation.DENY:
            continue
        if rec.actual_outcome != AuthTestOutcome.FAILED:
            continue

        role = role_by_label.get(rec.identity_label)
        has_object_ref = bool(_PATH_PARAM_RE.search(rec.endpoint_path))
        is_admin_target = "/admin" in rec.endpoint_path.lower()

        if has_object_ref and role in {IdentityRole.STANDARD_USER, IdentityRole.SECONDARY_USER}:
            rule_id = "ASD007"
            title = "Broken object-level authorization"
            description = (
                f"Identity {rec.identity_label!r} ({role.value}) received HTTP "
                f"{rec.actual_status_code} on {rec.method.value} {rec.endpoint_path} "
                "where access was expected to be denied."
            )
            recommendation = (
                "Enforce server-side object ownership checks comparing the authenticated "
                "principal against the target resource owner on every request."
            )
        elif is_admin_target or role == IdentityRole.ANONYMOUS:
            rule_id = "ASD008"
            title = "Broken function-level authorization"
            description = (
                f"Identity {rec.identity_label!r} received HTTP {rec.actual_status_code} on "
                f"{rec.method.value} {rec.endpoint_path} where function access was denied."
            )
            recommendation = (
                "Enforce role and permission checks at the handler or middleware layer before "
                "executing privileged or protected operations."
            )
        else:
            rule_id = "ASD009"
            title = "Insecure direct object reference indicators"
            description = (
                f"Identity {rec.identity_label!r} received HTTP {rec.actual_status_code} on "
                f"{rec.method.value} {rec.endpoint_path} where policy expected DENY."
            )
            recommendation = (
                "Replace guessable object references with opaque identifiers and validate "
                "authorization on every object lookup."
            )

        findings.append(
            Finding(
                rule_id=rule_id,
                title=title,
                description=description,
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
                status=FindingStatus.CONFIRMED,
                verification_state=VerificationState.VERIFIED,
                affected_endpoint=AffectedEndpoint(
                    method=rec.method,
                    path=rec.endpoint_path,
                ),
                evidence=[
                    EvidenceItem(
                        kind="http_trace",
                        summary=rec.redacted_evidence or "Authorization policy violation observed.",
                        location=f"{rec.method.value} {rec.endpoint_path}",
                        metadata={
                            "identity_label": rec.identity_label,
                            "status_code": rec.actual_status_code,
                        },
                    )
                ],
                recommendation=recommendation,
            )
        )

    return findings
