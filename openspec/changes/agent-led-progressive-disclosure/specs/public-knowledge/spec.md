# Public Knowledge Disclosure

## ADDED Requirements

### Requirement: Markdown visibility and provenance MUST be enforced before disclosure

The runtime MUST allow search and open operations only for documents declared
public by the active manifest/catalog and current revision. Every result MUST
carry stable source, document, section, revision, and evidence identifiers.

#### Scenario: Unlisted material is never returned

- **WHEN** a Markdown file is absent from the public manifest or is a symlink
  outside the knowledge root
- **THEN** it is excluded from the catalog, search results, and open results

#### Scenario: A revision change is visible in evidence

- **WHEN** a source is re-ingested at a new revision
- **THEN** new search/open results carry the active revision identifier
- **AND** an answer cannot cite an evidence ID from an inactive revision

### Requirement: Search and final context budgets MUST be separate

The retriever MUST support a larger candidate budget than the final answer
context. A knowledge action MUST accept structured query, topic/section filters,
required facts, and candidate limits rather than relying on a concatenated
keyword string.

#### Scenario: A relevant candidate is ranked after the first four results

- **WHEN** a query has more than four plausible chunks
- **THEN** candidate retrieval MAY inspect the configured candidate budget
- **AND** final evidence selection chooses a separately bounded subset

### Requirement: Factual answers SHOULD gain claim-level evidence coverage in the hardening phase

The hardening phase MUST make the answer model return factual claims with
evidence references and MUST verify quote membership, source visibility, and
required-fact coverage for every claim before returning a grounded answer. The
initial capability slice MAY return a synthesized answer with selected public
source metadata while this verification is explicitly disabled.

#### Scenario: A complete timeline is supported by multiple sections

- **WHEN** a visitor asks for a complete work timeline
- **THEN** the answer contains claims for each required public stage
- **AND** each claim maps to an exact quote from public evidence

#### Scenario: Evidence is incomplete

- **WHEN** one required timeline stage is absent from public material
- **THEN** the runtime does not invent or silently omit the gap
- **AND** it returns a grounded response that explicitly states the public
  material is incomplete

#### Scenario: Natural paraphrase remains grounded

- **WHEN** the answer connects multiple verified facts in natural Chinese
- **THEN** the response MAY paraphrase and organize them
- **AND** every factual claim still has a verified citation
