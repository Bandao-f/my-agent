"""In-memory, single-use storage for confirmation-gated actions."""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from threading import RLock
from typing import Any
from uuid import uuid4

from personal_agent.domain.action import (
    ActionInputField,
    ActionPresentation,
    ClaimedAction,
    PendingActionStatus,
    PendingActionTicket,
    utc_now,
)


class PendingActionError(RuntimeError):
    code = "pending_action_error"


class PendingActionNotFound(PendingActionError):
    code = "pending_action_not_found"


class PendingActionForbidden(PendingActionError):
    code = "pending_action_forbidden"


class PendingActionExpired(PendingActionError):
    code = "pending_action_expired"


class PendingActionConsumed(PendingActionError):
    code = "pending_action_consumed"


@dataclass
class _ActionRecord:
    action_id: str
    token_digest: bytes
    session_digest: bytes
    tool_name: str
    arguments: dict[str, Any]
    presentation: ActionPresentation
    expires_at: datetime
    status: PendingActionStatus = PendingActionStatus.PENDING


class PendingActionStore:
    def __init__(self, *, now: Callable[[], datetime] = utc_now) -> None:
        self._now = now
        self._records: dict[str, _ActionRecord] = {}
        self._lock = RLock()

    def create(
        self,
        *,
        session_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        presentation: ActionPresentation,
        ttl_seconds: int,
    ) -> PendingActionTicket:
        action_id = uuid4().hex
        token = secrets.token_urlsafe(32)
        expires_at = self._now() + timedelta(seconds=ttl_seconds)
        record = _ActionRecord(
            action_id=action_id,
            token_digest=_digest(token),
            session_digest=_digest(session_id),
            tool_name=tool_name,
            arguments=dict(arguments),
            presentation=presentation,
            expires_at=expires_at,
        )
        with self._lock:
            self._records[action_id] = record
        return PendingActionTicket(
            action_id=action_id,
            confirmation_token=token,
            presentation=presentation,
            expires_at=expires_at,
        )

    def claim(
        self,
        *,
        action_id: str,
        session_id: str,
        confirmation_token: str,
    ) -> ClaimedAction:
        with self._lock:
            record = self._require_authorized(
                action_id=action_id,
                session_id=session_id,
                confirmation_token=confirmation_token,
            )
            self._ensure_pending(record)
            record.status = PendingActionStatus.EXECUTING
            return ClaimedAction(
                action_id=record.action_id,
                tool_name=record.tool_name,
                arguments=dict(record.arguments),
                presentation=record.presentation,
            )

    def cancel(
        self,
        *,
        action_id: str,
        session_id: str,
        confirmation_token: str,
    ) -> None:
        with self._lock:
            record = self._require_authorized(
                action_id=action_id,
                session_id=session_id,
                confirmation_token=confirmation_token,
            )
            self._ensure_pending(record)
            record.status = PendingActionStatus.CANCELLED

    def finish(self, action_id: str, status: PendingActionStatus) -> None:
        if status not in {PendingActionStatus.SUCCEEDED, PendingActionStatus.FAILED}:
            raise ValueError("terminal action status is required")
        with self._lock:
            record = self._records.get(action_id)
            if record is None:
                raise PendingActionNotFound("pending action was not found")
            if record.status != PendingActionStatus.EXECUTING:
                raise PendingActionConsumed("pending action is not executing")
            record.status = status

    def _require_authorized(
        self,
        *,
        action_id: str,
        session_id: str,
        confirmation_token: str,
    ) -> _ActionRecord:
        record = self._records.get(action_id)
        if record is None:
            raise PendingActionNotFound("pending action was not found")
        if not secrets.compare_digest(
            record.session_digest, _digest(session_id)
        ) or not secrets.compare_digest(
            record.token_digest,
            _digest(confirmation_token),
        ):
            raise PendingActionForbidden("pending action does not belong to this session")
        return record

    def _ensure_pending(self, record: _ActionRecord) -> None:
        if record.status != PendingActionStatus.PENDING:
            raise PendingActionConsumed("pending action has already been consumed")
        if self._now() >= record.expires_at:
            record.status = PendingActionStatus.EXPIRED
            raise PendingActionExpired("pending action has expired")


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


