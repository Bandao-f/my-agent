"""Application-facing Agent runtime."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from personal_agent.agent.conversation import ConversationContextBuilder, ConversationSessionService
from personal_agent.agent.graph import AgentGraph, GraphInvocation
from personal_agent.domain.action import PendingActionTicket
from personal_agent.domain.answer import Answer
from personal_agent.domain.question import Question
from personal_agent.domain.trace import TraceEvent


@dataclass(frozen=True)
class AgentResponse:
    answer: Answer
    trace: list[TraceEvent] = field(default_factory=list)
    pending_action: PendingActionTicket | None = None


class AgentRuntime:
    def __init__(
        self,
        *,
        graph: AgentGraph,
        conversation: ConversationSessionService | None = None,
        context_builder: ConversationContextBuilder | None = None,
    ) -> None:
        self._graph = graph
        self._conversation = conversation or ConversationSessionService()
        self._context_builder = context_builder or ConversationContextBuilder()

    async def chat(
        self,
        question: Question,
        *,
        on_text_delta: Callable[[str], Awaitable[None]] | None = None,
    ) -> AgentResponse:
        history = self._conversation.history_for(question)
        active_question = Question(
            text=question.text,
            history=tuple(history),
            mode=question.mode,
            user_id=question.user_id,
            session_id=question.session_id,
            metadata=dict(question.metadata),
        )
        context = self._context_builder.build(active_question)
        result = await self._graph.invoke(
            GraphInvocation(context.question, on_text_delta=on_text_delta)
        )
        self._conversation.record(active_question, result.answer.content)
        return AgentResponse(
            answer=result.answer,
            trace=result.trace,
            pending_action=result.pending_action,
        )
