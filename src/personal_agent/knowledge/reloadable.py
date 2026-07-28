"""Atomic hot reload for a local Markdown knowledge directory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from threading import RLock

from personal_agent.knowledge.indexing.bm25 import MarkdownKnowledgeBase


class ReloadableKnowledgeBase:
    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._lock = RLock()
        self._active = MarkdownKnowledgeBase.from_directory(directory)
        self._fingerprint = self._source_fingerprint()

    def refresh_if_changed(self) -> bool:
        try:
            fingerprint = self._source_fingerprint()
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            return False
        with self._lock:
            if fingerprint == self._fingerprint:
                return False
        try:
            replacement = MarkdownKnowledgeBase.from_directory(self._directory)
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            return False
        with self._lock:
            self._active = replacement
            self._fingerprint = fingerprint
        return True

    def _snapshot(self) -> MarkdownKnowledgeBase:
        with self._lock:
            return self._active

    def _source_fingerprint(self) -> str:
        manifest = self._directory / "manifest.json"
        payload = manifest.read_bytes()
        parsed = json.loads(payload)
        public = parsed.get("public") if isinstance(parsed, dict) else None
        if not isinstance(public, list):
            raise TypeError("Knowledge manifest must contain a public string list")
        digest = hashlib.sha256(payload)
        for item in public:
            if not isinstance(item, str):
                raise TypeError("Knowledge manifest must contain a public string list")
            digest.update(item.encode("utf-8"))
            digest.update((self._directory / item).read_bytes())
        return digest.hexdigest()

    @property
    def chunks(self):
        return self._snapshot().chunks

    @property
    def document_count(self):
        return self._snapshot().document_count

    @property
    def revision(self):
        return self._snapshot().revision

    def search(self, *args, **kwargs):
        return self._snapshot().search(*args, **kwargs)

    def topics(self):
        return self._snapshot().topics()

    def outline(self, *args, **kwargs):
        return self._snapshot().outline(*args, **kwargs)

    def open_evidence(self, *args, **kwargs):
        return self._snapshot().open_evidence(*args, **kwargs)


__all__ = ["ReloadableKnowledgeBase"]
