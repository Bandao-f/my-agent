# Proposal: Unified Tool-Using Agent Loop

## Why

The current production path splits one conversational decision across a
mandatory `gpt-5.4-mini` planner, route-specific branches, fixed knowledge
actions, and a separate `gpt-5.6-sol` synthesis call. This makes the runtime
hard to reason about: a capability question can be routed into knowledge
search, an empty search can bypass the answer model and return a fixed string,
and adding a new tool requires extending orchestration branches instead of
registering a capability.

The intended product is a personal Agent, not a classifier followed by a
question-answer pipeline. The main model should receive the conversation,
bounded context, and every tool schema allowed for the current request. It
should then decide whether to answer immediately, search public knowledge,
inspect an outline, progressively open selected Markdown sections, invoke
another registered tool, or finish.

## Goal

Replace the mandatory planner/route/synthesis path with one native tool-calling
loop driven by `gpt-5.6-sol`:

- Send the persona instructions, current request, bounded conversation history,
  compact public knowledge catalog, and all currently allowed registered tool
  schemas to the main Agent model.
- Let that same model produce either a final answer or native tool calls; return
  validated tool observations to the same conversation until it produces a
  final answer.
- Permit direct answers with zero tool calls and multiple distinct searches
  when the model needs them. Remove the invariant that every personal question
  has exactly one initial search.
- Keep execution authority on the server through a per-request allowlist,
  schema validation, timeouts, duplicate-call protection, tool/round/output
  budgets, and current-turn identifier lineage.
- Keep all initially exposed tools read-only. Define an explicit confirmation
  boundary before any future idempotent-write or side-effecting tool can run.
- Preserve the public chat API. Derive `mode=knowledge` from actual knowledge
  tool use and keep `grounded=false` until claim-level validation is
  implemented.

## Non-goals

- Do not expose arbitrary Python functions, filesystem paths, shell execution,
  or every server-side registered tool without a request-scoped allowlist.
- Do not retain `gpt-5.4-mini` as a mandatory intent or planning step in the
  production path. It may remain available for unrelated future optimizations,
  but it cannot decide whether the main Agent is allowed to reason.
- Do not add write access to Markdown, Git, GitHub, Feishu, tickets, or external
  systems in this change.
- Do not add a second answer model, a post-tool synthesis service, keyword
  routing, fixed sensitive-word routing, or a fixed “unpublished fact” answer.
- Do not claim factual grounding merely because a knowledge tool returned a
  result. Claim/citation validation remains a later hardening phase.
- Do not replace the Markdown index, add a vector database, or implement new
  source connectors as part of the orchestration change.

## Success criteria

1. `gpt-5.6-sol` receives bounded history, the current question, the compact
   public catalog, and every tool schema allowed for that request on its first
   turn.
2. “你可以做啥” and ordinary greetings can receive a natural direct response
   without invoking any knowledge tool or fixed route.
3. A personal question can search, inspect returned IDs, optionally open
   relevant sections, and produce its final answer through the same model
   message sequence.
4. An empty search result is delivered to the model as an observation. The
   model may try a different bounded query or answer naturally; the server does
   not substitute a hard-coded knowledge fallback.
5. Distinct searches can execute within the configured budget. An identical
   tool name plus canonical validated arguments is rejected as a duplicate.
6. An open or outline call can reference only identifiers disclosed to the
   model in the current request and active knowledge revision.
7. Tool name/argument allowlists, schema validation, per-tool timeout,
   execution-mode policy, maximum model rounds, maximum tool calls, total tool
   output, and final-answer output remain server-enforced.
8. Existing clients continue to receive `answer`, `mode`, `grounded`,
   `sources`, and `request_id`; knowledge tool use sets `mode=knowledge`, and
   `grounded` remains `false` while claim validation is deferred.

## Impact

The change replaces the production graph composition and extends the model
adapter to preserve native assistant tool calls and matching tool-result
messages. Existing planner, routing, conversation capability, and knowledge
synthesis modules may remain temporarily as compatibility code, but the
default runtime must not call them. Knowledge loaders, the registry, executor,
and HTTP contracts remain reusable boundaries.
