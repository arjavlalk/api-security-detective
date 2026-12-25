"""Installable CLI for API Security Detective."""

from __future__ import annotations

import os
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from asd import AnalysisResult, ASDError, SecurityAnalyzer, Severity, __version__
from asd.reporting import render_html_report, render_json_report

app = typer.Typer(
    name="asd",
    help="API Security Detective — OpenAPI security analyzer and authorization tester.",
    no_args_is_help=True,
)

_SEVERITY_RANK: dict[Severity, int] = {
    Severity.INFO: 0,
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}


class ReportFormat(StrEnum):
    """Supported CLI report output formats."""

    JSON = "json"
    HTML = "html"


@app.command()
def version() -> None:
    """Print the installed API Security Detective version."""
    typer.echo(f"asd {__version__}")


@app.command()
def analyze(
    spec_path: Annotated[Path, typer.Argument(help="Path to OpenAPI 3.x JSON or YAML file.")],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write report output to a file."),
    ] = None,
    report_format: Annotated[
        ReportFormat,
        typer.Option("--format", "-f", help="Output format when writing or printing."),
    ] = ReportFormat.JSON,
    fail_on: Annotated[
        Severity | None,
        typer.Option("--fail-on", help="Exit with code 1 if any finding meets this severity."),
    ] = None,
) -> None:
    """Analyze an OpenAPI 3.x specification locally without a web account."""
    analyzer = SecurityAnalyzer()
    try:
        result = analyzer.analyze_spec(spec_path)
    except ASDError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    rendered = (
        render_html_report(result)
        if report_format == ReportFormat.HTML
        else render_json_report(result)
    )

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(
            f"Analyzed {result.summary.total_endpoints} endpoint(s), "
            f"found {result.summary.total_findings} issue(s). Saved to {output}."
        )
    else:
        typer.echo(rendered)

    if fail_on is not None:
        threshold = _SEVERITY_RANK[fail_on]
        if any(_SEVERITY_RANK[f.severity] >= threshold for f in result.findings):
            raise typer.Exit(code=1)


@app.command()
def endpoints(
    spec_path: Annotated[Path, typer.Argument(help="Path to OpenAPI 3.x JSON or YAML file.")],
) -> None:
    """List normalized endpoints extracted from an OpenAPI 3.x specification."""
    analyzer = SecurityAnalyzer()
    try:
        spec = analyzer.parse_spec(spec_path)
    except ASDError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    typer.echo(f"{spec.title} ({spec.version}) - {len(spec.endpoints)} endpoint(s)")
    for ep in spec.endpoints:
        auth_label = "auth" if ep.security_requirements else "no-auth"
        op_id = ep.operation_id or "-"
        typer.echo(f"{ep.method.value:<7} {ep.path} [{op_id}] ({auth_label})")


@app.command()
def findings(
    assessment_path: Annotated[Path, typer.Argument(help="Path to an assessment JSON file.")],
) -> None:
    """Summarize findings from a saved assessment JSON file."""
    result = _load_assessment(assessment_path)
    typer.echo(
        f"Assessment {result.assessment_id}: {result.summary.total_findings} finding(s) "
        f"across {result.summary.total_endpoints} endpoint(s)"
    )
    for f in result.findings:
        target = (
            f"{f.affected_endpoint.method.value} {f.affected_endpoint.path}"
            if f.affected_endpoint
            else "N/A"
        )
        typer.echo(
            f"[{f.rule_id}] {f.severity.value.upper()} ({f.confidence.value} conf, "
            f"{f.status.value}) {target} - {f.title}"
        )


@app.command()
def report(
    assessment_path: Annotated[Path, typer.Argument(help="Path to an assessment JSON file.")],
    report_format: Annotated[
        ReportFormat,
        typer.Option("--format", "-f", help="Report format: json or html."),
    ] = ReportFormat.HTML,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Optional output file path."),
    ] = None,
) -> None:
    """Generate a JSON or HTML report from a saved assessment JSON file."""
    result = _load_assessment(assessment_path)
    rendered = (
        render_html_report(result)
        if report_format == ReportFormat.HTML
        else render_json_report(result)
    )
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote {report_format.value} report to {output}")
    else:
        typer.echo(rendered)


def get_remote_config() -> tuple[str | None, bool]:
    """Return configured hosted API URL and whether an auth token is present."""
    api_url = os.environ.get("ASD_API_URL")
    has_token = bool(os.environ.get("ASD_API_TOKEN"))
    return api_url, has_token


def _load_assessment(assessment_path: Path) -> AnalysisResult:
    if not assessment_path.is_file():
        typer.secho(f"Error: Assessment file not found: {assessment_path}", err=True)
        raise typer.Exit(code=2)
    try:
        return AnalysisResult.model_validate_json(assessment_path.read_text(encoding="utf-8"))
    except Exception as exc:
        typer.secho(f"Error: Invalid assessment JSON: {exc}", err=True)
        raise typer.Exit(code=2) from exc


def main() -> None:
    """Console script entry point."""
    app()


if __name__ == "__main__":
    main()
