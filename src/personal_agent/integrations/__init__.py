"""External system adapters kept outside the Agent and domain layers."""

from personal_agent.integrations.knowledge_sources import (
    KnowledgeConnector,
    KnowledgeConnectorRegistry,
    LocalDirectoryConnector,
    MaterializedKnowledgeSource,
    SourceKind,
)

__all__ = [
    "KnowledgeConnector",
    "KnowledgeConnectorRegistry",
    "LocalDirectoryConnector",
    "MaterializedKnowledgeSource",
    "SourceKind",
]
