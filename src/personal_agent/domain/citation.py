"""Evidence and citation objects used by knowledge capabilities."""

from __future__ import annotations

from dataclasses import dataclass

from personal_agent.domain.contracts import SourceReference


@dataclass(frozen=True)
class KnowledgeCitation:
    source_id: str
    source_title: str
    section: str
    source: str
    quote: str

    def to_source_reference(self) -> SourceReference:
        return SourceReference(
            id=self.source_id,
            title=self.source_title,
            section=self.section,
            source=self.source,
        )
