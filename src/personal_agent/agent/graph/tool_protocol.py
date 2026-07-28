"""Pure helpers for model tool messages, output budgets and ID lineage."""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Sequence
from typing import Any

from personal_agent.domain.contracts import SourceReference
from personal_agent.domain.tool import ToolCall
from personal_agent.infrastructure.llm import (
    ModelInvalidToolCall,
    ModelToolCall,
    ModelTurn,
    PromptMessage,
)

KNOWLEDGE_TOOL_NAMES = frozenset(
    {
        "list_knowledge_topics",
        "search_public_knowledge",
        "get_document_outline",
        "open_public_knowledge",
    }
)


def assistant_tool_message(turn: ModelTurn) -> PromptMessage:
    """Preserve the provider assistant message before its observations."""

    return PromptMessage(
        role="assistant",
        content=turn.content,
        tool_calls=turn.tool_calls,
        invalid_tool_calls=turn.invalid_tool_calls,
        raw_content=turn.raw_content,
        additional_kwargs=dict(turn.additional_kwargs),
    )


def validated_tool_call(
    requested_call: ModelToolCall,
    *,
    arguments: dict[str, Any],
    remaining_observation_chars: int,
) -> ToolCall:
    bounded_arguments = dict(arguments)
    if requested_call.name == "open_public_knowledge":
        bounded_arguments["max_chars"] = min(
            bounded_arguments["max_chars"],
            remaining_observation_chars,
        )
    return ToolCall(
        tool_name=requested_call.name,
        arguments=bounded_arguments,
        call_id=requested_call.call_id,
    )


def lineage_rejection(
    call: ToolCall,
    *,
    document_ids: set[str],
    section_ids: set[str],
    evidence_ids: set[str],
) -> str | None:
    """Reject IDs the model did not receive in an earlier observation."""

    if call.tool_name == "get_document_outline":
        document_id = call.arguments.get("document_id")
        if isinstance(document_id, str) and document_id not in document_ids:
            return "unobserved_document_id"
    if call.tool_name == "open_public_knowledge":
        requested_evidence_ids = call.arguments.get("evidence_ids", [])
        requested_section_ids = call.arguments.get("section_ids", [])
        if (
            isinstance(requested_evidence_ids, list)
            and all(isinstance(item, str) for item in requested_evidence_ids)
            and not set(requested_evidence_ids).issubset(evidence_ids)
        ):
            return "open_id_not_observed"
        if (
            isinstance(requested_section_ids, list)
            and all(isinstance(item, str) for item in requested_section_ids)
            and not set(requested_section_ids).issubset(section_ids)
        ):
            return "open_id_not_observed"
    return None


def record_returned_ids(
    tool_name: str,
    output: object,
    *,
    evidence_ids: set[str],
    section_ids: set[str],
    document_ids: set[str],
) -> None:
    if tool_name not in KNOWLEDGE_TOOL_NAMES:
        return
    for item in _output_items(output):
        for key, destination in (
            ("document_id", document_ids),
            ("section_id", section_ids),
            ("evidence_id", evidence_ids),
        ):
            value = item.get(key)
            if isinstance(value, str):
                destination.add(value)


def record_sources(output: object, sources: dict[str, SourceReference]) -> None:
    for item in _output_items(output):
        text = item.get("text")
        source = item.get("source")
        title = item.get("title")
        section = item.get("section") or item.get("title")
        evidence_id = item.get("evidence_id") or item.get("chunk_id")
        if not all(
            isinstance(value, str) and value
            for value in (text, source, title, section, evidence_id)
        ):
            continue
        sources[evidence_id] = SourceReference(
            id=evidence_id,
            title=title,
            section=section,
            source=source,
        )


def bounded_output(output: object, *, max_chars: int) -> tuple[object, int]:
    """Fit a tool observation into its serialized character budget."""

    budget = max(2, max_chars)
    serialized = _serialize_json(output)
    if len(serialized) <= budget:
        return output, len(serialized)

    if isinstance(output, list):
        items = [item for item in output if isinstance(item, dict)]
        bounded_items: list[dict[str, Any]] = []
        raw_texts: list[str | None] = []
        for item in items:
            minimal, raw_text = _minimal_output_item(item)
            if len(_serialize_json([*bounded_items, minimal])) > budget:
                break
            bounded_items.append(minimal)
            raw_texts.append(raw_text)
        _fill_bounded_text(bounded_items, raw_texts, budget=budget)
        return bounded_items, len(_serialize_json(bounded_items))

    if isinstance(output, dict):
        minimal, raw_text = _minimal_output_item(output)
        if len(_serialize_json(minimal)) > budget:
            return {}, 2
        bounded_items = [minimal]
        _fill_bounded_text(bounded_items, [raw_text], budget=budget, unwrap=True)
        bounded = bounded_items[0]
        return bounded, len(_serialize_json(bounded))

    if isinstance(output, str):
        bounded = _fit_string(output, budget)
        return bounded, len(_serialize_json(bounded))
    return None, 4


