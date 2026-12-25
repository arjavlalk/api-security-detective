"""Unit tests for OpenAPI 3.x parsing, normalization, and safety limits."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from asd import (
    HttpMethod,
    SecurityAnalyzer,
    SpecParseError,
    SpecSizeLimitError,
    SpecValidationError,
)
from asd.parsers import load_openapi_file, normalize_openapi, parse_openapi_text

VALID_YAML_SPEC = """
openapi: "3.0.3"
info:
  title: Orders API
  version: "1.2.0"
servers:
  - url: https://api.orders.example.test/v1
security:
  - bearerAuth: []
paths:
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
          minLength: 3
      - name: X-Trace-Id
        in: header
        required: false
        schema:
          type: string
    get:
      operationId: getOrder
      summary: Fetch an order
      tags: [orders]
      parameters:
        - name: X-Trace-Id
          in: header
          required: true
          schema:
            type: string
            maxLength: 64
      responses:
        "200":
          description: Order found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
    post:
      operationId: updateOrder
      security: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/OrderInput"
      responses:
        "201":
          description: Updated
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      properties:
        id:
          type: string
        node:
          $ref: "#/components/schemas/Node"
    OrderInput:
      type: object
      properties:
        status:
          type: string
    Node:
      type: object
      properties:
        next:
          $ref: "#/components/schemas/Node"
"""


def test_parse_and_normalize_yaml_spec() -> None:
    doc = parse_openapi_text(VALID_YAML_SPEC)
    spec = normalize_openapi(doc)

    assert spec.title == "Orders API"
    assert spec.version == "1.2.0"
    assert spec.openapi_version == "3.0.3"
    assert spec.servers == ["https://api.orders.example.test/v1"]
    assert "bearerAuth" in spec.security_schemes
    assert spec.security_schemes["bearerAuth"].bearer_format == "JWT"
    assert spec.global_security == [{"bearerAuth": []}]
    assert len(spec.endpoints) == 2

    get_ep = next(ep for ep in spec.endpoints if ep.method == HttpMethod.GET)
    assert get_ep.operation_id == "getOrder"
    assert len(get_ep.parameters) == 2
    trace_param = next(p for p in get_ep.parameters if p.name == "X-Trace-Id")
    assert trace_param.required is True
    assert trace_param.constraints["maxLength"] == 64
    assert get_ep.security_requirements == [{"bearerAuth": []}]

    # Circular $ref is safely terminated without infinite recursion
    order_schema = get_ep.response_schemas["200"]
    assert order_schema["properties"]["node"]["properties"]["next"] == {
        "$circular_ref": "#/components/schemas/Node"
    }

    post_ep = next(ep for ep in spec.endpoints if ep.method == HttpMethod.POST)
    # Explicit empty security overrides global security
    assert post_ep.security_requirements == []
    assert post_ep.request_body_schema is not None
    assert "status" in post_ep.request_body_schema["properties"]


def test_parse_valid_json_spec(tmp_path: Path) -> None:
    spec_dict = {
        "openapi": "3.1.0",
        "info": {"title": "JSON API", "version": "0.1.0"},
        "paths": {
            "/health": {
                "get": {
                    "operationId": "healthCheck",
                    "responses": {"200": {"description": "OK"}},
                }
            }
        },
    }
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(spec_dict), encoding="utf-8")

    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_spec(spec_file)
    assert result.specification.title == "JSON API"
    assert result.summary.total_endpoints == 1
    assert result.summary.total_findings == 1
    assert result.findings[0].rule_id == "ASD001"


def test_malformed_and_invalid_specs(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"
    with pytest.raises(SpecParseError):
        load_openapi_file(missing)

    with pytest.raises(SpecParseError):
        parse_openapi_text("   \n  ")

    with pytest.raises(SpecParseError):
        parse_openapi_text("{invalid json")

    with pytest.raises(SpecParseError):
        parse_openapi_text("openapi: [unclosed")

    with pytest.raises(SpecValidationError):
        parse_openapi_text("- item1\n- item2\n")

    with pytest.raises(SpecValidationError):
        parse_openapi_text('{"swagger": "2.0", "info": {"title": "Legacy", "version": "1"}}')


@pytest.mark.parametrize(
    "external_ref",
    [
        "http://169.254.169.254/latest/meta-data/",
        "https://evil.example.test/schema.yaml",
        "file:///etc/passwd",
        "../other.yaml#/components/schemas/Secret",
    ],
)
def test_external_ref_blocked(external_ref: str) -> None:
    malicious = {
        "openapi": "3.0.0",
        "info": {"title": "SSRF Test", "version": "1.0"},
        "paths": {
            "/test": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {"application/json": {"schema": {"$ref": external_ref}}},
                        }
                    }
                }
            }
        },
    }
    with pytest.raises(SpecValidationError, match="External or invalid \\$ref"):
        parse_openapi_text(json.dumps(malicious))


def test_oversized_spec_rejected(tmp_path: Path) -> None:
    big_file = tmp_path / "big.json"
    big_file.write_text('{"openapi": "3.0.0", "info": {"title": "A", "version": "1"}}' + " " * 500)
    with pytest.raises(SpecSizeLimitError):
        load_openapi_file(big_file, max_bytes=100)


def test_excessive_nesting_depth_rejected() -> None:
    nested: dict[str, object] = {"type": "string"}
    for _ in range(25):
        nested = {"nested": nested}
    doc = {
        "openapi": "3.0.0",
        "info": {"title": "Deep", "version": "1.0"},
        "paths": {},
        "x-deep": nested,
    }
    with pytest.raises(SpecSizeLimitError, match="nesting depth"):
        parse_openapi_text(json.dumps(doc), max_depth=10)


def test_excessive_ref_chain_depth_rejected() -> None:
    schemas = {f"S{i}": {"$ref": f"#/components/schemas/S{i + 1}"} for i in range(10)}
    schemas["S10"] = {"type": "string"}
    doc = {
        "openapi": "3.0.0",
        "info": {"title": "RefBomb", "version": "1.0"},
        "paths": {
            "/boom": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {"schema": {"$ref": "#/components/schemas/S0"}}
                            },
                        }
                    }
                }
            }
        },
        "components": {"schemas": schemas},
    }
    parsed = parse_openapi_text(json.dumps(doc))
    with pytest.raises(SpecSizeLimitError, match="Reference resolution depth"):
        normalize_openapi(parsed, max_ref_depth=5)
