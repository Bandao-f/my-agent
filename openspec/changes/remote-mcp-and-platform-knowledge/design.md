# Design: Remote MCP Actions And Platform Knowledge

## Execution Flow

```text
visitor asks to register
  -> gpt-5.6-sol chooses start_bandao_account_registration(username)
  -> server validates only non-sensitive proposal arguments
  -> PendingActionStore creates session-bound, expiring, single-use action
  -> API returns confirmation card; MCP has not been called
  -> visitor enters password in the card and clicks confirm
  -> confirmation endpoint atomically claims the action
  -> server-side handler injects password and confirm=true
  -> fixed HTTPS MCP client validates tools/list and calls one allowlisted tool
  -> confirmation response returns public result fields and one-time API key
```

The model owns intent and tool selection. The server owns execution authority.
The deterministic confirmation response is a safety boundary, not an intent
classifier.

## Proposal Tool

The model-visible tool is `start_bandao_account_registration`, not the raw MCP
tool. Its schema contains `username`, optional `aff_code`, and the allowlisted
default group. Its description tells the model never to request a password in
chat because the web confirmation card collects it separately.

The proposal schema has `additionalProperties=false` and contains no
`password` or `confirm` property. The raw `register_bandao_account` schema is
never sent to the model.

The unified graph exposes the fixed local proposal tool in addition to
read-only tools. The proposal is validated and converted into a pending action
instead of being passed to the remote adapter. The actual
`register_bandao_account` adapter remains `side_effecting`, is not model
visible, and cannot be called by `ToolExecutor` even if its name is supplied in
an allowlist.

## Confirmation Authority

The API issues a 256-bit opaque, host-only production cookie named
`__Host-bandao_agent_session` with `Secure`, `HttpOnly`, `SameSite=Strict`, and
`Path=/`. A pending action is bound to the hashed session identity, its
canonical non-sensitive arguments, a random action ID, a separately generated
256-bit confirmation token digest, and a short TTL (five minutes by default).
The store contains neither plaintext session/token values nor any password.

Confirmation uses a transactional compare-and-set to change `pending` to
`executing` before network I/O. The same session and confirmation-token digest
must match and the TTL must still be valid. Exactly one concurrent claimant can
succeed. The action cannot be reclaimed after success, failure, timeout,
cancellation, or replay. Network timeouts are reported as an unknown result
and are not automatically retried.

The audited MCP HTTP server currently shares one `BandaoClient` across
requests, while that client owns the mutable login-cookie map used by token
operations. Concurrent registrations can therefore interleave accounts. The
MCP service must create an isolated `BandaoClient` and cookie jar per tool call
and pass a forced-interleaving concurrency test before production enablement.
An Agent resource lock may serialize calls from this process as temporary
defense in depth, but it does not protect other callers or replicas and cannot
replace the MCP-side repair.

## Secret Boundary

- The MCP bearer token is a `SecretStr` loaded only from the server `.env`.
- Passwords exist only in the confirmation request and the immediate MCP call.
- The pending store never contains passwords.
- The adapter consumes `structuredContent` and does not forward the MCP text
  block, which duplicates the API key.
- The API key is returned once in `one_time_secret`; it is not stored in the
  action record, conversation, trace, or browser local storage.
- Confirmation responses set `Cache-Control: no-store` and `Pragma: no-cache`.
- Chat responses containing a confirmation token use the same no-store policy.
- Pydantic validation diagnostics omit raw input values.

## MCP Adapter

The production endpoint is the fixed constant `https://bandao-ai.com/mcp` and
the only allowed remote tool is `register_bandao_account`. Tests may inject a
fake transport, but visitors, model output, history, and normal production
settings cannot replace either value. The client disables redirects and all
automatic retries, sends server-only Bearer authentication, bounds response
size and time, validates HTTP and JSON-RPC response IDs, and treats malformed
responses or MCP `isError` results as bounded errors.

Before its first call it performs `initialize`, validates a supported negotiated
protocol version and tools capability, sends `notifications/initialized`, then
uses `tools/list`. It verifies the exact allowlisted name and the pinned raw
schema constraints for username, password, optional referral/group fields,
`confirm=true`, and no extra properties. Additional advertised tools are
ignored; a missing or incompatible target fails closed. The actual call
injects `password` and literal `confirm=true` server-side, requires matching
JSON-RPC IDs, and validates bounded `structuredContent` rather than parsing the
free-form text block.

## API And Browser Contract

