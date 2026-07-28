## ADDED Requirements

### Requirement: Model calls can only propose remote side effects

The system SHALL expose Bandao registration to the model as a proposal-only
tool and SHALL NOT execute the MCP call during the model turn.

#### Scenario: Model proposes account registration

- **WHEN** the model calls `start_bandao_account_registration` with valid
  non-sensitive arguments
- **THEN** the system returns a pending action to the client
- **AND** performs zero remote MCP calls
- **AND** does not ask the model to provide or observe a password

#### Scenario: Side-effect tool reaches the ordinary executor

- **WHEN** any caller submits a `side_effecting` tool to `ToolExecutor`
- **THEN** the executor rejects it even if its name is otherwise allowlisted

### Requirement: Remote MCP access is fixed and allowlisted

The system SHALL call only the configured HTTPS endpoint and the exact
`register_bandao_account` tool after validating its discovered schema.

#### Scenario: Compatible registration tool is discovered

- **WHEN** `tools/list` returns the allowlisted tool with the required raw MCP
  arguments
- **THEN** the server may issue one `tools/call` after user confirmation
- **AND** injects password and literal `confirm=true` server-side

#### Scenario: Remote tool list is incompatible

- **WHEN** the server omits, renames, or changes the required registration tool
- **THEN** registration fails closed without invoking another remote tool

### Requirement: Secrets do not cross the model boundary

The system SHALL keep the MCP bearer token, password, and created API key out
of model messages, traces, validation diagnostics, and conversation storage.

#### Scenario: Registration succeeds

- **WHEN** the MCP returns public account fields and an API key
- **THEN** only the explicit confirmation response contains the API key
- **AND** the model receives no post-execution observation
- **AND** the response is marked non-cacheable

