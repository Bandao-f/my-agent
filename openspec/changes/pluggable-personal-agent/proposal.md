# Proposal: Pluggable Personal Agent

## Goal

Turn the current Bandao instance into the default distribution of a reusable Personal Agent. A new owner can initialize an identity and Markdown knowledge directory without editing core code, and installed Python packages can contribute explicitly enabled read-only tools.

## Scope

- Load owner identity from `agent.json`.
- Provide `personal-agent-init` to create `agent.json`, `knowledge/manifest.json`, and a starter profile.
- Discover named tool plugins through the `personal_agent.tools` Python entry-point group.
- Reject missing, duplicate, or side-effecting plugin tools at startup.
- Keep the existing Bandao identity, knowledge, MCP registration and web UI as the default instance.

## Non-goals

- Runtime installation of untrusted packages.
- Hot reload of identity, knowledge, or plugins.
- Third-party side effects without the server confirmation protocol.
