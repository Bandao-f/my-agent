# Tasks: Remote MCP Actions And Platform Knowledge

## Specification And Tests

- [x] Define proposal-only tools, confirmation authority, secret boundaries,
  MCP allowlisting, failure semantics, and knowledge-source exclusions.
- [ ] Add tests for MCP JSON-RPC discovery/call validation and secret-safe
  errors.
- [ ] Cover `initialize`, negotiated protocol version, initialized
  notification, matching JSON-RPC IDs, `tools/list`, pinned schema drift,
  extra/missing tools, malformed/oversized responses, redirect denial,
  timeout, HTTP errors, and invalid structured output.
- [ ] Add tests for action expiry, cross-session denial, cancellation, replay,
  and concurrent double confirmation.
- [ ] Add graph and API tests proving a proposal performs no MCP call and a
  later explicit confirmation performs exactly one call.
- [ ] Add frontend checks proving passwords and returned keys are not persisted.
- [ ] Seed passwords, cookies, bearer/confirmation tokens, and API keys, then
  scan model messages, validation errors, traces, logs, browser storage,
  snapshots, and fixtures to prove they are redacted or absent.
- [ ] Add a forced-interleaving MCP server test proving concurrent registrations
  use separate login cookies and user IDs.

## MCP And Action Runtime

- [ ] Implement the fixed `https://bandao-ai.com/mcp` client and allow only
  `register_bandao_account`; keep the bearer token in a server `SecretStr`,
  disable redirects/retries, and validate protocol discovery before calls.
- [ ] Implement the proposal tool, pending-action store, coordinator, and
  server-owned confirmation execution path.
- [ ] Keep `ToolExecutor` read-only and redact validation inputs.
- [ ] Wire optional MCP settings, composition, session cookie, confirmation and
  cancellation API endpoints, no-store responses, and bounded rate limits.
- [ ] Bind pending actions to a secure host-only HttpOnly/SameSite cookie,
  hashed 256-bit confirmation token, five-minute TTL, and a transactional
  single-use claim; store no password or one-time result secret.
- [ ] Ensure only the confirmation endpoint accepts the password, inject
  `confirm=true` server-side, make exactly one remote attempt, and return the
  API key only in the first no-store response.
- [ ] Extend the unified graph to produce pending actions without executing
  side effects or exposing secrets to the model.

## Browser Experience

- [ ] Render the confirmation card and password field outside conversation
  history.
- [ ] Add confirm/cancel behavior, one-time key reveal/copy, error states, and
  immediate password clearing.
- [ ] Add factual guidance that passwords and API keys do not belong in chat.

## Public Knowledge

- [x] Materialize platform overview, API/account usage, integrations, and
  current product-tool facts into approved Markdown.
- [x] Split the corpus into overview, technical boundaries, clients/tools, MCP,
  live-reference, and troubleshooting documents with stable IDs and sections.
- [x] Update the manifest and maintenance guidance with source allow/deny rules
  and dynamic-fact handling.
- [x] Add sidecar metadata for stable ID, topic, provenance paths,
  source/content revision, content version, aliases, summary, last-reviewed
  date, verification status, and live links; keep manifest string entries
  backward compatible.
- [x] Build a deterministic staged materialization/validation flow that scans
  secrets and private paths before atomically publishing a changed revision.
- [x] Record the successful 2026-07-27 live checks with dated verification
  status; distinguish endpoint reachability from registration execution and do
  not manufacture prices, quotas, per-Key access, or uptime guarantees.
- [x] Add retrieval probes/tests for Bandao API, account, Key, Codex, Claude
  Code, OpenClaw, image, video, pricing, and model-list questions.
- [x] Add negative retrieval/answer cases for current values without live
  evidence, internal costs/channels/accounts, credentials, admin APIs, and
  unsupported New API behavior.
- [x] Curate source-only `bandao-admin` and `bandao-monitor` engineering facts
  without ingesting their data directories, live values, or operations detail.
- [x] Distinguish `verified_source_only` from online verification and allow an
  empty live-link list only for that status.
- [x] Correct source-audit findings for fixed Agent registration grouping,
  Key-level model visibility, best-effort video flow control, and browser data
  handling.

## Verification And Deployment

- [ ] Run focused tests, full pytest, Ruff, compile, frontend syntax/security
  checks, knowledge validation, and strict OpenSpec validation.
- [ ] Fix and redeploy the MCP so every registration owns an isolated
  `BandaoClient` cookie jar before public traffic reaches registration; an
  Agent-side serialization lock is not sufficient as the permanent fix.
- [ ] Rotate the MCP bearer token before production use and place it only in
  server environments.
- [ ] Deploy without replacing unrelated containers or Nginx locations, then
  verify health, proposal-without-call, explicit confirmation, replay denial,
  and unchanged knowledge/chat behavior.
- [ ] Perform no real registration in automated tests. After all gates pass,
  run at most one production smoke registration only with explicit user
  authorization and verify the API key appears once and no retry occurs.
