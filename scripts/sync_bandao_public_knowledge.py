"""Refresh the allowlisted Bandao AI public status and model catalog snapshot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from personal_agent.infrastructure.llm import Settings
from personal_agent.integrations.bandao_public import BandaoPublicClient, write_live_catalog


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--timeout-seconds", type=float, default=15.0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output or Settings().knowledge_dir / "platform-live-catalog.md"
    snapshot = BandaoPublicClient(timeout_seconds=args.timeout_seconds).fetch_snapshot()
    write_live_catalog(snapshot, output)
    print(
        json.dumps(
            {
                "status": "synced",
                "output": str(output.resolve()),
                "synced_at": snapshot.synced_at.isoformat(),
                "pricing_version": snapshot.pricing_version,
                "models": len(snapshot.models),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
