"""Unit and fixture tests for static security rules ASD001-ASD006 and ASD010."""

from __future__ import annotations

from pathlib import Path

from asd import (
    Confidence,
    FindingStatus,
    SecurityAnalyzer,
    Severity,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_asd001_missing_auth_and_utility_edge_case() -> None:
    spec_text = """
openapi: "3.0.3"
info:
  title: Auth Test
  version: "1.0"
paths:
  /health:
    get:
      responses:
        "200": { description: ok }
  /items:
    post:
      responses:
        "201": { description: created }
  /secure:
    get:
      security:
        - missingScheme: []
      responses:
        "200": { description: ok }
"""
    analyzer = SecurityAnalyzer()
    spec = analyzer.parse_spec_text(spec_text)
    result = analyzer.analyze_specification(spec)

    asd001 = [f for f in result.findings if f.rule_id == "ASD001"]
    assert len(asd001) == 3

    health_finding = next(
        f for f in asd001 if f.affected_endpoint and f.affected_endpoint.path == "/health"
    )
    assert health_finding.severity == Severity.LOW
    assert health_finding.confidence == Confidence.LOW
    assert health_finding.status == FindingStatus.NEEDS_VERIFICATION

    post_finding = next(
        f for f in asd001 if f.affected_endpoint and f.affected_endpoint.path == "/items"
    )
    assert post_finding.severity == Severity.HIGH
    assert post_finding.confidence == Confidence.HIGH

    undefined_finding = next(
        f for f in asd001 if f.affected_endpoint and f.affected_endpoint.path == "/secure"
    )
    assert undefined_finding.title == "Undefined security scheme reference"


def test_asd002_sensitive_data_positive_and_negative() -> None:
    spec_text = """
openapi: "3.0.3"
info:
  title: Sensitive Data Test
  version: "1.0"
security:
  - bearerAuth: []
paths:
  /login:
    post:
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                password:
                  type: string
                  maxLength: 128
      responses:
        "200": { description: ok }
        "429": { description: rate limited }
  /profile:
    get:
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: object
                properties:
                  password_hash: { type: string }
                  ssn: { type: string }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
"""
    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_specification(analyzer.parse_spec_text(spec_text))
    asd002 = [f for f in result.findings if f.rule_id == "ASD002"]

    # Password in POST request body should NOT trigger ASD002; response secrets/PII SHOULD trigger
    assert len(asd002) == 1
    assert asd002[0].affected_endpoint is not None
    assert asd002[0].affected_endpoint.path == "/profile"
    assert asd002[0].severity == Severity.HIGH


def test_asd003_excessive_exposure_pagination_edge_case() -> None:
    spec_text = """
openapi: "3.0.3"
info:
  title: Exposure Test
  version: "1.0"
security:
  - bearerAuth: []
paths:
  /unbounded:
    get:
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: array
                items: { type: object }
  /paginated:
    get:
      parameters:
        - name: limit
          in: query
          schema: { type: integer, minimum: 1, maximum: 100 }
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: array
                items: { type: object }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
"""
    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_specification(analyzer.parse_spec_text(spec_text))
    asd003 = [f for f in result.findings if f.rule_id == "ASD003"]
    assert len(asd003) == 1
    assert asd003[0].affected_endpoint is not None
    assert asd003[0].affected_endpoint.path == "/unbounded"
    assert asd003[0].status == FindingStatus.NEEDS_VERIFICATION


def test_asd004_cors_and_asd005_rate_limit() -> None:
    spec_text = """
openapi: "3.0.3"
info:
  title: CORS & RateLimit Test
  version: "1.0"
security:
  - bearerAuth: []
paths:
  /auth/token:
    post:
      responses:
        "200":
          description: ok
          headers:
            Access-Control-Allow-Origin:
              schema: { type: string, default: "*" }
  /safe-auth:
    post:
      responses:
        "200":
          description: ok
          headers:
            Access-Control-Allow-Origin:
              schema: { type: string, default: "https://app.example.test" }
            X-RateLimit-Limit:
              schema: { type: integer }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
"""
    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_specification(analyzer.parse_spec_text(spec_text))

    asd004 = [f for f in result.findings if f.rule_id == "ASD004"]
    assert len(asd004) == 1
    assert asd004[0].affected_endpoint is not None
    assert asd004[0].affected_endpoint.path == "/auth/token"

    asd005 = [f for f in result.findings if f.rule_id == "ASD005"]
    assert len(asd005) == 1
    assert asd005[0].affected_endpoint is not None
    assert asd005[0].affected_endpoint.path == "/auth/token"


def test_asd006_and_asd010() -> None:
    spec_text = """
openapi: "3.0.3"
info:
  title: Methods & Constraints
  version: "1.0"
paths:
  /diag:
    trace:
      responses:
        "200": { description: ok }
  /widgets:
    post:
      security:
        - bearerAuth: []
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                name: { type: string }
                count: { type: integer }
                tags: { type: array }
      responses:
        "201": { description: created }
        "429": { description: limited }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
"""
    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_specification(analyzer.parse_spec_text(spec_text))

    asd006 = [f for f in result.findings if f.rule_id == "ASD006"]
    assert len(asd006) == 1
    assert asd006[0].affected_endpoint is not None
    assert asd006[0].affected_endpoint.path == "/diag"

    asd010 = [f for f in result.findings if f.rule_id == "ASD010"]
    assert len(asd010) == 1
    inputs = asd010[0].evidence[0].metadata["unconstrained_inputs"]
    assert inputs == ["body.name", "body.count", "body.tags"]


def test_benchmark_fixtures_vulnerable_and_hardened() -> None:
    analyzer = SecurityAnalyzer()

    vuln_result = analyzer.analyze_spec(REPO_ROOT / "examples" / "vulnerable-api.yaml")
    vuln_rules = {f.rule_id for f in vuln_result.findings}
    assert {"ASD001", "ASD002", "ASD003", "ASD004", "ASD005", "ASD006", "ASD010"}.issubset(
        vuln_rules
    )

    hardened_result = analyzer.analyze_spec(REPO_ROOT / "examples" / "hardened-api.yaml")
    assert hardened_result.findings == []
    assert hardened_result.summary.total_findings == 0
