import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from personal_agent.infrastructure.llm import (
    LangChainChatModel,
    ModelInvalidToolCall,
    ModelResponseError,
    ModelToolCall,
    ModelUsage,
    PromptMessage,
    Settings,
)


class EvidenceCitation(BaseModel):
    evidence_id: int
    quote: str


class StructuredAnswer(BaseModel):
    supported: bool
    answer: str
    citations: list[EvidenceCitation] = Field(max_length=4)


def test_langchain_client_initializes_with_socks_proxy(monkeypatch) -> None:
    monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:9")
    settings = Settings(api_key="test-key")

    model = LangChainChatModel(settings)

    assert model is not None


def test_langchain_client_accepts_an_independent_intent_model_override(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class StubClient:
        def __init__(self, **kwargs) -> None:
            captured.update(kwargs)

    settings = Settings(api_key="test-key", model="gpt-5.6-sol")
    LangChainChatModel(
        settings,
        model_name="gpt-5.4-mini",
        max_output_tokens=160,
        client_factory=StubClient,
    )

    assert captured["model"] == "gpt-5.4-mini"
    assert captured["max_tokens"] == 160


class StructuredClientStub:
    def __init__(self) -> None:
        self.schema = None

    def with_structured_output(self, schema, *, method, strict):
        assert method == "json_schema"
        assert strict is True
        self.schema = schema
        return self

    async def ainvoke(self, messages):
        assert messages[-1].content == "question"
        return self.schema(
            supported=True,
            answer="grounded answer",
            citations=[{"evidence_id": 1, "quote": "grounded answer"}],
        )


@pytest.mark.asyncio
async def test_structured_completion_uses_strict_json_schema() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = StructuredClientStub()

    result = await model.complete_structured(
        [PromptMessage(role="user", content="question")],
        StructuredAnswer,
    )

    assert result.supported is True
    assert result.citations[0].evidence_id == 1


class UnsupportedJsonSchemaError(RuntimeError):
    status_code = 400


class FallbackStructuredClientStub:
    def __init__(self) -> None:
        self.schema = None
        self.method = None
        self.methods: list[str] = []

    def with_structured_output(self, schema, *, method, strict):
        assert strict is True
        self.schema = schema
        self.method = method
        self.methods.append(method)
        return self

    async def ainvoke(self, messages):
        if self.method == "json_schema":
            raise UnsupportedJsonSchemaError("response_format json_schema is unsupported")
        return self.schema(
            supported=False,
            answer="",
            citations=[],
        )


@pytest.mark.asyncio
async def test_structured_completion_falls_back_to_function_calling() -> None:
    model = object.__new__(LangChainChatModel)
    client = FallbackStructuredClientStub()
    model._client = client

    result = await model.complete_structured(
        [PromptMessage(role="user", content="question")],
        StructuredAnswer,
    )

    assert result.supported is False
    assert client.methods == ["json_schema", "function_calling"]


class ToolCallingClientStub:
    def __init__(self) -> None:
        self.tools = None
        self.tool_choice = None

    def bind_tools(self, tools, *, tool_choice):
        self.tools = tools
        self.tool_choice = tool_choice
        return self

    async def ainvoke(self, messages):
        assert messages[-1].content == "question"
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "call-search",
                    "name": "search_public_knowledge",
                    "args": {"query": "工作经历"},
                    "type": "tool_call",
                }
            ],
            response_metadata={"finish_reason": "tool_calls"},
            usage_metadata={
                "input_tokens": 10,
                "output_tokens": 2,
                "total_tokens": 12,
            },
        )


@pytest.mark.asyncio
async def test_native_tool_completion_preserves_provider_tool_calls() -> None:
    model = object.__new__(LangChainChatModel)
    client = ToolCallingClientStub()
    model._client = client
    tools = [
        StructuredTool.from_function(
            lambda query: query,
            name="search_public_knowledge",
            description="Search public knowledge",
        )
    ]

    turn = await model.complete_with_tools(
        [PromptMessage(role="user", content="question")],
        tools,
    )

    assert turn.content == ""
    assert turn.tool_calls == (
        ModelToolCall(
            call_id="call-search",
            name="search_public_knowledge",
            arguments={"query": "工作经历"},
        ),
    )
    assert client.tools == tools
    assert client.tool_choice == "auto"
    assert turn.finish_reason == "tool_calls"
    assert turn.usage == ModelUsage(
        input_tokens=10,
        output_tokens=2,
        total_tokens=12,
    )


class StreamingClientStub:
    def bind_tools(self, tools, *, tool_choice):
        self.tools = tools
        self.tool_choice = tool_choice
        return self

    async def astream(self, messages):
        yield AIMessageChunk(content="你好，")
        yield AIMessageChunk(content="我是半岛。", response_metadata={"finish_reason": "stop"})


