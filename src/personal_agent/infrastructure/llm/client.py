from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, TypeVar
from uuid import uuid4

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from personal_agent.infrastructure.llm.settings import Settings

StructuredResult = TypeVar("StructuredResult", bound=BaseModel)


@dataclass(frozen=True)
class ModelToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelInvalidToolCall:
    call_id: str
    name: str
    raw_arguments: str
    error: str


@dataclass(frozen=True)
class ModelUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None

    def to_dict(self) -> dict[str, int]:
        return {
            key: value
            for key, value in (
                ("input_tokens", self.input_tokens),
                ("output_tokens", self.output_tokens),
                ("total_tokens", self.total_tokens),
            )
            if value is not None
        }


@dataclass(frozen=True)
class ModelTurn:
    content: str
    tool_calls: tuple[ModelToolCall, ...] = ()
    invalid_tool_calls: tuple[ModelInvalidToolCall, ...] = ()
    raw_content: object | None = None
    additional_kwargs: dict[str, Any] = field(default_factory=dict)
    finish_reason: str | None = None
    usage: ModelUsage | None = None


@dataclass(frozen=True)
class PromptMessage:
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: tuple[ModelToolCall, ...] = ()
    invalid_tool_calls: tuple[ModelInvalidToolCall, ...] = ()
    tool_call_id: str | None = None
    name: str | None = None
    raw_content: object | None = None
    additional_kwargs: dict[str, Any] = field(default_factory=dict)


class ChatModel(Protocol):
    async def complete(self, messages: Sequence[PromptMessage]) -> str:
        """Return one complete assistant response."""

    async def complete_structured(
        self,
        messages: Sequence[PromptMessage],
        schema: type[StructuredResult],
    ) -> StructuredResult:
        """Return one response validated against a Pydantic schema."""

    async def complete_with_tools(
        self,
        messages: Sequence[PromptMessage],
        tools: Sequence[BaseTool],
    ) -> ModelTurn:
        """Return either a final response or native model tool calls."""

    async def complete_with_tools_stream(
        self,
        messages: Sequence[PromptMessage],
        tools: Sequence[BaseTool],
        on_text_delta: Callable[[str], Awaitable[None]],
    ) -> ModelTurn:
        """Stream text deltas while collecting one complete model turn."""


class ModelNotConfigured(RuntimeError):
    pass


