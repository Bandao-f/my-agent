# Runtime Compatibility

## MODIFIED Requirements

### Requirement: The public chat API MUST remain compatible during migration

The existing `/api/agent/chat` and `/api/v1/chat` endpoints MUST continue to
accept the current request shape and return `answer`, `mode`, `grounded`,
`sources`, and `request_id`. New planner and tool traces MUST remain internal
unless an explicit diagnostics contract is added.

#### Scenario: Existing web client receives a knowledge answer

- **WHEN** the website sends its current chat payload
- **THEN** the API returns the existing response fields without requiring a
  frontend migration
- **AND** selected public sources remain renderable while claim-level
  verification is deferred

#### Scenario: A planner or tool fails

- **WHEN** a planner provider times out or a registered tool returns an error
- **THEN** the API returns the existing stable error/boundary behavior
- **AND** internal trace records the failure without exposing secrets
