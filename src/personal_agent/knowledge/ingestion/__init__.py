"""Knowledge ingestion APIs."""

from personal_agent.knowledge.ingestion.service import (
    KnowledgeIngestionResult,
    KnowledgeIngestionService,
)
from personal_agent.knowledge.ingestion.sync import KnowledgeSyncResult, KnowledgeSyncService

__all__ = [
    "KnowledgeIngestionResult",
    "KnowledgeIngestionService",
    "KnowledgeSyncResult",
    "KnowledgeSyncService",
]
