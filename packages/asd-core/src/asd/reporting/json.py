"""JSON report generator for API Security Detective."""

from __future__ import annotations

from pathlib import Path

from asd.models import AnalysisResult


def render_json_report(result: AnalysisResult, *, indent: int = 2) -> str:
    """Serialize an AnalysisResult to a deterministic JSON string."""
    return result.model_dump_json(indent=indent)


def write_json_report(result: AnalysisResult, output_path: str | Path, *, indent: int = 2) -> Path:
    """Write an AnalysisResult as JSON to disk."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_json_report(result, indent=indent), encoding="utf-8")
    return path
