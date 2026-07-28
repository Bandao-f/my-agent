"""Result returned by one Agent graph invocation."""

from dataclasses import dataclass, field

from personal_agent.domain.action import PendingActionTicket
from personal_agent.domain.answer import Answer
from personal_agent.domain.trace import TraceEvent


@dataclass(frozen=True)
class AgentTurnResult:
    answer: Answer
    route: str
    trace: list[TraceEvent] = field(default_factory=list)
    pending_action: PendingActionTicket | None = None
