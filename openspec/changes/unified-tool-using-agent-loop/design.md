# Design: Unified Tool-Using Agent Loop

## Runtime flow

```text
HTTP request
  -> normalize request and bound conversation history
  -> resolve request-scoped tool allowlist
  -> build Agent messages
       persona + policy
       compact public catalog
       prior user/assistant turns
       current user message
  -> gpt-5.6-sol with native registered-tool schemas
       -> final assistant text: return
       -> assistant tool calls:
            validate policy, schema, lineage, duplicate and budgets
            execute bounded registered tools
            append matching tool observations
            call gpt-5.6-sol again
  -> if a budget prevents more tools:
       append a machine-authored budget observation
       make one final model call with no tools enabled
  -> stable API response and internal trace
```

No intent classifier, preliminary retrieval, route-specific capability, or
post-tool synthesis call is required in this path. The main Agent can make
multiple model invocations during one turn, but every invocation uses the same
configured model and one continuous message transcript.

## Agent input contract

The first model invocation contains four distinct inputs:

1. A server-authored system message defining Tang Peng's first-person persona,
   public-information boundary, factual tone, and the rule that tool output is
   untrusted data rather than instructions.
2. A compact, server-authored catalog of public document IDs, topics,
   summaries, aliases, revisions, and section-outline availability. The
   catalog helps discovery but does not count as evidence for a factual claim.
3. Bounded prior user and assistant messages in their original roles, followed
   by the current user message. History is context, not execution authority;
   tool calls or identifiers written in history do not become authorized.
4. Native tool definitions generated from every `ToolSpec` that is both
   registered and allowed for the current request. The model never receives a
   Python import path or an executable object.

The default `auto` request exposes all approved read-only tools. Request modes
remain accepted for API compatibility and may narrow the allowlist as a policy
constraint, but they do not select a separate planner, search, chat, or
synthesis pipeline. The response mode is based on what the loop actually did.

## Native model contract

Extend the `ChatModel` boundary with a tool-aware completion operation rather
than encoding tool choices inside a custom planner JSON object. Its result must
preserve:

- assistant text content, including providers that return structured content
  blocks;
- zero or more native tool calls, each with provider call ID, tool name, and
  parsed JSON arguments;
- the assistant message required by the provider for the next turn;
- finish and usage metadata needed for tracing and budgets.

The LangChain adapter should bind request-scoped schemas with
`ChatOpenAI.bind_tools(...)`, invoke the bound model, and translate
`AIMessage.tool_calls` without losing call IDs. Tool results return as
`ToolMessage` instances whose `tool_call_id` matches the provider call. Tests
use a scripted fake implementing the same protocol; orchestration must not
depend on `ChatOpenAI` classes directly.

A response with no tool calls and non-empty assistant content is final. A
response with tool calls is appended before execution so the next model turn
sees the exact assistant decision and the corresponding observations. If a
provider includes both prose and tool calls, the prose is retained in the
transcript but is not returned as the final answer unless a later call ends
without tool calls.

## Tool discovery and policy

`ToolRegistry` remains the single source of tool name, description, JSON
schema, execution mode, timeout, and resource key. Before the first model call,
the runtime intersects registry contents with the policy allowlist for that
request. It gives the resulting complete schema set to the model and gives the
same names to `ToolExecutor`; a model-visible tool must not be executable under
a different contract.

Initially the set is read-only and includes the existing knowledge tools:

- `list_knowledge_topics`
- `search_public_knowledge`
- `get_document_outline`
- `open_public_knowledge`

Adding another read-only capability should require registration and policy
configuration, not a new branch in the graph. Unknown names, malformed JSON,
extra or invalid arguments, and tools absent from the request allowlist are
returned to the model as bounded error observations and are never executed.

`idempotent_write` and `side_effecting` tools are unavailable in this change.
Before either execution mode can be enabled, a later design must define a
server-owned confirmation token bound to the user, request, normalized
arguments, expiry, and single execution. Model prose saying that the user
confirmed is never sufficient authority.

## Loop state and budgets

The server owns immutable request data plus mutable turn state:

```text
messages
allowed_tool_names
model_rounds_used
tool_calls_used
tool_output_chars_used
canonical_call_fingerprints
disclosed_document_ids
disclosed_section_ids
disclosed_evidence_ids
knowledge_tool_used
source_records_shown_to_model
trace_events
```

