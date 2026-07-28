"""Prompt policy fragments for the production tool-using Agent."""

from personal_agent.agent.prompts.history import (
    role_preserving_history_messages,
    untrusted_history_messages,
)
from personal_agent.agent.prompts.persona import (
    CASUAL_TONE,
    PUBLIC_FACT_BOUNDARY,
    UNPUBLISHED_PERSONAL_FACT,
    agent_role,
)
from personal_agent.agent.prompts.tool_agent import (
    force_final_system_prompt,
    tool_agent_system_prompt,
)

__all__ = [
    "CASUAL_TONE",
    "PUBLIC_FACT_BOUNDARY",
    "UNPUBLISHED_PERSONAL_FACT",
    "agent_role",
    "force_final_system_prompt",
    "role_preserving_history_messages",
    "tool_agent_system_prompt",
    "untrusted_history_messages",
]
