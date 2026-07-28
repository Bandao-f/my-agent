"""Retriever boundary used by capabilities."""

from __future__ import annotations

from typing import Protocol

from personal_agent.knowledge.indexing.bm25 import MarkdownKnowledgeBase, RetrievalHit


class KnowledgeRetriever(Protocol):
    def search(self, query: str, *, limit: int = 4) -> list[RetrievalHit]: ...


class LocalKnowledgeRetriever:
    def __init__(self, index: MarkdownKnowledgeBase) -> None:
        self._index = index

    def search(self, query: str, *, limit: int = 4) -> list[RetrievalHit]:
        return self._index.search(query, limit=limit)

    @property
    def index(self) -> MarkdownKnowledgeBase:
        return self._index