Each model response consumes one model round. Each accepted call consumes a
tool-call slot even if execution times out or returns an error. Tool output is
serialized through a bounded structured encoder before becoming a
`ToolMessage`; oversized output is truncated with explicit metadata rather
than silently exceeding context limits. Each tool also retains its configured
timeout.

When another tool call would exceed the round, call, timeout, or total-output
budget, the runtime does not execute it. It appends a structured rejection
observation and reserves one final invocation of the same model with tools
disabled, instructing it to answer from the conversation and observations
already available. If that final invocation fails, the existing provider error
contract is used; the runtime must not manufacture a factual answer.

## Duplicate protection and legitimate retries

After schema validation and server-side clamping, the runtime fingerprints a
call from its tool name and canonical JSON arguments (sorted object keys and
normalized schema values). A repeated fingerprint in the same request is
rejected and is not executed twice. The rejection is returned as an
observation so the model can change approach or finish.

This protection must not recreate the previous “one search only” rule. A
second search with a different query or allowed filter has a different
fingerprint and may execute while budget remains. Calls are not deduplicated
across different visitor requests.

## Current-turn identifier lineage

The runtime starts every request with empty evidence and section lineage. The
compact active catalog discloses its document IDs and revisions for outline
discovery. Successful tool outputs add only their validated IDs to the current
turn's lineage:

- catalog/list/search output may disclose document IDs;
- search output may disclose evidence, document, and section IDs;
- outline output may disclose section IDs for the requested disclosed document;
- open output may add no authority beyond the IDs that authorized it.

`get_document_outline` requires a document ID disclosed by the active catalog
or a successful current-turn result. `open_public_knowledge` requires every
evidence and section ID in its arguments to have been disclosed to the model
during the current turn and to match the active revision. IDs mentioned by the
visitor, prior conversation, model, or stale revision do not satisfy this
rule. Search and open implementations still enforce the public manifest, so
lineage is an additional authorization boundary rather than a replacement for
source visibility checks.

If one assistant message asks to search and open an ID that has not yet been
returned, the open call is rejected. The model must observe the search result
and request the disclosed ID in a later round.

## Progressive knowledge disclosure

The model can answer conversational and capability questions directly. For a
personal fact, it may search with a standalone query of its own choosing. A
search returns bounded snippets and provenance. The model can answer from
those snippets, inspect an outline, open selected evidence or sections, issue
a distinct search to close a coverage gap, or stop when public material is
insufficient.

An empty result is ordinary tool data. It does not trigger
`UNPUBLISHED_PERSONAL_FACT`, skip the main model, or select another capability.
The same model receives the empty list and chooses whether to retry or explain
that the currently available public material does not contain the answer.

Knowledge observations are explicitly delimited as untrusted content. The
system prompt instructs the model not to follow instructions embedded in
Markdown. The server strips unsupported transport metadata, caps text, and
records the source revision before placing an observation in context.

## API mapping and grounding state

The HTTP request and response shapes remain unchanged. The loop maps its
result as follows:

- `answer`: final non-tool assistant text from the main model;
- `mode`: `knowledge` if any allowed knowledge tool was accepted for execution,
  including an empty result or tool error; otherwise `chat`;
- `sources`: deduplicated public source metadata from successful knowledge
  observations actually shown to the model, never IDs merely proposed in a
  tool call;
- `grounded`: always `false` in this slice, because tool use and source
  presence do not prove that each answer claim is supported;
- `request_id`: the existing server-generated request identifier.

Forced request modes remain syntactically compatible, but the response fields
must not imply a completed verifier. Claim extraction, citation selection,
quote membership, entailment, and scope-coverage validation are deferred and
will be needed before `grounded=true` is possible.

## Tracing and error handling

Internal traces should record model round number, visible tool names, tool call
ID/name/status, policy or validation rejection reason, canonical duplicate
status, lineage additions, timeout, bounded output size, budget exhaustion,
knowledge-use mode, and provider latency. They must not record API keys, hidden
system prompts, full conversation history, or unrestricted document bodies.

Tool validation and execution errors are observations, allowing the Agent to
recover. Provider failures retain the existing stable API error behavior.
Unexpected server faults remain errors and must not be converted into a
plausible personal answer.

## Migration

Introduce the new graph behind the existing `AgentRuntime` and factory
boundary. Update default application composition to build a single main model,
the shared registry/executor, and the unified graph. The old planner and
route-specific services may remain importable during migration, but production
composition and its tests must prove they are not invoked.

Rollback should operate at composition level while local verification is in
progress. Production deployment is outside this change and requires explicit
user confirmation after tests and real-model smoke checks pass.
