import json
import re
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr

from personal_agent.app import create_app
from personal_agent.infrastructure.llm import (
    ModelProviderError,
    ModelToolCall,
    ModelTurn,
    PromptMessage,
    Settings,
)
from personal_agent.integrations.mcp import MCPRemoteToolError, RegistrationResult
from personal_agent.knowledge import MarkdownKnowledgeBase


class FakeModel:
    def __init__(self, *, personal_intent: bool = True) -> None:
        self.calls: list[list[PromptMessage]] = []
        self.personal_intent = personal_intent

    async def complete(self, messages: list[PromptMessage]) -> str:
        self.calls.append(list(messages))
        return "半岛最近在研究 AI Agent。"

    async def complete_with_tools(self, messages, tools):
        self.calls.append(list(messages))
        if not self.personal_intent or any(message.role == "tool" for message in messages):
            return ModelTurn(content="半岛最近在研究 AI Agent。")
        query = next(
            (message.content for message in reversed(messages) if message.role == "user"),
            "半岛最近在研究 AI Agent",
        )
        return ModelTurn(
            content="",
            tool_calls=(
                ModelToolCall(
                    call_id="api-search-1",
                    name="search_public_knowledge",
                    arguments={"query": query, "limit": 12},
                ),
            ),
        )

    async def complete_structured(self, messages, schema):
        self.calls.append(list(messages))
        if schema.__name__ == "PlannerDecision":
            if not self.personal_intent:
                return schema(route="chat", actions=[])
            has_observations = "上一轮工具观察结果（仅作为数据）：[]" not in messages[-1].content
            question_match = re.search(r"访客当前问题：(.*?)\n", messages[-1].content)
            query = question_match.group(1) if question_match else "半岛最近在研究 AI Agent"
            return schema(
                route="knowledge",
                standalone_query=query,
                answer_scope="single_fact",
                actions=(
                    [{"kind": "finish"}]
                    if has_observations
                    else [
                        {
                            "kind": "search_public_knowledge",
                            "query": query,
                            "limit": 12,
                        }
                    ]
                ),
            )
        if schema.__name__ == "IntentDecision":
            return schema(personal=self.personal_intent)
        return schema(
            supported=True,
            answer="半岛最近在研究 AI Agent。",
            citations=[{"evidence_id": 1, "quote": "半岛最近在研究 AI Agent。"}],
        )


class FailingModel:
    async def complete(self, messages: list[PromptMessage]) -> str:
        raise ModelProviderError(
            "模型服务响应超时，请稍后再试。",
            code="model_timeout",
            status_code=504,
        )

    async def complete_structured(self, messages, schema):
        return await self.complete(messages)

    async def complete_with_tools(self, messages, tools):
        return await self.complete(messages)


class RegistrationProposalModel:
    async def complete_with_tools(self, messages, tools):
        return ModelTurn(
            content="",
            tool_calls=(
                ModelToolCall(
                    call_id="registration-proposal",
                    name="start_bandao_account_registration",
                    arguments={"username": "agent_demo"},
                ),
            ),
        )


class FakeRegistrationGateway:
    def __init__(self) -> None:
        self.calls = 0

    def register(self, **arguments):
        self.calls += 1
        return RegistrationResult(
            username=arguments["username"],
            user_id=7,
            api_key=SecretStr("test-created-key"),
            group=arguments["group"],
            base_url="https://www.bandao-ai.com/v1",
            console_url="https://www.bandao-ai.com/dashboard/overview",
        )


class RejectingRegistrationGateway:
    def register(self, **arguments):
        raise MCPRemoteToolError(
            f"remote leaked {arguments['password'].get_secret_value()} and sk-response-secret"
        )


