"""Explicit registry of enabled source connectors."""

from __future__ import annotations

from dataclasses import dataclass, field

from personal_agent.integrations.knowledge_sources.contracts import KnowledgeConnector


@dataclass
class KnowledgeConnectorRegistry:
    _connectors: dict[str, KnowledgeConnector] = field(default_factory=dict)

    def register(self, connector: KnowledgeConnector) -> None:
        if connector.source_id in self._connectors:
            raise ValueError(f"knowledge connector already registered: {connector.source_id}")
        self._connectors[connector.source_id] = connector

    def get(self, source_id: str) -> KnowledgeConnector | None:
        return self._connectors.get(source_id)

    def list_connectors(self) -> tuple[KnowledgeConnector, ...]:
        return tuple(self._connectors[key] for key in sorted(self._connectors))

    def source_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._connectors))


__all__ = ["KnowledgeConnectorRegistry"]
