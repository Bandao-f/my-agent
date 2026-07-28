# Design: Personal Agent Architecture Foundation

## Runtime shape

```text
HTTP / CLI
  -> app.api service
  -> AgentRuntime
  -> ConversationContext
  -> PersonalAgentGraph
  -> IntentRouter
  -> CapabilityRegistry
  -> KnowledgeQACapability | ConversationCapability
  -> AnswerPresenter
```

The first implementation keeps the graph deterministic and small. The graph
has two registered capabilities and does not allow model output to import
modules or choose arbitrary tools. The intent model only selects a capability;
answer generation remains in the capability executor.

## Package mapping

| Existing responsibility | New boundary |
| --- | --- |
| `contracts.py` | `domain/contracts.py`, re-exported by the compatibility module |
| routing implementation | `agent/control/routing/router.py` |
| grounded knowledge answer | `capabilities/knowledge_qa/service.py` |
| casual answer | `capabilities/conversation/service.py` |
| Markdown parsing and BM25 | `knowledge/loaders`, `knowledge/chunking`, `knowledge/indexing`, `knowledge/retrieval` |
| LLM adapter | `infrastructure/llm/client.py` and `factory.py` |
| FastAPI wiring | `app/bootstrap.py`, `app/api/server.py`, `app/api/service.py` |
| request limits | `infrastructure/runtime/limits.py` |

The old flat modules remain thin compatibility facades so existing website
imports and tests do not break; production composition imports the owning
layer directly.

## Domain boundary

Only public personal facts are loaded. Source connectors are represented by a
small `KnowledgeSource` protocol and are not enabled by default. No regional
statistics package is copied. Evidence verification stays server-side and
is not used as an intent classifier.

## Acceptance criteria

1. The package exposes the layered directories and importable `__init__.py`
   modules.
2. `create_app()` assembles the new runtime and keeps both existing endpoints.
3. `auto` requests call the intent model once and then exactly one capability.
4. Knowledge answers preserve citation/evidence and privacy checks.
5. The project contains no regional statistics domain residue.
6. Existing tests and new architecture tests pass.
