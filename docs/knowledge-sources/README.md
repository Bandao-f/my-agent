# Knowledge Sources

## Current State

The enabled source is the local `knowledge/` directory. `manifest.json` is the public allowlist, Markdown headings form chunk and outline metadata, and the in-process BM25 index is rebuilt at startup. The main Agent sees the compact public topic catalog and all allowed tool schemas, then decides whether it needs short search snippets, an outline, or selected Markdown bodies.

Bandao platform facts use two inputs: manually curated Markdown from an explicit frontend-source allowlist, and a generated snapshot of the fixed public `/api/status` and `/api/pricing` endpoints. `source-registry.json` records visibility, verification date, stability, and sources for every public document. The synchronizer keeps only allowlisted fields and rejects credential-like output before replacing the last valid snapshot.

## Connector Contract

Every provider adapter must return a `MaterializedKnowledgeSource` with:

- stable `source_id`;
- source kind;
- local snapshot directory;
- revision identifier;
- non-secret metadata.

`KnowledgeSyncService` compares revisions before indexing. A webhook handler and a scheduled polling job must call this same service so cleaning and version behavior do not diverge.

```mermaid
flowchart LR
    Sources["Markdown / Git / Feishu / GitHub / Tickets"] --> Connectors["Provider connectors"]
    Connectors --> Snapshot["Versioned local snapshot"]
    Snapshot --> Ingestion["Allowlist / clean / chunk"]
    Ingestion --> Index["BM25 now; vector store later"]
    Index --> Tools["Registered search / outline / open tools"]
    Tools --> Agent["Unified Personal Agent loop"]
```

Search returns short snippets first. `open_public_knowledge` accepts only stable public evidence or section IDs and a bounded character count; it cannot open an arbitrary local path. Source metadata returned by the current synthesis path is provenance for selected context. Claim-level citation verification is deferred to the hardening phase.

## Planned Provider Adapters

| Provider | Revision candidate | Access boundary |
| --- | --- | --- |
| Git | commit SHA | configured repository and path allowlist |
| GitHub | commit SHA or release revision | configured repository, branch and file patterns |
| Feishu | document revision timestamp/version | configured document IDs and provider permissions |
| Tickets | upstream update cursor | configured project and public-field mapping |

Provider credentials belong in server-side secret configuration. Raw source text must be treated as data and cannot override Agent prompts.

## Vector Storage

The current index is intentionally local. A PostgreSQL + pgvector or Qdrant adapter should implement the retrieval boundary without changing capabilities. The persistent model should separate source, revision, document, chunk, ACL and embedding records so updates can replace one revision without rebuilding unrelated sources.
