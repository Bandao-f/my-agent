"""Knowledge connector contracts for local and future remote sources."""

from personal_agent.integrations.knowledge_sources.contracts import (
    KnowledgeConnector,
    MaterializedKnowledgeSource,
    SourceKind,
)
from personal_agent.integrations.knowledge_sources.local import LocalDirectoryConnector
from personal_agent.integrations.knowledge_sources.registry import KnowledgeConnectorRegistry

__all__ = [
    "KnowledgeConnector",
    "KnowledgeConnectorRegistry",
    "LocalDirectoryConnector",
    "MaterializedKnowledgeSource",
    "SourceKind",
]
