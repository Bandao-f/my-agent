# Architecture Overview

## Boundaries

| Package | Owns | Must not own |
| --- | --- | --- |
| `app` | HTTP/CLI adapters, dependency assembly, process concerns | Personal answer rules |
| `agent` | Turn lifecycle, bounded tool loop, conversation context and runtime policy | Provider SDK setup |
| `capabilities` | Legacy knowledge and conversation compatibility behavior | HTTP response models |
| `domain` | Stable request, answer, citation, tool and trace objects | Filesystem or network access |
| `knowledge` | Loading, chunking, indexing, retrieval and evidence | API routing |
| `tools` | Tool contracts, allowlists and execution | Dynamic imports chosen by a model |
| `integrations` | Provider-specific knowledge source adapters | Agent decisions |
| `infrastructure` | LLM, persistence and runtime adapters | Product behavior |
| `evaluation` | Curated cases, deterministic metrics and reports | Production request state |

The dependency direction is toward domain contracts. `app/bootstrap.py` is the only composition root that constructs concrete model, knowledge, tool and runtime objects.

## Runtime

```mermaid
flowchart LR
    Client["Web / API / CLI"] --> App["Application adapter"]
    App --> Runtime["AgentRuntime"]
    Runtime --> Agent["Main Agent: gpt-5.6-sol"]
    Agent -->|final text| Answer["Stable API Answer"]
    Agent -->|native tool calls| Guard["Allowlist / schema / budgets / lineage"]
    Guard --> Tools["Registered read-only tools"]
    Tools --> Observation["Bounded ToolMessage + provenance"]
    Observation --> Agent
```

The graph owns a bounded model-tool-observation loop, not an open-ended runtime. The main Agent receives role-preserving history, a compact catalog, all request-allowed tool schemas, and structured tool observations. It does not receive Python module names, graph node names, arbitrary filesystem access, or unrestricted tools. Direct answers make one model call and perform zero retrieval; personal questions can progressively search or open selected public sections.

The public manifest, registry allowlist, argument schemas, model-round budget, tool-call budget, duplicate protection, current-turn ID lineage, timeouts, and evidence-size limits remain deterministic server-side boundaries. Final claim/citation verification is intentionally deferred. Until hardening is complete, source metadata records what was shown to the model rather than proving every generated claim.

## Compatibility

The original public imports and planner-based modules remain importable for existing tests and rollback. `app/bootstrap.py` composes only `ToolUsingAgentGraph`; new application code must import from the owning package directly.
