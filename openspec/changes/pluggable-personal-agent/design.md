# Design

## Identity

`AgentIdentity` is a provider-independent value object loaded from `agent.json`. The composition root passes it into prompt assembly. Defaults preserve the current Bandao deployment when no override is configured.

## Knowledge initialization

`personal-agent-init TARGET --name NAME` creates a self-contained instance directory. Existing files are never overwritten unless a future explicit force option is added. The generated manifest exposes only the generated profile.

## Tool plugins

An installed distribution declares an entry point in group `personal_agent.tools`. The entry point resolves to a factory accepting `ToolPluginContext` and returning one tool or an iterable of tools. `PERSONAL_AGENT_TOOL_PLUGINS` is a comma-separated allowlist; discovery alone never enables code.

Core validates every returned tool through the existing `ToolRegistry`. Phase one accepts only `read_only` tools. Duplicate names and unavailable requested plugins fail startup with actionable errors.

## Composition

`app/bootstrap.py` remains the only concrete composition root. It loads identity, builds the core registry, loads configured plugins, validates them, then constructs the existing bounded tool loop.
