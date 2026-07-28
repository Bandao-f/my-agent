"""Bounded context assembly for knowledge capabilities."""

from __future__ import annotations

from collections.abc import Sequence

from personal_agent.knowledge.indexing.bm25 import RetrievalHit


def format_evidence(hits: Sequence[RetrievalHit]) -> str:
    blocks = [
        f"[证据 {index} | {hit.chunk.title} / {hit.chunk.section}]\n{hit.chunk.text}"
        for index, hit in enumerate(hits, start=1)
    ]
    return "\n\n".join(blocks)
