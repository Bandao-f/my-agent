import json
import re
from pathlib import Path

from personal_agent.knowledge import validate_public_knowledge_governance


def test_public_manifest_contains_no_secret_or_phone_patterns() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    manifest = json.loads((knowledge_dir / "manifest.json").read_text(encoding="utf-8"))
    public_text = "\n".join(
        (knowledge_dir / file_name).read_text(encoding="utf-8") for file_name in manifest["public"]
    )

    forbidden_patterns = {
        "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        "api key": r"\bsk-[A-Za-z0-9_-]{16,}\b",
        "mainland phone": r"(?<!\d)1[3-9]\d{9}(?!\d)",
    }
    matches = [
        label for label, pattern in forbidden_patterns.items() if re.search(pattern, public_text)
    ]

    assert matches == []


def test_public_profile_contains_latest_approved_personal_facts() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    manifest = json.loads((knowledge_dir / "manifest.json").read_text(encoding="utf-8"))
    profile = (knowledge_dir / "profile.md").read_text(encoding="utf-8")
    portrait = (knowledge_dir / "portrait.md").read_text(encoding="utf-8")
    now = (knowledge_dir / "now.md").read_text(encoding="utf-8")

    assert "portrait.md" in manifest["public"]

    for fact in (
        "2021 年毕业",
        "2021 年 6 月，我加入滴滴",
        "2024 年 10 月，我去深圳加入字节跳动",
        "2025 年 5 月 8 日，我从字节跳动离职",
    ):
        assert fact in profile
    assert "我目前任职的公司是字节跳动" not in profile
    assert "目前在字节跳动" not in now
    assert "详细住址" in profile

    for fact in (
        "认真负责",
        "真诚",
        "充分听取对方的意见",
        "相互尊重",
        "把自己的想法强加给别人",
        "说话很冲",
        "LOL",
        "和朋友出去玩",
        "露营",
        "溯溪",
        "主要打野",
        "上过钻石",
        "黄金段位",
        "皎月",
        "以前喜欢 EDG",
        "夺冠以后队伍人员陆续分开",
        "一直在进步",
        "注意力转移到学习",
        "压力也会慢慢缓解",
    ):
        assert fact in portrait

    for fact in (
        "截至 2026 年 7 月",
        "目前在杭州",
        "钉钉的共享办公区",
        "晚上回去休息",
        "玩一会儿游戏",
        "个人 Agent 做好",
        "提升自己",
        "英语相关工作",
        "正常对话交流",
        "LOL 的比赛",
        "足球世界杯",
    ):
        assert fact in now


def test_public_manifest_contains_platform_knowledge_modules() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    manifest = json.loads((knowledge_dir / "manifest.json").read_text(encoding="utf-8"))

    assert {
        "platform-overview.md",
        "platform-technical-boundaries.md",
        "platform-engineering-operations.md",
        "platform-accounts-and-api-keys.md",
        "platform-agent-registration.md",
        "platform-api-compatibility.md",
        "platform-client-guides.md",
        "platform-image-studio.md",
        "platform-video-studio.md",
        "platform-privacy-and-support.md",
        "platform-live-catalog.md",
    }.issubset(set(manifest["public"]))


def test_every_public_document_has_source_governance_metadata() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    manifest = json.loads((knowledge_dir / "manifest.json").read_text(encoding="utf-8"))
    registry = json.loads((knowledge_dir / "source-registry.json").read_text(encoding="utf-8"))

    assert set(registry["documents"]) == set(manifest["public"])
    for metadata in registry["documents"].values():
        assert metadata["visibility"] == "public"
        assert metadata["stability"] in {"historical", "stable", "evolving", "live"}
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}|generated", metadata["verified_at"])
        assert metadata["sources"]

    platform_metadata = {
        name: metadata
        for name, metadata in registry["documents"].items()
        if name.startswith("platform-")
    }
    stable_ids = []
    for metadata in platform_metadata.values():
        for field in (
            "stable_id",
            "topic",
            "summary",
            "content_version",
            "source_revision",
            "last_reviewed",
            "verification_status",
        ):
            assert metadata[field]
        assert metadata["aliases"]
        if metadata["verification_status"] == "verified_source_only":
            assert metadata["live_links"] == []
        else:
            assert metadata["live_links"]
        assert metadata["provenance_paths"]
        assert "unverified" not in metadata["verification_status"]
        assert all(not path.startswith("/") for path in metadata["provenance_paths"])
        stable_ids.append(metadata["stable_id"])
    assert len(stable_ids) == len(set(stable_ids))


def test_platform_knowledge_excludes_unverified_marketing_and_internal_material() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    manifest = json.loads((knowledge_dir / "manifest.json").read_text(encoding="utf-8"))
    platform_text = "\n".join(
        (knowledge_dir / file_name).read_text(encoding="utf-8")
        for file_name in manifest["public"]
        if file_name.startswith("platform-")
    )

    forbidden_literals = (
        "10,000+",
        "99.9%",
        "40+",
        "1 亿+",
        "多节点全球加速",
        "完全隔离",
        "24 小时支持",
        "bandao-admin/data",
        "bandao-monitor/data",
        "docs/踩点",
        "bandao-server/data",
        "/opt/",
        "/etc/",
        "127.0.0.1",
        "/api/channel",
        "/api/admin",
    )
    assert not any(item in platform_text for item in forbidden_literals)


def test_public_knowledge_passes_governance_gate() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"

    result = validate_public_knowledge_governance(knowledge_dir)

    assert result.document_count == 16
    assert result.registry_path.name == "source-registry.json"