@pytest.mark.asyncio
async def test_native_model_stream_forwards_text_deltas() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = StreamingClientStub()
    deltas = []

    async def collect(delta):
        deltas.append(delta)

    turn = await model.complete_with_tools_stream(
        [PromptMessage(role="user", content="介绍一下自己")],
        (),
        collect,
    )

    assert deltas == ["你好，", "我是半岛。"]
    assert turn.content == "你好，我是半岛。"


class StreamingToolCallClientStub:
    def bind_tools(self, tools, *, tool_choice):
        return self

    async def astream(self, messages):
        yield AIMessageChunk(
            content="",
            tool_call_chunks=[
                {
                    "name": "search_public_knowledge",
                    "args": '{"query":"工作经历"}',
                    "id": "call-stream-search",
                    "index": 0,
                }
            ],
        )


@pytest.mark.asyncio
async def test_native_model_stream_collects_tool_calls_without_fake_text() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = StreamingToolCallClientStub()
    deltas = []

    async def collect(delta):
        deltas.append(delta)

    turn = await model.complete_with_tools_stream(
        [PromptMessage(role="user", content="工作经历")],
        (),
        collect,
    )

    assert deltas == []
    assert turn.tool_calls == (
        ModelToolCall(
            call_id="call-stream-search",
            name="search_public_knowledge",
            arguments={"query": "工作经历"},
        ),
    )


class ToolObservationClientStub:
    async def ainvoke(self, messages):
        assert messages[-2].tool_calls[0]["id"] == "call-search"
        assert isinstance(messages[-1], ToolMessage)
        assert messages[-1].tool_call_id == "call-search"
        return AIMessage(content="这是最终回答。")


@pytest.mark.asyncio
async def test_tool_observation_is_returned_with_matching_call_id() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = ToolObservationClientStub()
    call = ModelToolCall(
        call_id="call-search",
        name="search_public_knowledge",
        arguments={"query": "工作经历"},
    )

    turn = await model.complete_with_tools(
        [
            PromptMessage(role="user", content="你的工作经历？"),
            PromptMessage(role="assistant", content="", tool_calls=(call,)),
            PromptMessage(
                role="tool",
                content='{"status":"success"}',
                tool_call_id="call-search",
                name="search_public_knowledge",
            ),
        ],
        (),
    )

    assert turn.content == "这是最终回答。"
    assert turn.tool_calls == ()


class InvalidToolCallingClientStub:
    async def ainvoke(self, messages):
        return AIMessage(
            content="",
            invalid_tool_calls=[
                {
                    "id": "bad-call",
                    "name": "search_public_knowledge",
                    "args": '{"query":',
                    "error": "invalid JSON arguments",
                    "type": "invalid_tool_call",
                }
            ],
        )


@pytest.mark.asyncio
async def test_invalid_native_tool_arguments_are_preserved_for_recovery() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = InvalidToolCallingClientStub()

    turn = await model.complete_with_tools(
        [PromptMessage(role="user", content="查一下工作经历")],
        (),
    )

    assert turn.content == ""
    assert turn.invalid_tool_calls == (
        ModelInvalidToolCall(
            call_id="bad-call",
            name="search_public_knowledge",
            raw_arguments='{"query":',
            error="invalid JSON arguments",
        ),
    )


class StructuredAssistantReplayClientStub:
    async def ainvoke(self, messages):
        assistant = messages[-2]
        assert assistant.content == [
            {"type": "text", "text": "先查资料。"},
        ]
        assert assistant.additional_kwargs == {"provider_hint": "preserve-me"}
        return AIMessage(content="最终回答。")


@pytest.mark.asyncio
async def test_structured_assistant_content_is_replayed_to_next_tool_round() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = StructuredAssistantReplayClientStub()
    call = ModelToolCall(
        call_id="call-search",
        name="search_public_knowledge",
        arguments={"query": "工作经历"},
    )

    turn = await model.complete_with_tools(
        [
            PromptMessage(role="user", content="工作经历？"),
            PromptMessage(
                role="assistant",
                content="先查资料。",
                tool_calls=(call,),
                raw_content=[{"type": "text", "text": "先查资料。"}],
                additional_kwargs={"provider_hint": "preserve-me"},
            ),
            PromptMessage(
                role="tool",
                content="{}",
                tool_call_id="call-search",
                name="search_public_knowledge",
            ),
        ],
        (),
    )

    assert turn.content == "最终回答。"


class EmptyAssistantClientStub:
    async def ainvoke(self, messages):
        return AIMessage(content="")


@pytest.mark.asyncio
async def test_empty_assistant_without_tool_calls_is_rejected() -> None:
    model = object.__new__(LangChainChatModel)
    model._client = EmptyAssistantClientStub()

    with pytest.raises(ModelResponseError):
        await model.complete_with_tools(
            [PromptMessage(role="user", content="question")],
            (),
        )
