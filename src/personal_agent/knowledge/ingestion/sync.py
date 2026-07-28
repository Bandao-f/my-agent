"""Version-aware synchronization from external connectors into the local index."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from personal_agent.infrastructure.persistence import SourceRevisionStore
from personal_agent.integrations.knowledge_sources import KnowledgeConnector
from personal_agent.knowledge.indexing import MarkdownKnowledgeBase


@dataclass(frozen=True)
class KnowledgeSyncResult:
    source_id: str
    revision: str
    status: Literal["indexed", "unchanged"]
    document_count: int = 0
    chunk_count: int = 0


class KnowledgeSyncService:
    """Make polling and webhook handlers share one idempotent indexing path."""

    def __init__(self, revision_store: SourceRevisionStore | None = None) -> None:
        self._revision_store = revision_store or SourceRevisionStore()

    def sync(
        self,
        connector: KnowledgeConnector,
    ) -> tuple[MarkdownKnowledgeBase | None, KnowledgeSyncResult]:
        snapshot = connector.materialize()
        if self._revision_store.get(snapshot.source_id) == snapshot.revision:
            return None, KnowledgeSyncResult(
                source_id=snapshot.source_id,
                revision=snapshot.revision,
                status="unchanged",
            )

        index = MarkdownKnowledgeBase.from_directory(snapshot.directory)
        self._revision_store.put(snapshot.source_id, snapshot.revision)
        return index, KnowledgeSyncResult(
            source_id=snapshot.source_id,
            revision=snapshot.revision,
            status="indexed",
            document_count=index.document_count,
            chunk_count=len(index.chunks),
        )


__all__ = ["KnowledgeSyncResult", "KnowledgeSyncService"]
