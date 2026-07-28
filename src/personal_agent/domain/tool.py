"""Stable tool-call contracts shared by the registry and executor."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from uuid import uuid4


class ToolCallStatus(StrEnum):
    SUCCESS = "success"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class ToolCall:
    """A validated boundary between an Agent capability and a tool."""

    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    call_id: str = field(default_factory=lambda: uuid4().hex)


@dataclass(frozen=True)
class ToolResult:
    """Tool output that can be recorded in a trace without leaking exceptions."""

    call_id: str
    status: ToolCallStatus
    output: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


__all__ = ["ToolCall", "ToolCallStatus", "ToolResult"]
