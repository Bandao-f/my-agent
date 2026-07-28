# Progressive Agent Runtime

## ADDED Requirements

### Requirement: The Agent MUST plan a turn before selecting knowledge actions

The runtime MUST call the configured planner model with the current question,
bounded conversation context, and a compact public knowledge catalog. The
planner output MUST be schema-validated and MUST include a route, a standalone
query when knowledge is needed, an answer scope, and bounded actions.

#### Scenario: Casual conversation does not search knowledge

- **WHEN** a visitor sends a greeting or a general non-personal question in
  `auto` mode
- **THEN** the planner selects `chat`
- **AND** the runtime invokes no knowledge search or document-open operation

#### Scenario: A follow-up is rewritten with conversation context

- **WHEN** the visitor asks “不是某一段，我问的是完整工作履历” after asking
  about work history
- **THEN** the planner returns a standalone query representing the complete
  work timeline
- **AND** the runtime does not depend on a fixed follow-up marker list

### Requirement: Knowledge turns MUST use a bounded action loop

The runtime MUST execute only registered actions, MUST validate action
arguments before execution, and MUST stop after configured round, timeout,
output-size, and duplicate-call budgets.

#### Scenario: Search then disclose a section

- **WHEN** a knowledge plan requests public knowledge
- **THEN** the runtime performs one bounded search and returns snippets with
  stable evidence and provenance IDs
- **AND** it MAY open only IDs returned by that search when the answer scope
  requires more detail

#### Scenario: Invalid or unregistered action fails closed

- **WHEN** a planner emits an unknown action, a private source ID, an arbitrary
  filesystem path, or an argument outside its schema
- **THEN** the runtime executes no such action
- **AND** records a rejection reason in the turn trace

### Requirement: The planner MUST NOT import or select arbitrary code

All executable operations MUST come from an explicit registry with a declared
argument schema, execution mode, resource key, and timeout. Model output MUST
never name a Python module or invoke an unregistered tool.

#### Scenario: Read-only public tools are available

- **WHEN** the planner requests `search_public_knowledge` or
  `open_public_knowledge`
- **THEN** the registry validates and executes the corresponding read-only
  implementation
- **AND** the tool result is returned as untrusted data for the next planning
  step
