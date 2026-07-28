"""Knowledge source adapters."""

from personal_agent.knowledge.sources.base import KnowledgeSource
from personal_agent.knowledge.sources.local_markdown import LocalMarkdownSource

__all__ = ["KnowledgeSource", "LocalMarkdownSource"]
