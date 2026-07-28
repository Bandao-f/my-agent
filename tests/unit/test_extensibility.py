import json

import pytest
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict

from personal_agent.app.cli.init import initialize_instance
from personal_agent.domain.identity import AgentIdentity
from personal_agent.extensions import ToolPluginContext, load_tool_plugins
from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools.registry import ToolRegistry, policy_metadata


class NoArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExampleTool(BaseTool):
    name: str = "example_lookup"
    description: str = "Example lookup"
    args_schema: type[BaseModel] = NoArguments
    metadata: dict = policy_metadata()

    def _run(self):
        return {"ok": True}


class FakeEntryPoint:
    name = "example"

    def load(self):
        return lambda context: ExampleTool()


def test_initializer_creates_identity_and_public_manifest(tmp_path) -> None:
    outputs = initialize_instance(
        tmp_path,
        display_name="小明",
        real_name="王明",
        aliases=("明哥",),
    )

    identity = AgentIdentity.from_file(tmp_path / "agent.json")
    manifest = json.loads((tmp_path / "knowledge/manifest.json").read_text())
    assert identity.names == ("小明", "王明", "明哥")
    assert manifest["public"] == ["profile.md"]
    assert len(outputs) == 3


def test_initializer_never_overwrites_existing_identity(tmp_path) -> None:
    (tmp_path / "agent.json").write_text("{}")

    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        initialize_instance(tmp_path, display_name="小明")


def test_explicit_entry_point_registers_plugin_tool(tmp_path) -> None:
    (tmp_path / "manifest.json").write_text('{"version": 1, "public": []}')
    context = ToolPluginContext(
        identity=AgentIdentity(display_name="小明"),
        knowledge_base=MarkdownKnowledgeBase.from_directory(tmp_path),
    )
    registry = ToolRegistry()

    loaded = load_tool_plugins(
        registry,
        ("example",),
        context,
        discovered=(FakeEntryPoint(),),
    )

    assert loaded == ("example_lookup",)
    assert registry.names() == ("example_lookup",)


def test_uninstalled_configured_plugin_fails_startup(tmp_path) -> None:
    (tmp_path / "manifest.json").write_text('{"version": 1, "public": []}')
    context = ToolPluginContext(
        identity=AgentIdentity(display_name="小明"),
        knowledge_base=MarkdownKnowledgeBase.from_directory(tmp_path),
    )

    with pytest.raises(ValueError, match="not installed"):
        load_tool_plugins(ToolRegistry(), ("missing",), context, discovered=())