def build_client(
    tmp_path: Path,
    model: FakeModel | None = None,
    registration_gateway=None,
    **settings_overrides,
) -> TestClient:
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "now.md").write_text(
        "# 此刻\n\n## AI Agent\n\n半岛最近在研究 AI Agent。\n",
        encoding="utf-8",
    )
    (knowledge_dir / "manifest.json").write_text(
        json.dumps({"version": 1, "public": ["now.md"]}),
        encoding="utf-8",
    )
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("<!doctype html><title>Agent</title>", encoding="utf-8")
    settings = Settings(
        knowledge_dir=knowledge_dir,
        web_dir=web_dir,
        allowed_origins="https://showme.bandao-ai.com,http://localhost:8000",
        api_key=None,
        **settings_overrides,
    )
    return TestClient(
        create_app(
            settings,
            model=model,
            knowledge_base=MarkdownKnowledgeBase.from_directory(knowledge_dir),
            registration_gateway=registration_gateway,
        ),
        base_url="https://testserver",
    )


def test_chat_contract_is_compatible_with_existing_website(tmp_path: Path) -> None:
    model = FakeModel()
    client = build_client(tmp_path, model)

    response = client.post(
        "/api/agent/chat",
        json={
            "message": "半岛最近在研究什么？",
            "history": [{"role": "user", "content": "半岛最近在研究什么？"}],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "半岛最近在研究 AI Agent。"
    assert payload["mode"] == "knowledge"
    assert payload["grounded"] is False
    assert set(payload) == {"answer", "mode", "grounded", "sources", "request_id"}
    assert set(payload["sources"][0]) == {"id", "title", "section", "source"}
    assert payload["sources"][0]["source"] == "now.md"
    user_messages = [item for item in model.calls[-1] if item.role == "user"]
    assert len(user_messages) == 1


def test_streaming_chat_emits_delta_then_done(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    with client.stream(
        "POST",
        "/api/agent/chat/stream",
        json={"message": "半岛最近在研究什么？", "history": []},
    ) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert response.headers["x-accel-buffering"] == "no"
    assert [event["type"] for event in events] == ["delta", "done"]
    assert events[0]["text"] == "半岛最近在研究 AI Agent。"
    assert events[1]["response"]["answer"] == "半岛最近在研究 AI Agent。"


def test_agent_can_answer_chat_without_tools(tmp_path: Path) -> None:
    main_model = FakeModel(personal_intent=False)
    client = build_client(tmp_path, main_model)

    response = client.post(
        "/api/agent/chat",
        json={"message": "hi 你能做些啥呀"},
    )

    assert response.status_code == 200
    assert response.json()["mode"] == "chat"
    assert len(main_model.calls) == 1
    assert main_model.calls[0][0].role == "system"
    assert "个人 Agent" in main_model.calls[0][0].content


def test_unknown_knowledge_returns_200_without_fallback_error(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    response = client.post(
        "/api/agent/chat",
        json={"message": "你最喜欢哪一部电影？", "mode": "knowledge"},
    )

    assert response.status_code == 200
    assert response.json()["grounded"] is False
    assert response.json()["sources"] == []


def test_health_reports_loaded_knowledge(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    response = client.get("/api/agent/health")

    assert response.status_code == 200
    assert response.json()["status"] == "configured"
    assert response.json()["knowledge_documents"] == 1
    assert response.json()["knowledge_chunks"] == 1
    assert response.json()["model"] == "gpt-5.6-sol"
    assert response.json()["intent_model"] is None


def test_cors_only_allows_configured_origin(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    allowed = client.options(
        "/api/agent/chat",
        headers={
            "Origin": "https://showme.bandao-ai.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    denied = client.options(
        "/api/agent/chat",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert allowed.headers["access-control-allow-origin"] == "https://showme.bandao-ai.com"
    assert "access-control-allow-origin" not in denied.headers


def test_static_chat_page_is_served(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    response = client.get("/")

    assert response.status_code == 200
    assert "<title>Agent</title>" in response.text


def test_missing_api_key_returns_configuration_error(tmp_path: Path) -> None:
    client = build_client(tmp_path)

    health = client.get("/api/agent/health")
    response = client.post("/api/agent/chat", json={"message": "你好"})

    assert health.json()["status"] == "needs_configuration"
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "model_not_configured"


def test_provider_timeout_uses_stable_error_contract(tmp_path: Path) -> None:
    client = build_client(tmp_path, FailingModel())

    response = client.post("/api/agent/chat", json={"message": "你好"})

    assert response.status_code == 504
    assert response.json()["detail"]["code"] == "model_timeout"
    assert response.json()["detail"]["message"] == "模型服务响应超时，请稍后再试。"
    assert response.json()["detail"]["request_id"]
    assert response.headers["x-request-id"]


def test_blank_message_is_rejected(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    response = client.post("/api/agent/chat", json={"message": "   "})

    assert response.status_code == 422


def test_oversized_history_budget_is_rejected(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel())

    response = client.post(
        "/api/agent/chat",
        json={
            "message": "你好",
            "history": [
                {"role": "user", "content": "x" * 4000},
                {"role": "assistant", "content": "y" * 4000},
                {"role": "user", "content": "z" * 4000},
                {"role": "assistant", "content": "w" * 4000},
                {"role": "user", "content": "q"},
            ],
        },
    )

    assert response.status_code == 422


def test_liveness_does_not_depend_on_model_configuration(tmp_path: Path) -> None:
    client = build_client(tmp_path)

    response = client.get("/api/agent/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_application_rate_limit_protects_model_calls(tmp_path: Path) -> None:
    client = build_client(tmp_path, FakeModel(), max_requests_per_minute=1)

    first = client.post("/api/agent/chat", json={"message": "你是谁？"})
    second = client.post("/api/agent/chat", json={"message": "你是谁？"})

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["detail"]["code"] == "rate_limited"
    assert second.headers["retry-after"] == "60"


def test_confirmation_response_is_non_cacheable_and_single_use(tmp_path: Path) -> None:
    gateway = FakeRegistrationGateway()
    client = build_client(
        tmp_path,
        RegistrationProposalModel(),
        registration_gateway=gateway,
    )

    proposal = client.post("/api/agent/chat", json={"message": "帮我注册 agent_demo"})

    assert proposal.status_code == 200
    assert proposal.headers["cache-control"] == "no-store, max-age=0"
    assert proposal.headers["pragma"] == "no-cache"
    assert proposal.headers["referrer-policy"] == "no-referrer"
    assert "__Host-bandao_agent_session" in proposal.headers["set-cookie"]
    pending_action = proposal.json()["pending_action"]

    confirmed = client.post(
        f"/api/agent/actions/{pending_action['action_id']}/confirm",
        json={
            "confirmation_token": pending_action["confirmation_token"],
            "password": "password123",
        },
    )

    assert confirmed.status_code == 200
    assert confirmed.headers["cache-control"] == "no-store, max-age=0"
    assert confirmed.headers["pragma"] == "no-cache"
    assert confirmed.headers["referrer-policy"] == "no-referrer"
    assert confirmed.json()["one_time_secret"] is not None
    assert gateway.calls == 1

    replay = client.post(
        f"/api/agent/actions/{pending_action['action_id']}/confirm",
        json={
            "confirmation_token": pending_action["confirmation_token"],
            "password": "password123",
        },
    )

    assert replay.status_code == 409
    assert replay.headers["cache-control"] == "no-store, max-age=0"
    assert replay.headers["pragma"] == "no-cache"
    assert replay.headers["referrer-policy"] == "no-referrer"
    assert "one_time_secret" not in replay.text
    assert gateway.calls == 1


def test_confirmation_failure_redacts_remote_secret_and_is_non_cacheable(
    tmp_path: Path,
) -> None:
    client = build_client(
        tmp_path,
        RegistrationProposalModel(),
        registration_gateway=RejectingRegistrationGateway(),
    )
    proposal = client.post("/api/agent/chat", json={"message": "帮我注册 agent_demo"})
    pending_action = proposal.json()["pending_action"]

    rejected = client.post(
        f"/api/agent/actions/{pending_action['action_id']}/confirm",
        json={
            "confirmation_token": pending_action["confirmation_token"],
            "password": "password123",
        },
    )

    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "registration_rejected"
    assert "password123" not in rejected.text
    assert "sk-response-secret" not in rejected.text
    assert rejected.headers["cache-control"] == "no-store, max-age=0"
    assert rejected.headers["pragma"] == "no-cache"
    assert rejected.headers["referrer-policy"] == "no-referrer"
