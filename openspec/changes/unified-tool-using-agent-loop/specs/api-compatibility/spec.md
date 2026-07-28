# Public API Compatibility

## ADDED Requirements

### Requirement: Existing chat clients MUST remain compatible

The `/api/agent/chat` and `/api/v1/chat` endpoints MUST continue accepting the
existing request contract and returning `answer`, `mode`, `grounded`,
`sources`, and `request_id`. Native tool-call messages, schemas, observations,
budgets, and internal traces MUST remain server-side unless a separate
diagnostics contract is explicitly introduced.

#### Scenario: Existing website receives a direct answer

- **WHEN** the website sends its current chat payload and the Agent uses no
  knowledge tool
- **THEN** it receives a non-empty `answer`, `mode=chat`, `grounded=false`, an
  empty source list, and the existing request ID shape
- **AND** no frontend migration is required

#### Scenario: Existing website receives a knowledge-assisted answer

- **WHEN** the Agent uses public knowledge tools and returns a final answer
- **THEN** the website receives `mode=knowledge`, `grounded=false`, and the
  deduplicated renderable public sources shown to the model
- **AND** native provider call IDs and raw tool observations are not exposed

### Requirement: Failures MUST preserve stable public boundaries

Provider failures and unrecoverable runtime errors MUST use the existing public
error contract. Tool validation, policy, timeout, duplicate, and lineage
failures SHOULD be returned to the main model as bounded observations when a
final response remains possible, without disclosing secrets or private-source
existence.

#### Scenario: One tool call is rejected but the Agent can continue

- **WHEN** a requested tool call violates schema, duplicate, budget, or lineage
  policy and a final model round remains
- **THEN** the browser does not receive raw internal exception details
- **AND** the Agent can answer from the bounded rejection and prior context

#### Scenario: Model provider is unavailable

- **WHEN** the main model cannot produce a final response
- **THEN** the endpoint returns the established provider error status and code
- **AND** no hard-coded personal fact is returned as a substitute
