# Progressive Public Knowledge

## ADDED Requirements

### Requirement: The Agent MUST control progressive public knowledge access

Knowledge retrieval MUST be available as ordinary registered tools rather than
a mandatory route. The Agent MAY answer without retrieval, search with one or
more distinct queries, inspect an approved document outline, open selected
current-turn IDs, or finish when available public evidence is insufficient.

#### Scenario: Search snippet is sufficient

- **WHEN** a bounded search returns enough public text to answer the question
- **THEN** the Agent MAY answer without opening a complete section
- **AND** no second retrieval or synthesis stage is forced by the server

#### Scenario: Broad project question needs details

- **WHEN** search snippets identify a relevant project but omit details needed
  for a complete response
- **THEN** the Agent MAY inspect its outline or open the disclosed sections
- **AND** only the selected bounded public text is added to model context

### Requirement: Public visibility and observation provenance MUST be preserved

Every successful knowledge observation shown to the model MUST originate from
the active public manifest and carry stable source, document, section,
evidence, and revision metadata where applicable. Search/open implementations
MUST continue enforcing public visibility independently of Agent policy and ID
lineage.

#### Scenario: Unlisted Markdown is present on disk

- **WHEN** a Markdown file is absent from the active public manifest or escapes
  the knowledge root through a path or symlink
- **THEN** no catalog, search, outline, or open result exposes it

#### Scenario: Tool output is bounded

- **WHEN** a valid knowledge tool returns more text than the remaining
  observation budget
- **THEN** the runtime sends only a structured bounded representation to the
  model and marks truncation
- **AND** source identity and active revision remain attached

### Requirement: Sources MUST describe evidence shown, not grounding status

The API `sources` field MUST contain deduplicated public source metadata from
successful knowledge observations actually delivered to the main model. In
this change, source presence MUST NOT set `grounded=true`; claim-level support
validation remains deferred.

#### Scenario: Knowledge tool contributes observations

- **WHEN** an allowed knowledge tool is accepted for execution during a turn
- **THEN** the successful response uses `mode=knowledge` even if the result is
  empty or the tool reports an error
- **AND** only successful public observations add entries to `sources`
- **AND** `grounded` remains `false`

#### Scenario: Agent answers without a knowledge tool

- **WHEN** the Agent returns a final answer without executing a knowledge tool
- **THEN** the response uses `mode=chat`
- **AND** no knowledge source is fabricated
- **AND** `grounded` remains `false`
