"""Discover explicitly enabled tool plugins from installed Python packages."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from importlib.metadata import EntryPoint, entry_points

from langchain_core.tools import BaseTool

from personal_agent.domain.identity import AgentIdentity
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools.registry import ToolRegistry, tool_policy

TOOL_PLUGIN_ENTRY_POINT_GROUP = "personal_agent.tools"
ToolPluginFactory = Callable[["ToolPluginContext"], BaseTool | Iterable[BaseTool]]


@dataclass(frozen=True)
class ToolPluginContext:
    identity: AgentIdentity
    knowledge_base: MarkdownKnowledgeBase


def load_tool_plugins(
    registry: ToolRegistry,
    plugin_names: Sequence[str],
    context: ToolPluginContext,
    *,
    discovered: Iterable[EntryPoint] | None = None,
) -> tuple[str, ...]:
    """Load only allowlisted plugins and register their read-only tools."""

    if not plugin_names:
        return ()
    available = list(
        discovered
        if discovered is not None
        else entry_points().select(group=TOOL_PLUGIN_ENTRY_POINT_GROUP)
    )
    by_name: dict[str, EntryPoint] = {}
    for item in available:
        if item.name in by_name:
            raise ValueError(f"duplicate tool plugin entry point: {item.name}")
        by_name[item.name] = item

    loaded_tools: list[str] = []
    for plugin_name in plugin_names:
        entry_point = by_name.get(plugin_name)
        if entry_point is None:
            raise ValueError(f"configured tool plugin is not installed: {plugin_name}")
        factory: ToolPluginFactory = entry_point.load()
        produced = factory(context)
        tools = [produced] if isinstance(produced, BaseTool) else list(produced)
        if not tools:
            raise ValueError(f"tool plugin returned no tools: {plugin_name}")
        for tool in tools:
            if tool_policy(tool).execution_mode != "read_only":
                raise ValueError(f"plugin tool requires confirmation integration: {tool.name}")
            registry.register(tool)
            loaded_tools.append(tool.name)
    return tuple(loaded_tools)


__all__ = [
    "TOOL_PLUGIN_ENTRY_POINT_GROUP",
    "ToolPluginContext",
    "ToolPluginFactory",
    "load_tool_plugins",
]
