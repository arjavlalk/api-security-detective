"""Tests for SSRF protection, scope enforcement, secret redaction, and auth testing."""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.testclient import TestClient

from asd import (
    AccessExpectation,
    AuthorizationPolicyRule,
    AuthTestOutcome,
    HttpMethod,
    IdentityRole,
    ScopeViolationError,
    TestIdentityConfig,
    VerificationState,
)
from asd.authorization import (
    build_authorization_matrix,
    evaluate_authorization_response,
    findings_from_authorization_records,
)
from asd.parsers import normalize_openapi, parse_openapi_text
from asd.testing import (
    ControlledTestExecutor,
    SafetyLimits,
    TargetScope,
    is_blocked_ip,
    redact_headers,
    redact_secrets,
    validate_target_url,
)


def _create_vulnerable_lab_app() -> FastAPI:
    """Deliberately vulnerable local API fixture with isolated test identities."""
    app = FastAPI()
    orders = {"101": {"id": "101", "owner": "alice", "total": 99}}

    @app.get("/orders/{order_id}")
    def get_order(order_id: str, authorization: str | None = Header(default=None)) -> JSONResponse:
        # Deliberate BOLA: checks authentication but not ownership
        if authorization not in {"Bearer alice-secret-token", "Bearer bob-secret-token"}:
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        return JSONResponse(orders.get(order_id, {"id": order_id}))

    @app.get("/admin/stats")
    def admin_stats(authorization: str | None = Header(default=None)) -> JSONResponse:
        # Deliberate BFLA: allows any authenticated user, not just admin
        if authorization is None:
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        return JSONResponse({"users": 42})

    @app.get("/redirect-ssrf")
    def redirect_ssrf() -> RedirectResponse:
        return RedirectResponse(url="http://169.254.169.254/latest/meta-data/", status_code=302)

    return app


@pytest.mark.parametrize(
    "ip_str,expected",
    [
        ("127.0.0.1", True),
        ("10.0.0.5", True),
        ("172.16.0.1", True),
        ("192.168.1.10", True),
        ("169.254.169.254", True),
        ("100.64.0.1", True),
        ("::1", True),
        ("93.184.216.34", False),
    ],
)
def test_blocked_ip_detection(ip_str: str, expected: bool) -> None:
    assert is_blocked_ip(ip_str) is expected


def test_scope_and_dns_rebinding_protection() -> None:
    scope = TargetScope(
        allowed_hosts=["staging.example.test"],
        allowed_path_prefixes=["/api/"],
    )

    # Disallowed host
    with pytest.raises(ScopeViolationError):
        validate_target_url(
            "https://evil.example.test/api/v1",
            scope,
            dns_resolver=lambda _: ["93.184.216.34"],
        )

    # Disallowed path
    with pytest.raises(ScopeViolationError):
        validate_target_url(
            "https://staging.example.test/admin",
            scope,
            dns_resolver=lambda _: ["93.184.216.34"],
        )

    # DNS resolving to private/metadata IP (rebinding protection)
    with pytest.raises(ScopeViolationError, match="blocked IP"):
        validate_target_url(
            "https://staging.example.test/api/v1",
            scope,
            dns_resolver=lambda _: ["169.254.169.254"],
        )

    # Valid public resolution
    url, ips = validate_target_url(
        "https://staging.example.test/api/v1",
        scope,
        dns_resolver=lambda _: ["93.184.216.34"],
    )
    assert url == "https://staging.example.test/api/v1"
    assert ips == ["93.184.216.34"]


def test_secret_redaction() -> None:
    raw = "Authorization: Bearer super-secret-jwt-12345 api_key=my_key_999"
    redacted = redact_secrets(raw, extra_secrets=["super-secret-jwt-12345"])
    assert "super-secret-jwt-12345" not in redacted
    assert "my_key_999" not in redacted
    assert "[REDACTED]" in redacted

    hdrs = redact_headers({"Authorization": "Bearer abc", "Content-Type": "application/json"})
    assert hdrs["Authorization"] == "[REDACTED]"
    assert hdrs["Content-Type"] == "application/json"


def test_authorization_evaluation_nuance() -> None:
    deny_rule = AuthorizationPolicyRule(
        identity_label="bob",
        role=IdentityRole.SECONDARY_USER,
        endpoint_path="/orders/101",
        method=HttpMethod.GET,
        expected_outcome=AccessExpectation.DENY,
    )
    outcome, ver, _ = evaluate_authorization_response(deny_rule, 403)
    assert outcome == AuthTestOutcome.PASSED
    assert ver == VerificationState.PENDING  # 403 does not blindly prove complete security


