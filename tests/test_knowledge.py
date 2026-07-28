import json
from pathlib import Path

import pytest

from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.knowledge.retrieval.query import build_retrieval_query


def write_manifest(directory: Path, *files: str) -> None:
    (directory / "manifest.json").write_text(
        json.dumps({"version": 1, "public": list(files)}),
        encoding="utf-8",
    )


def test_loads_public_markdown_and_retrieves_chinese_question(tmp_path: Path) -> None:
    (tmp_path / "profile.md").write_text(
        "# 半岛\n\n## 最近\n\n正在研究 AI Agent 的知识组织。\n",
        encoding="utf-8",
    )
    (tmp_path / "_README.md").write_text("这不是公开资料", encoding="utf-8")
    write_manifest(tmp_path, "profile.md")

    knowledge_base = MarkdownKnowledgeBase.from_directory(tmp_path)
    hits = knowledge_base.search("半岛最近在研究什么？")

    assert knowledge_base.document_count == 1
    assert hits
    assert hits[0].chunk.source == "profile.md"
    assert hits[0].chunk.section == "最近"


@pytest.mark.parametrize("name", ["半岛", "汤鹏", "汤老师"])
def test_personal_name_aliases_expand_to_the_same_identity(name: str) -> None:
    query = build_retrieval_query(f"{name}最近在做什么？", [])

    assert "半岛 汤鹏 汤老师" in query


def test_retrieves_english_product_name(tmp_path: Path) -> None:
    (tmp_path / "products.md").write_text(
        "# 产品\n\n## Bandao AI\n\n地址是 https://www.bandao-ai.com/ 。\n",
        encoding="utf-8",
    )
    write_manifest(tmp_path, "products.md")

    hits = MarkdownKnowledgeBase.from_directory(tmp_path).search("Bandao AI 在哪里？")

    assert hits
    assert hits[0].chunk.section == "Bandao AI"


def test_does_not_load_symlinked_files(tmp_path: Path) -> None:
    public_dir = tmp_path / "public"
    public_dir.mkdir()
    private_file = tmp_path / "private.md"
    private_file.write_text("# 私密\n\n不应加载。", encoding="utf-8")
    (public_dir / "profile.md").write_text("# 公开\n\n公开内容。", encoding="utf-8")
    (public_dir / "leak.md").symlink_to(private_file)
    write_manifest(public_dir, "profile.md", "leak.md")

    knowledge_base = MarkdownKnowledgeBase.from_directory(public_dir)

    assert knowledge_base.document_count == 1
    assert all(chunk.source != "leak.md" for chunk in knowledge_base.chunks)


def test_empty_directory_builds_an_empty_knowledge_base(tmp_path: Path) -> None:
    write_manifest(tmp_path)
    knowledge_base = MarkdownKnowledgeBase.from_directory(tmp_path)

    assert knowledge_base.document_count == 0
    assert knowledge_base.search("anything") == []


def test_missing_manifest_fails_closed(tmp_path: Path) -> None:
    (tmp_path / "public.md").write_text("# 公开\n\n可以读取。", encoding="utf-8")
    (tmp_path / "draft.md").write_text("# 草稿\n\n不能读取。", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="manifest"):
        MarkdownKnowledgeBase.from_directory(tmp_path)


def test_manifest_only_loads_explicitly_public_documents(tmp_path: Path) -> None:
    (tmp_path / "public.md").write_text("# 公开\n\n可以读取。", encoding="utf-8")
    (tmp_path / "draft.md").write_text("# 草稿\n\n不能读取。", encoding="utf-8")
    (tmp_path / "manifest.json").write_text(
        '{"version": 1, "public": ["public.md"]}',
        encoding="utf-8",
    )

    knowledge_base = MarkdownKnowledgeBase.from_directory(tmp_path)

    assert knowledge_base.document_count == 1
    assert {chunk.source for chunk in knowledge_base.chunks} == {"public.md"}
