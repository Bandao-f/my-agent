"""Stable domain contracts shared by API adapters and Agent capabilities."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

ChatMode = Literal["auto", "knowledge", "chat"]
HISTORY_MESSAGE_MAX_CHARS = 10_000


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=HISTORY_MESSAGE_MAX_CHARS)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("history content must not be blank")
        return stripped


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=40)
    mode: ChatMode = "auto"

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must not be blank")
        return stripped

    @model_validator(mode="after")
    def enforce_history_budget(self) -> ChatRequest:
        history_characters = sum(len(item.content) for item in self.history)
        if history_characters > 16000:
            raise ValueError("history must not exceed 16000 characters")
        return self

    def history_without_current_message(self) -> list[HistoryMessage]:
        history = list(self.history)
        if history and history[-1].role == "user" and history[-1].content.strip() == self.message:
            history.pop()
        return history


class SourceReference(BaseModel):
    id: str
    title: str
    section: str
    source: str


class ActionInputFieldResponse(BaseModel):
    name: str
    label: str
    input_type: Literal["password"]
    autocomplete: str | None = None
    min_length: int | None = None
    max_length: int | None = None


class PendingActionResponse(BaseModel):
    action_id: str
    confirmation_token: str
    kind: str
    title: str
    summary: str
    confirm_label: str
    fields: list[ActionInputFieldResponse] = Field(default_factory=list)
    expires_at: datetime


class ChatResponse(BaseModel):
    answer: str
    mode: Literal["knowledge", "chat"]
    grounded: bool
    sources: list[SourceReference] = Field(default_factory=list)
    request_id: str
    pending_action: PendingActionResponse | None = None


class ConfirmActionRequest(BaseModel):
    confirmation_token: str = Field(min_length=32, max_length=256)
    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        length = len(value.get_secret_value())
        if length < 8 or length > 20:
            raise ValueError("password must be 8 to 20 characters")
        return value


class CancelActionRequest(BaseModel):
    confirmation_token: str = Field(min_length=32, max_length=256)


class OneTimeSecretResponse(BaseModel):
    name: str
    value: str


class ActionExecutionResponse(BaseModel):
    action_id: str
    status: Literal["succeeded"]
    message: str
    result: dict[str, Any] = Field(default_factory=dict)
    one_time_secret: OneTimeSecretResponse | None = None


class ActionCancellationResponse(BaseModel):
    action_id: str
    status: Literal["cancelled"]


class HealthResponse(BaseModel):
    status: Literal["configured", "needs_configuration"]
    model_configured: bool
    model: str
    intent_model: str | None
    knowledge_documents: int
    knowledge_chunks: int
