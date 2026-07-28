# Design

## Framework boundary

LangChain owns tool names, descriptions, argument schemas, model-provider conversion and invocation. The application owns authorization, execution mode, timeout, resource locking, confirmation and knowledge-ID lineage.

## Tool metadata

Agent policy is stored in `BaseTool.metadata`:

- `execution_mode`
- `default_timeout_ms`
- `resource_key`

Small typed helper functions read and validate this metadata. There is no second public tool-schema object.

## Model boundary

`ChatModel.complete_with_tools` accepts `BaseTool` objects. `LangChainChatModel` passes them directly to `bind_tools`; test doubles inspect the native tools rather than provider dictionaries.

## Execution boundary

The executor resolves a `BaseTool` from the registry and calls `ainvoke`. LangChain performs Pydantic argument validation. Application errors are still converted into the stable `ToolResult` contract.

## Compatibility

Installed plugins must return LangChain `BaseTool` instances. Read-only authorization remains mandatory. Side-effecting built-in tools retain their presentation and confirmed-execution methods in addition to the LangChain interface.
