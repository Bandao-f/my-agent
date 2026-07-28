"""Source boundary for Markdown, Git, GitHub and Feishu adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class KnowledgeSource(Protocol):
    name: str

    def materialize(self) -> Path:
        """Return a local, versioned directory ready for ingestion."""
