"""Document metadata shared by knowledge source and ingestion boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class KnowledgeDocument:
    source: str
    path: Path
    version: str = "local"
    visibility: str = "public"
