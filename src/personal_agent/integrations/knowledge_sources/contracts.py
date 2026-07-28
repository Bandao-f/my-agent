"""Source synchronization contracts independent of any provider SDK."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class SourceKind(StrEnum):
    LOCAL_MARKDOWN = "local_markdown"
    GIT = "git"
    GITHUB = "github"
    FEISHU = "feishu"
    TICKET = "ticket"


@dataclass(frozen=True)
class MaterializedKnowledgeSource:
    """A connector snapshot ready for deterministic cleaning and ingestion."""

    source_id: str
    kind: SourceKind
    directory: Path
    revision: str
    metadata: dict[str, str] = field(default_factory=dict)


class KnowledgeConnector(Protocol):
    source_id: str
    kind: SourceKind

    def materialize(self) -> MaterializedKnowledgeSource:
        """Return a local immutable snapshot; network access stays in the adapter."""


__all__ = ["KnowledgeConnector", "MaterializedKnowledgeSource", "SourceKind"]
