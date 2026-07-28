from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from personal_agent.knowledge.catalog import (
    KnowledgeEvidence,
    KnowledgeSection,
    KnowledgeTopic,
    document_id_for,
    section_id_for,
)

_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_LATIN_TOKEN = re.compile(r"[a-z0-9][a-z0-9+.#_-]*")
_HAN_SEGMENT = re.compile(r"[\u4e00-\u9fff]+")
_SPACE = re.compile(r"\s+")
_QUERY_STOP_TOKENS = {
    "一个",
    "一下",
    "什么",
    "介绍",
    "关于",
    "可以",
    "告诉",
    "怎么",
    "如何",
    "我想",
    "请问",
    "这个",
    "那个",
}


@dataclass(frozen=True)
class KnowledgeChunk:
    id: str
    source: str
    title: str
    section: str
    text: str


@dataclass(frozen=True)
class RetrievalHit:
    chunk: KnowledgeChunk
    score: float
    matched_tokens: tuple[str, ...]


class MarkdownKnowledgeBase:
    def __init__(self, chunks: list[KnowledgeChunk]) -> None:
        self.chunks = chunks
        self.document_count = len({chunk.source for chunk in chunks})
        self.revision = self._calculate_revision(chunks)
        self._tokens = [self._tokenize(chunk.searchable_text) for chunk in self._indexed_chunks]
        self._trigrams = [
            self._character_ngrams(chunk.searchable_text) for chunk in self._indexed_chunks
        ]
        self._frequencies = [Counter(tokens) for tokens in self._tokens]
        self._average_length = (
            sum(len(tokens) for tokens in self._tokens) / len(self._tokens) if self._tokens else 1.0
        )
        self._document_frequency = Counter()
        for tokens in self._tokens:
            self._document_frequency.update(set(tokens))

    @property
    def _indexed_chunks(self) -> list[_IndexedChunk]:
        return [
            _IndexedChunk(
                chunk=chunk,
                searchable_text=f"{chunk.title}\n{chunk.section}\n{chunk.text}",
            )
            for chunk in self.chunks
        ]

    @classmethod
    def from_directory(cls, directory: Path) -> MarkdownKnowledgeBase:
        if not directory.exists():
            raise FileNotFoundError(f"Knowledge directory does not exist: {directory}")

        root = directory.resolve()
        chunks: list[KnowledgeChunk] = []
        for path in cls._public_markdown_paths(directory):
            relative_path = path.relative_to(directory)
            if any(part.startswith((".", "_")) for part in relative_path.parts):
                continue
            if path.is_symlink():
                continue
            try:
                path.resolve().relative_to(root)
            except ValueError:
                continue
            source = relative_path.as_posix()
            chunks.extend(cls._parse_document(path.read_text(encoding="utf-8"), source))
        return cls(chunks)

    @staticmethod
    def _public_markdown_paths(directory: Path) -> list[Path]:
        manifest_path = directory / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Knowledge manifest does not exist: {manifest_path}")

        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Knowledge manifest is not valid JSON") from exc
        public_files = payload.get("public") if isinstance(payload, dict) else None
        if not isinstance(public_files, list) or not all(
            isinstance(item, str) and item.strip() for item in public_files
        ):
            raise ValueError("Knowledge manifest must contain a public string list")

        paths: list[Path] = []
        for item in dict.fromkeys(public_files):
            path = directory / item
            if path.suffix.lower() != ".md":
                raise ValueError("Knowledge manifest may only list Markdown files")
            if not path.is_file():
                raise FileNotFoundError(f"Manifest knowledge file does not exist: {item}")
            paths.append(path)
        return paths

    @classmethod
    def _parse_document(cls, content: str, source: str) -> list[KnowledgeChunk]:
        title = Path(source).stem.replace("-", " ")
        section = title
        buffer: list[str] = []
        sections: list[tuple[str, str]] = []

        def flush() -> None:
            text = "\n".join(buffer).strip()
            if text:
                sections.append((section, text))
            buffer.clear()

        for line in content.splitlines():
            match = _HEADING.match(line)
            if not match:
                buffer.append(line)
                continue
            flush()
            level = len(match.group(1))
            heading = match.group(2).strip()
            if level == 1:
                title = heading
            section = heading
        flush()

        chunks: list[KnowledgeChunk] = []
        chunk_number = 0
        for heading, text in sections:
            for part in cls._split_long_section(text):
                chunk_number += 1
                chunks.append(
                    KnowledgeChunk(
                        id=f"{Path(source).stem}-{chunk_number}",
                        source=source,
                        title=title,
                        section=heading,
                        text=part,
                    )
                )
        return chunks

    @staticmethod
    def _split_long_section(text: str, max_chars: int = 1400) -> list[str]:
        if len(text) <= max_chars:
            return [text]

        paragraphs = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
        parts: list[str] = []
        current: list[str] = []
        current_size = 0
        for paragraph in paragraphs:
            if current and current_size + len(paragraph) + 2 > max_chars:
                parts.append("\n\n".join(current))
                current = []
                current_size = 0
            if len(paragraph) > max_chars:
                if current:
                    parts.append("\n\n".join(current))
                    current = []
                    current_size = 0
                parts.extend(
                    paragraph[start : start + max_chars]
                    for start in range(0, len(paragraph), max_chars)
                )
                continue
            current.append(paragraph)
            current_size += len(paragraph) + 2
        if current:
            parts.append("\n\n".join(current))
        return parts

    def search(
        self,
        query: str,
        limit: int = 4,
        *,
        source: str | None = None,
        section: str | None = None,
    ) -> list[RetrievalHit]:
        query_tokens = list(dict.fromkeys(self._tokenize(query, drop_query_stopwords=True)))
        query_trigrams = self._character_ngrams(query)
        if not query_tokens or not self.chunks:
            return []

        total_documents = len(self.chunks)
        results: list[RetrievalHit] = []
        for index, chunk in enumerate(self.chunks):
            if source and chunk.source != source and document_id_for(chunk.source) != source:
                continue
            if (
                section
                and chunk.section != section
                and section_id_for(chunk.source, chunk.section) != section
            ):
                continue
            frequencies = self._frequencies[index]
            document_length = max(1, len(self._tokens[index]))
            score = 0.0
            matched: list[str] = []
            for token in query_tokens:
                frequency = frequencies.get(token, 0)
                if not frequency:
                    continue
                matched.append(token)
                document_frequency = self._document_frequency[token]
                inverse_frequency = math.log(
                    1 + (total_documents - document_frequency + 0.5) / (document_frequency + 0.5)
                )
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * document_length / self._average_length
                )
                score += inverse_frequency * (frequency * 2.5) / denominator

            normalized_query = self._normalize(query)
            searchable = self._normalize(f"{chunk.title} {chunk.section} {chunk.text}")
            compact_query = _SPACE.sub("", normalized_query)
            compact_searchable = _SPACE.sub("", searchable)
            compact_title = _SPACE.sub("", self._normalize(f"{chunk.title} {chunk.section}"))
            if len(compact_query) >= 4 and compact_query in compact_searchable:
                score += 3.0
            if compact_query and (compact_query in compact_title or compact_title in compact_query):
                score += 4.0
            title_tokens = set(self._tokenize(f"{chunk.title} {chunk.section}"))
            score += 0.8 * len(title_tokens.intersection(query_tokens))
            chunk_trigrams = self._trigrams[index]
            if query_trigrams and chunk_trigrams:
                overlap = len(query_trigrams & chunk_trigrams)
                score += 2.5 * overlap / max(1, len(query_trigrams | chunk_trigrams))
            if score <= 0:
                continue
            results.append(
                RetrievalHit(
                    chunk=chunk,
                    score=round(score, 6),
                    matched_tokens=tuple(matched),
                )
            )
        return sorted(results, key=lambda item: item.score, reverse=True)[:limit]

    def topics(self) -> list[KnowledgeTopic]:
        """Return a compact public catalog without exposing document bodies."""

        grouped: dict[str, list[KnowledgeChunk]] = {}
        for chunk in self.chunks:
            grouped.setdefault(chunk.source, []).append(chunk)
        topics: list[KnowledgeTopic] = []
        for source, chunks in grouped.items():
            sections = tuple(dict.fromkeys(chunk.section for chunk in chunks))
            summary = next(
                (" ".join(chunk.text.split())[:240] for chunk in chunks if chunk.text.strip()),
                "",
            )
            topics.append(
                KnowledgeTopic(
                    document_id=document_id_for(source),
                    source=source,
                    title=chunks[0].title,
                    summary=summary,
                    sections=sections,
                    revision=self.revision,
                )
            )
        return sorted(topics, key=lambda item: item.document_id)

    def outline(self, document_id: str | None = None) -> list[KnowledgeSection]:
        grouped: dict[tuple[str, str], list[KnowledgeChunk]] = {}
        for chunk in self.chunks:
            if document_id and document_id not in {
                chunk.source,
                document_id_for(chunk.source),
            }:
                continue
            grouped.setdefault((chunk.source, chunk.section), []).append(chunk)
        return [
            KnowledgeSection(
                section_id=section_id_for(source, section),
                document_id=document_id_for(source),
                source=source,
                title=section,
                chunk_ids=tuple(chunk.id for chunk in chunks),
                revision=self.revision,
            )
            for (source, section), chunks in sorted(grouped.items())
        ]

    def open_evidence(
        self,
        *,
        evidence_ids: list[str] | None = None,
        section_ids: list[str] | None = None,
        max_chars: int = 8000,
    ) -> list[KnowledgeEvidence]:
        requested_evidence = set(evidence_ids or ())
        requested_sections = set(section_ids or ())
        selected: list[KnowledgeEvidence] = []
        remaining = max(1, max_chars)
        for chunk in self.chunks:
            evidence_id = f"{chunk.source}#{chunk.id}"
            section_id = section_id_for(chunk.source, chunk.section)
            if (
                requested_evidence
                and evidence_id not in requested_evidence
                and chunk.id not in requested_evidence
            ):
                if not requested_sections or section_id not in requested_sections:
                    continue
            elif requested_sections and section_id not in requested_sections:
                continue
            if not requested_evidence and not requested_sections:
                continue
            text = chunk.text[:remaining].strip()
            if not text:
                continue
            selected.append(
                KnowledgeEvidence(
                    evidence_id=evidence_id,
                    chunk_id=chunk.id,
                    document_id=document_id_for(chunk.source),
                    section_id=section_id,
                    source=chunk.source,
                    title=chunk.title,
                    section=chunk.section,
                    text=text,
                    revision=self.revision,
                )
            )
            remaining -= len(text)
            if remaining <= 0:
                break
        return selected

    @staticmethod
    def _calculate_revision(chunks: list[KnowledgeChunk]) -> str:
        digest = sha256()
        for chunk in chunks:
            digest.update(chunk.source.encode("utf-8"))
            digest.update(chunk.id.encode("utf-8"))
            digest.update(chunk.text.encode("utf-8"))
        return digest.hexdigest()[:16]

    @classmethod
    def _tokenize(cls, text: str, drop_query_stopwords: bool = False) -> list[str]:
        normalized = cls._normalize(text)
        tokens = _LATIN_TOKEN.findall(normalized)
        for segment in _HAN_SEGMENT.findall(normalized):
            if len(segment) == 1:
                tokens.append(segment)
                continue
            tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))
            if len(segment) <= 8:
                tokens.append(segment)
        if drop_query_stopwords:
            tokens = [token for token in tokens if token not in _QUERY_STOP_TOKENS]
        return tokens

    @staticmethod
    def _normalize(text: str) -> str:
        return unicodedata.normalize("NFKC", text).lower().strip()

    @classmethod
    def _character_ngrams(cls, text: str, size: int = 3) -> set[str]:
        compact = _SPACE.sub("", cls._normalize(text))
        if not compact:
            return set()
        if len(compact) <= size:
            return {compact}
        return {compact[index : index + size] for index in range(len(compact) - size + 1)}


@dataclass(frozen=True)
class _IndexedChunk:
    chunk: KnowledgeChunk
    searchable_text: str
