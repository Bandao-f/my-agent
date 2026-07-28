# Tasks: Unified Tool-Using Agent Loop

## Phase 0: Lock behavior with tests

- [x] Add a scripted tool-calling model fake that records messages and bound
  schemas and can emit assistant text, native calls, malformed calls, and
  provider failures across multiple rounds.
- [x] Add failing tests proving that “你可以做啥” and a greeting finish in one
  main-model round with zero knowledge calls and no fixed fallback text.
- [x] Add failing tests for personal search -> observation -> optional open ->
  final answer, preserving provider call IDs and message order.
- [x] Add failing tests proving the model receives bounded role-preserving
  history, the compact active catalog, all request-allowed tool schemas, and
  each bounded tool observation.
- [x] Add failing tests for empty results, distinct retry searches, duplicate
  rejection, current-turn open/outline ID lineage, timeout, invalid arguments,
  tool-call budget, model-round budget, and total tool-output budget.

## Phase 1: Native model protocol

- [x] Add provider-neutral assistant-response and native tool-call contracts,
  including call ID, name, JSON arguments, assistant content, finish metadata,
  and the messages needed for a subsequent tool-result turn.
- [x] Extend `ChatModel` and `UnavailableChatModel` with a tool-aware completion
  method while keeping existing compatibility methods temporarily importable.
- [x] Implement the LangChain adapter with request-scoped
  `ChatOpenAI.bind_tools(...)`, `AIMessage.tool_calls`, and matching
  `ToolMessage` conversion; preserve structured content blocks and normalize
  provider errors through the existing error contract.
- [x] Unit-test native-call translation, empty final content, malformed
  arguments, multiple calls, call-ID preservation, and no-tool final answers.

## Phase 2: Unified Agent loop

- [x] Implement a `ToolUsingAgentGraph` that sends persona, compact catalog,
  bounded history, current question, and all allowed tool schemas to
  `gpt-5.6-sol` on the first round.
- [x] Append every assistant tool-call message and every matching bounded tool
  result to the same transcript before invoking that model again.
- [x] Finish directly on a non-empty response with no tool calls; do not call a
  route-specific chat service, knowledge synthesis service, or fixed
  insufficient-knowledge fallback.
- [x] Track actual knowledge tool use and evidence shown to the model, then map
  final text, mode, sources, and deferred grounding into `AgentTurnResult`.
- [x] Deliver empty results and tool errors to the model as structured
  observations so it can retry with a distinct call or answer naturally.

## Phase 3: Server-owned execution boundaries

- [x] Derive the model-visible schema list and executor allowlist from the same
  request-scoped intersection of registered tools and policy.
- [x] Validate names and arguments before execution, reject non-read-only tools
  in this slice, and keep per-tool timeout enforcement in `ToolExecutor`.
- [x] Canonicalize validated tool name/arguments for duplicate protection while
  allowing distinct knowledge searches within the configured call budget.
- [x] Track document, section, evidence, and revision lineage per request;
  permit outline/open only for IDs disclosed to the model in that current turn.
- [x] Enforce model-round, tool-call, total tool-output, per-observation, and
  final-answer budgets. On exhaustion, reserve one last same-model invocation
  with tools disabled and a machine-authored budget observation.
- [x] Add bounded structured trace events for decisions and rejections without
  logging secrets, hidden prompts, full history, or unrestricted bodies.

## Phase 4: Composition and compatibility

- [x] Change the runtime factory and application bootstrap to compose one
  `gpt-5.6-sol` main Agent model, the shared `ToolRegistry`/`ToolExecutor`, and
  the unified graph as the default production path.
- [x] Prove with composition tests that the mandatory `gpt-5.4-mini` planner,
  fixed route branches, preliminary search, and separate final synthesis are
  not invoked by the default path.
- [x] Keep `/api/agent/chat` and `/api/v1/chat` request compatibility and return
  `answer`, actual-use `mode`, `grounded=false`, public `sources`, and
  `request_id` for all successful responses.
- [x] Keep old modules only where imports still require them; mark rollback as
  a composition concern and do not maintain two orchestration paths inside the
  unified graph.

## Verification

- [x] Run the focused model-adapter, loop, tool-boundary, lineage, and API
  contract tests.
- [x] Run the full pytest suite, Ruff, compile checks, frontend checks, and
  strict OpenSpec validation.
- [ ] Run real-model local smoke cases for capability question, greeting,
  work-history follow-up, project detail requiring open, empty public evidence,
  and a distinct-query retry; inspect traces for actual tool use and budgets.
- [x] Confirm no API key, credential, private path, hidden prompt, or unrelated
  regional-statistics content is present in model-visible schemas, traces,
  responses, or repository fixtures.
- [x] Do not deploy to production until the user explicitly confirms after the
  local results are reported.
