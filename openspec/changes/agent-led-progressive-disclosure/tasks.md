# Tasks: Agent-Led Progressive Disclosure

## Phase 0: Contracts and measurements

- [ ] Add planner, retrieval-request, knowledge-action, claim, and trace
  contracts with strict Pydantic validation.
- [ ] Extend the public manifest/catalog with stable IDs, summaries, topics,
  aliases, visibility, and revisions while keeping current Markdown loading
  compatible.
- [ ] Add a retrieval evaluation fixture covering work-history synonyms,
  follow-ups, project details, unknown facts, and privacy questions.
- [ ] Add trace assertions for route, query, candidates, filters, and rejection
  reason without recording secrets or full client history.

## Phase 1: Single planner and single retrieval

- [x] Replace the boolean intent call with a `gpt-5.4-mini` structured planner
  that emits route, standalone query, answer scope, required facts, and an
  initial action.
- [x] Remove preliminary retrieval from the route decision; provide only a
  compact public topic catalog to the planner.
- [ ] Introduce `RetrievalRequest` and separate `candidate_k` from final
  evidence count; keep the current lexical index behind the retriever
  boundary.
- [x] Pass the planner request and selected evidence through the graph so a
  knowledge turn performs one initial search and a chat turn performs none.
- [x] Add tests that spy on search calls and assert one/zero calls for
  knowledge/chat requests.

## Phase 2: Progressive disclosure tools

- [x] Implement and register bounded read-only
  `search_public_knowledge` and `open_public_knowledge` tools using existing
  `ToolRegistry` and `ToolExecutor` contracts.
- [x] Add orchestrator budgets for maximum knowledge rounds, output chars,
  timeouts, duplicate calls, and public source IDs.
- [x] Add graph transitions for search -> optional open -> evidence selection;
  fail closed on invalid or unsupported actions.
- [ ] Add integration tests for a complete work-history timeline, a project
  overview followed by detail opening, and an insufficient-evidence response.

## Phase 3: Claim-level grounding (deferred)

- [ ] Change answer synthesis to return atomic claims and evidence references.
- [ ] Keep deterministic quote/source/visibility/sensitive checks and add
  bounded claim-entailment verification for natural paraphrases.
- [ ] Enforce scope coverage for timeline/list questions and return an explicit
  incomplete-material response when required stages are absent.
- [x] Preserve the existing API response fields and update source rendering
  only after the contract tests pass.

The first runnable slice intentionally skips this phase's blocking checks. It
must be completed before presenting the Agent as a grounded public-information
service.

## Phase 4: Retrieval quality and source growth

- [ ] Add metadata/section boosts and alias handling outside Python branch
  rules; verify that original question terms remain weighted.
- [ ] Add optional lexical + pgvector/Qdrant hybrid retrieval and a real
  reranker behind `KnowledgeRetriever`.
- [ ] Implement Git/GitHub/Feishu/ticket connectors through versioned local
  snapshots and the existing sync service, with source-specific visibility
  filters.
- [ ] Add scheduled/webhook ingestion checks and revision-aware index swaps.

## Verification

- [x] Run the full pytest suite, Ruff, compile checks, and API smoke tests.
- [ ] Run the retrieval evaluation report and record Recall@candidate_k,
  timeline coverage, citation precision, unsupported-fact false positives,
  average tool rounds, and latency.
- [x] Verify that no unrelated regional-statistics packages or private source
  paths enter the personal-agent build.
