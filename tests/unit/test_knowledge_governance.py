import json
from pathlib import Path

import pytest

from personal_agent.knowledge import validate_public_knowledge_governance


def platform_metadata(**overrides):
    metadata = {
        "visibility": "public",
        "stability": "evolving",
        "verified_at": "2026-07-27",
        "sources": ["reviewed source"],
        "stable_id": "platform.example",
        "topic": "platform_example",
        "aliases": ["example"],
        "summary": "Factual public example.",
        "content_version": "1.0.0",
        "source_revision": "review-2026-07-27",
        "last_reviewed": "2026-07-27",
        "verification_status": "verified_online_and_source",
        "live_links": ["https://www.bandao-ai.com/"],
        "provenance_paths": ["bandao-web/src/App.jsx"],
    }
    metadata.update(overrides)
    return metadata


def write_governed_source(directory: Path, metadata: dict) -> None:
    (directory / "platform-example.md").write_text(
        "# Example\n\n## Facts\n\nPublic fact.\n",
        encoding="utf-8",
    )
    (directory / "manifest.json").write_text(
        json.dumps({"version": 1, "public": ["platform-example.md"]}),
        encoding="utf-8",
    )
    (directory / "source-registry.json").write_text(
        json.dumps({"version": 2, "documents": {"platform-example.md": metadata}}),
        encoding="utf-8",
    )


def test_platform_metadata_requires_a_stable_id(tmp_path: Path) -> None:
    metadata = platform_metadata()
    del metadata["stable_id"]
    write_governed_source(tmp_path, metadata)

    with pytest.raises(ValueError, match="stable_id"):
        validate_public_knowledge_governance(tmp_path)


def test_source_only_platform_metadata_may_omit_live_links(tmp_path: Path) -> None:
    metadata = platform_metadata(
        verification_status="verified_source_only",
        live_links=[],
    )
    write_governed_source(tmp_path, metadata)

    result = validate_public_knowledge_governance(tmp_path)

    assert result.document_count == 1


def test_online_platform_metadata_still_requires_a_live_link(tmp_path: Path) -> None:
    write_governed_source(tmp_path, platform_metadata(live_links=[]))

    with pytest.raises(ValueError, match="live_links"):
        validate_public_knowledge_governance(tmp_path)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"live_links": ["http://www.bandao-ai.com/"]}, "live link"),
        ({"live_links": ["https://example.com/"]}, "live link"),
        ({"provenance_paths": ["/private/source.py"]}, "provenance path"),
        ({"provenance_paths": ["docs/踩点/capture.md"]}, "provenance path"),
        ({"verification_status": "online_unverified"}, "verification_status"),
    ],
)
def test_platform_metadata_rejects_unsafe_or_unverified_values(
    tmp_path: Path,
    overrides: dict,
    message: str,
) -> None:
    write_governed_source(tmp_path, platform_metadata(**overrides))

    with pytest.raises(ValueError, match=message):
        validate_public_knowledge_governance(tmp_path)
