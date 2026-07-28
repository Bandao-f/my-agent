"""Domain contracts for the personal Agent."""

from personal_agent.domain.answer import Answer, AnswerStatus
from personal_agent.domain.citation import KnowledgeCitation
from personal_agent.domain.contracts import (
    ChatMode,
    ChatRequest,
    ChatResponse,
    HealthResponse,
    HistoryMessage,
    SourceReference,
)
from personal_agent.domain.conversation import ConversationContext
from personal_agent.domain.document import KnowledgeDocument
from personal_agent.domain.identity import DEFAULT_AGENT_IDENTITY, AgentIdentity
from personal_agent.domain.question import Question
from personal_agent.domain.tool import ToolCall, ToolCallStatus, ToolResult
from personal_agent.domain.trace import TraceEvent

__all__ = [
    "DEFAULT_AGENT_IDENTITY",
    "AgentIdentity",
    "Answer",
    "AnswerStatus",
    "ChatMode",
    "ChatRequest",
    "ChatResponse",
    "ConversationContext",
    "HealthResponse",
    "HistoryMessage",
    "KnowledgeCitation",
    "KnowledgeDocument",
    "Question",
    "SourceReference",
    "ToolCall",
    "ToolCallStatus",
    "ToolResult",
    "TraceEvent",
]
