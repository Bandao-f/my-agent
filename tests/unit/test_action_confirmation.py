import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr

from personal_agent.agent.actions import ActionCoordinator
from personal_agent.domain.action import PendingActionStatus
from personal_agent.domain.tool import ToolCall, ToolCallStatus
from personal_agent.infrastructure.persistence import (
    PendingActionConsumed,
    PendingActionExpired,
    PendingActionForbidden,
    PendingActionStore,
)
from personal_agent.integrations.mcp import RegistrationResult
from personal_agent.tools import ToolExecutor, ToolRegistry
from personal_agent.tools.platform_registration import BandaoRegistrationActionTool


class FakeRegistrationGateway:
    def __init__(self) -> None:
        self.calls = []

    def register(self, **arguments):
        self.calls.append(arguments)
        return RegistrationResult(
            username=arguments["username"],
            user_id=7,
            api_key=SecretStr("sk-one-time-secret"),
            group=arguments["group"],
            base_url="https://www.bandao-ai.com/v1",
            console_url="https://www.bandao-ai.com/dashboard/overview",
        )


def action_fixture(*, store=None):
    gateway = FakeRegistrationGateway()
    tool = BandaoRegistrationActionTool(gateway)
    coordinator = ActionCoordinator(
        {tool.name: tool},
        store=store,
        ttl_seconds=300,
    )
    ticket = coordinator.propose(
        session_id="session-a" * 4,
        call=ToolCall(tool.name, {"username": "agent_demo"}),
    )
    return gateway, tool, coordinator, ticket


@pytest.mark.asyncio
async def test_confirmation_executes_once_and_returns_secret_outside_store() -> None:
    gateway, _, coordinator, ticket = action_fixture()

    result = await coordinator.confirm(
        action_id=ticket.action_id,
        session_id="session-a" * 4,
        confirmation_token=ticket.confirmation_token,
        confirmation={"password": SecretStr("password123")},
    )

    assert result.status == PendingActionStatus.SUCCEEDED
    assert result.payload.secret_value == "sk-one-time-secret"
    assert len(gateway.calls) == 1
    with pytest.raises(PendingActionConsumed):
        await coordinator.confirm(
            action_id=ticket.action_id,
            session_id="session-a" * 4,
            confirmation_token=ticket.confirmation_token,
            confirmation={"password": SecretStr("password123")},
        )
    assert len(gateway.calls) == 1


@pytest.mark.asyncio
async def test_cross_session_confirmation_is_rejected_before_gateway() -> None:
    gateway, _, coordinator, ticket = action_fixture()

    with pytest.raises(PendingActionForbidden):
        await coordinator.confirm(
            action_id=ticket.action_id,
            session_id="session-b" * 4,
            confirmation_token=ticket.confirmation_token,
            confirmation={"password": SecretStr("password123")},
        )

    assert gateway.calls == []


def test_cancel_consumes_action() -> None:
    gateway, _, coordinator, ticket = action_fixture()

    coordinator.cancel(
        action_id=ticket.action_id,
        session_id="session-a" * 4,
        confirmation_token=ticket.confirmation_token,
    )

    with pytest.raises(PendingActionConsumed):
        coordinator.cancel(
            action_id=ticket.action_id,
            session_id="session-a" * 4,
            confirmation_token=ticket.confirmation_token,
        )
    assert gateway.calls == []


def test_expired_action_cannot_be_claimed() -> None:
    current = [datetime(2026, 7, 27, tzinfo=UTC)]
    store = PendingActionStore(now=lambda: current[0])
    gateway, _, _coordinator, ticket = action_fixture(store=store)
    current[0] += timedelta(seconds=301)

    with pytest.raises(PendingActionExpired):
        store.claim(
            action_id=ticket.action_id,
            session_id="session-a" * 4,
            confirmation_token=ticket.confirmation_token,
        )
    assert gateway.calls == []


@pytest.mark.asyncio
async def test_concurrent_double_confirmation_calls_gateway_once() -> None:
    gateway, _, coordinator, ticket = action_fixture()

    async def confirm():
        return await coordinator.confirm(
            action_id=ticket.action_id,
            session_id="session-a" * 4,
            confirmation_token=ticket.confirmation_token,
            confirmation={"password": SecretStr("password123")},
        )

    results = await asyncio.gather(confirm(), confirm(), return_exceptions=True)

    assert sum(not isinstance(item, Exception) for item in results) == 1
    assert sum(isinstance(item, PendingActionConsumed) for item in results) == 1
    assert len(gateway.calls) == 1


def test_ordinary_executor_never_runs_side_effecting_tool() -> None:
    gateway = FakeRegistrationGateway()
    tool = BandaoRegistrationActionTool(gateway)
    registry = ToolRegistry()
    registry.register(tool)

    result = ToolExecutor(registry).execute(
        ToolCall(tool.name, {"username": "agent_demo"}),
        allowed_names={tool.name},
    )

    assert result.status == ToolCallStatus.SKIPPED
    assert "confirmation" in result.error
    assert gateway.calls == []
