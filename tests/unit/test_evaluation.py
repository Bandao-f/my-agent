import pytest

from personal_agent.agent.runtime import AgentResponse
from personal_agent.domain import Answer, AnswerStatus
from personal_agent.evaluation import (
    EvaluationCase,
    EvaluationRunner,
    MarkdownEvaluationReport,
)


class FakeRuntime:
    async def chat(self, question) -> AgentResponse:
        return AgentResponse(
            answer=Answer(
                content="我最近在研究 AI Agent。",
                status=AnswerStatus.KNOWLEDGE,
                grounded=True,
            )
        )


@pytest.mark.asyncio
async def test_evaluation_runner_and_markdown_report() -> None:
    summary = await EvaluationRunner(FakeRuntime()).run(
        [
            EvaluationCase(
                case_id="research",
                message="你最近在研究什么？",
                expected_mode="knowledge",
                expected_grounded=True,
                expected_contains=("AI Agent",),
            )
        ]
    )

    report = MarkdownEvaluationReport().render(summary)

    assert summary.total == 1
    assert summary.passed == 1
    assert summary.pass_rate == 1.0
    assert "| research | knowledge | true" in report
