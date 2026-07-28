"""Render registry contracts for design docs and operator inspection."""

from __future__ import annotations

import json

from personal_agent.tools.registry.registry import ToolRegistry


def render_tool_contract_markdown(
    registry: ToolRegistry,
    *,
    allowed_names: set[str] | None = None,
) -> str:
    lines = [
        "# Tool Contracts",
        "",
        "Generated from the runtime ToolRegistry; this file is not a second source of truth.",
        "",
    ]
    for tool in registry.list_tools(allowed_names=allowed_names):
        parameters = tool.get_input_schema().model_json_schema()
        lines.extend(
            [
                f"## `{tool.name}`",
                "",
                tool.description,
                "",
                "```json",
                json.dumps(parameters, ensure_ascii=False, indent=2, sort_keys=True),
                "```",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


__all__ = ["render_tool_contract_markdown"]
