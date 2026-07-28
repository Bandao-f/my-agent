"""Composition helper for the unified tool-using Agent graph."""

from __future__ import annotations

from personal_agent.agent.actions import ActionCoordinator
from personal_agent.agent.graph import ToolUsingAgentGraph
from personal_agent.domain.identity import DEFAULT_AGENT_IDENTITY, AgentIdentity
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools import (
    ToolExecutor,
    ToolRegistry,
    build_personal_agent_tool_registry,
)


def build_personal_agent_graph(
    *,
    knowledge_base: MarkdownKnowledgeBase,
    answer_model,
    max_history_messages: int,
    agent_max_rounds: int = 3,
    agent_max_tool_calls: int = 4,
    knowledge_max_chars: int = 12000,
    tool_registry: ToolRegistry | None = None,
    tool_executor: ToolExecutor | None = None,
    action_coordinator: ActionCoordinator | None = None,
    identity: AgentIdentity = DEFAULT_AGENT_IDENTITY,
) -> ToolUsingAgentGraph:
    active_registry = tool_registry or build_personal_agent_tool_registry(knowledge_base)
    active_executor = tool_executor or ToolExecutor(active_registry)
    if active_executor.registry is not active_registry:
        raise ValueError("tool registry and executor must share the same instance")
    return ToolUsingAgentGraph(
        model=answer_model,
        knowledge_base=knowledge_base,
        tool_registry=active_registry,
        tool_executor=active_executor,
        max_history_messages=max_history_messages,
        max_rounds=agent_max_rounds,
        max_tool_calls=agent_max_tool_calls,
        max_observation_chars=knowledge_max_chars,
        action_coordinator=action_coordinator,
        identity=identity,
    )
