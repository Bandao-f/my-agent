# Operations Runbook

## Local Checks

```bash
.venv/bin/python scripts/validate_knowledge.py
.venv/bin/pytest -q
.venv/bin/ruff check src tests
node --check web/app.js
```

## Health

- `/api/agent/live` checks process availability without contacting the model.
- `/api/agent/health` reports model configuration and loaded document/chunk counts.
- `configured` means required settings exist; it is not an upstream availability probe.

## Knowledge Update

1. For live Bandao catalog facts, run `scripts/sync_bandao_public_knowledge.py` from a network-enabled maintenance environment.
2. Edit other approved Markdown files or update `knowledge/manifest.json` and `source-registry.json` together.
3. Run `scripts/validate_knowledge.py`; it checks source metadata and rejects credential-like or internal material.
4. Probe representative questions with `scripts/probe_retrieval.py`.
5. Run tests.
6. Restart the process so the in-memory index loads the new revision.

## Secrets

Keep API keys in the server `.env` or a secret manager. Never include them in source control, client JavaScript, knowledge files, logs, tool metadata or generated reports.
