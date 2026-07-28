"""Internal answer lifecycle objects, kept separate from HTTP response DTOs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from personal_agent.domain.contracts import SourceReference


class AnswerStatus(StrEnum):
    KNOWLEDGE = "knowledge"
    CHAT = "chat"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Answer:
    content: str
    status: AnswerStatus
    grounded: bool = False
    sources: list[SourceReference] = field(default_factory=list)
    answer_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, object] = field(default_factory=dict)
