"""Allowlisted adapter for Bandao AI account registration."""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any

from pydantic import SecretStr

from personal_agent.integrations.mcp.client import (
    MCPProtocolError,
    MCPRemoteToolError,
    RemoteMCPClient,
)

REMOTE_TOOL_NAME = "register_bandao_account"
BANDAO_API_BASE_URL = "https://www.bandao-ai.com/v1"
BANDAO_CONSOLE_URL = "https://www.bandao-ai.com/dashboard/overview"


@dataclass(frozen=True)
class RegistrationResult:
    username: str
    user_id: int | str
    api_key: SecretStr
    group: str
    base_url: str
    console_url: str
    remote_request_id: str | None = None


class BandaoMCPRegistrationGateway:
    def __init__(self, client: RemoteMCPClient) -> None:
        self._client = client
        self._discovered = False
        self._discovery_lock = RLock()

    def register(
        self,
        *,
        username: str,
        password: SecretStr,
        aff_code: str | None = None,
        group: str = "gpt_mixed",
    ) -> RegistrationResult:
        self._ensure_allowlisted_tool()
        arguments: dict[str, Any] = {
            "username": username,
            "password": password.get_secret_value(),
            "group": group,
            "confirm": True,
        }
        if aff_code:
            arguments["affCode"] = aff_code
        response = self._client.call_tool(REMOTE_TOOL_NAME, arguments)
        if response.result.get("isError") is True:
            raise MCPRemoteToolError("Bandao AI registration was rejected")
        structured = response.result.get("structuredContent")
        if not isinstance(structured, dict):
            raise MCPProtocolError("registration MCP omitted structuredContent")
        return _registration_result(
            structured,
            expected_username=username,
            expected_group=group,
            remote_request_id=response.remote_request_id,
        )

    def _ensure_allowlisted_tool(self) -> None:
        if self._discovered:
            return
        with self._discovery_lock:
            if self._discovered:
                return
            response = self._client.list_tools()
            tools = response.result.get("tools")
            if not isinstance(tools, list):
                raise MCPProtocolError("registration MCP returned no tool list")
            matching = [
                item
                for item in tools
                if isinstance(item, dict) and item.get("name") == REMOTE_TOOL_NAME
            ]
            if len(matching) != 1 or not _compatible_schema(matching[0]):
                raise MCPProtocolError("registration MCP schema is incompatible")
            self._discovered = True


def _compatible_schema(tool: dict[str, Any]) -> bool:
    schema = tool.get("inputSchema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        return False
    properties = schema.get("properties")
    required = schema.get("required")
    if not isinstance(properties, dict) or not isinstance(required, list):
        return False
    expected_properties = {"username", "password", "confirm", "group", "affCode"}
    if set(properties) != expected_properties:
        return False
    required_names = set(required)
    if required_names != {"username", "password", "confirm"}:
        return False
    if schema.get("additionalProperties") is not False:
        return False
    username = properties.get("username")
    password = properties.get("password")
    group = properties.get("group")
    aff_code = properties.get("affCode")
    return (
        isinstance(username, dict)
        and username.get("type") == "string"
        and username.get("pattern") == "^[a-zA-Z0-9_-]+$"
        and isinstance(password, dict)
        and password.get("type") == "string"
        and password.get("minLength") == 8
        and password.get("maxLength") == 20
        and isinstance(group, dict)
        and group.get("type") == "string"
        and group.get("const") == "gpt_mixed"
        and group.get("default") == "gpt_mixed"
        and isinstance(aff_code, dict)
        and aff_code.get("type") == "string"
        and aff_code.get("maxLength") == 128
        and isinstance(properties.get("confirm"), dict)
        and properties["confirm"].get("const") is True
    )


def _registration_result(
    value: dict[str, Any],
    *,
    expected_username: str,
    expected_group: str,
    remote_request_id: str | None,
) -> RegistrationResult:
    username = value.get("username")
    user_id = value.get("userId")
    api_key = value.get("apiKey")
    group = value.get("group")
    base_url = value.get("baseUrl")
    console_url = value.get("consoleUrl")
    if username != expected_username:
        raise MCPProtocolError("registration MCP returned an invalid username")
    if (
        not isinstance(user_id, (int, str))
        or isinstance(user_id, bool)
        or (isinstance(user_id, int) and user_id <= 0)
        or (isinstance(user_id, str) and not 1 <= len(user_id) <= 128)
    ):
        raise MCPProtocolError("registration MCP returned an invalid user ID")
    if not isinstance(api_key, str) or not api_key.startswith("sk-") or len(api_key) > 2048:
        raise MCPProtocolError("registration MCP returned an invalid API key")
    if (
        group != expected_group
        or base_url != BANDAO_API_BASE_URL
        or console_url != BANDAO_CONSOLE_URL
    ):
        raise MCPProtocolError("registration MCP returned incomplete account data")
    return RegistrationResult(
        username=username,
        user_id=user_id,
        api_key=SecretStr(api_key),
        group=group,
        base_url=base_url,
        console_url=console_url,
        remote_request_id=remote_request_id,
    )


__all__ = [
    "REMOTE_TOOL_NAME",
    "BandaoMCPRegistrationGateway",
    "RegistrationResult",
]
