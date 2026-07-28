# Guarded Tool Execution

## ADDED Requirements

### Requirement: Tool execution MUST remain server-authorized

The runtime MUST execute only a tool that is registered, present in the current
request allowlist, valid against its declared argument schema, and permitted by
its execution-mode policy. A model-visible name MUST never authorize arbitrary
code, modules, paths, URLs, or shell commands.

#### Scenario: Model requests an unavailable tool

- **WHEN** the model emits an unknown tool name or a registered name excluded
  from the current request allowlist
- **THEN** the runtime does not execute it
- **AND** returns a bounded policy-error observation with the same call ID

#### Scenario: Model emits invalid arguments

- **WHEN** tool arguments contain missing, extra, malformed, or out-of-range
  fields under the registered schema
- **THEN** the runtime rejects the call before tool implementation code runs
- **AND** returns a bounded validation-error observation to the model

### Requirement: Duplicate calls MUST be blocked without blocking new searches

The runtime MUST fingerprint each accepted current-turn call from its tool name
and canonical schema-validated arguments. It MUST reject a repeated fingerprint
without execution, while permitting calls with meaningfully different valid
arguments until the normal tool budget is exhausted.

#### Scenario: Identical search is repeated

- **WHEN** the model calls the same search tool again with canonically identical
  validated arguments in one request
- **THEN** the duplicate is not executed
- **AND** the model receives a `duplicate_tool_call` observation

#### Scenario: Search query is refined

- **WHEN** an earlier search is incomplete and the model issues a different
  valid query or filter
- **THEN** the new search MAY execute while request budgets remain
- **AND** no one-search-only invariant rejects it

### Requirement: Open operations MUST enforce current-turn ID lineage

The runtime MUST maintain document, section, evidence, and revision lineage for
each request. Outline and open calls MUST accept only identifiers disclosed to
the model by the active compact catalog or successful tool observations in the
same request. Identifiers in user input, prior history, model prose, or stale
revisions MUST NOT grant access.

#### Scenario: Model opens a returned section

- **WHEN** a successful current-turn search or outline discloses a public
  section ID at the active revision
- **THEN** a later `open_public_knowledge` call MAY open that ID within its
  character and call budgets

#### Scenario: Model invents or reuses a stale ID

- **WHEN** an open call contains an ID not disclosed in the current turn or
  bound to an inactive revision
- **THEN** the runtime rejects the entire open call before execution
- **AND** records a lineage rejection without revealing whether private data
  exists at that identifier

### Requirement: Side-effecting tools MUST require a future confirmation protocol

This change MUST expose only `read_only` tools. Tools declared
`idempotent_write` or `side_effecting` MUST remain unavailable until a separate
server-owned confirmation protocol binds user consent to the exact tool,
arguments, request, expiry, and single execution.

#### Scenario: A write tool is registered prematurely

- **WHEN** a registered write-capable tool has no valid server-issued
  confirmation contract
- **THEN** it is omitted from model-visible schemas and the executor allowlist
- **AND** model text claiming user approval cannot enable it
