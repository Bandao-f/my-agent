## ADDED Requirements

### Requirement: Confirmation is server-issued and session-bound

Each pending action SHALL be bound to an HttpOnly browser session, an opaque
action ID, a confirmation token digest, canonical non-sensitive arguments, and
an expiry.

#### Scenario: Matching visitor confirms before expiry

- **WHEN** the same browser session submits the matching action and token with
  a valid password before expiry
- **THEN** the server atomically claims and executes the action once

#### Scenario: Another session attempts confirmation

- **WHEN** a different session submits a valid action ID and token
- **THEN** the server rejects the request
- **AND** performs zero MCP calls

#### Scenario: Confirmation is replayed

- **WHEN** an already claimed, completed, failed, cancelled, or expired action
  is submitted again
- **THEN** the server rejects the replay
- **AND** never returns the previous API key

### Requirement: Password entry stays outside chat

The confirmation UI SHALL collect the password in a dedicated password field
and SHALL clear it after submission.

#### Scenario: Visitor confirms registration

- **WHEN** the visitor enters a password and clicks the confirmation command
- **THEN** the password is sent only to the confirmation endpoint
- **AND** it is absent from the browser message array and local storage

#### Scenario: Visitor cancels registration

- **WHEN** the visitor clicks cancel
- **THEN** the pending action becomes non-executable
- **AND** no password or MCP request is required

### Requirement: Ambiguous remote outcomes are not retried

The system SHALL treat a dispatched registration timeout or connection loss as
an unknown outcome and SHALL NOT automatically retry it.

#### Scenario: Remote request times out after dispatch

- **WHEN** the MCP result cannot be determined
- **THEN** the action is consumed
- **AND** the visitor is told to check the account before creating another one

