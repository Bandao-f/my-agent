"""Knowledge subsystem for public personal documents."""

from personal_agent.knowledge.catalog import (
    KnowledgeEvidence,
    KnowledgeSection,
    KnowledgeTopic,
)
from personal_agent.knowledge.governance import (
    PublicKnowledgeGovernanceResult,
    assert_public_text_safe,
    validate_public_knowledge_governance,
)
from personal_agent.knowledge.indexing.bm25 import (
    KnowledgeChunk,
    MarkdownKnowledgeBase,
    RetrievalHit,
)
from personal_agent.knowledge.ingestion import (
    KnowledgeIngestionResult,
    KnowledgeIngestionService,
    KnowledgeSyncResult,
    KnowledgeSyncService,
)
from personal_agent.knowledge.reloadable import ReloadableKnowledgeBase
from personal_agent.knowledge.retrieval import KnowledgeRetriever, LocalKnowledgeRetriever
from personal_agent.knowledge.sources import KnowledgeSource, LocalMarkdownSource

__all__ = [
    "KnowledgeChunk",
    "KnowledgeEvidence",
    "KnowledgeIngestionResult",
    "KnowledgeIngestionService",
    "KnowledgeRetriever",
    "KnowledgeSection",
    "KnowledgeSource",
    "KnowledgeSyncResult",
    "KnowledgeSyncService",
    "KnowledgeTopic",
    "LocalKnowledgeRetriever",
    "LocalMarkdownSource",
    "MarkdownKnowledgeBase",
    "PublicKnowledgeGovernanceResult",
    "ReloadableKnowledgeBase",
    "RetrievalHit",
    "assert_public_text_safe",
    "validate_public_knowledge_governance",
]
