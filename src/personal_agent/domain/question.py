"""Normalized question object used by the Agent runtime."""

from __future__ import annotations

from dataclasses import dataclass, field

from personal_agent.domain.contracts import ChatMode, HistoryMessage


@dataclass(frozen=True)
class Question:
    text: str
    history: tuple[HistoryMessage, ...] = ()
    mode: ChatMode = "auto"
    user_id: str = "web-visitor"
    session_id: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    @property
    def normalized_text(self) -> str:
        return self.text.strip()
