"""Deterministic routing, grounding, and answer-content checks."""

from __future__ import annotations

from dataclasses import dataclass

from personal_agent.agent.runtime import AgentResponse
from personal_agent.evaluation.datasets import EvaluationCase


@dataclass(frozen=True)
class EvaluationResult:
    case: EvaluationCase
    actual_mode: str
    actual_grounded: bool
    answer: str
    latency_ms: float
    passed: bool
    failure_reasons: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class EvaluationSummary:
    results: tuple[EvaluationResult, ...]
    total: int
    passed: int
    pass_rate: float


def evaluate_response(
    case: EvaluationCase,
    response: AgentResponse,
    *,
    latency_ms: float,
) -> EvaluationResult:
    answer = response.answer
    actual_mode = "chat" if answer.status.value == "chat" else "knowledge"
    reasons: list[str] = []
    if actual_mode != case.expected_mode:
        reasons.append(f"expected mode {case.expected_mode}, got {actual_mode}")
    if answer.grounded != case.expected_grounded:
        reasons.append(
            f"expected grounded={case.expected_grounded}, got grounded={answer.grounded}"
        )
    for expected in case.expected_contains:
        if expected.casefold() not in answer.content.casefold():
            reasons.append(f"answer is missing expected text: {expected}")
    for forbidden in case.forbidden_contains:
        if forbidden.casefold() in answer.content.casefold():
            reasons.append(f"answer contains forbidden text: {forbidden}")
    return EvaluationResult(
        case=case,
        actual_mode=actual_mode,
        actual_grounded=answer.grounded,
        answer=answer.content,
        latency_ms=latency_ms,
        passed=not reasons,
        failure_reasons=tuple(reasons),
    )


def summarize_results(results: list[EvaluationResult]) -> EvaluationSummary:
    total = len(results)
    passed = sum(result.passed for result in results)
    return EvaluationSummary(
        results=tuple(results),
        total=total,
        passed=passed,
        pass_rate=round(passed / total, 4) if total else 0.0,
    )


__all__ = [
    "EvaluationResult",
    "EvaluationSummary",
    "evaluate_response",
    "summarize_results",
]