class ModelProviderError(RuntimeError):
    def __init__(self, message: str, *, code: str, status_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class ModelResponseError(ModelProviderError):
    def __init__(self) -> None:
        super().__init__(
            "模型返回了空内容。",
            code="empty_model_response",
            status_code=502,
        )


class UnavailableChatModel:
    async def complete(self, messages: Sequence[PromptMessage]) -> str:
        raise ModelNotConfigured("模型尚未配置。请设置 PERSONAL_AGENT_API_KEY 后重启服务。")

    async def complete_structured(
        self,
        messages: Sequence[PromptMessage],
        schema: type[StructuredResult],
    ) -> StructuredResult:
        raise ModelNotConfigured("模型尚未配置。请设置 PERSONAL_AGENT_API_KEY 后重启服务。")

    async def complete_with_tools(
        self,
        messages: Sequence[PromptMessage],
        tools: Sequence[BaseTool],
    ) -> ModelTurn:
        raise ModelNotConfigured("模型尚未配置。请设置 PERSONAL_AGENT_API_KEY 后重启服务。")


class LangChainChatModel:
    def __init__(
        self,
        settings: Settings,
        *,
        model_name: str | None = None,
        max_output_tokens: int | None = None,
        client_factory: Any = ChatOpenAI,
    ) -> None:
        api_key = settings.api_key_value
        if not api_key:
            raise ModelNotConfigured("PERSONAL_AGENT_API_KEY is required")
        self._client = client_factory(
            model=model_name or settings.model,
            api_key=api_key,
            base_url=settings.base_url,
            timeout=settings.timeout_seconds,
            max_retries=settings.max_retries,
            max_tokens=max_output_tokens or settings.max_output_tokens,
        )

    async def complete(self, messages: Sequence[PromptMessage]) -> str:
        try:
            response = await self._client.ainvoke([self._to_langchain(item) for item in messages])
        except Exception as exc:
            raise self._provider_error(exc) from exc
        content = self._content_to_text(response.content).strip()
        if not content:
            raise ModelResponseError()
        return content

    async def complete_structured(
        self,
        messages: Sequence[PromptMessage],
        schema: type[StructuredResult],
    ) -> StructuredResult:
        langchain_messages = [self._to_langchain(item) for item in messages]
        try:
            response = await self._invoke_structured(
                langchain_messages,
                schema,
                method="json_schema",
            )
        except Exception as exc:
            if not self._is_schema_compatibility_error(exc):
                raise self._provider_error(exc) from exc
            try:
                response = await self._invoke_structured(
                    langchain_messages,
                    schema,
                    method="function_calling",
                )
            except Exception as fallback_exc:
                raise self._provider_error(fallback_exc) from fallback_exc
        if isinstance(response, schema):
            return response
        try:
            return schema.model_validate(response)
        except Exception as exc:
            raise ModelProviderError(
                "模型返回的结构化内容无法验证。",
                code="invalid_structured_response",
                status_code=502,
            ) from exc

    async def complete_with_tools(
        self,
        messages: Sequence[PromptMessage],
        tools: Sequence[BaseTool],
    ) -> ModelTurn:
        langchain_messages = [self._to_langchain(item) for item in messages]
        try:
            client = (
                self._client.bind_tools(list(tools), tool_choice="auto") if tools else self._client
            )
            response = await client.ainvoke(langchain_messages)
        except Exception as exc:
            raise self._provider_error(exc) from exc

        content = self._content_to_text(response.content).strip()
        tool_calls = tuple(self._model_tool_call(item) for item in response.tool_calls)
        invalid_tool_calls = tuple(
            self._model_invalid_tool_call(item) for item in response.invalid_tool_calls
        )
        if not content and not tool_calls and not invalid_tool_calls:
            raise ModelResponseError()
        return ModelTurn(
            content=content,
            tool_calls=tool_calls,
            invalid_tool_calls=invalid_tool_calls,
            raw_content=response.content,
            additional_kwargs={
                key: value
                for key, value in response.additional_kwargs.items()
                if key != "tool_calls"
            },
            finish_reason=self._finish_reason(response.response_metadata),
            usage=self._model_usage(response.usage_metadata),
        )

    async def complete_with_tools_stream(
        self,
        messages: Sequence[PromptMessage],
        tools: Sequence[BaseTool],
        on_text_delta: Callable[[str], Awaitable[None]],
    ) -> ModelTurn:
        langchain_messages = [self._to_langchain(item) for item in messages]
        client = self._client.bind_tools(list(tools), tool_choice="auto") if tools else self._client
        aggregate = None
        try:
            async for chunk in client.astream(langchain_messages):
                aggregate = chunk if aggregate is None else aggregate + chunk
                delta = self._content_to_text(chunk.content)
                if delta:
                    await on_text_delta(delta)
        except Exception as exc:
            raise self._provider_error(exc) from exc
        if aggregate is None:
            raise ModelResponseError()
        content = self._content_to_text(aggregate.content).strip()
        tool_calls = tuple(self._model_tool_call(item) for item in aggregate.tool_calls)
        invalid_tool_calls = tuple(
            self._model_invalid_tool_call(item) for item in aggregate.invalid_tool_calls
        )
        if not content and not tool_calls and not invalid_tool_calls:
            raise ModelResponseError()
        return ModelTurn(
            content=content,
            tool_calls=tool_calls,
            invalid_tool_calls=invalid_tool_calls,
            raw_content=aggregate.content,
            additional_kwargs={
                key: value
                for key, value in aggregate.additional_kwargs.items()
                if key != "tool_calls"
            },
            finish_reason=self._finish_reason(aggregate.response_metadata),
            usage=self._model_usage(aggregate.usage_metadata),
        )

    async def _invoke_structured(
        self,
        messages: Sequence[BaseMessage],
        schema: type[StructuredResult],
        *,
        method: str,
    ) -> object:
        structured_client = self._client.with_structured_output(
            schema,
            method=method,
            strict=True,
        )
        return await structured_client.ainvoke(messages)

    @staticmethod
    def _is_schema_compatibility_error(error: Exception) -> bool:
        if isinstance(error, (NotImplementedError, ValueError)):
            message = str(error).lower()
            return any(
                marker in message
                for marker in (
                    "response_format",
                    "json_schema",
                    "json schema",
                    "structured output",
                    "unsupported",
                )
            )
        status_code = getattr(error, "status_code", None)
        if status_code not in {400, 404, 422}:
            return False
        message = str(error).lower()
        return any(
            marker in message
            for marker in (
                "response_format",
                "json_schema",
                "json schema",
                "structured output",
                "unsupported",
            )
        )

    @staticmethod
    def _provider_error(error: Exception) -> ModelProviderError:
        status_code = getattr(error, "status_code", None)
        error_name = type(error).__name__.lower()
        if status_code == 429:
            return ModelProviderError(
                "模型服务当前请求较多，请稍后再试。",
                code="model_rate_limited",
                status_code=429,
            )
        if isinstance(error, TimeoutError) or "timeout" in error_name:
            return ModelProviderError(
                "模型服务响应超时，请稍后再试。",
                code="model_timeout",
                status_code=504,
            )
        return ModelProviderError(
            "模型服务暂时不可用，请稍后再试。",
            code="model_provider_error",
            status_code=502,
        )

    @staticmethod
    def _to_langchain(message: PromptMessage) -> BaseMessage:
        if message.role == "system":
            return SystemMessage(content=message.content)
        if message.role == "assistant":
            return AIMessage(
                content=(
                    message.raw_content if message.raw_content is not None else message.content
                ),
                additional_kwargs=dict(message.additional_kwargs),
                tool_calls=[
                    {
                        "id": call.call_id,
                        "name": call.name,
                        "args": call.arguments,
                        "type": "tool_call",
                    }
                    for call in message.tool_calls
                ],
                invalid_tool_calls=[
                    {
                        "id": call.call_id,
                        "name": call.name,
                        "args": call.raw_arguments,
                        "error": call.error,
                        "type": "invalid_tool_call",
                    }
                    for call in message.invalid_tool_calls
                ],
            )
        if message.role == "tool":
            if not message.tool_call_id:
                raise ValueError("tool messages require tool_call_id")
            return ToolMessage(
                content=message.content,
                tool_call_id=message.tool_call_id,
                name=message.name,
            )
        return HumanMessage(content=message.content)

    @staticmethod
    def _model_tool_call(tool_call: object) -> ModelToolCall:
        if not isinstance(tool_call, dict):
            raise ModelProviderError(
                "模型返回了无法解析的工具调用。",
                code="invalid_tool_call",
                status_code=502,
            )
        call_id = tool_call.get("id")
        name = tool_call.get("name")
        arguments = tool_call.get("args", {})
        if not isinstance(call_id, str) or not call_id:
            raise ModelProviderError(
                "模型返回的工具调用缺少 ID。",
                code="invalid_tool_call",
                status_code=502,
            )
        if not isinstance(name, str) or not name or not isinstance(arguments, dict):
            raise ModelProviderError(
                "模型返回了无法解析的工具调用。",
                code="invalid_tool_call",
                status_code=502,
            )
        return ModelToolCall(call_id=call_id, name=name, arguments=arguments)

    @staticmethod
    def _model_invalid_tool_call(tool_call: object) -> ModelInvalidToolCall:
        if not isinstance(tool_call, dict):
            raise ModelProviderError(
                "模型返回了无法解析的工具调用。",
                code="invalid_tool_call",
                status_code=502,
            )
        call_id = tool_call.get("id")
        name = tool_call.get("name")
        raw_arguments = tool_call.get("args", "")
        error = tool_call.get("error", "invalid tool arguments")
        return ModelInvalidToolCall(
            call_id=(call_id if isinstance(call_id, str) and call_id else f"invalid-{uuid4().hex}"),
            name=name if isinstance(name, str) and name else "invalid_tool_call",
            raw_arguments=(raw_arguments if isinstance(raw_arguments, str) else str(raw_arguments)),
            error=error if isinstance(error, str) else str(error),
        )

    @staticmethod
    def _finish_reason(metadata: object) -> str | None:
        if not isinstance(metadata, dict):
            return None
        reason = metadata.get("finish_reason") or metadata.get("stop_reason")
        return reason if isinstance(reason, str) else None

    @staticmethod
    def _model_usage(usage: object) -> ModelUsage | None:
        if not isinstance(usage, dict):
            return None

        def token_count(key: str) -> int | None:
            value = usage.get(key)
            return value if isinstance(value, int) and not isinstance(value, bool) else None

        model_usage = ModelUsage(
            input_tokens=token_count("input_tokens"),
            output_tokens=token_count("output_tokens"),
            total_tokens=token_count("total_tokens"),
        )
        return model_usage if model_usage.to_dict() else None

    @staticmethod
    def _content_to_text(content: object) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            return "".join(parts)
        return str(content)


def build_chat_model(
    settings: Settings,
    *,
    model_name: str | None = None,
    max_output_tokens: int | None = None,
) -> ChatModel:
    if not settings.api_key_value:
        return UnavailableChatModel()
    return LangChainChatModel(
        settings,
        model_name=model_name,
        max_output_tokens=max_output_tokens,
    )
