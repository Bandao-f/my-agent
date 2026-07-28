import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from personal_agent.agent.actions import ActionCoordinator
from personal_agent.agent.graph import GraphInvocation
from personal_agent.agent.runtime import build_personal_agent_graph
from personal_agent.domain.contracts import HistoryMessage
from personal_agent.domain.question import Question
from personal_agent.infrastructure import llm as llm_contracts
from personal_agent.infrastructure.llm import (
    ModelInvalidToolCall,
    ModelToolCall,
    ModelTurn,
)
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools import ToolExecutor, build_personal_agent_tool_registry
from personal_agent.tools.platform_registration import BandaoRegistrationActionTool

ALLOWED_TOOL_NAMES = {
    "get_document_outline",
    "list_knowledge_topics",
    "open_public_knowledge",
    "search_public_knowledge",
}


@dataclass(frozen=True)
class RecordedModelCall:
    messages: tuple[object, ...]
    tools: tuple[object, ...]


class ToolUsingModel:
    def __init__(self, responses) -> None:
        self.responses = list(responses)
        self.calls: list[RecordedModelCall] = []

    async def complete_with_tools(self, messages, tools):
        self.calls.append(
            RecordedModelCall(
                messages=tuple(messages),
                tools=tuple(tools),
            )
        )
        if not self.responses:
            raise AssertionError("tool model was called more times than scripted")
        return self.responses.pop(0)

    async def complete(self, messages):
        raise AssertionError("unified Agent must not call legacy complete()")

    async def complete_structured(self, messages, schema):
        raise AssertionError("unified Agent must not call legacy complete_structured()")


class CountingKnowledgeBase(MarkdownKnowledgeBase):
    def __init__(self, chunks) -> None:
        super().__init__(chunks)
        self.search_queries: list[str] = []
        self.open_calls = 0

    def search(self, query, limit=4, *, source=None, section=None):
        self.search_queries.append(query)
        return super().search(query, limit, source=source, section=section)

    def open_evidence(
        self,
        *,
        evidence_ids=None,
        section_ids=None,
        max_chars=8000,
    ):
        self.open_calls += 1
        return super().open_evidence(
            evidence_ids=evidence_ids,
            section_ids=section_ids,
            max_chars=max_chars,
        )


def build_knowledge_base(tmp_path: Path) -> CountingKnowledgeBase:
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "profile.md").write_text(
        (
            "# 半岛的个人资料\n\n"
            "## 工作经历\n\n"
            "2021 年 6 月，我加入滴滴。\n\n"
            "2024 年 10 月，我加入字节跳动。\n\n"
            "2025 年 5 月 8 日，我从字节跳动离职。\n\n"
            "## 个人爱好\n\n"
            "我平时喜欢玩 LOL，主要玩打野。\n"
        ),
        encoding="utf-8",
    )
    (knowledge_dir / "manifest.json").write_text(
        json.dumps({"version": 1, "public": ["profile.md"]}),
        encoding="utf-8",
    )
    loaded = MarkdownKnowledgeBase.from_directory(knowledge_dir)
    return CountingKnowledgeBase(loaded.chunks)


def build_graph(
    knowledge_base,
    model,
    *,
    max_rounds=4,
    max_tool_calls=4,
    knowledge_max_chars=12000,
):
    return build_personal_agent_graph(
        knowledge_base=knowledge_base,
        answer_model=model,
        max_history_messages=16,
        agent_max_rounds=max_rounds,
        agent_max_tool_calls=max_tool_calls,
        knowledge_max_chars=knowledge_max_chars,
    )


def tool_call(
    name: str,
    arguments: dict[str, object],
    *,
    call_id: str,
):
    return ModelToolCall(call_id=call_id, name=name, arguments=arguments)


def model_turn(
    content: str = "",
    tool_calls: tuple[object, ...] = (),
    invalid_tool_calls: tuple[object, ...] = (),
):
    return ModelTurn(
        content=content,
        tool_calls=tool_calls,
        invalid_tool_calls=invalid_tool_calls,
    )


def message_role(message: object) -> object:
    return getattr(message, "role", getattr(message, "type", None))


def message_content(message: object) -> str:
    return str(getattr(message, "content", ""))


def joined_message_content(call: RecordedModelCall) -> str:
    return "\n".join(message_content(message) for message in call.messages)


def tool_messages(call: RecordedModelCall) -> list[object]:
    return [message for message in call.messages if message_role(message) == "tool"]


def completed_tools(result) -> list[str]:
    return [
        str(event.payload["tool"])
        for event in result.trace
        if event.event_type == "tool_call_completed"
    ]


