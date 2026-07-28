import json

import httpx
import pytest
from pydantic import SecretStr

from personal_agent.integrations.mcp import (
    BandaoMCPRegistrationGateway,
    MCPClientError,
    MCPOutcomeUnknown,
    MCPProtocolError,
    MCPRemoteToolError,
    RemoteMCPClient,
)


def mcp_client(handler) -> RemoteMCPClient:
    return RemoteMCPClient(
        endpoint="https://mcp.example.test/mcp",
        auth_token=SecretStr("test-token-that-is-never-logged"),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def tool_schema():
    return {
        "name": "register_bandao_account",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["username", "password", "confirm"],
            "properties": {
                "username": {
                    "type": "string",
                    "pattern": "^[a-zA-Z0-9_-]+$",
                },
                "password": {
                    "type": "string",
                    "minLength": 8,
                    "maxLength": 20,
                },
                "affCode": {"type": "string", "maxLength": 128},
                "group": {
                    "type": "string",
                    "const": "gpt_mixed",
                    "default": "gpt_mixed",
                },
                "confirm": {"const": True},
            },
        },
    }


def initialize_result(*, protocol_version="2025-06-18"):
    return {
        "protocolVersion": protocol_version,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "bandao-mcp", "version": "test"},
    }


def test_gateway_discovers_allowlisted_tool_and_uses_structured_result() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"].startswith("Bearer ")
        payload = json.loads(request.content)
        calls.append(payload)
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            assert "id" not in payload
            return httpx.Response(202)
        elif payload["method"] == "tools/list":
            result = {"tools": [tool_schema()]}
        else:
            arguments = payload["params"]["arguments"]
            assert arguments == {
                "username": "agent_demo",
                "password": "password123",
                "group": "gpt_mixed",
                "confirm": True,
            }
            result = {
                "content": [{"type": "text", "text": "must not be parsed"}],
                "structuredContent": {
                    "username": "agent_demo",
                    "userId": 42,
                    "apiKey": "sk-created-secret",
                    "group": "gpt_mixed",
                    "baseUrl": "https://www.bandao-ai.com/v1",
                    "consoleUrl": "https://www.bandao-ai.com/dashboard/overview",
                },
            }
        return httpx.Response(
            200,
            headers={"X-Request-Id": "remote-123"},
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))
    result = gateway.register(
        username="agent_demo",
        password=SecretStr("password123"),
    )

    assert [call["method"] for call in calls] == [
        "initialize",
        "notifications/initialized",
        "tools/list",
        "tools/call",
    ]
    assert result.api_key.get_secret_value() == "sk-created-secret"
    assert "sk-created-secret" not in repr(result)
    assert result.remote_request_id == "remote-123"


def test_mcp_response_id_must_match() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": "wrong", "result": {"tools": []}},
        )

    with pytest.raises(MCPProtocolError, match="ID"):
        mcp_client(handler).list_tools()


def test_gateway_fails_closed_for_incompatible_remote_schema() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            return httpx.Response(204)
        else:
            result = {"tools": [{"name": "some_other_tool"}]}
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "result": result,
            },
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))
    with pytest.raises(MCPProtocolError, match="schema"):
        gateway.register(username="demo", password=SecretStr("password123"))


def test_gateway_redacts_mcp_tool_error_text() -> None:
    secret = "sk-secret-that-must-never-escape"

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            return httpx.Response(202)
        elif payload["method"] == "tools/list":
            result = {"tools": [tool_schema()]}
        else:
            result = {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": f"upstream echoed password123 and {secret}",
                    }
                ],
            }
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))
    with pytest.raises(MCPRemoteToolError, match="registration was rejected") as exc_info:
        gateway.register(username="demo", password=SecretStr("password123"))
    assert secret not in str(exc_info.value)
    assert "password123" not in str(exc_info.value)


def test_json_rpc_error_message_is_not_exposed() -> None:
    secret = "sk-json-rpc-secret-must-not-escape"

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "error": {"code": -32000, "message": f"provider leaked {secret}"},
            },
        )

    with pytest.raises(MCPRemoteToolError, match="reported an error") as exc_info:
        mcp_client(handler).list_tools()
    assert secret not in str(exc_info.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("username", "another-user"),
        ("userId", 0),
        ("apiKey", "not-a-key"),
        ("group", "default"),
        ("baseUrl", "https://example.test/v1"),
        ("consoleUrl", "https://example.test/dashboard"),
    ],
)
def test_gateway_rejects_drifted_structured_registration_result(
    field: str,
    value: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            return httpx.Response(202)
        elif payload["method"] == "tools/list":
            result = {"tools": [tool_schema()]}
        else:
            structured = {
                "username": "agent_demo",
                "userId": 42,
                "apiKey": "sk-created-secret",
                "group": "gpt_mixed",
                "baseUrl": "https://www.bandao-ai.com/v1",
                "consoleUrl": "https://www.bandao-ai.com/dashboard/overview",
            }
            structured[field] = value
            result = {"structuredContent": structured}
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))

    with pytest.raises(MCPProtocolError, match="registration MCP"):
        gateway.register(
            username="agent_demo",
            password=SecretStr("password123"),
        )


def test_mcp_rejects_unsupported_protocol_before_tool_discovery() -> None:
    methods = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        methods.append(payload["method"])
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "result": initialize_result(protocol_version="2024-11-05"),
            },
        )

    with pytest.raises(MCPProtocolError, match="unsupported protocol"):
        mcp_client(handler).list_tools()
    assert methods == ["initialize"]


def test_mcp_rejects_schema_with_unexpected_properties() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        calls.append(payload["method"])
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            return httpx.Response(202)
        else:
            schema = tool_schema()
            schema["inputSchema"]["properties"]["untrusted"] = {"type": "string"}
            result = {"tools": [schema]}
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))
    with pytest.raises(MCPProtocolError, match="schema"):
        gateway.register(username="demo", password=SecretStr("password123"))
    assert calls == ["initialize", "notifications/initialized", "tools/list"]


@pytest.mark.parametrize(
    ("field", "attribute", "value"),
    [
        ("username", "pattern", "^.*$"),
        ("password", "minLength", 1),
        ("password", "maxLength", 200),
        ("group", "default", "default"),
        ("group", "const", "other"),
        ("affCode", "maxLength", 4096),
        ("confirm", "const", False),
    ],
)
def test_mcp_rejects_drifted_registration_constraints(
    field: str,
    attribute: str,
    value: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if payload["method"] == "initialize":
            result = initialize_result()
        elif payload["method"] == "notifications/initialized":
            return httpx.Response(202)
        else:
            schema = tool_schema()
            schema["inputSchema"]["properties"][field][attribute] = value
            result = {"tools": [schema]}
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": payload["id"], "result": result},
        )

    gateway = BandaoMCPRegistrationGateway(mcp_client(handler))

    with pytest.raises(MCPProtocolError, match="schema"):
        gateway.register(username="demo", password=SecretStr("password123"))


def test_non_side_effecting_mcp_timeout_is_not_reported_as_unknown() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(MCPClientError) as exc_info:
        mcp_client(handler).list_tools()
    assert not isinstance(exc_info.value, MCPOutcomeUnknown)
