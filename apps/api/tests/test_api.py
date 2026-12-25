"""API integration, tenant isolation, and encrypted credential tests."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from asd_api.db.base import Base, create_db_engine, get_db
from asd_api.db.models import Organization, OrganizationMember, TestIdentity, User
from asd_api.main import create_app
from asd_api.security.rate_limit import auth_rate_limiter, global_rate_limiter

SAMPLE_SPEC = """
openapi: "3.0.3"
info:
  title: API Integration Test Spec
  version: "1.0.0"
paths:
  /users:
    get:
      operationId: listUsers
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: array
                items: { type: object }
"""


@pytest.fixture()
def api_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    from asd_api.config import settings

    monkeypatch.setattr(settings, "allow_password_auth", True)
    db_file = tmp_path / "test_api.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    auth_rate_limiter.reset()
    global_rate_limiter.reset()
    with TestClient(app) as client:
        yield client, testing_session_local


def _register_and_headers(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "strong-password-123"},
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user_id"]


def test_assessment_lifecycle_and_tenant_isolation(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_client
    alice_headers, _ = _register_and_headers(client, "alice@example.test")
    bob_headers, _ = _register_and_headers(client, "bob@example.test")

    # Alice creates an assessment
    create_resp = client.post(
        "/api/v1/assessments",
        headers=alice_headers,
        json={
            "name": "Orders Security Review",
            "target_base_url": "https://staging.orders.example.test",
            "authorized_hosts": ["staging.orders.example.test"],
        },
    )
    assert create_resp.status_code == 201
    assessment_id = create_resp.json()["id"]

    # Bob cannot view Alice's assessment or list it
    assert (
        client.get(f"/api/v1/assessments/{assessment_id}", headers=bob_headers).status_code == 404
    )
    bob_list = client.get("/api/v1/assessments", headers=bob_headers).json()
    assert bob_list["total"] == 0

    # Alice uploads OpenAPI spec and runs analysis
    spec_resp = client.post(
        f"/api/v1/assessments/{assessment_id}/spec",
        headers=alice_headers,
        json={"content": SAMPLE_SPEC},
    )
    assert spec_resp.status_code == 201
    assert spec_resp.json()["title"] == "API Integration Test Spec"

    analyze_resp = client.post(
        f"/api/v1/assessments/{assessment_id}/analyze",
        headers=alice_headers,
    )
    assert analyze_resp.status_code == 202
    job_id = analyze_resp.json()["id"]

    # Bob cannot view job, endpoints, or findings
    assert client.get(f"/api/v1/jobs/{job_id}", headers=bob_headers).status_code == 404
    assert (
        client.get(f"/api/v1/assessments/{assessment_id}/findings", headers=bob_headers).status_code
        == 404
    )

    # Alice lists endpoints and findings
    ep_resp = client.get(f"/api/v1/assessments/{assessment_id}/endpoints", headers=alice_headers)
    assert ep_resp.status_code == 200
    assert ep_resp.json()["total"] == 1

    findings_resp = client.get(
        f"/api/v1/assessments/{assessment_id}/findings", headers=alice_headers
    )
    assert findings_resp.status_code == 200
    assert findings_resp.json()["total"] >= 1
    finding_id = findings_resp.json()["items"][0]["id"]

    # Bob cannot view individual finding
    assert client.get(f"/api/v1/findings/{finding_id}", headers=bob_headers).status_code == 404

    # Alice generates HTML report
    report_resp = client.post(
        f"/api/v1/assessments/{assessment_id}/reports",
        headers=alice_headers,
        json={"report_format": "html"},
    )
    assert report_resp.status_code == 201
    assert "API Security Detective Report" in report_resp.json()["content"]

    # Unregistered host is blocked for authorization tests
    bad_auth_test = client.post(
        f"/api/v1/assessments/{assessment_id}/authorization-tests",
        headers=alice_headers,
        json={
            "target_base_url": "https://evil.example.test",
            "identities": [{"label": "anon", "role": "anonymous", "headers": {}}],
        },
    )
    assert bad_auth_test.status_code == 403

    # Registered host queues job and encrypts credentials
    good_auth_test = client.post(
        f"/api/v1/assessments/{assessment_id}/authorization-tests",
        headers=alice_headers,
        json={
            "target_base_url": "https://staging.orders.example.test",
            "identities": [
                {
                    "label": "user1",
                    "role": "standard_user",
                    "headers": {"Authorization": "Bearer top-secret-user-jwt"},
                }
            ],
        },
    )
    assert good_auth_test.status_code == 202

    with session_factory() as db:
        ident = db.scalar(
            select(TestIdentity).where(TestIdentity.assessment_id == UUID(assessment_id))
        )
        assert ident is not None
        assert ident.encrypted_credentials is not None
        assert "top-secret-user-jwt" not in ident.encrypted_credentials

    # Bob cannot delete Alice's assessment, Alice can
    assert (
        client.delete(f"/api/v1/assessments/{assessment_id}", headers=bob_headers).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/assessments/{assessment_id}", headers=alice_headers).status_code
        == 204
    )


def test_organization_membership_grants_access(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_client
    owner_headers, owner_id = _register_and_headers(client, "org-owner@example.test")
    member_headers, member_id = _register_and_headers(client, "org-member@example.test")

    with session_factory() as db:
        org = Organization(name="Acme Security", slug="acme-security")
        db.add(org)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=UUID(owner_id), role="owner"))
        db.add(OrganizationMember(organization_id=org.id, user_id=UUID(member_id), role="member"))
        db.commit()
        org_id = str(org.id)

    create_resp = client.post(
        "/api/v1/assessments",
        headers=owner_headers,
        json={"name": "Shared Org Assessment", "organization_id": org_id},
    )
    assert create_resp.status_code == 201
    assessment_id = create_resp.json()["id"]

    # Org member can access shared assessment
    get_resp = client.get(f"/api/v1/assessments/{assessment_id}", headers=member_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Shared Org Assessment"

    # Unrelated user still gets 404
    outsider_headers, _ = _register_and_headers(client, "outsider@example.test")
    assert (
        client.get(f"/api/v1/assessments/{assessment_id}", headers=outsider_headers).status_code
        == 404
    )
    # Keep User imported check clean
    with session_factory() as db:
        assert db.scalar(select(User).where(User.email == "org-owner@example.test")) is not None


def test_session_expiration_and_auth_rate_limit(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_client
    headers, user_id = _register_and_headers(client, "timeout-user@example.test")

    # Expire the user's token
    with session_factory() as db:
        user = db.get(User, UUID(user_id))
        assert user is not None
        user.api_token_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    expired_resp = client.get("/api/v1/assessments", headers=headers)
    assert expired_resp.status_code == 401
    assert "expired" in expired_resp.json()["detail"].lower()

    # Exceed login rate limit (10 attempts in window -> 11th returns 429)
    for _ in range(10):
        resp = client.post(
            "/api/v1/auth/token",
            json={"email": "timeout-user@example.test", "password": "wrong-password"},
        )
        assert resp.status_code == 401

    limited = client.post(
        "/api/v1/auth/token",
        json={"email": "timeout-user@example.test", "password": "wrong-password"},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_google_sign_in_verification(
    api_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api_client
    from asd_api.config import settings

    monkeypatch.setattr(settings, "google_client_id", "test-google-client-id")
    monkeypatch.setattr(
        "asd_api.routes.v1.google_id_token.verify_oauth2_token",
        lambda token, req, aud: {
            "email": "google.user@example.test",
            "email_verified": token == "valid-google-id-token",
        },
    )

    bad_resp = client.post("/api/v1/auth/google", json={"id_token": "unverified-google-token"})
    assert bad_resp.status_code == 401

    ok_resp = client.post("/api/v1/auth/google", json={"id_token": "valid-google-id-token"})
    assert ok_resp.status_code == 200
    token_data = ok_resp.json()
    assert token_data["access_token"]
    assert token_data["expires_at"]

    # Token works for authenticated assessment queries
    me_resp = client.get(
        "/api/v1/assessments",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_resp.status_code == 200


def test_password_auth_disabled_by_default(
    api_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api_client
    from asd_api.config import settings

    monkeypatch.setattr(settings, "allow_password_auth", False)
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "blocked@example.test", "password": "strong-password-123"},
    )
    assert reg.status_code == 403
    tok = client.post(
        "/api/v1/auth/token",
        json={"email": "blocked@example.test", "password": "strong-password-123"},
    )
    assert tok.status_code == 403


def test_global_rate_limit_and_payload_size_guard(
    api_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api_client
    from asd_api.config import settings

    oversized = client.post(
        "/api/v1/auth/google",
        headers={"Content-Length": str(settings.max_request_body_bytes + 1)},
        content=b"{}",
    )
    assert oversized.status_code == 413

    monkeypatch.setattr(settings, "global_rate_limit_max_requests", 3)
    for _ in range(3):
        assert client.get("/health").status_code == 200

    blocked = client.get("/health")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
