"""Human-readable evaluation report."""

from __future__ import annotations

from personal_agent.evaluation.metrics import EvaluationSummary


class MarkdownEvaluationReport:
    def render(self, summary: EvaluationSummary) -> str:
        lines = [
            "# Personal Agent Evaluation",
            "",
            f"- Cases: {summary.total}",
            f"- Passed: {summary.passed}",
            f"- Pass rate: {summary.pass_rate:.1%}",
            "",
            "| Case | Mode | Grounded | Latency | Result |",
            "| --- | --- | --- | ---: | --- |",
        ]
        for result in summary.results:
            status = "PASS" if result.passed else "FAIL"
            lines.append(
                f"| {result.case.case_id} | {result.actual_mode} | "
                f"{str(result.actual_grounded).lower()} | {result.latency_ms:.1f} ms | {status} |"
            )
            if result.failure_reasons:
                lines.append(f"\nFailure: {'; '.join(result.failure_reasons)}")
            if result.error:
                lines.append(f"\nError: `{result.error}`")
        return "\n".join(lines).rstrip() + "\n"


__all__ = ["MarkdownEvaluationReport"]
