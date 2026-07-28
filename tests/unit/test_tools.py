import json
import time
from pathlib import Path

import pytest
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict

from personal_agent.domain import ToolCall, ToolCallStatus
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools import ToolExecutor, build_default_tool_registry
from personal_agent.tools.registry import (
    ToolRegistry,
    policy_metadata,
    render_tool_contract_markdown,
)


def build_index(tmp_path: Path) -> MarkdownKnowledgeBase:
    (tmp_path / "profile.md").write_text(
        "# 半岛\n\n## 当前研究\n\n我最近在研究 AI Agent。\n",
        encoding="utf-8",
    )
    (tmp_path / "manifest.json").write_text(
        json.dumps({"version": 1, "public": ["profile.md"]}),
        encoding="utf-8",
    )
    return MarkdownKnowledgeBase.from_directory(tmp_path)


def test_document_search_is_the_only_default_tool(tmp_path: Path) -> None:
    registry = build_default_tool_registry(build_index(tmp_path))

    assert registry.names() == ("document_search",)
    tool = registry.list_tools()[0]
    assert isinstance(tool, BaseTool)
    assert tool.metadata["execution_mode"] == "read_only"


def test_tool_executor_validates_and_executes_document_search(tmp_path: Path) -> None:
    executor = ToolExecutor(build_default_tool_registry(build_index(tmp_path)))

    result = executor.execute(
        ToolCall(tool_name="document_search", arguments={"query": "研究什么", "limit": 2})
    )

    assert result.status == ToolCallStatus.SUCCESS
    assert result.output[0]["source"] == "profile.md"
    assert "AI Agent" in result.output[0]["text"]


def test_tool_executor_enforces_capability_whitelist(tmp_path: Path) -> None:
    executor = ToolExecutor(build_default_tool_registry(build_index(tmp_path)))

    result = executor.execute(
        ToolCall(tool_name="document_search", arguments={"query": "Agent"}),
        allowed_names=set(),
    )

    assert result.status == ToolCallStatus.SKIPPED
    assert "not allowed" in result.error


def test_tool_contract_documentation_comes_from_registry(tmp_path: Path) -> None:
    registry = build_default_tool_registry(build_index(tmp_path))

    document = render_tool_contract_markdown(registry)

    assert "`document_search`" in document
    assert '"query"' in document


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SlowReadTool(BaseTool):
    name: str = "slow_read"
    description: str = "A deliberately slow read-only test tool."
    args_schema: type[BaseModel] = NoArguments
    metadata: dict = policy_metadata(
        execution_mode="read_only",
        default_timeout_ms=10,
    )

    def _run(self):
        time.sleep(0.05)
        return {"ok": True}


class SideEffectTool(BaseTool):
    name: str = "side_effect"
    description: str = "A test-only side effect."
    args_schema: type[BaseModel] = NoArguments
    metadata: dict = policy_metadata(
        execution_mode="side_effecting",
    )

    def _run(self):
        return {"changed": True}


@pytest.mark.asyncio
async def test_tool_executor_returns_bounded_timeout_error() -> None:
    registry = ToolRegistry()
    registry.register(SlowReadTool())
    executor = ToolExecutor(registry)

    result = await executor.execute_async(ToolCall("slow_read", {}))

    assert result.status == ToolCallStatus.ERROR
    assert result.error == "tool execution timed out"
    assert result.metadata["timeout_ms"] == 10


def test_read_only_discovery_excludes_side_effecting_tools() -> None:
    registry = ToolRegistry()
    registry.register(SlowReadTool())
    registry.register(SideEffectTool())

    assert registry.names_for_mode("read_only") == {"slow_read"}
