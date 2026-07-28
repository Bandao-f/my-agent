"""Explicit read-only tools available to the personal Agent."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.knowledge.retrieval import KnowledgeRetriever
from personal_agent.tools.registry import policy_metadata


class ListKnowledgeTopicsArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListKnowledgeTopicsTool(BaseTool):
    name: str = "list_knowledge_topics"
    description: str = (
        "List public personal-document topics and section outlines without opening正文。"
    )
    args_schema: type[BaseModel] = ListKnowledgeTopicsArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="read_only", resource_key="public-knowledge-catalog"
    )
    _knowledge_base: MarkdownKnowledgeBase = PrivateAttr()

    def __init__(self, knowledge_base: MarkdownKnowledgeBase) -> None:
        super().__init__()
        self._knowledge_base = knowledge_base

    def _run(self) -> list[dict[str, object]]:
        return [topic.to_dict() for topic in self._knowledge_base.topics()]


class SearchPublicKnowledgeArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=1200)
    topic: str | None = Field(default=None, max_length=120)
    section: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=12, ge=1, le=20)


class SearchPublicKnowledgeTool(BaseTool):
    name: str = "search_public_knowledge"
    description: str = (
        "Search approved public personal Markdown and return bounded snippets with provenance."
    )
    args_schema: type[BaseModel] = SearchPublicKnowledgeArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="read_only", resource_key="public-knowledge"
    )
    _knowledge_base: MarkdownKnowledgeBase | KnowledgeRetriever = PrivateAttr()

    def __init__(self, knowledge_base: MarkdownKnowledgeBase | KnowledgeRetriever) -> None:
        super().__init__()
        self._knowledge_base = knowledge_base

    def _run(
        self,
        query: str,
        topic: str | None = None,
        section: str | None = None,
        limit: int = 12,
    ) -> list[dict[str, object]]:
        if hasattr(self._knowledge_base, "revision") and hasattr(self._knowledge_base, "outline"):
            hits = self._knowledge_base.search(
                query,
                limit=limit,
                source=topic,
                section=section,
            )
            revision = self._knowledge_base.revision
            return [
                {
                    "evidence_id": f"{hit.chunk.source}#{hit.chunk.id}",
                    "chunk_id": hit.chunk.id,
                    "document_id": hit.chunk.source.rsplit("/", 1)[-1].rsplit(".", 1)[0],
                    "section_id": f"{hit.chunk.source}#{hit.chunk.section}",
                    "source": hit.chunk.source,
                    "title": hit.chunk.title,
                    "section": hit.chunk.section,
                    "text": _snippet(hit.chunk.text),
                    "is_snippet": True,
                    "score": hit.score,
                    "matched_tokens": list(hit.matched_tokens),
                    "revision": revision,
                }
                for hit in hits
            ]
        hits = self._knowledge_base.search(query, limit=limit)
        return [
            {
                "evidence_id": hit.chunk.id,
                "chunk_id": hit.chunk.id,
                "source": hit.chunk.source,
                "title": hit.chunk.title,
                "section": hit.chunk.section,
                "text": _snippet(hit.chunk.text),
                "is_snippet": True,
                "score": hit.score,
                "matched_tokens": list(hit.matched_tokens),
            }
            for hit in hits
        ]


class GetDocumentOutlineArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1, max_length=200)


class GetDocumentOutlineTool(BaseTool):
    name: str = "get_document_outline"
    description: str = (
        "Read the public section outline of one approved document without opening its body."
    )
    args_schema: type[BaseModel] = GetDocumentOutlineArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="read_only", resource_key="public-knowledge-catalog"
    )
    _knowledge_base: MarkdownKnowledgeBase = PrivateAttr()

    def __init__(self, knowledge_base: MarkdownKnowledgeBase) -> None:
        super().__init__()
        self._knowledge_base = knowledge_base

    def _run(self, document_id: str) -> list[dict[str, object]]:
        return [item.to_dict() for item in self._knowledge_base.outline(document_id)]


class OpenPublicKnowledgeArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    section_ids: list[str] = Field(default_factory=list, max_length=4)
    max_chars: int = Field(default=8000, ge=200, le=12000)


class OpenPublicKnowledgeTool(BaseTool):
    name: str = "open_public_knowledge"
    description: str = "Open selected public evidence or sections returned by search/outline, within a character budget."
    args_schema: type[BaseModel] = OpenPublicKnowledgeArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="read_only", resource_key="public-knowledge"
    )
    _knowledge_base: MarkdownKnowledgeBase = PrivateAttr()

    def __init__(self, knowledge_base: MarkdownKnowledgeBase) -> None:
        super().__init__()
        self._knowledge_base = knowledge_base

    def _run(
        self,
        evidence_ids: list[str] | None = None,
        section_ids: list[str] | None = None,
        max_chars: int = 8000,
    ) -> list[dict[str, object]]:
        evidence_ids = evidence_ids or []
        section_ids = section_ids or []
        if not evidence_ids and not section_ids:
            return []
        return [
            item.to_dict()
            for item in self._knowledge_base.open_evidence(
                evidence_ids=evidence_ids,
                section_ids=section_ids,
                max_chars=max_chars,
            )
        ]


__all__ = [
    "GetDocumentOutlineArguments",
    "GetDocumentOutlineTool",
    "ListKnowledgeTopicsArguments",
    "ListKnowledgeTopicsTool",
    "OpenPublicKnowledgeArguments",
    "OpenPublicKnowledgeTool",
    "SearchPublicKnowledgeArguments",
    "SearchPublicKnowledgeTool",
]


def _snippet(text: str, max_chars: int = 720) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return f"{compact[:max_chars].rstrip()}…"
