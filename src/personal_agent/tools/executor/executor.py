"""Execute registered tools with validation and a stable result contract."""

from __future__ import annotations

import asyncio
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from personal_agent.domain.tool import ToolCall, ToolCallStatus, ToolResult
from personal_agent.tools.registry import ToolRegistry, tool_policy


class ToolExecutor:
    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    @property
    def registry(self) -> ToolRegistry:
        return self._registry

    def execute(
        self,
        call: ToolCall,
        *,
        allowed_names: set[str] | None = None,
    ) -> ToolResult:
        started = perf_counter()
        if allowed_names is not None and call.tool_name not in allowed_names:
            return self._result(
                call,
                started,
                ToolCallStatus.SKIPPED,
                error=f"tool is not allowed for this capability: {call.tool_name}",
            )
        tool = self._registry.get(call.tool_name)
        if tool is None:
            return self._result(
                call,
                started,
                ToolCallStatus.ERROR,
                error=f"tool is not registered: {call.tool_name}",
            )

        try:
            policy = tool_policy(tool)
            if policy.execution_mode != "read_only":
                return self._result(
                    call,
                    started,
                    ToolCallStatus.SKIPPED,
                    error="tool requires the separate server confirmation path",
                )
            output = tool.invoke(dict(call.arguments))
        except ValidationError as exc:
            return self._result(
                call,
                started,
                ToolCallStatus.ERROR,
                error="invalid tool arguments",
                metadata={
                    "tool_name": call.tool_name,
                    "validation_errors": exc.errors(
                        include_url=False,
                        include_input=False,
                    ),
                },
            )
        # Tool failures are data returned to the graph and must not escape it.
        except Exception as exc:  # noqa: BLE001
            return self._result(call, started, ToolCallStatus.ERROR, error=str(exc))
        return self._result(call, started, ToolCallStatus.SUCCESS, output=output)

    async def execute_async(
        self,
        call: ToolCall,
        *,
        allowed_names: set[str] | None = None,
        timeout_ms: int | None = None,
    ) -> ToolResult:
        """Run a synchronous registered tool off-loop with a bounded wait."""

        tool = self._registry.get(call.tool_name)
        policy = tool_policy(tool) if tool is not None else None
        effective_timeout_ms = timeout_ms or (
            policy.default_timeout_ms if policy is not None else 10_000
        )
        started = perf_counter()
        try:
            return await asyncio.wait_for(
                self._execute_native_async(call, allowed_names=allowed_names),
                timeout=effective_timeout_ms / 1000,
            )
        except TimeoutError:
            return self._result(
                call,
                started,
                ToolCallStatus.ERROR,
                error="tool execution timed out",
                metadata={
                    "tool_name": call.tool_name,
                    "timeout_ms": effective_timeout_ms,
                },
            )

    async def _execute_native_async(
        self,
        call: ToolCall,
        *,
        allowed_names: set[str] | None,
    ) -> ToolResult:
        started = perf_counter()
        if allowed_names is not None and call.tool_name not in allowed_names:
            return self._result(
                call,
                started,
                ToolCallStatus.SKIPPED,
                error=f"tool is not allowed for this capability: {call.tool_name}",
            )
        tool = self._registry.get(call.tool_name)
        if tool is None:
            return self._result(
                call,
                started,
                ToolCallStatus.ERROR,
                error=f"tool is not registered: {call.tool_name}",
            )
        if tool_policy(tool).execution_mode != "read_only":
            return self._result(
                call,
                started,
                ToolCallStatus.SKIPPED,
                error="tool requires the separate server confirmation path",
            )
        try:
            output = await tool.ainvoke(dict(call.arguments))
        except ValidationError as exc:
            return self._result(
                call,
                started,
                ToolCallStatus.ERROR,
                error="invalid tool arguments",
                metadata={
                    "tool_name": call.tool_name,
                    "validation_errors": exc.errors(include_url=False, include_input=False),
                },
            )
        except Exception as exc:  # noqa: BLE001
            return self._result(call, started, ToolCallStatus.ERROR, error=str(exc))
        return self._result(call, started, ToolCallStatus.SUCCESS, output=output)

    @staticmethod
    def _result(
        call: ToolCall,
        started: float,
        status: ToolCallStatus,
        *,
        output: Any = None,
        error: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(
            call_id=call.call_id,
            status=status,
            output=output,
            error=error,
            latency_ms=round((perf_counter() - started) * 1000, 3),
            metadata=metadata or {"tool_name": call.tool_name},
        )


__all__ = ["ToolExecutor"]
