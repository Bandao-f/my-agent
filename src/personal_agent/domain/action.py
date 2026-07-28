"""Server-owned confirmation objects for external side effects."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class PendingActionStatus(StrEnum):
    PENDING = "pending"
    EXECUTING = "executing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True)
class ActionInputField:
    name: str
    label: str
    input_type: str
    autocomplete: str | None = None
    min_length: int | None = None
    max_length: int | None = None


@dataclass(frozen=True)
class ActionPresentation:
    kind: str
    title: str
    summary: str
    confirm_label: str
    fields: tuple[ActionInputField, ...] = ()


@dataclass(frozen=True)
class PendingActionTicket:
    action_id: str
    confirmation_token: str
    presentation: ActionPresentation
    expires_at: datetime


@dataclass(frozen=True)
class ClaimedAction:
    action_id: str
    tool_name: str
    arguments: dict[str, Any]
    presentation: ActionPresentation


@dataclass(frozen=True)
class ActionExecutionPayload:
    message: str
    public_result: dict[str, Any] = field(default_factory=dict)
    secret_name: str | None = None
    secret_value: str | None = None


@dataclass(frozen=True)
class ActionExecutionResult:
    action_id: str
    status: PendingActionStatus
    payload: ActionExecutionPayload


def utc_now() -> datetime:
    return datetime.now(UTC)


__all__ = [
    "ActionExecutionPayload",
    "ActionExecutionResult",
    "ActionInputField",
    "ActionPresentation",
    "ClaimedAction",
    "PendingActionStatus",
    "PendingActionTicket",
    "utc_now",
]
