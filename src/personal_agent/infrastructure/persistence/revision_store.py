"""Revision state used by scheduled knowledge synchronization."""

from __future__ import annotations

from datetime import UTC, datetime
from threading import RLock


class SourceRevisionStore:
    def __init__(self) -> None:
        self._revisions: dict[str, str] = {}
        self._lock = RLock()

    def get(self, source_id: str) -> str | None:
        with self._lock:
            return self._revisions.get(source_id)

    def put(self, source_id: str, revision: str) -> None:
        with self._lock:
            self._revisions[source_id] = revision


class SQLiteSourceRevisionStore:
    def __init__(self, database) -> None:
        self._database = database

    def get(self, source_id: str) -> str | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT revision FROM source_revisions WHERE source_id = ?", (source_id,)
            ).fetchone()
        return row["revision"] if row else None

    def put(self, source_id: str, revision: str) -> None:
        with self._database.connect() as connection:
            connection.execute(
                """INSERT INTO source_revisions(source_id, revision, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET revision=excluded.revision,
                updated_at=excluded.updated_at""",
                (source_id, revision, datetime.now(UTC).isoformat()),
            )


__all__ = ["SQLiteSourceRevisionStore", "SourceRevisionStore"]
