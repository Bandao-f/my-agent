"""Local Markdown source used by the first production slice."""

from __future__ import annotations

from pathlib import Path

from personal_agent.knowledge.indexing.bm25 import MarkdownKnowledgeBase


class LocalMarkdownSource:
    name = "local-markdown"

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def materialize(self) -> Path:
        return self.directory

    def load(self) -> MarkdownKnowledgeBase:
        return MarkdownKnowledgeBase.from_directory(self.directory)
