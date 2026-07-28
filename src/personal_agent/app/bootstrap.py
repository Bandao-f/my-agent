"""Composition root for the personal Agent."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import SecretStr

from personal_agent.agent.actions import ActionCoordinator
from personal_agent.agent.conversation import ConversationSessionService
from personal_agent.agent.runtime import AgentRuntime, build_personal_agent_graph
from personal_agent.domain.identity import AgentIdentity
from personal_agent.extensions import ToolPluginContext, load_tool_plugins
from personal_agent.infrastructure.llm.factory import build_answer_model
from personal_agent.infrastructure.llm.settings import Settings
from personal_agent.infrastructure.persistence import (
    SQLiteDatabase,
    SQLitePendingActionStore,
    SQLiteSessionStore,
)
from personal_agent.integrations import KnowledgeConnectorRegistry, LocalDirectoryConnector
from personal_agent.integrations.mcp import (
    BANDAO_MCP_ENDPOINT,
    BandaoMCPRegistrationGateway,
    RemoteMCPClient,
)
from personal_agent.knowledge import MarkdownKnowledgeBase, ReloadableKnowledgeBase
from personal_agent.tools import (
    BandaoRegistrationActionTool,
    ToolExecutor,
    ToolRegistry,
    build_personal_agent_tool_registry,
)


@dataclass(frozen=True)
class AgentComponents:
    settings: Settings
    knowledge_base: MarkdownKnowledgeBase
    knowledge_connectors: KnowledgeConnectorRegistry
    tool_registry: ToolRegistry
    tool_executor: ToolExecutor
    runtime: AgentRuntime
    identity: AgentIdentity
    action_coordinator: ActionCoordinator | None = None
    injected_model: bool = False


def create_agent_components(
    settings: Settings | None = None,
    *,
    model=None,
    knowledge_base: MarkdownKnowledgeBase | None = None,
    registration_gateway: BandaoMCPRegistrationGateway | None = None,
) -> AgentComponents:
    active_settings = settings or Settings()
    identity = AgentIdentity.from_file(active_settings.identity_file)
    active_knowledge_base = knowledge_base or ReloadableKnowledgeBase(active_settings.knowledge_dir)
    state_database = SQLiteDatabase(active_settings.state_db)
    answer_model = model if model is not None else build_answer_model(active_settings)
    active_registration_gateway = registration_gateway
    if active_registration_gateway is None and active_settings.mcp_enabled:
        active_registration_gateway = BandaoMCPRegistrationGateway(
            RemoteMCPClient(
                endpoint=BANDAO_MCP_ENDPOINT,
                auth_token=SecretStr(active_settings.mcp_auth_token_value or ""),
                timeout_seconds=active_settings.mcp_timeout_seconds,
            )
        )
    registration_tool = (
        BandaoRegistrationActionTool(active_registration_gateway)
        if active_registration_gateway is not None
        else None
    )
    action_coordinator = (
        ActionCoordinator(
            {registration_tool.name: registration_tool},
            store=SQLitePendingActionStore(state_database),
            ttl_seconds=active_settings.pending_action_ttl_seconds,
        )
        if registration_tool is not None
        else None
    )
    tool_registry = build_personal_agent_tool_registry(
        active_knowledge_base,
        registration_tool=registration_tool,
    )
    load_tool_plugins(
        tool_registry,
        active_settings.enabled_tool_plugins,
        ToolPluginContext(identity=identity, knowledge_base=active_knowledge_base),
    )
    tool_executor = ToolExecutor(tool_registry)
    graph = build_personal_agent_graph(
        knowledge_base=active_knowledge_base,
        answer_model=answer_model,
        max_history_messages=active_settings.max_history_messages,
        agent_max_rounds=active_settings.agent_max_rounds,
        agent_max_tool_calls=active_settings.agent_max_tool_calls,
        knowledge_max_chars=active_settings.knowledge_max_chars,
        tool_registry=tool_registry,
        tool_executor=tool_executor,
        action_coordinator=action_coordinator,
        identity=identity,
    )
    runtime = AgentRuntime(
        graph=graph,
        conversation=ConversationSessionService(
            store=SQLiteSessionStore(
                state_database,
                retention_messages=active_settings.session_retention_messages,
                ttl_days=active_settings.session_ttl_days,
            ),
            max_messages=active_settings.max_history_messages,
        ),
    )
    knowledge_connectors = KnowledgeConnectorRegistry()
    knowledge_connectors.register(LocalDirectoryConnector(active_settings.knowledge_dir))
    return AgentComponents(
        settings=active_settings,
        knowledge_base=active_knowledge_base,
        knowledge_connectors=knowledge_connectors,
        tool_registry=tool_registry,
        tool_executor=tool_executor,
        runtime=runtime,
        identity=identity,
        action_coordinator=action_coordinator,
        injected_model=model is not None,
    )


def create_agent_runtime(
    settings: Settings | None = None,
    *,
    model=None,
    knowledge_base: MarkdownKnowledgeBase | None = None,
    registration_gateway: BandaoMCPRegistrationGateway | None = None,
) -> AgentRuntime:
    return create_agent_components(
        settings,
        model=model,
        knowledge_base=knowledge_base,
        registration_gateway=registration_gateway,
    ).runtime
