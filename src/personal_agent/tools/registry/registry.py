"""LangChain-native tool registry with application policy metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from langchain_core.tools import BaseTool

ToolExecutionMode = Literal["read_only", "idempotent_write", "side_effecting"]


@dataclass(frozen=True)
class ToolPolicy:
    execution_mode: ToolExecutionMode = "read_only"
    default_timeout_ms: int = 10_000
    resource_key: str | None = None


def policy_metadata(
    *,
    execution_mode: ToolExecutionMode = "read_only",
    default_timeout_ms: int = 10_000,
    resource_key: str | None = None,
) -> dict[str, Any]:
    if default_timeout_ms <= 0:
        raise ValueError("tool timeout must be positive")
    return {
        "execution_mode": execution_mode,
        "default_timeout_ms": default_timeout_ms,
        "resource_key": resource_key,
    }


def tool_policy(tool: BaseTool) -> ToolPolicy:
    metadata = tool.metadata or {}
    return ToolPolicy(
        execution_mode=metadata.get("execution_mode", "read_only"),
        default_timeout_ms=int(metadata.get("default_timeout_ms", 10_000)),
        resource_key=metadata.get("resource_key") or tool.name,
    )


@dataclass
class ToolRegistry:
    """Keep authorization and discovery around native LangChain tools."""

    _tools: dict[str, BaseTool] = field(default_factory=dict)

    def register(self, tool: BaseTool) -> None:
        if not isinstance(tool, BaseTool):
            raise TypeError("registered tools must inherit langchain_core.tools.BaseTool")
        name = tool.name.strip()
        if not name:
            raise ValueError("tool name must not be blank")
        if name in self._tools:
            raise ValueError(f"tool already registered: {name}")
        self._tools[name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def require(self, name: str) -> BaseTool:
        tool = self.get(name)
        if tool is None:
            raise KeyError(f"tool not registered: {name}")
        return tool

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools))

    def list_tools(self, allowed_names: set[str] | None = None) -> tuple[BaseTool, ...]:
        return tuple(
            self._tools[name]
            for name in self.names()
            if allowed_names is None or name in allowed_names
        )

    def names_for_mode(self, execution_mode: ToolExecutionMode) -> set[str]:
        return {
            tool.name
            for tool in self.list_tools()
            if tool_policy(tool).execution_mode == execution_mode
        }


__all__ = [
    "ToolExecutionMode",
    "ToolPolicy",
    "ToolRegistry",
    "policy_metadata",
    "tool_policy",
]
