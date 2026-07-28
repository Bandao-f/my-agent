"""Unified model -> tool -> observation loop for the personal Agent."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from personal_agent.agent.actions import ActionCoordinator
from personal_agent.agent.graph.invocation import GraphInvocation
from personal_agent.agent.graph.state import AgentTurnResult
from personal_agent.agent.graph.tool_protocol import (
    KNOWLEDGE_TOOL_NAMES,
    assistant_tool_message,
    bounded_output,
    call_fingerprint,
    invalid_tool_message,
    lineage_rejection,
    record_returned_ids,
    record_sources,
    rejected_tool_message,
    tool_result_message,
    validated_tool_call,
)
from personal_agent.agent.prompts import (
    force_final_system_prompt,
    role_preserving_history_messages,
    tool_agent_system_prompt,
)
from personal_agent.domain.answer import Answer, AnswerStatus
from personal_agent.domain.contracts import SourceReference
from personal_agent.domain.identity import DEFAULT_AGENT_IDENTITY, AgentIdentity
from personal_agent.domain.question import Question
from personal_agent.domain.tool import ToolCall, ToolCallStatus
from personal_agent.domain.trace import TraceEvent
from personal_agent.infrastructure.llm import (
    ChatModel,
    ModelResponseError,
    ModelToolCall,
    ModelTurn,
    PromptMessage,
)
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools import ToolExecutor, ToolRegistry


@dataclass(frozen=True)
class _DisclosureSnapshot:
    """IDs visible before the model emitted one batch of sibling tool calls."""

    document_ids: set[str]
    section_ids: set[str]
    evidence_ids: set[str]


@dataclass
class _TurnState:
    """Mutable state owned by one invocation of the Agent loop."""

    messages: list[PromptMessage]
    trace: list[TraceEvent]
    disclosed_document_ids: set[str]
    disclosed_section_ids: set[str] = field(default_factory=set)
    disclosed_evidence_ids: set[str] = field(default_factory=set)
    executed_fingerprints: set[str] = field(default_factory=set)
    seen_call_ids: set[str] = field(default_factory=set)
    sources: dict[str, SourceReference] = field(default_factory=dict)
    tool_calls_used: int = 0
    observation_chars: int = 0
    knowledge_used: bool = False

    def disclosure_snapshot(self) -> _DisclosureSnapshot:
        # Calls returned together are siblings: later calls in the same batch
        # cannot consume IDs disclosed by earlier siblings.
        return _DisclosureSnapshot(
            document_ids=set(self.disclosed_document_ids),
            section_ids=set(self.disclosed_section_ids),
            evidence_ids=set(self.disclosed_evidence_ids),
        )


class ToolUsingAgentGraph:
    """Let one model own the turn while the server enforces tool boundaries."""

    def __init__(
        self,
        *,
        model: ChatModel,
        knowledge_base: MarkdownKnowledgeBase,
        tool_registry: ToolRegistry,
        tool_executor: ToolExecutor,
        max_history_messages: int = 16,
        max_rounds: int = 3,
        max_tool_calls: int = 4,
        max_observation_chars: int = 12000,
        allowed_tool_names: set[str] | None = None,
        action_coordinator: ActionCoordinator | None = None,
        identity: AgentIdentity = DEFAULT_AGENT_IDENTITY,
    ) -> None:
        self._model = model
        self._knowledge_base = knowledge_base
        self._tool_registry = tool_registry
        self._tool_executor = tool_executor
        self._max_history_messages = max(0, max_history_messages)
        self._max_rounds = max(1, max_rounds)
        self._max_tool_calls = max(1, max_tool_calls)
        self._max_observation_chars = max(200, max_observation_chars)
        self._action_coordinator = action_coordinator
        self._identity = identity

        registered_read_only = tool_registry.names_for_mode("read_only")
        registered_proposals = (
            action_coordinator.proposal_tool_names if action_coordinator is not None else set()
        ) & tool_registry.names_for_mode("side_effecting")
        registered_allowed = registered_read_only | registered_proposals
        requested = registered_allowed if allowed_tool_names is None else allowed_tool_names
        self._allowed_tool_names = frozenset(requested & registered_allowed)
        self._read_only_tool_names = frozenset(registered_read_only)
        self._proposal_tool_names = frozenset(registered_proposals)

    async def invoke(self, invocation: GraphInvocation) -> AgentTurnResult:
        question = invocation.question

        refresh = getattr(self._knowledge_base, "refresh_if_changed", None)
        if refresh is not None:
            refresh()

        # 每个请求只创建一份状态，后续模型消息、工具观察和预算都在这里累计。
        state = self._start_turn(question)
        tools = self._tool_registry.list_tools(allowed_names=set(self._allowed_tool_names))

        # 主循环只负责流程编排：模型决策 -> 工具执行 -> 模型继续决策。
        for round_number in range(1, self._max_rounds + 1):
            turn = await self._complete_model_round(
                state,
                tools,
                round_number,
                on_text_delta=invocation.on_text_delta,
            )

            # 模型没有请求工具，说明本轮已经得到最终回答。
            if not turn.tool_calls and not turn.invalid_tool_calls:
                return self._final_result(turn, state)

            # 工具结果会作为 observation 放回同一段对话，供模型下一轮使用。
            pending_result = await self._handle_tool_batch(
                question,
                turn,
                round_number,
                state,
            )
            if pending_result is not None:
                return pending_result

            # 达到轮次或工具预算后，关闭工具并要求模型基于已有信息收尾。
            if self._budget_exhausted(round_number, state):
                return await self._force_final_result(
                    state,
                    on_text_delta=invocation.on_text_delta,
                )

        raise AssertionError("bounded Agent loop did not terminate")

    def _start_turn(self, question: Question) -> _TurnState:
        # 这里只披露知识目录，不提前召回正文；是否搜索由模型根据问题决定。
        catalog = [topic.to_dict() for topic in self._knowledge_base.topics()]
        messages = [
            PromptMessage(
                role="system",
                content=tool_agent_system_prompt(
                    catalog,
                    requested_mode=question.mode,
                    identity=self._identity,
                ),
            ),
            *role_preserving_history_messages(
                question.history,
                self._max_history_messages,
            ),
            PromptMessage(role="user", content=question.normalized_text),
        ]
        trace = [
            TraceEvent(
                "agent_turn_started",
                {
                    "tool_names": sorted(self._allowed_tool_names),
                    "history_messages": min(len(question.history), self._max_history_messages),
                    "catalog_documents": len(catalog),
                },
            )
        ]
        catalog_document_ids = {
            item["document_id"] for item in catalog if isinstance(item.get("document_id"), str)
        }
        return _TurnState(messages, trace, catalog_document_ids)

    async def _complete_model_round(
        self,
        state: _TurnState,
        tools: Sequence[Any],
        round_number: int,
        *,
        on_text_delta=None,
    ) -> ModelTurn:
        started = perf_counter()
        stream_method = getattr(self._model, "complete_with_tools_stream", None)
        if on_text_delta is not None and stream_method is not None:
            turn = await stream_method(state.messages, tools, on_text_delta)
        else:
            turn = await self._model.complete_with_tools(state.messages, tools)
            if on_text_delta is not None and turn.content:
                await on_text_delta(turn.content)
        state.trace.append(
            TraceEvent(
                "agent_model_completed",
                {
                    "round": round_number,
                    "tool_calls": [call.name for call in turn.tool_calls],
                    "invalid_tool_calls": [call.name for call in turn.invalid_tool_calls],
                    "has_answer": bool(turn.content.strip()),
                    "latency_ms": round((perf_counter() - started) * 1000, 3),
                    "finish_reason": turn.finish_reason,
                    "usage": turn.usage.to_dict() if turn.usage else {},
                },
            )
        )
        return turn

    async def _handle_tool_batch(
        self,
        question: Question,
        turn: ModelTurn,
        round_number: int,
        state: _TurnState,
    ) -> AgentTurnResult | None:
        # 必须保留模型原始的 assistant tool-call 消息，工具 observation 才能
        # 通过 call_id 与请求正确配对。
        state.messages.append(assistant_tool_message(turn))
        visible_ids = state.disclosure_snapshot()

        for requested_call in turn.tool_calls:
            pending_result = await self._handle_requested_call(
                question,
                requested_call,
                visible_ids,
                round_number,
                state,
            )
            if pending_result is not None:
                return pending_result

        for invalid_call in turn.invalid_tool_calls:
            state.seen_call_ids.add(invalid_call.call_id)
            state.messages.append(
                invalid_tool_message(invalid_call, reason="invalid_json_arguments")
            )
            self._record_rejection(
                state,
                tool_name=invalid_call.name,
                call_id=invalid_call.call_id,
                reason="invalid_json_arguments",
                round_number=round_number,
            )
        return None

    async def _handle_requested_call(
        self,
        question: Question,
        requested_call: ModelToolCall,
        visible_ids: _DisclosureSnapshot,
        round_number: int,
        state: _TurnState,
    ) -> AgentTurnResult | None:
        # 工具调用进入执行器前统一完成白名单、参数、预算、去重和 ID 血缘校验。
        call, rejection = self._prepare_tool_call(
            requested_call,
            tool_calls_used=state.tool_calls_used,
            seen_call_ids=state.seen_call_ids,
            executed_fingerprints=state.executed_fingerprints,
            disclosed_document_ids=visible_ids.document_ids,
            disclosed_section_ids=visible_ids.section_ids,
            disclosed_evidence_ids=visible_ids.evidence_ids,
            remaining_observation_chars=(self._max_observation_chars - state.observation_chars),
        )
        state.seen_call_ids.add(requested_call.call_id)
        if rejection is not None:
            state.messages.append(rejected_tool_message(requested_call, rejection))
            self._record_rejection(
                state,
                tool_name=requested_call.name,
                call_id=requested_call.call_id,
                reason=rejection,
                round_number=round_number,
            )
            return None

        assert call is not None
        state.executed_fingerprints.add(call_fingerprint(call))
        state.tool_calls_used += 1

        if call.tool_name in self._proposal_tool_names:
            return self._handle_action_proposal(
                question,
                requested_call,
                call,
                round_number,
                state,
            )

        await self._execute_read_only_tool(requested_call, call, round_number, state)
        return None

    def _handle_action_proposal(
        self,
        question: Question,
        requested_call: ModelToolCall,
        call: ToolCall,
        round_number: int,
        state: _TurnState,
    ) -> AgentTurnResult | None:
        # Side effects stop at a proposal. The actual tool runs only through
        # the API confirmation endpoint, where secrets never enter the model.
        if not question.session_id or self._action_coordinator is None:
            reason = "confirmation_session_required"
            state.messages.append(rejected_tool_message(requested_call, reason))
            self._record_rejection(
                state,
                tool_name=requested_call.name,
                call_id=requested_call.call_id,
                reason=reason,
                round_number=round_number,
            )
            return None

        pending_action = self._action_coordinator.propose(
            session_id=question.session_id,
            call=call,
        )
        state.trace.append(
            TraceEvent(
                "action_confirmation_requested",
                {
                    "tool": call.tool_name,
                    "action_id": pending_action.action_id,
                    "round": round_number,
                },
            )
        )
        return self._pending_action_result(
            pending_action,
            trace=state.trace,
            tool_calls_used=state.tool_calls_used,
        )

    async def _execute_read_only_tool(
        self,
        requested_call: ModelToolCall,
        call: ToolCall,
        round_number: int,
        state: _TurnState,
    ) -> None:
        if call.tool_name in KNOWLEDGE_TOOL_NAMES:
            state.knowledge_used = True

        result = await self._tool_executor.execute_async(
            call,
            allowed_names=set(self._read_only_tool_names),
        )

        # 工具原始输出不能无限进入上下文，先按本轮剩余字符预算裁剪。
        bounded_output, added_chars = self._bounded_tool_result(result, state)
        state.observation_chars += added_chars

        if result.status == ToolCallStatus.SUCCESS:
            # 记录本轮真实披露给模型的 ID。后续 open 只能使用这些 ID，
            # 防止模型构造一个未曾见过的文档或章节标识直接读取。
            record_returned_ids(
                call.tool_name,
                bounded_output,
                evidence_ids=state.disclosed_evidence_ids,
                section_ids=state.disclosed_section_ids,
                document_ids=state.disclosed_document_ids,
            )
            record_sources(bounded_output, state.sources)

        state.messages.append(
            tool_result_message(
                requested_call,
                status=result.status.value,
                output=bounded_output,
                error=result.error,
            )
        )
        state.trace.append(
            TraceEvent(
                "tool_call_completed",
                {
                    "tool": call.tool_name,
                    "call_id": call.call_id,
                    "status": result.status.value,
                    "latency_ms": result.latency_ms,
                    "round": round_number,
                    "output_chars": added_chars,
                    "total_output_chars": state.observation_chars,
                },
            )
        )

    def _bounded_tool_result(
        self,
        result,
        state: _TurnState,
    ) -> tuple[object, int]:
        if result.status != ToolCallStatus.SUCCESS:
            return None, 0
        return bounded_output(
            result.output,
            max_chars=max(
                0,
                self._max_observation_chars - state.observation_chars,
            ),
        )

    @staticmethod
    def _record_rejection(
        state: _TurnState,
        *,
        tool_name: str,
        call_id: str,
        reason: str,
        round_number: int,
    ) -> None:
        state.trace.append(
            TraceEvent(
                "tool_call_rejected",
                {
                    "tool": tool_name,
                    "call_id": call_id,
                    "reason": reason,
                    "round": round_number,
                },
            )
        )

    def _budget_exhausted(self, round_number: int, state: _TurnState) -> bool:
        return round_number >= self._max_rounds or state.tool_calls_used >= self._max_tool_calls

    async def _force_final_result(
        self,
        state: _TurnState,
        *,
        on_text_delta=None,
    ) -> AgentTurnResult:
        reason = (
            "tool_budget_exhausted"
            if state.tool_calls_used >= self._max_tool_calls
            else "round_budget_exhausted"
        )
        state.trace.append(TraceEvent("final_response_forced", {"reason": reason}))

        started = perf_counter()
        forced_turn = await self._force_final(state.messages, on_text_delta=on_text_delta)
        state.trace.append(
            TraceEvent(
                "agent_model_completed",
                {
                    "round": "forced_final",
                    "tool_calls": [],
                    "invalid_tool_calls": [],
                    "has_answer": True,
                    "latency_ms": round((perf_counter() - started) * 1000, 3),
                },
            )
        )
        return self._final_result(forced_turn, state)

    @staticmethod
    def _pending_action_result(
        pending_action,
        *,
        trace: list[TraceEvent],
        tool_calls_used: int,
    ) -> AgentTurnResult:
        answer = (
            "这个动作会真正创建账号和 API Key。"
            "请在下面的确认区核对用户名，密码在那里单独输入，不会发给模型。"
        )
        return AgentTurnResult(
            answer=Answer(
                content=answer,
                status=AnswerStatus.CHAT,
                grounded=False,
                metadata={
                    "mode": "chat",
                    "grounded": False,
                    "tool_calls_used": tool_calls_used,
                    "confirmation_required": True,
                },
            ),
            route="chat",
            trace=trace,
            pending_action=pending_action,
        )

    async def _force_final(
        self,
        messages: Sequence[PromptMessage],
        *,
        on_text_delta=None,
    ) -> ModelTurn:
        first, *rest = messages
        forced_messages = [
            PromptMessage(
                role="system",
                content=f"{first.content}\n\n{force_final_system_prompt()}",
            ),
            *rest,
        ]
        stream_method = getattr(self._model, "complete_with_tools_stream", None)
        if on_text_delta is not None and stream_method is not None:
            turn = await stream_method(forced_messages, (), on_text_delta)
        else:
            turn = await self._model.complete_with_tools(forced_messages, ())
            if on_text_delta is not None and turn.content:
                await on_text_delta(turn.content)
        if not turn.content.strip():
            raise ModelResponseError()
        return ModelTurn(content=turn.content)

    def _prepare_tool_call(
        self,
        requested_call: ModelToolCall,
        *,
        tool_calls_used: int,
        seen_call_ids: set[str],
        executed_fingerprints: set[str],
        disclosed_document_ids: set[str],
        disclosed_section_ids: set[str],
        disclosed_evidence_ids: set[str],
        remaining_observation_chars: int,
    ) -> tuple[ToolCall | None, str | None]:
        # 校验顺序有意保持稳定，trace 和返回给模型的拒绝原因依赖第一个失败项。
        if requested_call.call_id in seen_call_ids:
            return None, "duplicate_call_id"
        if requested_call.name not in self._allowed_tool_names:
            return None, "tool_not_allowed"
        if tool_calls_used >= self._max_tool_calls:
            return None, "tool_budget_exhausted"
        tool = self._tool_registry.require(requested_call.name)
        try:
            arguments = (
                tool.get_input_schema()
                .model_validate(requested_call.arguments)
                .model_dump(exclude_none=True)
            )
        except ValidationError:
            return None, "invalid_arguments"
        call = validated_tool_call(
            requested_call,
            arguments=arguments,
            remaining_observation_chars=remaining_observation_chars,
        )
        if call_fingerprint(call) in executed_fingerprints:
            return None, "duplicate_tool_call"
        minimum_output_chars = 200 if call.tool_name == "open_public_knowledge" else 2
        if remaining_observation_chars < minimum_output_chars:
            return None, "output_budget_exhausted"
        lineage_error = lineage_rejection(
            call,
            document_ids=disclosed_document_ids,
            section_ids=disclosed_section_ids,
            evidence_ids=disclosed_evidence_ids,
        )
        if lineage_error:
            return None, lineage_error
        return call, None

    @staticmethod
    def _final_result(turn: ModelTurn, state: _TurnState) -> AgentTurnResult:
        content = turn.content.strip()
        if not content:
            raise ModelResponseError()
        status = AnswerStatus.KNOWLEDGE if state.knowledge_used else AnswerStatus.CHAT
        state.trace.append(
            TraceEvent(
                "answer_completed",
                {
                    "mode": status.value,
                    "tool_calls_used": state.tool_calls_used,
                    "source_count": len(state.sources),
                    "verification": "deferred",
                },
            )
        )
        return AgentTurnResult(
            answer=Answer(
                content=content,
                status=status,
                grounded=False,
                sources=list(state.sources.values()),
                metadata={
                    "mode": status.value,
                    "grounded": False,
                    "tool_calls_used": state.tool_calls_used,
                },
            ),
            route=status.value,
            trace=state.trace,
        )


__all__ = ["ToolUsingAgentGraph"]
