"""Public analysis engine entrypoint for API Security Detective."""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

from asd.analyzers import (
    analyze_authentication,
    analyze_exposure,
    analyze_schema_constraints,
)
from asd.models import (
    AnalysisResult,
    AnalysisSummary,
    ApiSpecification,
    Finding,
    FindingStatus,
    Severity,
)
from asd.parsers import (
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_REF_DEPTH,
    DEFAULT_MAX_SPEC_BYTES,
    load_openapi_file,
    normalize_openapi,
    parse_openapi_text,
)

logger = logging.getLogger(__name__)


class SecurityAnalyzer:
    """Orchestrates specification parsing, static rules, and authorization analysis."""

    def __init__(
        self,
        *,
        max_spec_bytes: int = DEFAULT_MAX_SPEC_BYTES,
        max_depth: int = DEFAULT_MAX_DEPTH,
        max_ref_depth: int = DEFAULT_MAX_REF_DEPTH,
    ) -> None:
        """Initialize the analyzer with strict parsing resource limits."""
        self.max_spec_bytes = max_spec_bytes
        self.max_depth = max_depth
        self.max_ref_depth = max_ref_depth

    def parse_spec(self, spec_path: str | Path) -> ApiSpecification:
        """Load, validate, and normalize an OpenAPI 3.x JSON or YAML file."""
        logger.debug("Parsing OpenAPI specification from %s", spec_path)
        raw_doc = load_openapi_file(
            spec_path,
            max_bytes=self.max_spec_bytes,
            max_depth=self.max_depth,
        )
        return normalize_openapi(raw_doc, max_ref_depth=self.max_ref_depth)

    def parse_spec_text(self, raw_text: str) -> ApiSpecification:
        """Validate and normalize an OpenAPI 3.x JSON or YAML string."""
        raw_doc = parse_openapi_text(
            raw_text,
            max_bytes=self.max_spec_bytes,
            max_depth=self.max_depth,
        )
        return normalize_openapi(raw_doc, max_ref_depth=self.max_ref_depth)

    def analyze_spec(self, spec_path: str | Path) -> AnalysisResult:
        """Parse and run static security analysis on an OpenAPI 3.x specification file."""
        spec = self.parse_spec(spec_path)
        return self.analyze_specification(spec)

    def analyze_specification(self, spec: ApiSpecification) -> AnalysisResult:
        """Run all deterministic static security rules against a normalized specification."""
        findings: list[Finding] = []
        findings.extend(analyze_authentication(spec))
        findings.extend(analyze_exposure(spec))
        findings.extend(analyze_schema_constraints(spec))

        severity_counts: dict[Severity, int] = dict(Counter(f.severity for f in findings))
        status_counts: dict[FindingStatus, int] = dict(Counter(f.status for f in findings))

        summary = AnalysisSummary(
            total_endpoints=len(spec.endpoints),
            total_findings=len(findings),
            severity_counts=severity_counts,
            status_counts=status_counts,
        )
        return AnalysisResult(
            specification=spec,
            findings=findings,
            summary=summary,
        )
