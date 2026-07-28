"""Materialize and index one local knowledge-source revision."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from personal_agent.infrastructure.llm import Settings
from personal_agent.integrations import LocalDirectoryConnector
from personal_agent.knowledge.ingestion import KnowledgeSyncService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--knowledge-dir", type=Path, default=None)
    parser.add_argument("--source-id", default="public-personal-documents")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    directory = (args.knowledge_dir or Settings().knowledge_dir).expanduser().resolve()
    connector = LocalDirectoryConnector(directory, source_id=args.source_id)
    _, result = KnowledgeSyncService().sync(connector)
    print(
        json.dumps(
            {
                "status": result.status,
                "source_id": result.source_id,
                "revision": result.revision,
                "documents": result.document_count,
                "chunks": result.chunk_count,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
