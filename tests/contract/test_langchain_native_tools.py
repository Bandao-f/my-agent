from langchain_core.tools import BaseTool

from personal_agent.knowledge import MarkdownKnowledgeBase
from personal_agent.tools import build_personal_agent_tool_registry


def test_production_tools_use_langchain_contract(tmp_path) -> None:
    (tmp_path / "manifest.json").write_text('{"version": 1, "public": []}')
    registry = build_personal_agent_tool_registry(MarkdownKnowledgeBase.from_directory(tmp_path))

    assert registry.list_tools()
    assert all(isinstance(tool, BaseTool) for tool in registry.list_tools())
    assert all(tool.get_input_schema() is not None for tool in registry.list_tools())
