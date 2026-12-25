"""Authorization matrix and evaluation logic."""

from asd.authorization.evaluator import (
    evaluate_authorization_response,
    findings_from_authorization_records,
)
from asd.authorization.matrix import build_authorization_matrix

__all__ = [
    "build_authorization_matrix",
    "evaluate_authorization_response",
    "findings_from_authorization_records",
]
