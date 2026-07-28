"""Offline regression evaluation for routing and grounded answers."""

from personal_agent.evaluation.datasets import EvaluationCase, default_evaluation_cases
from personal_agent.evaluation.metrics import EvaluationResult, EvaluationSummary
from personal_agent.evaluation.reports import MarkdownEvaluationReport
from personal_agent.evaluation.runners import EvaluationRunner

__all__ = [
    "EvaluationCase",
    "EvaluationResult",
    "EvaluationRunner",
    "EvaluationSummary",
    "MarkdownEvaluationReport",
    "default_evaluation_cases",
]
