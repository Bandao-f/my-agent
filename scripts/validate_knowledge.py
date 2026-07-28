"""Validate the public manifest and all local Markdown documents."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from personal_agent.infrastructure.llm import Settings
from personal_agent.knowledge import (
    MarkdownKnowledgeBase,
    validate_public_knowledge_governance,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--knowledge-dir", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    directory = (args.knowledge_dir or Settings().knowledge_dir).expanduser().resolve()
    governance = validate_public_knowledge_governance(directory)
    index = MarkdownKnowledgeBase.from_directory(directory)
    print(
        json.dumps(
            {
                "status": "valid",
                "knowledge_dir": str(directory),
                "documents": index.document_count,
                "chunks": len(index.chunks),
                "sources": sorted({chunk.source for chunk in index.chunks}),
                "governance": "valid",
                "source_registry": str(governance.registry_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
