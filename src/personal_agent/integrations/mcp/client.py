"""Minimal JSON-RPC client for one fixed Streamable HTTP MCP endpoint."""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from pydantic import SecretStr

SUPPORTED_PROTOCOL_VERSIONS = frozenset({"2025-06-18"})
MAX_RESPONSE_BYTES = 1_000_000
BANDAO_MCP_ENDPOINT = "https://bandao-ai.com/mcp"


class MCPClientError(RuntimeError):
    """A bounded remote MCP failure safe to expose without request data."""


class MCPProtocolError(MCPClientError):
    pass


class MCPRemoteToolError(MCPClientError):
    pass


class MCPOutcomeUnknown(MCPClientError):
    """The request may have reached a side-effecting remote tool."""


@dataclass(frozen=True)
class MCPResult:
    result: dict[str, Any]
    remote_request_id: str | None = None


class RemoteMCPClient:
    def __init__(
        self,
        *,
        endpoint: str,
        auth_token: SecretStr,
        timeout_seconds: float = 45.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
            raise ValueError("remote MCP endpoint must be a fixed HTTPS URL")
        self._endpoint = endpoint
        self._auth_token = auth_token
        self._client = http_client or httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        )
        self._initialized = False
        self._initialization_lock = RLock()

    def list_tools(self) -> MCPResult:
        self._ensure_initialized()
        return self._request("tools/list", {}, side_effecting=False)

    def call_tool(self, name: str, arguments: dict[str, Any]) -> MCPResult:
        self._ensure_initialized()
        return self._request(
            "tools/call",
            {"name": name, "arguments": arguments},
            side_effecting=True,
        )

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._initialization_lock:
            if self._initialized:
                return
            result = self._request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "bandao-personal-agent",
                        "version": "0.2.0",
                    },
                },
                side_effecting=False,
            ).result
            protocol_version = result.get("protocolVersion")
            capabilities = result.get("capabilities")
            if protocol_version not in SUPPORTED_PROTOCOL_VERSIONS:
                raise MCPProtocolError("remote MCP negotiated an unsupported protocol")
            if not isinstance(capabilities, dict) or not isinstance(
                capabilities.get("tools"), dict
            ):
                raise MCPProtocolError("remote MCP did not advertise tools capability")
            self._notify_initialized()
            self._initialized = True

    def _notify_initialized(self) -> None:
        try:
            response = self._client.post(
                self._endpoint,
                headers=self._headers(),
                json={
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                    "params": {},
                },
            )
        except httpx.HTTPError as exc:
            raise MCPClientError("remote MCP initialization notification failed") from exc
        if response.is_redirect:
            raise MCPProtocolError("remote MCP redirects are not allowed")
        if not 200 <= response.status_code < 300:
            raise MCPClientError(f"remote MCP returned HTTP {response.status_code}")

    def _request(
        self,
        method: str,
        params: dict[str, Any],
        *,
        side_effecting: bool,
    ) -> MCPResult:
        request_id = uuid4().hex
        try:
            response = self._client.post(
                self._endpoint,
                headers=self._headers(),
                json={
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": method,
                    "params": params,
                },
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            if not side_effecting:
                raise MCPClientError("remote MCP request failed") from exc
            raise MCPOutcomeUnknown("remote MCP outcome is unknown") from exc
        except httpx.HTTPError as exc:
            raise MCPClientError("remote MCP request failed") from exc

        if response.is_redirect:
            raise MCPProtocolError("remote MCP redirects are not allowed")
        if response.status_code != 200:
            raise MCPClientError(f"remote MCP returned HTTP {response.status_code}")
        content_length = response.headers.get("Content-Length")
        if content_length is not None:
            try:
                if int(content_length) > MAX_RESPONSE_BYTES:
                    raise MCPProtocolError("remote MCP response exceeded size limit")
            except ValueError as exc:
                raise MCPProtocolError("remote MCP returned invalid Content-Length") from exc
        if len(response.content) > MAX_RESPONSE_BYTES:
            raise MCPProtocolError("remote MCP response exceeded size limit")
        try:
            payload = response.json()
        except ValueError as exc:
            raise MCPProtocolError("remote MCP returned invalid JSON") from exc
        if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
            raise MCPProtocolError("remote MCP returned an invalid JSON-RPC envelope")
        if payload.get("id") != request_id:
            raise MCPProtocolError("remote MCP response ID did not match")
        error = payload.get("error")
        if isinstance(error, dict):
            raise MCPRemoteToolError("remote MCP reported an error")
        result = payload.get("result")
        if not isinstance(result, dict):
            raise MCPProtocolError("remote MCP result was missing")
        return MCPResult(
            result=result,
            remote_request_id=response.headers.get("X-Request-Id"),
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._auth_token.get_secret_value()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "MCP-Protocol-Version": "2025-06-18",
        }


__all__ = [
    "MCPClientError",
    "MCPOutcomeUnknown",
    "MCPProtocolError",
    "MCPRemoteToolError",
    "MCPResult",
    "RemoteMCPClient",
]
