"""CLI tests for the asd command-line interface."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from asd_cli.main import app

runner = CliRunner()
REPO_ROOT = Path(__file__).resolve().parents[3]


def test_cli_version() -> None:
    res = runner.invoke(app, ["version"])
    assert res.exit_code == 0
    assert "asd 0.1.0" in res.stdout


def test_cli_analyze_endpoints_findings_and_report(tmp_path: Path) -> None:
    vuln_spec = REPO_ROOT / "examples" / "vulnerable-api.yaml"
    assessment_json = tmp_path / "assessment.json"
    report_html = tmp_path / "report.html"

    # analyze with --fail-on high should exit 1 when high findings exist
    res_fail = runner.invoke(
        app,
        ["analyze", str(vuln_spec), "-o", str(assessment_json), "--fail-on", "high"],
    )
    assert res_fail.exit_code == 1
    assert assessment_json.is_file()

    # endpoints command
    res_ep = runner.invoke(app, ["endpoints", str(vuln_spec)])
    assert res_ep.exit_code == 0
    assert "/auth/login" in res_ep.stdout

    # findings command
    res_findings = runner.invoke(app, ["findings", str(assessment_json)])
    assert res_findings.exit_code == 0
    assert "ASD001" in res_findings.stdout

    # report command
    res_report = runner.invoke(
        app,
        ["report", str(assessment_json), "--format", "html", "-o", str(report_html)],
    )
    assert res_report.exit_code == 0
    assert report_html.is_file()
    assert "API Security Detective Report" in report_html.read_text(encoding="utf-8")


def test_cli_invalid_spec_returns_exit_code_2(tmp_path: Path) -> None:
    res = runner.invoke(app, ["analyze", str(tmp_path / "does-not-exist.yaml")])
    assert res.exit_code == 2
