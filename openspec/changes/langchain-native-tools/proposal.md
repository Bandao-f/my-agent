# Proposal: LangChain-native tools

## Goal

Reuse LangChain's native tool contract, schema conversion and invocation instead of maintaining a parallel tool framework.

## Scope

- Represent production tools as LangChain `BaseTool` implementations.
- Pass native tools to `ChatOpenAI.bind_tools`.
- Invoke tools through LangChain `invoke` / `ainvoke`.
- Store Agent-specific policy as tool metadata.
- Preserve capability allowlists, budgets, progressive disclosure and confirmation-gated actions.

## Non-goals

- Replacing the policy-aware Agent loop with LangGraph in the same change.
- Changing API or web contracts.
- Changing knowledge retrieval behavior.
- Deploying automatically.
