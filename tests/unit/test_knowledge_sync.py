import json
from pathlib import Path

from personal_agent.integrations import LocalDirectoryConnector
from personal_agent.knowledge.ingestion import KnowledgeSyncService


def write_source(directory: Path, body: str) -> None:
    (directory / "profile.md").write_text(
        f"# 半岛\n\n## 当前研究\n\n{body}\n",
        encoding="utf-8",
    )
    (directory / "manifest.json").write_text(
        json.dumps({"version": 1, "public": ["profile.md"]}),
        encoding="utf-8",
    )


def test_sync_indexes_changed_revisions_and_skips_unchanged_source(tmp_path: Path) -> None:
    write_source(tmp_path, "我最近在研究 AI Agent。")
    connector = LocalDirectoryConnector(tmp_path)
    service = KnowledgeSyncService()

    first_index, first = service.sync(connector)
    second_index, second = service.sync(connector)
    write_source(tmp_path, "我最近在研究个人知识库和 AI Agent。")
    third_index, third = service.sync(connector)

    assert first.status == "indexed"
    assert first_index is not None
    assert second.status == "unchanged"
    assert second_index is None
    assert third.status == "indexed"
    assert third_index is not None
    assert third.revision != first.revision
