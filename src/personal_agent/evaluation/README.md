# Evaluation

Evaluation cases run through `AgentRuntime` and check route, the current
`grounded` contract, and answer text. Progressive knowledge answers retain
sources but expect `grounded=false` while claim-level verification is deferred.
Reports are deterministic Markdown and do not call external services by themselves.
