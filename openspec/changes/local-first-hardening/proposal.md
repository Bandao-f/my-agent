# Proposal: Local-first hardening

## Goal

Keep the project simple enough for one person to operate on one machine while removing the largest correctness gaps: instance-specific hardcoding, volatile state, restart-only knowledge updates, and weak lexical recall.

## Scope

- Make prompt and retrieval aliases derive from `agent.json`.
- Persist sessions, pending actions, and source revisions in one local SQLite database.
- Keep plugins explicitly trusted, locally installed Python packages.
- Reload local Markdown atomically when the public knowledge revision changes.
- Add lightweight hybrid lexical retrieval without external embeddings.

## Non-goals

- Redis, PostgreSQL, vector databases, multi-tenant ACLs, plugin sandboxing.
- Claim-level answer verification.
- Metrics, tracing platform, or CI/CD expansion.
