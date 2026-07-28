"""Proposal-only model tool backed by the confirmed Bandao MCP action."""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, SecretStr, field_validator

from personal_agent.domain.action import (
    ActionExecutionPayload,
    ActionInputField,
    ActionPresentation,
)
from personal_agent.integrations.mcp import BandaoMCPRegistrationGateway
from personal_agent.tools.registry import policy_metadata


class StartBandaoRegistrationArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    aff_code: str | None = Field(default=None, max_length=128)
    group: Literal["gpt_mixed"] = "gpt_mixed"

    @field_validator("username", "aff_code")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class BandaoRegistrationConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        length = len(value.get_secret_value())
        if length < 8 or length > 20:
            raise ValueError("password must be 8 to 20 characters")
        return value


class BandaoRegistrationActionTool(BaseTool):
    name: str = "start_bandao_account_registration"
    description: str = (
        "Propose creating a Bandao AI account after the visitor supplies a username. "
        "Never ask for a password in chat: a separate confirmation card collects it "
        "without sending it to the model. This call only creates a pending action and "
        "does not register the account."
    )
    args_schema: type[BaseModel] = StartBandaoRegistrationArguments
    metadata: dict[str, Any] = policy_metadata(
        execution_mode="side_effecting",
        default_timeout_ms=60_000,
        resource_key="bandao_account_registration",
    )
    _gateway: BandaoMCPRegistrationGateway = PrivateAttr()

    def __init__(self, gateway: BandaoMCPRegistrationGateway) -> None:
        super().__init__()
        self._gateway = gateway

    def _run(
        self,
        username: str,
        aff_code: str | None = None,
        group: Literal["gpt_mixed"] = "gpt_mixed",
    ) -> Any:
        raise PermissionError("registration requires a separate user confirmation")

    def presentation(self, arguments: dict[str, Any]) -> ActionPresentation:
        parsed = StartBandaoRegistrationArguments.model_validate(arguments)
        return ActionPresentation(
            kind="bandao_account_registration",
            title="创建 Bandao AI 账号",
            summary=(
                f"用户名：{parsed.username} · 默认分组：{parsed.group}。"
                "确认后才会创建账号和默认 API Key。"
            ),
            confirm_label="确认并创建",
            fields=(
                ActionInputField(
                    name="password",
                    label="设置密码",
                    input_type="password",
                    autocomplete="new-password",
                    min_length=8,
                    max_length=20,
                ),
            ),
        )

    def execute_confirmed(
        self,
        arguments: dict[str, Any],
        confirmation: dict[str, Any],
    ) -> ActionExecutionPayload:
        parsed = StartBandaoRegistrationArguments.model_validate(arguments)
        confirmed = BandaoRegistrationConfirmation.model_validate(confirmation)
        result = self._gateway.register(
            username=parsed.username,
            password=confirmed.password,
            aff_code=parsed.aff_code,
            group=parsed.group,
        )
        return ActionExecutionPayload(
            message="Bandao AI 账号已创建，API Key 只在这次结果中显示。",
            public_result={
                "username": result.username,
                "userId": result.user_id,
                "group": result.group,
                "baseUrl": result.base_url,
                "consoleUrl": result.console_url,
            },
            secret_name="apiKey",
            secret_value=result.api_key.get_secret_value(),
        )


__all__ = [
    "BandaoRegistrationActionTool",
    "BandaoRegistrationConfirmation",
    "StartBandaoRegistrationArguments",
]
