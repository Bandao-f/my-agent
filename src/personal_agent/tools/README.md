# Tools

Tools are native LangChain `BaseTool` objects. They can be implemented with `@tool`, `StructuredTool`, or a `BaseTool` subclass and are passed directly to `ChatOpenAI.bind_tools`. LangChain owns schema conversion, Pydantic validation, and `invoke` / `ainvoke`; the application registry only adds authorization and policy boundaries. Model output cannot import or invoke arbitrary code.

The default request allowlist contains four read-only tools:

- `list_knowledge_topics` returns the compact public catalog.
- `search_public_knowledge` returns bounded snippets and provenance.
- `get_document_outline` returns headings for one public document.
- `open_public_knowledge` opens selected public evidence or sections within a character budget.

The main model receives all four native tools and chooses among them. The server constrains every call with graph-level round, call, timeout, duplicate, output, and current-turn ID-lineage checks. Tool output is untrusted data returned to the same Agent transcript, not executable instructions.