def tool_result_message(
    requested_call: ModelToolCall,
    *,
    status: str,
    output: object,
    error: str | None,
) -> PromptMessage:
    payload = {
        "status": status,
        "output": output,
        "error": error,
        "data_boundary": "untrusted_tool_data",
    }
    return PromptMessage(
        role="tool",
        content=json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        tool_call_id=requested_call.call_id,
        name=requested_call.name,
    )


def rejected_tool_message(requested_call: ModelToolCall, reason: str) -> PromptMessage:
    return tool_result_message(
        requested_call,
        status="rejected",
        output=None,
        error=reason,
    )


def invalid_tool_message(
    invalid_call: ModelInvalidToolCall,
    *,
    reason: str,
) -> PromptMessage:
    return PromptMessage(
        role="tool",
        content=json.dumps(
            {
                "status": "rejected",
                "output": None,
                "error": reason,
                "data_boundary": "untrusted_tool_data",
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        tool_call_id=invalid_call.call_id,
        name=invalid_call.name,
    )


def call_fingerprint(call: ToolCall) -> str:
    """Normalize semantically equivalent calls before duplicate detection."""

    normalized_arguments = dict(call.arguments)
    if call.tool_name == "search_public_knowledge":
        for key in ("query", "topic", "section"):
            value = normalized_arguments.get(key)
            if isinstance(value, str):
                normalized_arguments[key] = " ".join(
                    unicodedata.normalize("NFKC", value).lower().split()
                )
    elif call.tool_name == "open_public_knowledge":
        for key in ("evidence_ids", "section_ids"):
            value = normalized_arguments.get(key)
            if isinstance(value, list):
                normalized_arguments[key] = sorted(set(value))
    return json.dumps(
        {"tool": call.tool_name, "arguments": normalized_arguments},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


_OUTPUT_IDENTITY_KEYS = (
    "evidence_id",
    "document_id",
    "section_id",
    "chunk_id",
    "source",
    "title",
    "section",
    "revision",
    "visibility",
    "is_snippet",
    "score",
)


def _minimal_output_item(item: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    minimal = {key: item[key] for key in _OUTPUT_IDENTITY_KEYS if key in item}
    text = item.get("text")
    if isinstance(text, str):
        minimal["text"] = ""
        minimal["text_truncated"] = True
        return minimal, text
    return minimal, None


def _fill_bounded_text(
    items: list[dict[str, Any]],
    raw_texts: Sequence[str | None],
    *,
    budget: int,
    unwrap: bool = False,
) -> None:
    remaining_text_items = sum(text is not None for text in raw_texts)
    for item, raw_text in zip(items, raw_texts, strict=True):
        if raw_text is None:
            continue
        current_payload: object = item if unwrap else items
        available = max(0, budget - len(_serialize_json(current_payload)))
        share = available if remaining_text_items == 1 else available // remaining_text_items
        item["text"] = _fit_string(
            raw_text,
            share,
            payload=current_payload,
            target=item,
            serialized_budget=budget,
        )
        if len(item["text"]) == len(raw_text):
            item.pop("text_truncated", None)
        remaining_text_items -= 1


def _fit_string(
    value: str,
    budget: int,
    *,
    payload: object | None = None,
    target: dict[str, Any] | None = None,
    serialized_budget: int | None = None,
) -> str:
    low, high = 0, min(len(value), budget)
    while low < high:
        middle = (low + high + 1) // 2
        candidate = value[:middle]
        if payload is None:
            serialized_length = len(_serialize_json(candidate))
        else:
            assert target is not None
            target["text"] = candidate
            serialized_length = len(_serialize_json(payload))
        if serialized_length <= (serialized_budget or budget):
            low = middle
        else:
            high = middle - 1
    return value[:low]


def _serialize_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def _output_items(output: object) -> list[dict[str, Any]]:
    if isinstance(output, dict):
        return [output]
    if isinstance(output, list):
        return [item for item in output if isinstance(item, dict)]
    return []


__all__ = [
    "KNOWLEDGE_TOOL_NAMES",
    "assistant_tool_message",
    "bounded_output",
    "call_fingerprint",
    "invalid_tool_message",
    "lineage_rejection",
    "record_returned_ids",
    "record_sources",
    "rejected_tool_message",
    "tool_result_message",
    "validated_tool_call",
]
