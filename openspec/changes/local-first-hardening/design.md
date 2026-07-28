# Design

## State database

One SQLite database in WAL mode stores bounded session messages, pending action state, and connector revisions. Tables are created idempotently at startup. Expired sessions/actions are removed opportunistically. The Docker deployment mounts a named volume at `/app/data`.

## Identity

Prompt identity references are generated only from `AgentIdentity.names`. Retrieval query enrichment accepts the same identity and adds its aliases without embedding instance-specific career or hobby facts in core code.

## Knowledge lifecycle

`ReloadableKnowledgeBase` owns an immutable active `MarkdownKnowledgeBase`. A cheap manifest/file fingerprint check runs before a turn; changes build a complete replacement index and swap it under a lock only after successful parsing.

## Retrieval

The local index combines existing BM25 token scoring with character-trigram similarity and exact title/section boosts. This improves typo and paraphrase tolerance while preserving deterministic local operation.

## Plugins

Python entry-point plugins remain trusted administrator-installed code. Documentation must state this explicitly; `read_only` is a routing contract, not a sandbox.
