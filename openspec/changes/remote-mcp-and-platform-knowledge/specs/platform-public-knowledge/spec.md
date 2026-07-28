## ADDED Requirements

### Requirement: Platform knowledge uses approved reviewed sources

The system SHALL materialize factual Bandao knowledge only from reviewed
website source, quick-integration pages, approved public API contracts,
reviewed non-sensitive Bandao service or engineering source, and pinned public
upstream contracts whose deployment boundary is stated explicitly.

#### Scenario: Public platform material is ingested

- **WHEN** reviewed public facts are added to Markdown files listed in the
  knowledge manifest
- **THEN** the Agent can search and progressively open those sections
- **AND** answer with the actual Markdown source metadata

#### Scenario: Internal or credential-bearing material is encountered

- **WHEN** a source path is under denied admin data, monitoring data, research
  captures, environment files, raw operational records, or credential-bearing
  material
- **THEN** it is excluded from materialization even if it contains useful text

#### Scenario: Source-only engineering material is curated

- **WHEN** reviewed non-sensitive source establishes a component responsibility
  but no online observation proves deployment
- **THEN** the curated document records `verified_source_only`
- **AND** states that source existence does not prove online enablement
- **AND** raw source and operational data remain outside retrieval

### Requirement: Dynamic platform facts remain dynamic

The knowledge base SHALL keep model, pricing, quota, balance, and availability
claims tied to their authoritative live surfaces instead of presenting
volatile values as durable facts. A model/group/status snapshot MAY be
materialized from fixed public endpoints only when it records its synchronization
time and source version.

#### Scenario: Visitor asks which models or prices are current

- **WHEN** the static knowledge document is retrieved
- **THEN** it explains how to check the current model or pricing page/API
- **AND** labels any generated model snapshot with its synchronization time
- **AND** does not claim an unverified fixed rate, quota, balance, or per-Key access

### Requirement: Knowledge copy is factual

Platform knowledge SHALL describe observable behavior and URLs without
marketing claims, unsupported scale metrics, or inferred guarantees.

#### Scenario: Platform overview is retrieved

- **WHEN** the Agent opens a platform overview section
- **THEN** the section states what the code and public interfaces implement
- **AND** distinguishes confirmed behavior from planned or dynamic behavior

### Requirement: Platform metadata is stable and source-governed

Every public platform document SHALL have a unique stable ID, topic, aliases,
summary, content version, source revision, last-reviewed date, verification
status, a live-link list, and exact repository-relative provenance paths.
Online verification statuses SHALL include at least one approved HTTPS live
link; `verified_source_only` MAY use an empty live-link list.

#### Scenario: Platform metadata is incomplete or unsafe

- **WHEN** a platform entry omits a required field, duplicates a stable ID,
  uses an unapproved live host, or references an absolute, traversing, or denied path
- **THEN** knowledge validation fails before indexing

#### Scenario: Dated online evidence exists

- **WHEN** a page or public endpoint was checked successfully on 2026-07-27
- **THEN** its metadata records a verified online status and review date
- **AND** does not use the obsolete `online_unverified` label

### Requirement: Registration knowledge preserves the secret boundary

The public registration document SHALL describe proposal-only model behavior,
chat-external password confirmation, one-time Key display, and the difference
between endpoint reachability and an executed registration.

#### Scenario: Visitor asks how Agent registration works

- **WHEN** the Agent retrieves the registration document
- **THEN** it directs the visitor to the personal Agent page
- **AND** tells the visitor to enter the password only in the confirmation card
- **AND** states that the full API Key is shown only in the first confirmation response
- **AND** does not claim that a live registration was performed during verification

### Requirement: Component capabilities do not leak across project boundaries

The technical-boundary document SHALL distinguish `bandao-web`, New API,
`bandao-admin`, `bandao-monitor`, `bandao-server`, `bandao-mcp`, and the
personal Agent without publishing deployment details or treating source or
upstream capabilities as enabled Bandao features.

#### Scenario: Visitor asks how the platform is composed

- **WHEN** the Agent opens the technical-boundary document
- **THEN** it explains each component's observed responsibility
- **AND** states that the local platform tree contains no independent New API Go source
- **AND** does not infer online routing, channels, retries, or provider support from upstream source alone
