"""Build bounded per-turn conversation context."""

from __future__ import annotations

from personal_agent.domain.conversation import ConversationContext
from personal_agent.domain.question import Question


def build_thread_id(user_id: str, session_id: str | None) -> str:
    return f"{user_id}:{session_id or 'default'}"


class ConversationContextBuilder:
    def build(self, question: Question) -> ConversationContext:
        return ConversationContext(
            question=question,
            thread_id=build_thread_id(question.user_id, question.session_id),
        )
