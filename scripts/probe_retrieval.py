"""Inspect local retrieval results without calling a model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from personal_agent.infrastructure.llm import Settings
from personal_agent.knowledge import MarkdownKnowledgeBase


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--knowledge-dir", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    directory = (args.knowledge_dir or Settings().knowledge_dir).expanduser().resolve()
    index = MarkdownKnowledgeBase.from_directory(directory)
    hits = index.search(args.query, limit=max(1, min(args.limit, 10)))
    print(
        json.dumps(
            [
                {
                    "source": hit.chunk.source,
                    "title": hit.chunk.title,
                    "section": hit.chunk.section,
                    "score": hit.score,
                    "matched_tokens": hit.matched_tokens,
                    "text": hit.chunk.text,
                }
                for hit in hits
            ],
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
