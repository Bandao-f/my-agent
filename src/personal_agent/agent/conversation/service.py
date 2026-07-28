"""Short-term conversation service; no personal facts are learned from chat."""

from __future__ import annotations

from personal_agent.agent.conversation.context import build_thread_id
from personal_agent.domain.contracts import HISTORY_MESSAGE_MAX_CHARS, HistoryMessage
from personal_agent.domain.question import Question
from personal_agent.infrastructure.persistence import SessionStore


class ConversationSessionService:
    def __init__(self, store: SessionStore | None = None, *, max_messages: int = 16) -> None:
        self._store = store or SessionStore()
        self._max_messages = max_messages

    def history_for(self, question: Question) -> list[HistoryMessage]:
        if not question.session_id:
            return list(question.history[-self._max_messages :])
        stored = self._store.read(build_thread_id(question.user_id, question.session_id))
        return list((stored or list(question.history))[-self._max_messages :])

    def record(self, question: Question, answer: str) -> None:
        if not question.session_id:
            return
        thread_id = build_thread_id(question.user_id, question.session_id)
        # The complete answer has already been returned to the caller. Keep the
        # persisted context bounded so a long answer cannot fail the whole turn.
        persisted_answer = answer[:HISTORY_MESSAGE_MAX_CHARS]
        self._store.append(
            thread_id,
            HistoryMessage(role="user", content=question.normalized_text),
            HistoryMessage(role="assistant", content=persisted_answer),
        )
