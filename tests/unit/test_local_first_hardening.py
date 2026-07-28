from pathlib import Path

import pytest

from personal_agent.agent.conversation import ConversationSessionService
from personal_agent.agent.prompts import tool_agent_system_prompt
from personal_agent.domain.action import ActionPresentation
from personal_agent.domain.contracts import HistoryMessage
from personal_agent.domain.identity import AgentIdentity
from personal_agent.domain.question import Question
from personal_agent.infrastructure.persistence import (
    PendingActionConsumed,
    SessionStore,
    SQLiteDatabase,
    SQLitePendingActionStore,
    SQLiteSessionStore,
    SQLiteSourceRevisionStore,
)
from personal_agent.knowledge import ReloadableKnowledgeBase
from personal_agent.knowledge.retrieval.query import build_retrieval_query


def _knowledge(directory: Path, body: str) -> None:
    (directory / "manifest.json").write_text(
        '{"version": 1, "public": ["profile.md"]}', encoding="utf-8"
    )
    (directory / "profile.md").write_text(body, encoding="utf-8")


def test_generic_prompt_and_query_only_use_configured_identity() -> None:
    identity = AgentIdentity(display_name="小明", real_name="王明", aliases=("明哥",))

    prompt = tool_agent_system_prompt([], requested_mode="auto", identity=identity)
    query = build_retrieval_query("明哥最近在做什么？", [], identity)

    assert "小明、王明、明哥" in prompt
    assert "小明 王明 明哥" in query
    assert all(name not in prompt + query for name in ("半岛", "汤鹏", "汤老师"))


def test_sqlite_session_survives_restart_and_prunes(tmp_path: Path) -> None:
    database = SQLiteDatabase(tmp_path / "agent.db")
    store = SQLiteSessionStore(database, retention_messages=2)
    store.append("thread", HistoryMessage(role="user", content="one"))
    store.append("thread", HistoryMessage(role="assistant", content="two"))
    store.append("thread", HistoryMessage(role="user", content="three"))

    restarted = SQLiteSessionStore(SQLiteDatabase(tmp_path / "agent.db"))

    assert [item.content for item in restarted.read("thread")] == ["two", "three"]


def test_history_message_accepts_ten_thousand_characters() -> None:
    message = HistoryMessage(role="assistant", content="x" * 10_000)

    assert len(message.content) == 10_000


def test_conversation_truncates_only_the_persisted_copy_of_long_answers() -> None:
    store = SessionStore()
    conversation = ConversationSessionService(store=store)
    answer = "x" * 12_000

    conversation.record(Question(text="question", session_id="session"), answer)

    history = store.read("web-visitor:session")
    assert history[0].content == "question"
    assert history[1].content == answer[:10_000]


def test_sqlite_action_survives_restart_and_is_single_use(tmp_path: Path) -> None:
    path = tmp_path / "agent.db"
    ticket = SQLitePendingActionStore(SQLiteDatabase(path)).create(
        session_id="session",
        tool_name="demo",
        arguments={"value": 1},
        presentation=ActionPresentation(
            kind="demo", title="Demo", summary="Run", confirm_label="Confirm"
        ),
        ttl_seconds=300,
    )
    restarted = SQLitePendingActionStore(SQLiteDatabase(path))

    claimed = restarted.claim(
        action_id=ticket.action_id,
        session_id="session",
        confirmation_token=ticket.confirmation_token,
    )

    assert claimed.arguments == {"value": 1}
    with pytest.raises(PendingActionConsumed):
        restarted.claim(
            action_id=ticket.action_id,
            session_id="session",
            confirmation_token=ticket.confirmation_token,
        )


def test_sqlite_revision_survives_restart(tmp_path: Path) -> None:
    path = tmp_path / "agent.db"
    SQLiteSourceRevisionStore(SQLiteDatabase(path)).put("local", "v2")

    assert SQLiteSourceRevisionStore(SQLiteDatabase(path)).get("local") == "v2"


def test_knowledge_hot_reload_keeps_last_good_revision(tmp_path: Path) -> None:
    _knowledge(tmp_path, "# Profile\n\n## Focus\n\nBuilding agents.")
    knowledge = ReloadableKnowledgeBase(tmp_path)
    first_revision = knowledge.revision

    _knowledge(tmp_path, "# Profile\n\n## Focus\n\nBuilding retrieval systems.")
    assert knowledge.refresh_if_changed() is True
    assert knowledge.revision != first_revision
    assert knowledge.search("retrieval systems")
    good_revision = knowledge.revision

    (tmp_path / "manifest.json").write_text("not-json", encoding="utf-8")
    assert knowledge.refresh_if_changed() is False
    assert knowledge.revision == good_revision


def test_hybrid_retrieval_tolerates_minor_typo(tmp_path: Path) -> None:
    _knowledge(
        tmp_path, "# Projects\n\n## Tier billing\n\nBuilt a transaction aggregation architecture."
    )
    knowledge = ReloadableKnowledgeBase(tmp_path)

    hits = knowledge.search("transaction agregation architecture")

    assert hits
    assert hits[0].chunk.section == "Tier billing"
