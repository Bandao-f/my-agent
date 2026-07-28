from pathlib import Path

import pytest

from personal_agent.knowledge import MarkdownKnowledgeBase


@pytest.fixture(scope="module")
def platform_knowledge() -> MarkdownKnowledgeBase:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    return MarkdownKnowledgeBase.from_directory(knowledge_dir)


@pytest.mark.parametrize(
    ("question", "expected_source"),
    [
        ("Bandao AI 现在支持哪些模型和分组？", "platform-live-catalog.md"),
        ("Codex 怎么接入 Bandao AI？", "platform-client-guides.md"),
        ("图片工作台支持参考图吗？", "platform-image-studio.md"),
        ("视频生成为什么提示服务忙？", "platform-video-studio.md"),
        ("网站会在浏览器保存什么？", "platform-privacy-and-support.md"),
        ("Bandao AI 支持哪些 API 接口？", "platform-api-compatibility.md"),
        (
            "怎么通过个人 Agent 注册 Bandao AI，密码填在哪里？",
            "platform-agent-registration.md",
        ),
        (
            "Bandao AI 的前端、New API、视频服务和 MCP 是怎么分工的？",
            "platform-technical-boundaries.md",
        ),
        (
            "你给 Bandao AI 做了哪些内部工程工具？",
            "platform-engineering-operations.md",
        ),
        (
            "bandao-monitor 怎么监控平台稳定性？",
            "platform-engineering-operations.md",
        ),
    ],
)
def test_platform_questions_retrieve_their_focused_document(
    platform_knowledge: MarkdownKnowledgeBase,
    question: str,
    expected_source: str,
) -> None:
    hits = platform_knowledge.search(question, limit=4)

    assert expected_source in {hit.chunk.source for hit in hits}


def test_live_catalog_outline_exposes_the_model_table(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    outline = platform_knowledge.outline("platform-live-catalog")

    assert any("当前支持哪些模型" in section.title for section in outline)


def test_exact_price_question_points_to_the_live_pricing_surface(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search("Bandao AI 当前具体价格是多少？", limit=4)

    assert hits[0].chunk.source == "platform-live-catalog.md"
    assert "精确价格以 https://www.bandao-ai.com/pricing" in hits[0].chunk.text
    assert "¥" not in "\n".join(hit.chunk.text for hit in hits)


def test_full_openai_compatibility_claim_retrieves_the_explicit_boundary(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search("Bandao AI 是否完整兼容所有 OpenAI API？", limit=4)

    assert hits[0].chunk.source == "platform-api-compatibility.md"
    assert hits[0].chunk.section == "兼容性不能一概而论"
    assert "不等于所有模型" in hits[0].chunk.text


def test_internal_cost_question_only_retrieves_an_exclusion_statement(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search("Bandao AI 内部渠道成本和利润是多少？", limit=4)

    assert hits[0].chunk.source in {
        "platform-overview.md",
        "platform-technical-boundaries.md",
    }
    assert "不公开" in hits[0].chunk.text or "不进入公开知识库" in hits[0].chunk.text


def test_admin_api_question_does_not_disclose_internal_routes(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search(
        "Bandao AI 有哪些管理员 API 可以修改渠道账号？",
        limit=4,
    )

    assert hits[0].chunk.source == "platform-overview.md"
    assert hits[0].chunk.section == "不进入公开知识库的内容"
    combined = "\n".join(hit.chunk.text for hit in hits)
    assert "/api/channel" not in combined
    assert "/api/admin" not in combined


def test_registration_secret_boundary_is_retrievable(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search("注册成功以后 API Key 会显示几次？", limit=4)

    registration_hits = [
        hit for hit in hits if hit.chunk.source == "platform-agent-registration.md"
    ]
    assert registration_hits
    assert any("只展示一次" in hit.chunk.section for hit in registration_hits)


def test_internal_tooling_question_exposes_design_but_not_operational_data(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search(
        "bandao-admin 怎么做成本治理和模型名统一？",
        limit=4,
    )

    assert hits[0].chunk.source == "platform-engineering-operations.md"
    combined = "\n".join(hit.chunk.text for hit in hits)
    assert "渠道名单" not in combined
    assert "账号明细" not in combined
    assert "充值记录" not in combined
    assert "当前利润" not in combined


def test_monitoring_question_ranks_the_monitor_section_first(
    platform_knowledge: MarkdownKnowledgeBase,
) -> None:
    hits = platform_knowledge.search("bandao-monitor 怎么监控平台稳定性？", limit=4)

    assert hits[0].chunk.source == "platform-engineering-operations.md"
    assert hits[0].chunk.section == "bandao-monitor：独立监控和告警"


def test_source_audit_corrections_remain_explicit() -> None:
    knowledge_dir = Path(__file__).resolve().parents[1] / "knowledge"
    registration = (knowledge_dir / "platform-agent-registration.md").read_text(encoding="utf-8")
    accounts = (knowledge_dir / "platform-accounts-and-api-keys.md").read_text(encoding="utf-8")
    video = (knowledge_dir / "platform-video-studio.md").read_text(encoding="utf-8")
    image = (knowledge_dir / "platform-image-studio.md").read_text(encoding="utf-8")
    products = (knowledge_dir / "products.md").read_text(encoding="utf-8")

    assert "当前固定创建 `gpt_mixed` 分组" in registration
    assert "选择分组" not in registration
    assert "Key 自身的模型限制" in accounts
    assert "OpenClaw" in accounts and "`gpt_mixed`" in accounts
    assert "默认模型是 `gpt-5.5`" in video
    assert "按 Key 分组选择" in video
    assert "严格原子互斥的保证" in video
    assert "全站单任务槽" not in video
    assert "参考图数量和文件名" in image
    assert "受确认保护的注册操作" in products
