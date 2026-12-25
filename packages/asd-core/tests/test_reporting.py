"""Unit tests for JSON and HTML report generation."""

from __future__ import annotations

from pathlib import Path

from asd import SecurityAnalyzer
from asd.reporting import (
    render_html_report,
    render_json_report,
    write_html_report,
    write_json_report,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_json_and_html_reporting(tmp_path: Path) -> None:
    analyzer = SecurityAnalyzer()
    result = analyzer.analyze_spec(REPO_ROOT / "examples" / "vulnerable-api.yaml")

    json_str = render_json_report(result)
    assert '"rule_id": "ASD001"' in json_str

    html_str = render_html_report(result)
    assert "<!DOCTYPE html>" in html_str
    assert "Vulnerable Sample API" in html_str
    assert "ASD001" in html_str

    json_file = write_json_report(result, tmp_path / "out" / "report.json")
    html_file = write_html_report(result, tmp_path / "out" / "report.html")
    assert json_file.is_file()
    assert html_file.is_file()


def test_html_report_escapes_untrusted_spec_strings() -> None:
    analyzer = SecurityAnalyzer()
    xss_spec = """
openapi: "3.0.3"
info:
  title: "<script>alert(1)</script>"
  version: "1.0"
paths:
  /xss:
    get:
      responses:
        "200": { description: ok }
"""
    spec = analyzer.parse_spec_text(xss_spec)
    result = analyzer.analyze_specification(spec)
    html_str = render_html_report(result)
    assert "<script>alert(1)</script>" not in html_str
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_str