class UncalledRegistrationGateway:
    def __init__(self) -> None:
        self.calls = 0

    def register(self, **arguments):
        self.calls += 1
        raise AssertionError("proposal turn must not execute remote registration")


def rejection_reasons(result) -> list[str]:
    return [
        str(event.payload["reason"])
        for event in result.trace
        if event.event_type == "tool_call_rejected"
    ]


def test_native_tool_call_contracts_are_exported() -> None:
    assert hasattr(llm_contracts, "ModelToolCall")
    assert hasattr(llm_contracts, "ModelTurn")

    call = llm_contracts.ModelToolCall(
        call_id="call-1",
        name="search_public_knowledge",
        arguments={"query": "工作经历"},
    )
    turn = llm_contracts.ModelTurn(content="", tool_calls=(call,))

    assert turn.tool_calls[0].call_id == "call-1"
    assert turn.tool_calls[0].name == "search_public_knowledge"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("你能做什么？", "我可以和你聊天，也可以按需查阅公开资料。"),
        ("你好，今天过得怎么样？", "你好，今天还不错。你呢？"),
    ],
)
async def test_direct_answer_uses_zero_tools_for_capability_and_casual_chat(
    tmp_path: Path,
    question: str,
    answer: str,
) -> None:
    knowledge_base = build_knowledge_base(tmp_path)
    model = ToolUsingModel([model_turn(answer)])
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text=question)))

    assert result.answer.content == answer
    assert result.route == "chat"
    assert result.answer.grounded is False
    assert result.answer.sources == []
    assert knowledge_base.search_queries == []
    assert knowledge_base.open_calls == 0
    assert completed_tools(result) == []
    assert len(model.calls) == 1


@pytest.mark.asyncio
async def test_side_effect_tool_call_creates_pending_action_without_execution(
    tmp_path: Path,
) -> None:
    gateway = UncalledRegistrationGateway()
    registration_tool = BandaoRegistrationActionTool(gateway)
    coordinator = ActionCoordinator({registration_tool.name: registration_tool})
    knowledge_base = build_knowledge_base(tmp_path)
    registry = build_personal_agent_tool_registry(
        knowledge_base,
        registration_tool=registration_tool,
    )
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "start_bandao_account_registration",
                        {"username": "agent_demo"},
                        call_id="register-proposal-1",
                    ),
                )
            )
        ]
    )
    graph = build_personal_agent_graph(
        knowledge_base=knowledge_base,
        answer_model=model,
        max_history_messages=16,
        tool_registry=registry,
        tool_executor=ToolExecutor(registry),
        action_coordinator=coordinator,
    )

    result = await graph.invoke(
        GraphInvocation(
            Question(
                text="帮我注册 agent_demo",
                session_id="session-for-registration-1234567890",
            )
        )
    )

    assert result.pending_action is not None
    assert result.pending_action.presentation.kind == "bandao_account_registration"
    assert result.route == "chat"
    assert gateway.calls == 0
    assert "start_bandao_account_registration" in {tool.name for tool in model.calls[0].tools}


@pytest.mark.asyncio
async def test_personal_question_uses_native_search_open_and_same_model_answer(
    tmp_path: Path,
) -> None:
    search = tool_call(
        "search_public_knowledge",
        {"query": "完整工作经历", "limit": 12},
        call_id="search-1",
    )
    open_section = tool_call(
        "open_public_knowledge",
        {"section_ids": ["profile.md#工作经历"], "max_chars": 8000},
        call_id="open-1",
    )
    model = ToolUsingModel(
        [
            model_turn(tool_calls=(search,)),
            model_turn(tool_calls=(open_section,)),
            model_turn("我 2021 年加入滴滴，之后去了字节，2025 年离职。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)
    history = (
        HistoryMessage(role="user", content="上一轮我问了你的项目。"),
        HistoryMessage(role="assistant", content="我们聊到了计费项目。"),
    )

    result = await graph.invoke(
        GraphInvocation(Question(text="再讲讲你的完整工作经历", history=history))
    )

    assert result.answer.content == "我 2021 年加入滴滴，之后去了字节，2025 年离职。"
    assert result.route == "knowledge"
    assert result.answer.grounded is False
    assert [source.source for source in result.answer.sources] == ["profile.md"]
    assert knowledge_base.search_queries == ["完整工作经历"]
    assert knowledge_base.open_calls == 1
    assert completed_tools(result) == [
        "search_public_knowledge",
        "open_public_knowledge",
    ]
    assert len(model.calls) == 3

    first_call_text = joined_message_content(model.calls[0])
    assert "上一轮我问了你的项目" in first_call_text
    assert "我们聊到了计费项目" in first_call_text
    assert "profile" in first_call_text
    assert "半岛的个人资料" in first_call_text
    assert [message_role(item) for item in model.calls[0].messages] == [
        "system",
        "user",
        "assistant",
        "user",
    ]
    for call in model.calls:
        assert {tool.name for tool in call.tools} == ALLOWED_TOOL_NAMES
        assert all(tool.metadata["execution_mode"] == "read_only" for tool in call.tools)
        assert all(tool.get_input_schema().model_json_schema() for tool in call.tools)

    assert tool_messages(model.calls[1])
    assert "profile.md#profile-1" in joined_message_content(model.calls[1])
    assert tool_messages(model.calls[2])
    assert "2025 年 5 月 8 日" in joined_message_content(model.calls[2])


@pytest.mark.asyncio
async def test_empty_search_is_returned_to_model_instead_of_fixed_refusal(
    tmp_path: Path,
) -> None:
    final_answer = "公开资料暂时没覆盖这个问题，我只能如实说到这里。"
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "zzzz-no-public-match-42", "limit": 12},
                        call_id="search-empty",
                    ),
                )
            ),
            model_turn(final_answer),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="你最喜欢哪部电影？")))

    assert result.answer.content == final_answer
    assert result.answer.sources == []
    assert result.answer.grounded is False
    assert knowledge_base.search_queries == ["zzzz-no-public-match-42"]
    assert len(model.calls) == 2
    assert tool_messages(model.calls[1])


