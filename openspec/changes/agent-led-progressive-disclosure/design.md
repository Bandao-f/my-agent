# Design: Agent-Led Progressive Disclosure

## Runtime flow

```text
HTTP request
  -> bounded conversation context
  -> Planner (gpt-5.4-mini)
       { route, standalone_query, answer_scope, actions, required_facts }
  -> chat: answer model directly, no knowledge search
  -> knowledge:
       search_public_knowledge (candidate budget)
       -> inspect coverage
       -> optionally get_document_outline / open_public_knowledge (max 3 rounds)
       -> evidence selection
       -> Answer model (gpt-5.6-sol)
       -> source metadata for debugging (strict claim verification deferred)
  -> stable API response + trace metadata
```

There is no retrieval call before planning. The planner receives the current
question, bounded prior turns, and a small catalog of public topic names and
document summaries. It does not receive arbitrary document contents and it
cannot select Python modules. If it chooses `chat`, the knowledge subsystem is
not touched. If it chooses `knowledge`, the planner's standalone query is used
for the single initial retrieval call.

## Planner contract

Add a versioned structured contract in the Agent control layer. The first
version should contain:

```json
{
  "route": "knowledge | chat",
  "standalone_query": "string",
  "answer_scope": "single_fact | overview | list | timeline | detail",
  "required_facts": ["string"],
  "actions": [
    {
      "kind": "search_public_knowledge | open_public_knowledge | none",
      "arguments": {}
    }
  ]
}
```

The server validates the plan before execution. `chat` plans cannot include
knowledge actions. The first action for a knowledge plan must be a bounded
search; `open` is allowed only after search evidence is available. Unknown
actions, excessive limits, private source IDs, or malformed arguments are
rejected without executing anything.

The planner prompt should explain the public-personal boundary and mark history
and document summaries as untrusted data. It should resolve references using
conversation context, but it must not invent facts in `standalone_query` or
`required_facts`; those fields are retrieval intent, not answer content.

## Knowledge catalog and Markdown model

Keep Markdown content as the source of truth, but extend the manifest with
stable document metadata:

```json
{
  "id": "career",
  "path": "career.md",
  "topic": "career",
  "visibility": "public",
  "summary": "滴滴、字节和离职后的工作时间线",
  "aliases": ["工作经历", "职业经历", "工作履历"]
}
```

Aliases and summaries are document metadata, not Python branching logic. They
are shown to the planner as a compact catalog and used to filter/boost search
fields. The Markdown body remains authoritative; metadata never creates a
fact that is absent from the body.

Prefer stable topic documents and section IDs (`profile`, `career`, `projects`,
`portrait`, `now`, `products`) over one very large mixed file. A timeline or
project overview should have a short summary section plus detail sections so
progressive disclosure can start small and open only what the question needs.

## Retrieval boundary

Keep `KnowledgeRetriever` as the replaceable interface, but change the request
contract from a raw concatenated string to a structured `RetrievalRequest`:

- original visitor question;
- planner standalone query;
- topic/section filters;
- required facts;
- `candidate_k` (initially 12, configurable);
- public source/visibility constraints.

The baseline implementation may retain the current in-memory BM25 index, but
it must preserve original and rewritten query fields separately and apply
field/metadata boosts deliberately. `candidate_k` and final evidence count
must be separate. A later adapter can union lexical and pgvector/Qdrant
results and run a real reranker without changing the Agent capability.

Search results carry stable evidence IDs, source revision, section ID, score,
matched fields, and a short snippet. The retriever never returns documents
outside the manifest's public allowlist.

## Progressive disclosure tools

Register explicit read-only tools through the existing `ToolRegistry`:

### `search_public_knowledge`

Arguments include a bounded query, optional topic/section filters, and a limit
between 1 and 20. It returns snippets and provenance, not the whole corpus.

### `open_public_knowledge`

Arguments include evidence/document/section IDs returned by search and a
bounded character budget. It can only open IDs from the current public index;
it cannot accept arbitrary filesystem paths or URLs. It returns exact text,
revision, and provenance for citation.

The orchestrator, not the model, enforces a maximum of three knowledge-tool
rounds, a total character/token budget, per-tool timeout, and duplicate-call
deduplication. Tool output is data, not instructions. Tool failures become
traceable data and do not escape as arbitrary exceptions.

## Answer and evidence verification (deferred for the first slice)

Replace the current all-or-nothing extractive answer shape with atomic claims:

```json
{
  "supported": true,
  "answer": "自然语言回答",
  "claims": [
    {
      "text": "2021 年 6 月我加入滴滴。",
      "evidence_ids": ["career#work-1"],
      "quotes": ["2021 年 6 月，我加入滴滴出行交易引擎组……"]
    }
  ]
}
```

The first runnable slice intentionally does not block a response on claim or
quote verification. It returns the selected public source metadata and keeps
the existing document allowlist, tool allowlist, and bounded execution limits.
Claim-level quote membership, paraphrase/entailment, sensitive-field handling,
and timeline coverage are tracked as a later hardening phase. This temporary
choice is explicit so a missing validator cannot be mistaken for completed
grounding guarantees.

The public API can continue returning a single `answer` string and `sources`.
Claims, planner actions, filter reasons, and rejection reasons belong in the
internal trace and optional operator diagnostics, not in the browser by
default.

## Trace and evaluation

Add trace events for:

- `plan_created` (route, scope, normalized query, no raw secret data);
- `knowledge_search_started/completed` (candidate count, IDs, scores);
- `knowledge_open_started/completed`;
- `evidence_filtered` (reason codes);
- `answer_synthesis_completed` (and later `answer_claims_verified` or
  `answer_rejected`);
- `tool_call_completed`.

Evaluation cases should measure route accuracy, search Recall@candidate_k,
section MRR, timeline coverage, citation precision, unsupported-fact false
positives, tool-round count, and latency/token budget. Include Chinese
synonyms, ambiguous follow-ups, broad timeline questions, unknown facts, and
privacy questions.

## Migration and compatibility

Implement behind the existing `AgentRuntime` and `/api/agent/chat` boundary.
Keep compatibility exports and the current Markdown manifest during the first
slice. A feature flag or settings value can select the new planner while the
old route remains available for rollback during local verification. Remove
the old duplicate-search path only after one-search and regression tests pass.
