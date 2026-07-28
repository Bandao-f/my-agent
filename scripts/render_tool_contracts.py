"""Render enabled tool contracts from the runtime registry."""

from personal_agent.app.bootstrap import create_agent_components
from personal_agent.tools.registry import render_tool_contract_markdown


def main() -> None:
    components = create_agent_components()
    print(render_tool_contract_markdown(components.tool_registry), end="")


if __name__ == "__main__":
    main()
