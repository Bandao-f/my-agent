"""Pure health payload helpers."""

from personal_agent.app.bootstrap import AgentComponents


def health_payload(components: AgentComponents) -> dict[str, object]:
    settings = components.settings
    return {
        "model": settings.model,
        "intent_model": None,
        "knowledge_documents": components.knowledge_base.document_count,
        "knowledge_chunks": len(components.knowledge_base.chunks),
    }
