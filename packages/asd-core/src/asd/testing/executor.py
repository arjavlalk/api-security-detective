"""Controlled, scope-enforced HTTP executor for authorization testing."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from urllib.parse import urljoin

import httpx

from asd.authorization.evaluator import evaluate_authorization_response
from asd.exceptions import AuthorizationTestError, ScopeViolationError
from asd.models import (
    AuthorizationPolicyRule,
    AuthorizationTestRecord,
    AuthTestOutcome,
    HttpMethod,
    VerificationState,
)
from asd.testing.safety import SafetyLimits, redact_headers, redact_secrets
from asd.testing.scope import TargetScope, validate_redirect_url, validate_target_url


class ControlledTestExecutor:
    """Executes read-only (by default) authorization checks within strict scope limits."""

    def __init__(
        self,
        *,
        scope: TargetScope,
        limits: SafetyLimits | None = None,
        transport: httpx.BaseTransport | None = None,
        dns_resolver: Callable[[str], list[str]] | None = None,
    ) -> None:
        self.scope = scope
        self.limits = limits or SafetyLimits()
        self.transport = transport
        self.dns_resolver = dns_resolver

    def run_checks(
        self,
        base_url: str,
        rules: list[AuthorizationPolicyRule],
        *,
        identity_headers: Mapping[str, Mapping[str, str]],
        path_substitutions: Mapping[str, str] | None = None,
    ) -> list[AuthorizationTestRecord]:
        """Run controlled authorization checks for the provided policy rules."""
        if len(rules) > self.limits.max_requests:
            raise AuthorizationTestError(
                f"Requested {len(rules)} checks exceeds max_requests ({self.limits.max_requests})."
            )

        secret_values = [val for hdrs in identity_headers.values() for val in hdrs.values() if val]
        records: list[AuthorizationTestRecord] = []

        with httpx.Client(
            transport=self.transport,
            timeout=self.limits.timeout_seconds,
            follow_redirects=False,
        ) as client:
            for rule in rules:
                if (
                    rule.method not in {HttpMethod.GET, HttpMethod.HEAD}
                    and not self.limits.allow_mutating_methods
                ):
                    records.append(
                        AuthorizationTestRecord(
                            identity_label=rule.identity_label,
                            endpoint_path=rule.endpoint_path,
                            method=rule.method,
                            expected_outcome=rule.expected_outcome,
                            actual_status_code=None,
                            actual_outcome=AuthTestOutcome.SKIPPED,
                            redacted_evidence=(
                                "Skipped: mutating HTTP method requires explicit approval."
                            ),
                            verification_status=VerificationState.NOT_APPLICABLE,
                        )
                    )
                    continue

                concrete_path = rule.endpoint_path
                if path_substitutions:
                    for key, val in path_substitutions.items():
                        concrete_path = concrete_path.replace(f"{{{key}}}", val)

                target_url = urljoin(base_url.rstrip("/") + "/", concrete_path.lstrip("/"))
                try:
                    validate_target_url(
                        target_url,
                        self.scope,
                        method=rule.method,
                        dns_resolver=self.dns_resolver,
                    )
                except ScopeViolationError as exc:
                    records.append(
                        AuthorizationTestRecord(
                            identity_label=rule.identity_label,
                            endpoint_path=concrete_path,
                            method=rule.method,
                            expected_outcome=rule.expected_outcome,
                            actual_status_code=None,
                            actual_outcome=AuthTestOutcome.SKIPPED,
                            redacted_evidence=f"Blocked by scope enforcement: {exc}",
                            verification_status=VerificationState.NOT_APPLICABLE,
                        )
                    )
                    continue

                headers = dict(identity_headers.get(rule.identity_label, {}))
                status_code: int | None = None
                err_msg: str | None = None
                extra_note = ""

                try:
                    resp = client.request(rule.method.value, target_url, headers=headers)
                    status_code = resp.status_code
                    if 300 <= status_code < 400 and "location" in resp.headers:
                        loc = urljoin(target_url, resp.headers["location"])
                        validate_redirect_url(loc, self.scope, dns_resolver=self.dns_resolver)
                        extra_note = f" Redirect target validated: {loc}."
                    safe_resp_headers = redact_headers(
                        dict(resp.headers), extra_secrets=secret_values
                    )
                    extra_note += f" Headers: {safe_resp_headers}"
                except ScopeViolationError as exc:
                    err_msg = f"Redirect blocked by scope enforcement: {exc}"
                    status_code = None
                except httpx.HTTPError as exc:
                    err_msg = redact_secrets(str(exc), extra_secrets=secret_values)

                outcome, ver_status, summary = evaluate_authorization_response(
                    rule, status_code, error=err_msg
                )
                evidence = redact_secrets(
                    f"{summary}{extra_note}".strip(),
                    extra_secrets=secret_values,
                )

                records.append(
                    AuthorizationTestRecord(
                        identity_label=rule.identity_label,
                        endpoint_path=concrete_path,
                        method=rule.method,
                        expected_outcome=rule.expected_outcome,
                        actual_status_code=status_code,
                        actual_outcome=outcome,
                        redacted_evidence=evidence,
                        verification_status=ver_status,
                    )
                )

        return records