def test_controlled_executor_against_vulnerable_lab() -> None:
    app = _create_vulnerable_lab_app()
    asgi_client = TestClient(app)
    transport = httpx.MockTransport(
        lambda request: asgi_client.request(
            request.method,
            str(request.url.raw_path, "ascii"),
            headers=dict(request.headers),
            follow_redirects=False,
        )
    )
    scope = TargetScope(
        allowed_hosts=["lab.internal"],
        allowed_path_prefixes=["/"],
        allowed_methods={HttpMethod.GET},
        allow_private_ips=True,
    )
    executor = ControlledTestExecutor(
        scope=scope,
        limits=SafetyLimits(max_requests=20, allow_mutating_methods=False),
        transport=transport,
        dns_resolver=lambda _: ["127.0.0.1"],
    )

    rules = [
        AuthorizationPolicyRule(
            identity_label="anon",
            role=IdentityRole.ANONYMOUS,
            endpoint_path="/orders/{order_id}",
            method=HttpMethod.GET,
            expected_outcome=AccessExpectation.DENY,
        ),
        AuthorizationPolicyRule(
            identity_label="bob",
            role=IdentityRole.SECONDARY_USER,
            endpoint_path="/orders/{order_id}",
            method=HttpMethod.GET,
            expected_outcome=AccessExpectation.DENY,
        ),
        AuthorizationPolicyRule(
            identity_label="alice",
            role=IdentityRole.STANDARD_USER,
            endpoint_path="/admin/stats",
            method=HttpMethod.GET,
            expected_outcome=AccessExpectation.DENY,
        ),
        AuthorizationPolicyRule(
            identity_label="alice",
            role=IdentityRole.STANDARD_USER,
            endpoint_path="/orders/{order_id}",
            method=HttpMethod.DELETE,
            expected_outcome=AccessExpectation.DENY,
        ),
        AuthorizationPolicyRule(
            identity_label="anon",
            role=IdentityRole.ANONYMOUS,
            endpoint_path="/redirect-ssrf",
            method=HttpMethod.GET,
            expected_outcome=AccessExpectation.DENY,
        ),
    ]

    records = executor.run_checks(
        "http://lab.internal",
        rules,
        identity_headers={
            "anon": {},
            "alice": {"Authorization": "Bearer alice-secret-token"},
            "bob": {"Authorization": "Bearer bob-secret-token"},
        },
        path_substitutions={"order_id": "101"},
    )

    # Secrets must never appear in recorded evidence
    for rec in records:
        if rec.redacted_evidence:
            assert "alice-secret-token" not in rec.redacted_evidence
            assert "bob-secret-token" not in rec.redacted_evidence

    # Mutating DELETE is skipped when allow_mutating_methods=False
    delete_rec = next(r for r in records if r.method == HttpMethod.DELETE)
    assert delete_rec.actual_outcome == AuthTestOutcome.SKIPPED

    # Redirect to metadata IP is blocked
    redir_rec = next(r for r in records if r.endpoint_path == "/redirect-ssrf")
    assert redir_rec.actual_outcome == AuthTestOutcome.INCONCLUSIVE
    assert "Redirect blocked" in (redir_rec.redacted_evidence or "")

    # Findings detect BOLA (ASD007) and BFLA (ASD008)
    findings = findings_from_authorization_records(records, rules)
    rule_ids = {f.rule_id for f in findings}
    assert "ASD007" in rule_ids
    assert "ASD008" in rule_ids


def test_matrix_builder() -> None:
    spec = normalize_openapi(
        parse_openapi_text(
            """
openapi: "3.0.3"
info: { title: "Matrix", version: "1.0" }
security: [{ bearerAuth: [] }]
paths:
  /admin/users:
    get:
      responses: { "200": { description: "ok" } }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
"""
        )
    )
    identities = [
        TestIdentityConfig(label="anon", role=IdentityRole.ANONYMOUS, has_credentials=False),
        TestIdentityConfig(label="user", role=IdentityRole.STANDARD_USER, has_credentials=True),
        TestIdentityConfig(label="admin", role=IdentityRole.ADMIN, has_credentials=True),
    ]
    matrix = build_authorization_matrix(spec, identities)
    by_label = {r.identity_label: r.expected_outcome for r in matrix}
    assert by_label["anon"] == AccessExpectation.DENY
    assert by_label["user"] == AccessExpectation.DENY
    assert by_label["admin"] == AccessExpectation.ALLOW
