"""Expose retrieval as a bounded, read-only tool."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from personal_agent.knowledge.retrieval import KnowledgeRetriever
from personal_agent.tools.registry import policy_metadata


class DocumentSearchArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=4, ge=1, le=10)


class DocumentSearchTool(BaseTool):
    name: str = "document_search"
    description: str = "Search the approved public personal documents and return evidence snippets."
    args_schema: type[BaseModel] = DocumentSearchArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="read_only", resource_key="public-knowledge"
    )
    _retriever: KnowledgeRetriever = PrivateAttr()

    def __init__(self, retriever: KnowledgeRetriever) -> None:
        super().__init__()
        self._retriever = retriever

    def _run(self, query: str, limit: int = 4) -> list[dict[str, Any]]:
        return [
            {
                "id": hit.chunk.id,
                "source": hit.chunk.source,
                "title": hit.chunk.title,
                "section": hit.chunk.section,
                "text": hit.chunk.text,
                "score": hit.score,
            }
            for hit in self._retriever.search(query, limit=limit)
        ]


__all__ = ["DocumentSearchArguments", "DocumentSearchTool"]