Ordinary chat responses are unchanged. A proposal adds an optional
`pending_action` with display-safe summary, field descriptors, expiry, action
ID, and confirmation token. Separate confirm and cancel endpoints require the
session cookie and action token.

The confirm endpoint is the only API that accepts a registration password. It
atomically claims the action before making exactly one remote call. Cancel
atomically invalidates a still-pending action. Neither endpoint asks the model
to interpret confirmation, and replay/status responses cannot recover the API
key. Responses carrying a confirmation token or one-time key set
`Cache-Control: no-store, max-age=0`, `Pragma: no-cache`, and
`Referrer-Policy: no-referrer`.

The browser renders a compact action card. The password field uses
`type=password` and is cleared immediately after submission. The returned key
is shown once with reveal/copy controls and is never added to the message array
or local storage. The composer explicitly tells visitors not to send passwords
or API keys in chat.

## Knowledge Curation

Reviewed candidate evidence includes `bandao-web` frontend and
quick-integration assets, public-facing contracts implemented by
`bandao-server`, the `bandao-mcp` README and implementation, sanitized
component responsibilities from `bandao-admin` and `bandao-monitor`, and the
relevant New API public account/token/pricing/OpenAI-compatible contracts.
Local code may support a curated public fact after review; raw implementation
files are never indexed as public knowledge.
The following stay denied by default: `docs/踩点/**`, `bandao-admin/data/**`,
`bandao-monitor/data/**`, `.env*`, raw operational records and instructions,
cookies, tokens, account exports, and channel-cost values.

Materialized Markdown is split by user question domain: platform overview,
technical boundaries, account/token/API usage, Agent registration, client
integrations, image/video tools, dynamic live references, and privacy/support.
Source-only engineering and operations design is a separate topic so a model
can explain work performed without opening operational data or treating a
repository feature as deployed.
Dynamic model and group data may be materialized only as a generated snapshot
from the fixed public status and pricing endpoints with a visible `synced_at`
and source version. Exact prices, quota, balance, per-Key model access, and
availability remain live facts and are not converted into durable claims.
Every file remains subject to the existing public manifest.

The reviewed corpus uses focused documents for platform overview, technical
boundaries, account/API usage, clients and product tools, Agent/MCP
registration, dynamic live references, and troubleshooting. Keep the manifest
as a backward-compatible string allowlist and use `source-registry.json` as a
sidecar so each platform entry has a stable ID, topic, aliases, summary,
content version, source revision, exact provenance paths, `last_reviewed`,
verification status, and approved public live links.

Documents backed only by reviewed local source use
`verified_source_only`. They keep exact provenance and a review date but may
have an empty live-link list, because attaching an unrelated website URL would
misrepresent the evidence. Online statuses continue to require an approved
HTTPS live link.

Source evidence is ranked as dated live observation, deployed artifact,
reviewed Bandao source at a recorded Git revision, pinned New API public
contract, then README/design intent. Copied upstream code does not prove a
Bandao deployment feature. Local source is cleaned into reviewed factual
Markdown; raw source trees never enter retrieval.

The 2026-07-27 online review verified that the image, video, Codex, Claude
Code, OpenClaw, and personal Agent pages returned successfully; public status
and pricing endpoints were readable; protected `/v1/responses`,
`/v1/messages`, `/v1/images/generations`, and `/v1/models` rejected missing
credentials; and the MCP health endpoint reported healthy while the MCP route
accepted POST/OPTIONS rather than HEAD. These observations are dated evidence,
not uptime guarantees. No real registration was executed, so Agent
registration metadata uses
`verified_entry_and_source_no_live_registration`. Current exact prices,
quota, balance, and per-Key access continue to point to live surfaces.

Materialization is staged: fixed public endpoints are parsed through a field
allowlist, untrusted labels are restricted, the rendered text is scanned for
credential and private-path patterns, and a temporary file replaces the last
valid snapshot only after validation. The governance gate requires metadata
coverage, unique stable IDs, allowed HTTPS hosts, repository-relative
provenance, and denylist compliance before indexing.

## Failure Semantics

- Invalid or unavailable proposal tool: returned to the model as a bounded
  tool rejection.
- Invalid, expired, cancelled, replayed, or cross-session confirmation: 4xx
  response with a stable code and no remote call.
- Remote deterministic failure: action becomes failed and cannot be replayed.
- Remote timeout or connection loss after dispatch: result is unknown; the UI
  tells the visitor to check login before trying another registration.
