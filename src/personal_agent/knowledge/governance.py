"""Fail-closed governance checks for the public Markdown allowlist."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_ALLOWED_STABILITY = {"historical", "stable", "evolving", "live"}
_ALLOWED_VERIFICATION_STATUS = {
    "verified_entry_and_source_no_live_registration",
    "verified_online_and_source",
    "verified_online_snapshot",
    "verified_source_only",
}
_ALLOWED_LIVE_HOSTS = {
    "bandao-ai.com",
    "github.com",
    "showme.bandao-ai.com",
    "www.bandao-ai.com",
}
_VERIFIED_AT = re.compile(r"\d{4}-\d{2}-\d{2}|generated")
_CONTENT_VERSION = re.compile(r"\d+\.\d+\.\d+")
_STABLE_ID = re.compile(r"[a-z0-9][a-z0-9._-]{2,119}")
_TOPIC = re.compile(r"[a-z0-9][a-z0-9_]{2,119}")
_FORBIDDEN_PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "api key": re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    "bearer credential": re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}\b", re.IGNORECASE),
    "cookie or session assignment": re.compile(
        r"\b(?:cookie|session|sessionid)\s*[:=]\s*['\"]?[A-Za-z0-9._~+/=-]{16,}",
        re.IGNORECASE,
    ),
    "credential assignment": re.compile(
        r"\b(?:api[_ -]?key|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9._~+/=-]{16,}",
        re.IGNORECASE,
    ),
    "mainland phone": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
    "ipv4 address": re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)"),
    "internal filesystem path": re.compile(r"/(?:etc|home|opt|root|Users)/"),
}
_FORBIDDEN_SOURCE_FRAGMENTS = {
    "bandao-admin/data",
    "bandao-monitor/data",
    "bandao-server/data",
    "docs/价格对比.md",
    "docs/关于订阅.md",
    "docs/基本概念.md",
    "docs/定价.md",
    "docs/踩点",
}


@dataclass(frozen=True)
class PublicKnowledgeGovernanceResult:
    document_count: int
    registry_path: Path


def validate_public_knowledge_governance(
    directory: Path,
) -> PublicKnowledgeGovernanceResult:
    root = directory.resolve()
    manifest = _load_object(root / "manifest.json", label="manifest")
    public_files = manifest.get("public")
    if not isinstance(public_files, list) or not all(
        isinstance(item, str) and item for item in public_files
    ):
        raise ValueError("Knowledge manifest must contain a public string list")
    if len(set(public_files)) != len(public_files):
        raise ValueError("Knowledge manifest contains duplicate public files")
    if any(Path(item).name != item or not item.endswith(".md") for item in public_files):
        raise ValueError("Public knowledge files must use flat Markdown filenames")

    registry_path = root / "source-registry.json"
    registry = _load_object(registry_path, label="source registry")
    documents = registry.get("documents")
    if not isinstance(documents, dict) or set(documents) != set(public_files):
        raise ValueError("Source registry must cover exactly the public manifest")

    public_texts: list[str] = []
    stable_ids: list[str] = []
    for file_name in public_files:
        path = root / file_name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Public knowledge file is missing or unsafe: {file_name}")
        public_texts.append(path.read_text(encoding="utf-8"))
        _validate_metadata(file_name, documents[file_name])
        if file_name.startswith("platform-"):
            stable_ids.append(documents[file_name]["stable_id"])

    if len(set(stable_ids)) != len(stable_ids):
        raise ValueError("Platform source registry contains duplicate stable IDs")

    combined = "\n".join(public_texts)
    assert_public_text_safe(combined)

    registry_text = registry_path.read_text(encoding="utf-8")
    assert_public_text_safe(registry_text)
    denied_sources = sorted(
        fragment for fragment in _FORBIDDEN_SOURCE_FRAGMENTS if fragment in registry_text
    )
    if denied_sources:
        raise ValueError(
            f"Source registry references denied source paths: {', '.join(denied_sources)}"
        )

    return PublicKnowledgeGovernanceResult(
        document_count=len(public_files),
        registry_path=registry_path,
    )


def assert_public_text_safe(text: str) -> None:
    matches = [label for label, pattern in _FORBIDDEN_PATTERNS.items() if pattern.search(text)]
    if matches:
        raise ValueError(f"Public knowledge contains forbidden material: {', '.join(matches)}")


def _validate_metadata(file_name: str, value: Any) -> None:
    if not isinstance(value, dict):
        raise TypeError(f"Source metadata must be an object: {file_name}")
    if value.get("visibility") != "public":
        raise ValueError(f"Public source visibility must be public: {file_name}")
    if value.get("stability") not in _ALLOWED_STABILITY:
        raise ValueError(f"Public source stability is invalid: {file_name}")
    verified_at = value.get("verified_at")
    if not isinstance(verified_at, str) or _VERIFIED_AT.fullmatch(verified_at) is None:
        raise ValueError(f"Public source verified_at is invalid: {file_name}")
    sources = value.get("sources")
    if (
        not isinstance(sources, list)
        or not sources
        or not all(isinstance(source, str) and source.strip() for source in sources)
    ):
        raise ValueError(f"Public source list is invalid: {file_name}")
    if file_name.startswith("platform-"):
        _validate_platform_metadata(file_name, value)


def _validate_platform_metadata(file_name: str, value: dict[str, Any]) -> None:
    stable_id = value.get("stable_id")
    if not isinstance(stable_id, str) or _STABLE_ID.fullmatch(stable_id) is None:
        raise ValueError(f"Platform stable_id is invalid: {file_name}")

    topic = value.get("topic")
    if not isinstance(topic, str) or _TOPIC.fullmatch(topic) is None:
        raise ValueError(f"Platform topic is invalid: {file_name}")

    aliases = value.get("aliases")
    if (
        not isinstance(aliases, list)
        or not aliases
        or not all(isinstance(alias, str) and 1 <= len(alias.strip()) <= 80 for alias in aliases)
    ):
        raise ValueError(f"Platform aliases are invalid: {file_name}")

    summary = value.get("summary")
    if not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 240:
        raise ValueError(f"Platform summary is invalid: {file_name}")

    content_version = value.get("content_version")
    if not isinstance(content_version, str) or _CONTENT_VERSION.fullmatch(content_version) is None:
        raise ValueError(f"Platform content_version is invalid: {file_name}")

    source_revision = value.get("source_revision")
    if not isinstance(source_revision, str) or not 1 <= len(source_revision.strip()) <= 300:
        raise ValueError(f"Platform source_revision is invalid: {file_name}")

    last_reviewed = value.get("last_reviewed")
    if not isinstance(last_reviewed, str) or _VERIFIED_AT.fullmatch(last_reviewed) is None:
        raise ValueError(f"Platform last_reviewed is invalid: {file_name}")
    if last_reviewed == "generated":
        raise ValueError(f"Platform last_reviewed must be a date: {file_name}")

    verification_status = value.get("verification_status")
    if verification_status not in _ALLOWED_VERIFICATION_STATUS:
        raise ValueError(f"Platform verification_status is invalid: {file_name}")

    live_links = value.get("live_links")
    if not isinstance(live_links, list):
        raise TypeError(f"Platform live_links are invalid: {file_name}")
    if verification_status != "verified_source_only" and not live_links:
        raise ValueError(f"Platform live_links are invalid: {file_name}")
    for link in live_links:
        if not isinstance(link, str) or not _is_allowed_live_link(link):
            raise ValueError(f"Platform live link is unsafe: {file_name}")

    provenance_paths = value.get("provenance_paths")
    if not isinstance(provenance_paths, list) or not provenance_paths:
        raise ValueError(f"Platform provenance_paths are invalid: {file_name}")
    for provenance in provenance_paths:
        if not isinstance(provenance, str) or not _is_safe_provenance_path(provenance):
            raise ValueError(f"Platform provenance path is unsafe: {file_name}")


def _is_allowed_live_link(value: str) -> bool:
    parsed = urlparse(value)
    return (
        parsed.scheme == "https"
        and parsed.hostname in _ALLOWED_LIVE_HOSTS
        and parsed.username is None
        and parsed.password is None
        and parsed.fragment == ""
    )


def _is_safe_provenance_path(value: str) -> bool:
    if not value.strip() or value != value.strip() or "\\" in value:
        return False
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or any(part.startswith(".") for part in path.parts):
        return False
    lowered = value.lower()
    return ".env" not in lowered and not any(
        fragment.lower() in lowered for fragment in _FORBIDDEN_SOURCE_FRAGMENTS
    )


def _load_object(path: Path, *, label: str) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Knowledge {label} is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise TypeError(f"Knowledge {label} must be an object")
    return payload


__all__ = [
    "PublicKnowledgeGovernanceResult",
    "assert_public_text_safe",
    "validate_public_knowledge_governance",
]
