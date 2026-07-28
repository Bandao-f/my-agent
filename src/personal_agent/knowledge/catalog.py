"""Public knowledge catalog and progressive-disclosure records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeTopic:
    """Small catalog item shown to the planner before document disclosure."""

    document_id: str
    source: str
    title: str
    summary: str
    sections: tuple[str, ...]
    visibility: str = "public"
    revision: str = "local"

    def to_dict(self) -> dict[str, object]:
        return {
            "document_id": self.document_id,
            "source": self.source,
            "title": self.title,
            "summary": self.summary,
            "sections": list(self.sections),
            "visibility": self.visibility,
            "revision": self.revision,
        }


@dataclass(frozen=True)
class KnowledgeSection:
    """Section outline item with stable IDs and no body text."""

    section_id: str
    document_id: str
    source: str
    title: str
    chunk_ids: tuple[str, ...]
    revision: str = "local"

    def to_dict(self) -> dict[str, object]:
        return {
            "section_id": self.section_id,
            "document_id": self.document_id,
            "source": self.source,
            "title": self.title,
            "chunk_ids": list(self.chunk_ids),
            "revision": self.revision,
        }


@dataclass(frozen=True)
class KnowledgeEvidence:
    """A bounded piece of public text returned by a knowledge tool."""

    evidence_id: str
    chunk_id: str
    document_id: str
    section_id: str
    source: str
    title: str
    section: str
    text: str
    score: float | None = None
    revision: str = "local"

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "evidence_id": self.evidence_id,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "section_id": self.section_id,
            "source": self.source,
            "title": self.title,
            "section": self.section,
            "text": self.text,
            "revision": self.revision,
        }
        if self.score is not None:
            payload["score"] = self.score
        return payload


def document_id_for(source: str) -> str:
    """Use a path-stable ID without exposing an absolute filesystem path."""

    return source.rsplit("/", 1)[-1].rsplit(".", 1)[0]


def section_id_for(source: str, section: str) -> str:
    return f"{source}#{section}"


__all__ = [
    "KnowledgeEvidence",
    "KnowledgeSection",
    "KnowledgeTopic",
    "document_id_for",
    "section_id_for",
]
