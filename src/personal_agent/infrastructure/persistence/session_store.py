"""Small in-memory session store; persistence can be swapped without touching Agent code."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from threading import RLock

from personal_agent.domain.contracts import HistoryMessage


class SessionStore:
    def __init__(self) -> None:
        self._history: dict[str, list[HistoryMessage]] = defaultdict(list)
        self._lock = RLock()

    def read(self, session_id: str) -> list[HistoryMessage]:
        with self._lock:
            return list(self._history.get(session_id, ()))

    def append(self, session_id: str, *messages: HistoryMessage) -> None:
        with self._lock:
            self._history[session_id].extend(messages)

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._history.pop(session_id, None)


class SQLiteSessionStore:
    def __init__(self, database, *, retention_messages: int = 40, ttl_days: int = 30) -> None:
        self._database = database
        self._retention_messages = max(2, retention_messages)
        self._ttl = timedelta(days=ttl_days)

    def read(self, session_id: str) -> list[HistoryMessage]:
        cutoff = (datetime.now(UTC) - self._ttl).isoformat()
        with self._database.connect() as connection:
            connection.execute("DELETE FROM session_messages WHERE created_at < ?", (cutoff,))
            rows = connection.execute(
                "SELECT role, content FROM session_messages WHERE thread_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [HistoryMessage(role=row["role"], content=row["content"]) for row in rows]

    def append(self, session_id: str, *messages: HistoryMessage) -> None:
        now = datetime.now(UTC).isoformat()
        with self._database.connect() as connection:
            connection.executemany(
                "INSERT INTO session_messages(thread_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                [(session_id, item.role, item.content, now) for item in messages],
            )
            connection.execute(
                """DELETE FROM session_messages WHERE thread_id = ? AND id NOT IN
                (SELECT id FROM session_messages WHERE thread_id = ? ORDER BY id DESC LIMIT ?)""",
                (session_id, session_id, self._retention_messages),
            )

    def clear(self, session_id: str) -> None:
        with self._database.connect() as connection:
            connection.execute("DELETE FROM session_messages WHERE thread_id = ?", (session_id,))


__all__ = ["SQLiteSessionStore", "SessionStore"]