@pytest.mark.asyncio
async def test_model_can_retry_search_with_different_arguments(tmp_path: Path) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "zzzz-no-public-match-42"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "滴滴 完整工作经历"},
                        call_id="search-2",
                    ),
                )
            ),
            model_turn("我在 2021 年 6 月加入滴滴。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="你的职业经历呢？")))

    assert knowledge_base.search_queries == [
        "zzzz-no-public-match-42",
        "滴滴 完整工作经历",
    ]
    assert completed_tools(result) == [
        "search_public_knowledge",
        "search_public_knowledge",
    ]
    assert result.answer.content == "我在 2021 年 6 月加入滴滴。"
    assert result.answer.sources


@pytest.mark.asyncio
async def test_same_query_with_different_limit_is_a_distinct_search(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历", "limit": 1},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历", "limit": 2},
                        call_id="search-2",
                    ),
                )
            ),
            model_turn("我已经扩大了检索范围。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="工作经历")))

    assert completed_tools(result) == [
        "search_public_knowledge",
        "search_public_knowledge",
    ]
    assert rejection_reasons(result) == []


@pytest.mark.asyncio
async def test_default_and_explicit_null_arguments_share_one_fingerprint(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历", "topic": None},
                        call_id="search-2",
                    ),
                )
            ),
            model_turn("我按已有资料回答。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="工作经历")))

    assert completed_tools(result) == ["search_public_knowledge"]
    assert rejection_reasons(result) == ["duplicate_tool_call"]


@pytest.mark.asyncio
async def test_invalid_native_tool_call_returns_rejection_observation(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                invalid_tool_calls=(
                    ModelInvalidToolCall(
                        call_id="bad-call",
                        name="search_public_knowledge",
                        raw_arguments='{"query":',
                        error="invalid JSON arguments",
                    ),
                )
            ),
            model_turn("参数没解析成功，我没有执行查询。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="查一下")))

    assert knowledge_base.search_queries == []
    assert rejection_reasons(result) == ["invalid_json_arguments"]
    assert "invalid_json_arguments" in joined_message_content(model.calls[1])


@pytest.mark.asyncio
async def test_duplicate_native_tool_call_is_rejected_and_reported_to_model(
    tmp_path: Path,
) -> None:
    duplicate_arguments = {"query": "滴滴 工作经历", "limit": 12}
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        duplicate_arguments,
                        call_id="search-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        duplicate_arguments,
                        call_id="search-duplicate",
                    ),
                )
            ),
            model_turn("我在 2021 年加入滴滴。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="你的工作经历？")))

    assert knowledge_base.search_queries == ["滴滴 工作经历"]
    assert rejection_reasons(result) == ["duplicate_tool_call"]
    assert "duplicate_tool_call" in joined_message_content(model.calls[2])


@pytest.mark.asyncio
async def test_open_rejects_public_id_not_disclosed_in_current_turn(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "open_public_knowledge",
                        {"evidence_ids": ["profile.md#profile-1"]},
                        call_id="forged-open",
                    ),
                )
            ),
            model_turn("我还没有读取足够资料，先不猜。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="完整工作经历")))

    assert knowledge_base.open_calls == 0
    assert rejection_reasons(result) == ["open_id_not_observed"]
    assert "open_id_not_observed" in joined_message_content(model.calls[1])


@pytest.mark.asyncio
async def test_tool_budget_exhaustion_forces_final_model_turn_without_tools(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "完整工作经历"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn("基于已经读到的资料，我先回答到这里。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model, max_tool_calls=1)

    result = await graph.invoke(GraphInvocation(Question(text="完整工作经历")))

    assert result.answer.content == "基于已经读到的资料，我先回答到这里。"
    assert knowledge_base.search_queries == ["完整工作经历"]
    assert len(model.calls) == 2
    assert model.calls[1].tools == ()
    assert tool_messages(model.calls[1])


@pytest.mark.asyncio
async def test_catalog_document_can_disclose_outline_then_section_body(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "get_document_outline",
                        {"document_id": "profile"},
                        call_id="outline-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "open_public_knowledge",
                        {"section_ids": ["profile.md#个人爱好"]},
                        call_id="open-1",
                    ),
                )
            ),
            model_turn("我平时喜欢玩 LOL，主要玩打野。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="你有什么爱好？")))

    assert completed_tools(result) == [
        "get_document_outline",
        "open_public_knowledge",
    ]
    assert knowledge_base.search_queries == []
    assert knowledge_base.open_calls == 1
    assert "profile.md#个人爱好" in joined_message_content(model.calls[1])
    assert "主要玩打野" in joined_message_content(model.calls[2])


@pytest.mark.asyncio
async def test_invalid_arguments_return_tool_error_to_same_model(tmp_path: Path) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": ""},
                        call_id="invalid-search",
                    ),
                )
            ),
            model_turn("这个查询参数不完整，我先不编造。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="查一下")))

    assert knowledge_base.search_queries == []
    assert completed_tools(result) == []
    assert rejection_reasons(result) == ["invalid_arguments"]
    assert "invalid_arguments" in joined_message_content(model.calls[1])
    assert result.answer.content == "这个查询参数不完整，我先不编造。"


@pytest.mark.asyncio
async def test_every_parallel_tool_call_receives_matching_observation(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call("list_knowledge_topics", {}, call_id="topics-1"),
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn("我已经看过目录和相关资料。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model)

    result = await graph.invoke(GraphInvocation(Question(text="看看你的公开资料")))

    observations = tool_messages(model.calls[1])
    assert [item.tool_call_id for item in observations] == ["topics-1", "search-1"]
    assert completed_tools(result) == [
        "list_knowledge_topics",
        "search_public_knowledge",
    ]


@pytest.mark.asyncio
async def test_round_budget_reserves_one_tools_disabled_final_call(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "完整工作经历"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn("轮次结束后，我基于已有资料回答。"),
        ]
    )
    graph = build_graph(build_knowledge_base(tmp_path), model, max_rounds=1)

    result = await graph.invoke(GraphInvocation(Question(text="完整工作经历")))

    assert result.answer.content == "轮次结束后，我基于已有资料回答。"
    assert model.calls[1].tools == ()
    forced = [
        event.payload["reason"]
        for event in result.trace
        if event.event_type == "final_response_forced"
    ]
    assert forced == ["round_budget_exhausted"]


@pytest.mark.asyncio
async def test_total_text_budget_rejects_later_open(tmp_path: Path) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "完整工作经历"},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn(
                tool_calls=(
                    tool_call(
                        "open_public_knowledge",
                        {"section_ids": ["profile.md#工作经历"]},
                        call_id="open-1",
                    ),
                )
            ),
            model_turn("正文预算已经用完，我只根据片段回答。"),
        ]
    )
    knowledge_base = build_knowledge_base(tmp_path)
    graph = build_graph(knowledge_base, model, knowledge_max_chars=200)

    result = await graph.invoke(GraphInvocation(Question(text="完整工作经历")))

    assert knowledge_base.open_calls == 0
    assert rejection_reasons(result) == ["output_budget_exhausted"]
    assert "output_budget_exhausted" in joined_message_content(model.calls[2])


@pytest.mark.asyncio
async def test_serialized_tool_output_is_bounded_not_only_evidence_text(
    tmp_path: Path,
) -> None:
    model = ToolUsingModel(
        [
            model_turn(
                tool_calls=(
                    tool_call(
                        "search_public_knowledge",
                        {"query": "工作经历", "limit": 12},
                        call_id="search-1",
                    ),
                )
            ),
            model_turn("我根据预算内的结果回答。"),
        ]
    )
    graph = build_graph(
        build_knowledge_base(tmp_path),
        model,
        knowledge_max_chars=200,
    )

    await graph.invoke(GraphInvocation(Question(text="工作经历")))

    payload = json.loads(tool_messages(model.calls[1])[0].content)
    serialized_output = json.dumps(
        payload["output"],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    assert len(serialized_output) <= 200
