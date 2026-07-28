"""Role-aware model factory."""

from __future__ import annotations

from personal_agent.infrastructure.llm.client import ChatModel, build_chat_model
from personal_agent.infrastructure.llm.settings import Settings


def build_answer_model(settings: Settings) -> ChatModel:
    return build_chat_model(settings, model_name=settings.model)
