"""Coordinate model proposals and later user-confirmed execution."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, Protocol

from personal_agent.domain.action import (
    ActionExecutionPayload,
    ActionExecutionResult,
    ActionPresentation,
    PendingActionStatus,
    PendingActionTicket,
)
from personal_agent.domain.tool import ToolCall
from personal_agent.infrastructure.persistence import PendingActionStore
from personal_agent.integrations.mcp import MCPOutcomeUnknown
from personal_agent.tools.registry import tool_policy


class ActionExecutionUnknown(RuntimeError):
    code = "action_result_unknown"


class ConfirmedActionTool(Protocol):
    name: str
    metadata: dict[str, Any] | None

    def get_input_schema(self): ...

    def presentation(self, arguments: dict[str, Any]) -> ActionPresentation: ...

    def execute_confirmed(
        self,
        arguments: dict[str, Any],
        confirmation: dict[str, Any],
    ) -> ActionExecutionPayload: ...


class ActionCoordinator:
    def __init__(
        self,
        tools: Mapping[str, ConfirmedActionTool],
        *,
        store: PendingActionStore | None = None,
        ttl_seconds: int = 300,
    ) -> None:
        self._tools = dict(tools)
        self._store = store or PendingActionStore()
        self._ttl_seconds = ttl_seconds
        self._resource_locks: dict[str, asyncio.Lock] = {}

    @property
    def proposal_tool_names(self) -> set[str]:
        return set(self._tools)

    def propose(self, *, session_id: str, call: ToolCall) -> PendingActionTicket:
        tool = self._require_tool(call.tool_name)
        arguments = (
            tool.get_input_schema().model_validate(call.arguments).model_dump(exclude_none=True)
        )
        return self._store.create(
            session_id=session_id,
            tool_name=call.tool_name,
            arguments=arguments,
            presentation=tool.presentation(arguments),
            ttl_seconds=self._ttl_seconds,
        )

    async def confirm(
        self,
        *,
        action_id: str,
        session_id: str,
        confirmation_token: str,
        confirmation: dict[str, Any],
    ) -> ActionExecutionResult:
        claimed = self._store.claim(
            action_id=action_id,
            session_id=session_id,
            confirmation_token=confirmation_token,
        )
        tool = self._require_tool(claimed.tool_name)
        resource_key = tool_policy(tool).resource_key or tool.name
        lock = self._resource_locks.setdefault(resource_key, asyncio.Lock())
        try:
            async with lock:
                payload = await asyncio.to_thread(
                    tool.execute_confirmed,
                    claimed.arguments,
                    confirmation,
                )
        except MCPOutcomeUnknown as exc:
            self._store.finish(action_id, PendingActionStatus.FAILED)
            raise ActionExecutionUnknown(
                "注册请求的远程结果无法确认，请先尝试登录，不要立即重复创建。"
            ) from exc
        except Exception:
            self._store.finish(action_id, PendingActionStatus.FAILED)
            raise
        self._store.finish(action_id, PendingActionStatus.SUCCEEDED)
        return ActionExecutionResult(
            action_id=action_id,
            status=PendingActionStatus.SUCCEEDED,
            payload=payload,
        )

    def cancel(
        self,
        *,
        action_id: str,
        session_id: str,
        confirmation_token: str,
    ) -> None:
        self._store.cancel(
            action_id=action_id,
            session_id=session_id,
            confirmation_token=confirmation_token,
        )

    def _require_tool(self, name: str) -> ConfirmedActionTool:
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"confirmed action tool is not registered: {name}")
        if tool_policy(tool).execution_mode != "side_effecting":
            raise ValueError("confirmed action tools must be side_effecting")
        return tool


__all__ = ["ActionCoordinator", "ActionExecutionUnknown", "ConfirmedActionTool"]
