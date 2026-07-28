# Personal Agent Graph

The production graph has one bounded tool loop:

```text
conversation + compact catalog + allowed LangChain BaseTools
  -> gpt-5.6-sol
       -> final text
       -> native tool calls -> policy check -> BaseTool.ainvoke -> ToolMessage
            -> gpt-5.6-sol
```

The model decides whether a tool is useful and when the answer is ready. The
server still enforces the registry allowlist, read-only execution policy,
timeout, duplicate-call protection, round/call/output budgets,
and current-turn public ID lineage. The model cannot import modules, select
arbitrary tools, or change the public-fact policy.

Successful observations shown to the model contribute public source metadata.
Blocking claim/citation verification is intentionally deferred, so knowledge
answers keep their sources but return `grounded: false`.
