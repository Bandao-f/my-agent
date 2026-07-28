# Request Flow

1. `app/api/server.py` validates the HTTP body, applies request and concurrency limits, and assigns a request ID.
2. `app/api/service.py` converts the HTTP DTO into a domain `Question`.
3. `AgentRuntime` builds bounded conversation context. Client-provided user and assistant history retains its role but is marked as untrusted context.
4. `ToolUsingAgentGraph` sends the persona, compact public-topic catalog, bounded history, current question, and every request-allowed registered tool schema to `gpt-5.6-sol`.
5. A response without tool calls is the final answer. Greetings, capability questions and ordinary conversation can finish here with zero knowledge access.
6. Native tool calls pass through the server allowlist, Pydantic schema, timeout, duplicate, call/round/output budget, and current-turn ID-lineage checks.
7. Every call receives a matching bounded `ToolMessage`, including validation errors and policy rejections. The same `gpt-5.6-sol` transcript then decides whether to search differently, open a disclosed section, call another registered tool, or finish.
8. Successful knowledge observations shown to the model contribute deduplicated public `sources`. Final claim/citation verification remains deferred, so `grounded` stays false.
9. The application maps the domain `Answer` to the existing website response contract.

## Model Roles

| Role | Default | Output |
| --- | --- | --- |
| Main Agent | `gpt-5.6-sol` | Direct answer or native registered-tool calls, then final answer in one transcript |

Request modes remain accepted as prompt-level compatibility preferences; they do not select a second model or a fixed code branch. Response `mode` reflects actual knowledge-tool use.

## Execution Boundaries

- The knowledge action allowlist contains only `list_knowledge_topics`, `search_public_knowledge`, `get_document_outline`, and `open_public_knowledge`.
- Every tool has a registered Pydantic argument schema and is read-only. Unknown names, malformed arguments, arbitrary paths, and URLs are rejected rather than dynamically executed.
- The graph bounds model rounds and total tool calls. Search and open schemas separately bound result count, evidence/section IDs, and opened characters.
- The active public manifest and revision-aware IDs remain the disclosure boundary even while final answer validation is deferred.
- Tool budgets reserve one final call to the same model with tools disabled, so the runtime finishes from observations already collected instead of inventing a server-side answer.

## Deferred Verification

The current unified path does not verify every generated claim against an exact quote and does not yet enforce timeline/list coverage. Returned `sources` identify public evidence actually shown to the main model. Knowledge answers return `grounded: false` while keeping those sources, so selected context is not mistaken for a claim-level correctness guarantee.

## Failure Contract

- Missing server-side model configuration returns `503 model_not_configured`.
- Provider timeouts and rate limits keep stable error codes.
- Missing or insufficient personal evidence is returned to the main model as tool data; its natural answer remains HTTP 200 with `grounded: false`.
- An unknown capability or tool cannot be imported dynamically; registry lookup fails closed.
