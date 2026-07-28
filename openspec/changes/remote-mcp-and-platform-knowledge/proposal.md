# Proposal: Remote MCP Actions And Platform Knowledge

## Why

The personal Agent can currently read approved Markdown but cannot execute the
already deployed Bandao registration MCP. Registering an account creates
external state and returns credentials, so treating it like a normal read-only
tool would let a model execute it without a genuine user confirmation and
would place passwords or API keys in model context and browser history.

The public knowledge set also describes Bandao AI only at a high level. It
does not yet cover the factual account, token, API, quick-integration, image,
and video workflows implemented by the public platform source.

A dated live review succeeded on 2026-07-27. The image, video, client-guide,
and personal Agent pages were reachable; `/api/status` and `/api/pricing`
returned public data; protected Responses, Messages, image-generation, and
model endpoints rejected unauthenticated requests; and the MCP health endpoint
reported healthy while `/mcp` advertised POST/OPTIONS rather than HEAD. No
real registration or credential-bearing model request was performed, so those
checks establish reachability and public contracts rather than end-to-end
registration success, model availability for a particular Key, prices, or
quotas.

## Goal

- Let the main model decide when to propose Bandao account registration.
- Keep password collection outside chat and outside model-visible tool input.
- Require a server-issued, session-bound, expiring, single-use confirmation
  before the server calls the fixed remote MCP endpoint.
- Connect only to `https://bandao-ai.com/mcp`, validate MCP initialization and
  discovery, and allow only `register_bandao_account`.
- Return the created API key only from the confirmation response, with
  `no-store` headers; never return it to the model, trace, knowledge base, or
  conversation persistence.
- Add factual, source-reviewed Bandao platform knowledge to the public
  Markdown manifest, including sanitized source-only engineering facts, while
  excluding internal admin data, credentials, operational records, and
  research captures.
- Version every curated platform document with provenance, source revision,
  verification status, and a last-reviewed date.

## Non-goals

- Do not dynamically expose every tool returned by an arbitrary MCP server.
- Do not accept an MCP URL or tool name from visitors, model output, history,
  or ordinary production configuration.
- Do not let model prose, a `confirm: true` argument, or chat history grant
  execution authority.
- Do not accept passwords in the model tool schema or store them in a pending
  action.
- Do not ingest changing model lists, prices, balances, channel costs, account
  data, or cookies as static facts.
- Do not make the Agent a general New API administration interface.

## Success Criteria

1. The model sees one allowlisted proposal tool for Bandao registration when
   MCP is configured, alongside the existing read-only knowledge tools.
2. A proposal produces a confirmation card and performs zero MCP calls.
3. The confirmation card collects an 8-20 character password in a password
   input that is never written to local storage or chat history.
4. Only the same server-issued browser session with the matching action token
   can confirm once before expiry; replay, cross-session, cancellation, and
   expired actions are rejected.
5. Confirmed execution discovers and calls only
   `register_bandao_account` at `https://bandao-ai.com/mcp`, injecting
   `confirm=true` on the server.
6. MCP bearer tokens, passwords, cookies, and returned API keys never appear
   in logs, traces, validation errors, knowledge files, or model observations.
7. Public knowledge answers factual questions about platform usage and points
   dynamic questions to the live pricing/model/account surfaces.
8. MCP initialization, protocol negotiation, JSON-RPC IDs, `tools/list`, the
   pinned input schema, and structured tool output are validated before use;
   redirects or contract drift fail closed.
9. The secure browser cookie, random confirmation token, TTL, and pending
   action are server-owned. Only one atomic claimant can execute; no transport,
   model, executor, or application retry repeats a side effect.
10. The API key appears only in the first no-store confirmation response.
    Replay and status responses never return it, and responses carrying a
    confirmation token are also no-store.
11. The remote MCP isolates its mutable login cookie jar per registration
    before production enablement; an Agent-side lock is defense in depth, not
    the permanent concurrency fix.
12. Every new platform Markdown entry has a unique stable ID and records topic,
    aliases, summary, content/source revision, last review date, verification
    status, approved live links, and exact non-sensitive provenance paths.
    Dated online observations are marked verified; the registration entry
    explicitly records that no live registration was performed.
13. Source-only engineering documents identify themselves as source-only,
    make no deployment claim, and may omit a live link while retaining exact
    non-sensitive provenance paths.

## Impact

The change adds a pending-action domain boundary, a fixed remote MCP adapter,
an explicit confirmation API and UI, optional MCP settings, and approved
platform Markdown. Existing chat clients remain compatible because the new
`pending_action` field is omitted when absent.
