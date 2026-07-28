"""Conversation context passed into one Agent turn."""

from __future__ import annotations

from dataclasses import dataclass

from personal_agent.domain.contracts import HistoryMessage
from personal_agent.domain.question import Question


@dataclass(frozen=True)
class ConversationContext:
    question: Question
    thread_id: str

    @property
    def history(self) -> tuple[HistoryMessage, ...]:
        return self.question.history