class SQLitePendingActionStore:
    """Single-use action tickets persisted across process restarts."""

    def __init__(self, database, *, now: Callable[[], datetime] = utc_now) -> None:
        self._database = database
        self._now = now

    def create(
        self,
        *,
        session_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        presentation: ActionPresentation,
        ttl_seconds: int,
    ) -> PendingActionTicket:
        action_id = uuid4().hex
        token = secrets.token_urlsafe(32)
        expires_at = self._now() + timedelta(seconds=ttl_seconds)
        with self._database.connect() as connection:
            connection.execute(
                "DELETE FROM pending_actions WHERE expires_at < ?", (self._now().isoformat(),)
            )
            connection.execute(
                """INSERT INTO pending_actions VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    action_id,
                    _digest(token),
                    _digest(session_id),
                    tool_name,
                    json.dumps(arguments, ensure_ascii=False),
                    json.dumps(asdict(presentation), ensure_ascii=False),
                    expires_at.isoformat(),
                    PendingActionStatus.PENDING.value,
                ),
            )
        return PendingActionTicket(action_id, token, presentation, expires_at)

    def claim(self, *, action_id: str, session_id: str, confirmation_token: str) -> ClaimedAction:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self._authorized(connection, action_id, session_id, confirmation_token)
            self._ensure_pending_row(connection, row)
            changed = connection.execute(
                "UPDATE pending_actions SET status = ? WHERE action_id = ? AND status = ?",
                (PendingActionStatus.EXECUTING.value, action_id, PendingActionStatus.PENDING.value),
            ).rowcount
            if changed != 1:
                raise PendingActionConsumed("pending action has already been consumed")
        return ClaimedAction(
            action_id, row["tool_name"], json.loads(row["arguments_json"]), self._presentation(row)
        )

    def cancel(self, *, action_id: str, session_id: str, confirmation_token: str) -> None:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self._authorized(connection, action_id, session_id, confirmation_token)
            self._ensure_pending_row(connection, row)
            connection.execute(
                "UPDATE pending_actions SET status = ? WHERE action_id = ?",
                (PendingActionStatus.CANCELLED.value, action_id),
            )

    def finish(self, action_id: str, status: PendingActionStatus) -> None:
        if status not in {PendingActionStatus.SUCCEEDED, PendingActionStatus.FAILED}:
            raise ValueError("terminal action status is required")
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT status FROM pending_actions WHERE action_id = ?", (action_id,)
            ).fetchone()
            if row is None:
                raise PendingActionNotFound("pending action was not found")
            if row["status"] != PendingActionStatus.EXECUTING.value:
                raise PendingActionConsumed("pending action is not executing")
            connection.execute(
                "UPDATE pending_actions SET status = ? WHERE action_id = ?",
                (status.value, action_id),
            )

    def _authorized(self, connection, action_id: str, session_id: str, token: str):
        row = connection.execute(
            "SELECT * FROM pending_actions WHERE action_id = ?", (action_id,)
        ).fetchone()
        if row is None:
            raise PendingActionNotFound("pending action was not found")
        if not secrets.compare_digest(
            row["session_digest"], _digest(session_id)
        ) or not secrets.compare_digest(row["token_digest"], _digest(token)):
            raise PendingActionForbidden("pending action does not belong to this session")
        return row

    def _ensure_pending_row(self, connection, row) -> None:
        if row["status"] != PendingActionStatus.PENDING.value:
            raise PendingActionConsumed("pending action has already been consumed")
        if self._now() >= datetime.fromisoformat(row["expires_at"]):
            connection.execute(
                "UPDATE pending_actions SET status = ? WHERE action_id = ?",
                (PendingActionStatus.EXPIRED.value, row["action_id"]),
            )
            raise PendingActionExpired("pending action has expired")

    @staticmethod
    def _presentation(row) -> ActionPresentation:
        payload = json.loads(row["presentation_json"])
        payload["fields"] = tuple(ActionInputField(**item) for item in payload.get("fields", ()))
        return ActionPresentation(**payload)


__all__ = [
    "PendingActionConsumed",
    "PendingActionError",
    "PendingActionExpired",
    "PendingActionForbidden",
    "PendingActionNotFound",
    "PendingActionStore",
    "SQLitePendingActionStore",
]
