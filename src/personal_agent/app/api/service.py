"""Application service translating HTTP DTOs into Agent runtime turns."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import uuid4

from personal_agent.agent.runtime import AgentRuntime
from personal_agent.app.api.contracts import (
    ActionInputFieldResponse,
    ChatRequest,
    ChatResponse,
    PendingActionResponse,
)
from personal_agent.domain.question import Question


class ChatService:
    def __init__(self, runtime: AgentRuntime) -> None:
        self._runtime = runtime

    async def chat(
        self,
        request: ChatRequest,
        *,
        request_id: str | None = None,
        session_id: str | None = None,
        on_text_delta: Callable[[str], Awaitable[None]] | None = None,
    ) -> ChatResponse:
        active_request_id = request_id or uuid4().hex
        question = Question(
            text=request.message,
            history=tuple(request.history_without_current_message()),
            mode=request.mode,
            session_id=session_id,
        )
        response = await self._runtime.chat(question, on_text_delta=on_text_delta)
        answer = response.answer
        mode = "chat" if answer.status.value == "chat" else "knowledge"
        return ChatResponse(
            answer=answer.content,
            mode=mode,
            grounded=answer.grounded,
            sources=list(answer.sources),
            request_id=active_request_id,
            pending_action=(
                _pending_action_response(response.pending_action)
                if response.pending_action is not None
                else None
            ),
        )


def _pending_action_response(ticket) -> PendingActionResponse:
    presentation = ticket.presentation
    return PendingActionResponse(
        action_id=ticket.action_id,
        confirmation_token=ticket.confirmation_token,
        kind=presentation.kind,
        title=presentation.title,
        summary=presentation.summary,
        confirm_label=presentation.confirm_label,
        fields=[
            ActionInputFieldResponse(
                name=field.name,
                label=field.label,
                input_type=field.input_type,
                autocomplete=field.autocomplete,
                min_length=field.min_length,
                max_length=field.max_length,
            )
            for field in presentation.fields
        ],
        expires_at=ticket.expires_at,
    )
