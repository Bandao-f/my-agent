# Unified Agent Runtime

## ADDED Requirements

### Requirement: One main Agent model MUST own tool choice and final response

The default runtime MUST use `gpt-5.6-sol` as the main Agent model. The same
model MUST decide whether to answer directly, call an allowed tool, call
additional tools after observing results, or return the final response. The
default path MUST NOT require a separate intent classifier, planner route,
preliminary retrieval, route-specific answer capability, or post-tool
synthesis model.

#### Scenario: Capability question is answered directly

- **WHEN** a visitor asks “你可以做啥”
- **THEN** the main Agent returns a natural description of its available role
  and capabilities
- **AND** no knowledge tool is invoked merely to classify the question
- **AND** no fixed insufficient-knowledge response replaces the model answer

#### Scenario: Personal question uses progressive disclosure

- **WHEN** a visitor asks for a personal fact that requires public material
- **THEN** the main Agent MAY call search, observe its snippets, and open only
  the sections needed for the answer
- **AND** the same model produces the final response from the accumulated
  conversation and observations

### Requirement: The first Agent turn MUST contain complete allowed context

The runtime MUST provide the main Agent with server-authored persona and policy,
a compact active public-knowledge catalog, bounded role-preserving conversation
history, the current user message, and every registered tool schema allowed for
the current request. The model-visible schema set and executor allowlist MUST
be derived from the same request policy.

#### Scenario: A follow-up depends on earlier conversation

- **WHEN** a visitor asks a referential follow-up after discussing work history
- **THEN** the model receives the bounded prior user and assistant turns in
  their original roles
- **AND** it can choose a standalone search query without a hand-written
  follow-up phrase rule

#### Scenario: A new read-only tool is registered and allowed

- **WHEN** a read-only tool is present in the registry and current request
  allowlist
- **THEN** its complete name, description, and JSON argument schema are bound
  to the first main-model invocation
- **AND** no graph branch is required for the model to select it

### Requirement: Native tool calls and observations MUST share one transcript

The model adapter MUST preserve each native assistant tool call and provider
call ID. The runtime MUST append the assistant call message and one matching
bounded tool-result message before asking the same model to continue. Tool
output MUST be marked as untrusted data.

#### Scenario: Search result is returned to the Agent

- **WHEN** the model emits a valid `search_public_knowledge` call
- **THEN** the runtime appends the original assistant tool call
- **AND** appends a tool result whose `tool_call_id` matches that call
- **AND** the next `gpt-5.6-sol` invocation sees both messages

#### Scenario: Search returns no matches

- **WHEN** an allowed knowledge search returns an empty result
- **THEN** the empty observation is returned to the main Agent
- **AND** the Agent MAY issue a distinct search or answer that the public
  material does not contain the information
- **AND** the server MUST NOT emit a fixed factual fallback in place of the
  model

### Requirement: Bounded execution MUST still end through the main Agent

The runtime MUST enforce configured model-round, tool-call, per-tool timeout,
tool-output, and final-answer budgets. When no further tool call can be
accepted, it MUST give the same model one reserved final turn with tools
disabled and the observations already available.

#### Scenario: Tool-call budget is exhausted

- **WHEN** the model requests another tool after the configured tool-call
  budget is consumed
- **THEN** that call is not executed and a bounded rejection observation is
  appended
- **AND** the same model receives a final no-tools invocation and returns the
  best response possible from available context

#### Scenario: Final model call fails

- **WHEN** the reserved final invocation times out or the provider fails
- **THEN** the runtime returns the existing stable provider error behavior
- **AND** it does not construct an unsupported personal answer
