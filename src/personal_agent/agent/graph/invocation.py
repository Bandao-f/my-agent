"""Agent graph invocation boundary."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from personal_agent.agent.graph.state import AgentTurnResult
from personal_agent.domain.question import Question


@dataclass(frozen=True)
class GraphInvocation:
    question: Question
    on_text_delta: Callable[[str], Awaitable[None]] | None = None


class AgentGraph(Protocol):
    """Runtime-facing contract implemented by the active Agent graph."""

    async def invoke(self, invocation: GraphInvocation) -> AgentTurnResult: ...


__all__ = ["AgentGraph", "GraphInvocation"]
