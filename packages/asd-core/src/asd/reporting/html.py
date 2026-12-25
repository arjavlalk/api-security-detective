"""Self-contained, XSS-safe HTML report generator for API Security Detective."""

from __future__ import annotations

from html import escape
from pathlib import Path

from asd.models import AnalysisResult, Severity


def render_html_report(result: AnalysisResult) -> str:
    """Render an AnalysisResult into a standalone, escaped HTML report."""
    spec = result.specification
    summary = result.summary

    severity_badges = "".join(
        f'<span class="badge badge-{escape(sev.value)}">'
        f"{escape(sev.value.upper())}: {summary.severity_counts.get(sev, 0)}</span>"
        for sev in Severity
    )

    finding_rows = "\n".join(
        _render_finding_row(
            rule_id=f.rule_id,
            title=f.title,
            severity=f.severity.value,
            confidence=f.confidence.value,
            status=f.status.value,
            endpoint=(
                f"{f.affected_endpoint.method.value} {f.affected_endpoint.path}"
                if f.affected_endpoint
                else "N/A"
            ),
            description=f.description,
            recommendation=f.recommendation,
            evidence_summary="; ".join(e.summary for e in f.evidence) or "None",
        )
        for f in result.findings
    )

    if not finding_rows:
        finding_rows = '<tr><td colspan="7" class="empty">No security findings detected.</td></tr>'

    endpoint_rows = "\n".join(
        f"<tr>"
        f"<td><code>{escape(ep.method.value)}</code></td>"
        f"<td><code>{escape(ep.path)}</code></td>"
        f"<td>{escape(ep.operation_id or '-')}</td>"
        f"<td>{len(ep.parameters)}</td>"
        f"<td>{len(ep.security_requirements)}</td>"
        f"</tr>"
        for ep in spec.endpoints
    )
    if not endpoint_rows:
        endpoint_rows = '<tr><td colspan="5" class="empty">No endpoints documented.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>API Security Detective Report - {escape(spec.title)}</title>
  <style>
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      margin: 2rem; color: #0f172a; background: #f8fafc;
    }}
    .container {{
      max-width: 1120px; margin: 0 auto; background: #fff;
      padding: 2rem; border-radius: 10px; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
    }}
    h1, h2 {{ margin-top: 0; }}
    .meta {{ color: #475569; font-size: 0.92rem; margin-bottom: 1.5rem; }}
    .badges {{ display: flex; gap: 0.5rem; flex-wrap: wrap; margin: 1rem 0 1.5rem; }}
    .badge {{
      padding: 0.3rem 0.65rem; border-radius: 999px;
      font-size: 0.8rem; font-weight: 600; background: #e2e8f0;
    }}
    .badge-critical {{ background: #fee2e2; color: #991b1b; }}
    .badge-high {{ background: #ffedd5; color: #9a3412; }}
    .badge-medium {{ background: #fef9c3; color: #854d0e; }}
    .badge-low {{ background: #dbeafe; color: #1e40af; }}
    .badge-info {{ background: #f1f5f9; color: #334155; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 2rem; font-size: 0.9rem; }}
    th, td {{
      text-align: left; padding: 0.65rem;
      border-bottom: 1px solid #e2e8f0; vertical-align: top;
    }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    code {{ background: #f1f5f9; padding: 0.1rem 0.3rem; border-radius: 4px; }}
    .empty {{ text-align: center; color: #64748b; padding: 1.5rem; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>API Security Detective Report</h1>
    <div class="meta">
      <strong>API:</strong> {escape(spec.title)} ({escape(spec.version)}) &middot;
      <strong>OpenAPI:</strong> {escape(spec.openapi_version)} &middot;
      <strong>Endpoints:</strong> {summary.total_endpoints} &middot;
      <strong>Findings:</strong> {summary.total_findings} &middot;
      <strong>Generated:</strong> {escape(result.created_at.isoformat())}
    </div>
    <div class="badges">{severity_badges}</div>
    <h2>Findings</h2>
    <table>
      <thead>
        <tr>
          <th>Rule</th>
          <th>Severity</th>
          <th>Confidence</th>
          <th>Status</th>
          <th>Endpoint</th>
          <th>Details</th>
          <th>Recommendation</th>
        </tr>
      </thead>
      <tbody>
        {finding_rows}
      </tbody>
    </table>
    <h2>Endpoint Inventory</h2>
    <table>
      <thead>
        <tr>
          <th>Method</th>
          <th>Path</th>
          <th>Operation ID</th>
          <th>Parameters</th>
          <th>Security Reqs</th>
        </tr>
      </thead>
      <tbody>
        {endpoint_rows}
      </tbody>
    </table>
  </div>
</body>
</html>
"""


def write_html_report(result: AnalysisResult, output_path: str | Path) -> Path:
    """Write an AnalysisResult as a standalone HTML report."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html_report(result), encoding="utf-8")
    return path


def _render_finding_row(
    *,
    rule_id: str,
    title: str,
    severity: str,
    confidence: str,
    status: str,
    endpoint: str,
    description: str,
    recommendation: str,
    evidence_summary: str,
) -> str:
    return (
        "<tr>"
        f"<td><code>{escape(rule_id)}</code><br/><strong>{escape(title)}</strong></td>"
        f'<td><span class="badge badge-{escape(severity)}">{escape(severity.upper())}</span></td>'
        f"<td>{escape(confidence)}</td>"
        f"<td>{escape(status)}</td>"
        f"<td><code>{escape(endpoint)}</code></td>"
        f"<td>{escape(description)}<br/>"
        f"<small><strong>Evidence:</strong> {escape(evidence_summary)}</small></td>"
        f"<td>{escape(recommendation)}</td>"
        "</tr>"
    )
