"""Bounded local ingestion service.

Remote connectors can later implement the same source contract without making
the chat runtime responsible for filesystem traversal or synchronization.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from personal_agent.knowledge.indexing.bm25 import MarkdownKnowledgeBase
from personal_agent.knowledge.sources.local_markdown import LocalMarkdownSource


@dataclass(frozen=True)
class KnowledgeIngestionResult:
    source: str
    document_count: int
    chunk_count: int


class KnowledgeIngestionService:
    def ingest_local(
        self, directory: Path
    ) -> tuple[MarkdownKnowledgeBase, KnowledgeIngestionResult]:
        source = LocalMarkdownSource(directory)
        index = source.load()
        return index, KnowledgeIngestionResult(
            source=str(directory),
            document_count=index.document_count,
            chunk_count=len(index.chunks),
        )
