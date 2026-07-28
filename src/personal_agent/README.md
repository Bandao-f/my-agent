# Package Map

- `app`: process adapters and dependency assembly.
- `agent`: tool graph, runtime, conversation context and prompts.
- `domain`: provider-independent contracts.
- `knowledge`: ingestion, indexing, retrieval and evidence.
- `tools`: explicitly registered read-only tools.
- `integrations`: external knowledge source adapters.
- `infrastructure`: provider and persistence implementations.
- `evaluation`: offline regression cases and reports.

Imports should follow these ownership boundaries. Cross-layer concrete dependencies are assembled in `app/bootstrap.py`.
