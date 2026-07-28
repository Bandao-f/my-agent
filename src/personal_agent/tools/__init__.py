"""Bounded tools exposed to personal Agent capabilities.

The runtime currently registers document search only.  Keeping tools behind a
registry means a future source connector cannot silently become a model
callable side effect.
"""

from personal_agent.tools.defaults import (
    build_default_tool_registry,
    build_personal_agent_tool_registry,
)
from personal_agent.tools.document_search import DocumentSearchTool
from personal_agent.tools.executor import ToolExecutor
from personal_agent.tools.platform_registration import BandaoRegistrationActionTool
from personal_agent.tools.registry import ToolPolicy, ToolRegistry

__all__ = [
    "BandaoRegistrationActionTool",
    "DocumentSearchTool",
    "ToolExecutor",
    "ToolPolicy",
    "ToolRegistry",
    "build_default_tool_registry",
    "build_personal_agent_tool_registry",
]
