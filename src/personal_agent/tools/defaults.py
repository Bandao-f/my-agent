"""Default tool composition for the personal Agent."""

from personal_agent.knowledge.indexing import MarkdownKnowledgeBase
from personal_agent.knowledge.retrieval import LocalKnowledgeRetriever
from personal_agent.tools.document_search import DocumentSearchTool
from personal_agent.tools.knowledge import (
    GetDocumentOutlineTool,
    ListKnowledgeTopicsTool,
    OpenPublicKnowledgeTool,
    SearchPublicKnowledgeTool,
)
from personal_agent.tools.platform_registration import BandaoRegistrationActionTool
from personal_agent.tools.registry import ToolRegistry


def build_default_tool_registry(knowledge_base: MarkdownKnowledgeBase) -> ToolRegistry:
    """Register only the read-only document search capability by default."""

    registry = ToolRegistry()
    registry.register(DocumentSearchTool(LocalKnowledgeRetriever(knowledge_base)))
    return registry


def build_personal_agent_tool_registry(
    knowledge_base: MarkdownKnowledgeBase,
    *,
    registration_tool: BandaoRegistrationActionTool | None = None,
) -> ToolRegistry:
    """Register public knowledge tools and configured proposal-only actions."""

    registry = ToolRegistry()
    registry.register(ListKnowledgeTopicsTool(knowledge_base))
    registry.register(SearchPublicKnowledgeTool(knowledge_base))
    registry.register(GetDocumentOutlineTool(knowledge_base))
    registry.register(OpenPublicKnowledgeTool(knowledge_base))
    if registration_tool is not None:
        registry.register(registration_tool)
    return registry


__all__ = [
    "build_default_tool_registry",
    "build_personal_agent_tool_registry",
]
