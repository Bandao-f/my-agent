"""Run curated cases through the same runtime used by HTTP and CLI."""

from __future__ import annotations

from time import perf_counter
from typing import Protocol

from personal_agent.agent.runtime import AgentResponse
from personal_agent.domain.question import Question
from personal_agent.evaluation.datasets import EvaluationCase
from personal_agent.evaluation.metrics import (
    EvaluationResult,
    EvaluationSummary,
    evaluate_response,
    summarize_results,
)


class EvaluationRuntime(Protocol):
    async def chat(self, question: Question) -> AgentResponse: ...


class EvaluationRunner:
    def __init__(self, runtime: EvaluationRuntime) -> None:
        self._runtime = runtime

    async def run(self, cases: list[EvaluationCase]) -> EvaluationSummary:
        results = [await self._run_case(case) for case in cases]
        return summarize_results(results)

    async def _run_case(self, case: EvaluationCase) -> EvaluationResult:
        started = perf_counter()
        # Runtime/provider failures are evaluation outcomes, not runner crashes.
        try:
            response = await self._runtime.chat(
                Question(
                    text=case.message,
                    history=case.history,
                    mode=case.requested_mode,
                    user_id="evaluation",
                    session_id=case.case_id,
                    metadata={"evaluation_case_id": case.case_id},
                )
            )
        except Exception as exc:  # noqa: BLE001
            return EvaluationResult(
                case=case,
                actual_mode="error",
                actual_grounded=False,
                answer="",
                latency_ms=self._elapsed_ms(started),
                passed=False,
                failure_reasons=("runtime error",),
                error=f"{type(exc).__name__}: {exc}",
            )
        return evaluate_response(case, response, latency_ms=self._elapsed_ms(started))

    @staticmethod
    def _elapsed_ms(started: float) -> float:
        return round((perf_counter() - started) * 1000, 3)


__all__ = ["EvaluationRunner"]
