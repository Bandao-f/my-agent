"""Tool discovery contracts."""

from personal_agent.tools.registry.documentation import render_tool_contract_markdown
from personal_agent.tools.registry.registry import (
    ToolPolicy,
    ToolRegistry,
    policy_metadata,
    tool_policy,
)

__all__ = [
    "ToolPolicy",
    "ToolRegistry",
    "policy_metadata",
    "render_tool_contract_markdown",
    "tool_policy",
]
