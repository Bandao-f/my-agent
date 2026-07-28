"""Public extension contracts for installed Personal Agent plugins."""

from personal_agent.extensions.tools import (
    TOOL_PLUGIN_ENTRY_POINT_GROUP,
    ToolPluginContext,
    load_tool_plugins,
)

__all__ = ["TOOL_PLUGIN_ENTRY_POINT_GROUP", "ToolPluginContext", "load_tool_plugins"]
