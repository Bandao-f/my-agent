# Proposal: Personal Agent Architecture Foundation

## Why

The current personal Agent runs, but its application, routing, retrieval, model
adapters, and response policy are concentrated in a few modules. That makes the
project hard to extend with Feishu/GitHub/document knowledge sources and makes
the execution boundary unclear.

## Goal

Adopt the proven layered Agent shape used by the former data Agent while keeping
the personal domain clean:

- `app` owns HTTP/CLI contracts and dependency assembly.
- `agent` owns turn runtime, routing, graph/control contracts, prompts, and
  conversation context.
- `capabilities` owns personal knowledge QA and casual conversation.
- `domain` owns stable request, answer, citation, and trace objects.
- `knowledge` owns document loading, chunking, indexing, retrieval, and
  evidence verification.
- `infrastructure` owns LLM and persistence adapters.
- `tools` owns bounded document-search and future source connectors.
- `evaluation` owns regression suites and quality gates.

The existing `/api/agent/chat` contract, public knowledge boundary, model split
(`gpt-5.4-mini` for intent and `gpt-5.6-sol` for answers), and local startup
workflow must remain compatible.

## Non-goals

Do not copy regional statistics, area catalogs, data-query tools, report
generation, or unrelated business fixtures from the former data Agent.
