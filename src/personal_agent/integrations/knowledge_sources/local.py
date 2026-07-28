"""Local directory connector used by the current production slice."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from personal_agent.integrations.knowledge_sources.contracts import (
    MaterializedKnowledgeSource,
    SourceKind,
)


class LocalDirectoryConnector:
    kind = SourceKind.LOCAL_MARKDOWN

    def __init__(self, directory: Path, *, source_id: str = "public-personal-documents") -> None:
        self.directory = directory
        self.source_id = source_id

    def materialize(self) -> MaterializedKnowledgeSource:
        directory = self.directory.resolve()
        if not directory.is_dir():
            raise FileNotFoundError(f"knowledge source directory does not exist: {directory}")
        return MaterializedKnowledgeSource(
            source_id=self.source_id,
            kind=self.kind,
            directory=directory,
            revision=self._revision(directory),
        )

    @staticmethod
    def _revision(directory: Path) -> str:
        digest = sha256()
        for path in sorted(directory.glob("*.md")) + [directory / "manifest.json"]:
            if not path.is_file():
                continue
            digest.update(path.name.encode("utf-8"))
            digest.update(path.read_bytes())
        return digest.hexdigest()


__all__ = ["LocalDirectoryConnector"]
