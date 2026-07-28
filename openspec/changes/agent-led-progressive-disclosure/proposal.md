# Proposal: Agent-Led Progressive Disclosure

## Why

The current runtime is a working demonstration, but its central decision is
split across fixed query-expansion rules, a preliminary BM25 lookup, a small
model route decision, and a second BM25 lookup. The first lookup is not passed
to the answer capability, so chat requests pay for retrieval and personal
questions retrieve the same corpus twice. Hard-coded expansion rules also make
natural follow-ups and new knowledge topics brittle.

The intended product is different: Markdown files are the maintained source of
truth, while the Agent decides what the visitor is asking, whether knowledge
is needed, how much of a document to reveal, and whether a bounded read-only
tool should be called. The runtime must keep the public-information boundary
and remain auditable as Git, GitHub, Feishu, and ticket sources are added.

## Goal

Replace the current route-and-retrieve chain with a model-planned,
single-retrieval, progressive-disclosure workflow:

- Keep approved Markdown as the canonical public knowledge source.
- Let `gpt-5.4-mini` produce a structured turn plan containing route,
  standalone query, answer scope, and bounded knowledge/tool actions.
- Avoid retrieval for ordinary chat and perform one retrieval pass for a
  knowledge turn.
- Return small evidence snippets first; permit a bounded `open` operation when
  the question requires a timeline, overview, or missing detail.
- Keep all tools explicitly registered, read-only by default, schema-validated,
  time-bounded, and unable to import arbitrary code.
- Let `gpt-5.6-sol` synthesize the response from selected evidence. Final
  claim/citation verification is deliberately deferred in the first runnable
  slice so the Agent capability can be exercised end to end.
- Preserve the existing `/api/agent/chat` response contract and public-only
  behavior during migration.

## Non-goals

- Do not copy unrelated regional-statistics business logic or data-query
  capabilities into this project.
- Do not let a model write to Markdown, Git, Feishu, GitHub, tickets, or the
  server in the first implementation.
- Do not learn new personal facts from visitor conversations automatically.
- Do not require a vector database before the orchestration contract is sound;
  lexical retrieval remains a replaceable baseline.
- Do not expose internal planner prompts, secrets, or raw provider credentials
  to the browser.

## Success criteria

1. An `auto` chat request invokes the planner once; chat requests perform zero
   knowledge searches and knowledge requests perform one initial search.
2. A follow-up such as “不是某一段，我问的是完整工作履历” is converted into
   a standalone timeline query without a hand-written phrase rule.
3. A broad timeline question can search summaries, open the relevant sections,
   and cover all required career stages or explicitly report missing coverage.
4. The first slice returns a natural answer from selected public Markdown
   evidence and exposes the selected sources for debugging; strict claim and
   citation verification is a later phase.
5. Tool calls are limited by allowlist, argument schema, round count, timeout,
   and output-size budgets, and every plan/tool/evidence decision is traceable.
6. Existing website/API clients continue to receive `answer`, `mode`,
   `grounded`, `sources`, and `request_id` fields.
