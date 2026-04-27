"""Tests for the SQLite memory adapter."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from pycloud_assistant.domain.models import ChatSession, Message
from pycloud_assistant.infrastructure.memory_adapter import SQLiteMemoryAdapter


@pytest.fixture
def adapter(tmp_path: Path) -> SQLiteMemoryAdapter:
    """Adapter con base temporal única para cada test."""
    db_file = tmp_path / "test_memory.db"
    return SQLiteMemoryAdapter(db_path=db_file)


def make_session(
    session_id: str,
    title: str,
    messages: list[Message] | None = None,
) -> ChatSession:
    """Helper para crear ChatSession con defaults."""
    return ChatSession(
        id=session_id,
        title=title,
        messages=tuple(messages) if messages else (),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )


def make_message(role: str, content: str) -> Message:
    """Helper para crear Message."""
    return Message(role=role, content=content)


class TestSQLiteMemoryAdapterInit:
    """Tests for adapter initialization."""

    def test_creates_db_file(self, tmp_path: Path) -> None:
        """Creates database file when given a path."""
        db_file = tmp_path / "memory.db"
        SQLiteMemoryAdapter(db_path=db_file)
        assert db_file.exists()


class TestSaveAndGet:
    """Tests for save() and get()."""

    def test_save_and_get_roundtrip(self, adapter: SQLiteMemoryAdapter) -> None:
        """Session retrieved matches what was saved."""
        session = make_session(
            session_id="test-123",
            title="Test Session",
            messages=[make_message("user", "Hola")],
        )
        adapter.save(session)

        retrieved = adapter.get("test-123")
        assert retrieved is not None
        assert retrieved.id == "test-123"
        assert retrieved.title == "Test Session"
        assert len(retrieved.messages) == 1
        assert retrieved.messages[0].content == "Hola"

    def test_get_nonexistent_returns_none(self, adapter: SQLiteMemoryAdapter) -> None:
        """get() returns None for non-existent session."""
        assert adapter.get("no-existe") is None

    def test_save_updates_existing(self, adapter: SQLiteMemoryAdapter) -> None:
        """Saving with same ID updates existing session."""
        session1 = make_session(
            session_id="update-test",
            title="Original",
        )
        adapter.save(session1)

        session2 = make_session(
            session_id="update-test",
            title="Updated Title",
            messages=[make_message("user", "New message")],
        )
        adapter.save(session2)

        retrieved = adapter.get("update-test")
        assert retrieved is not None
        assert retrieved.title == "Updated Title"
        assert len(retrieved.messages) == 1


class TestList:
    """Tests for list()."""

    def test_list_returns_saved_sessions(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """list() returns all saved sessions."""
        for i in range(3):
            adapter.save(make_session(session_id=f"s-{i}", title=f"Session {i}"))

        sessions = adapter.list(limit=10)
        assert len(sessions) == 3

    def test_list_respects_limit(self, adapter: SQLiteMemoryAdapter) -> None:
        """list() respects the limit parameter."""
        for i in range(5):
            adapter.save(make_session(session_id=f"s-{i}", title=f"Session {i}"))

        sessions = adapter.list(limit=2)
        assert len(sessions) == 2

    def test_list_ordered_by_updated_desc(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """list() returns sessions ordered by updated_at DESC."""
        s1 = make_session(session_id="s1", title="First")
        s2 = make_session(session_id="s2", title="Second")
        adapter.save(s1)
        adapter.save(s2)

        sessions = adapter.list()
        assert sessions[0].id == "s2"
        assert sessions[1].id == "s1"


class TestSearch:
    """Tests for search() using FTS5."""

    def test_search_finds_in_title(self, adapter: SQLiteMemoryAdapter) -> None:
        """search() finds sessions by title content."""
        adapter.save(make_session(
            session_id="abc",
            title="Python dataclass tips",
            messages=[make_message("user", "frozen dataclass")],
        ))
        adapter.save(make_session(
            session_id="def",
            title="SSH tunnel setup",
        ))

        results = adapter.search("dataclass")
        assert len(results) == 1
        assert results[0].id == "abc"

    def test_search_finds_in_messages(self, adapter: SQLiteMemoryAdapter) -> None:
        """search() finds sessions by message content."""
        adapter.save(make_session(
            session_id="msg-test",
            title="Generic Chat",
            messages=[make_message("user", "asyncio gather vs wait")],
        ))

        results = adapter.search("asyncio")
        assert len(results) == 1
        assert results[0].id == "msg-test"

    def test_search_returns_multiple_matches(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """search() returns all matching sessions."""
        adapter.save(make_session(
            session_id="a",
            title="Python tips",
            messages=[make_message("user", "hello")],
        ))
        adapter.save(make_session(
            session_id="b",
            title="Python async",
            messages=[make_message("user", "world")],
        ))

        results = adapter.search("python")
        assert len(results) == 2

    def test_search_returns_empty_for_no_match(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """search() returns empty list when no match."""
        adapter.save(make_session(
            session_id="x",
            title="Specific Title",
        ))

        results = adapter.search("nonexistentterm")
        assert len(results) == 0


class TestDelete:
    """Tests for delete()."""

    def test_delete_removes_session(self, adapter: SQLiteMemoryAdapter) -> None:
        """delete() removes session and returns True."""
        adapter.save(make_session(session_id="del-me", title="Delete me"))

        result = adapter.delete("del-me")
        assert result is True
        assert adapter.get("del-me") is None

    def test_delete_nonexistent_returns_false(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """delete() returns False for non-existent session."""
        assert adapter.delete("no-existe") is False


class TestUpdateTitle:
    """Tests for update_title()."""

    def test_update_title_changes_title(self, adapter: SQLiteMemoryAdapter) -> None:
        """update_title() changes the session title."""
        adapter.save(make_session(session_id="upd", title="Old Title"))

        result = adapter.update_title("upd", "New Title")
        assert result is True

        updated = adapter.get("upd")
        assert updated is not None
        assert updated.title == "New Title"

    def test_update_title_returns_false_for_nonexistent(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """update_title() returns False for non-existent session."""
        result = adapter.update_title("no-existe", "New Title")
        assert result is False


class TestToConversation:
    """Tests for to_conversation()."""

    def test_to_conversation_preserves_messages(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """to_conversation() converts ChatSession to Conversation correctly."""
        session = make_session(
            session_id="conv",
            title="Conversation",
            messages=[
                make_message("system", "You are a helpful assistant"),
                make_message("user", "Hello"),
                make_message("assistant", "Hi there!"),
            ],
        )
        adapter.save(session)

        conversation = adapter.to_conversation(session)
        assert conversation.id == "conv"
        assert len(conversation.messages) == 3
        assert conversation.messages[0].content == "You are a helpful assistant"
        assert conversation.messages[1].content == "Hello"
        assert conversation.messages[2].content == "Hi there!"


class TestPersistence:
    """Tests for actual file persistence."""

    def test_persists_to_disk(self, tmp_path: Path) -> None:
        """Session survives adapter recreation."""
        db_file = tmp_path / "test.db"
        adapter1 = SQLiteMemoryAdapter(db_path=db_file)
        adapter1.save(make_session(
            session_id="disk",
            title="On disk",
        ))

        assert db_file.exists()
        assert db_file.stat().st_size > 0

        # Recrear adapter — datos persisten
        adapter2 = SQLiteMemoryAdapter(db_path=db_file)
        retrieved = adapter2.get("disk")
        assert retrieved is not None
        assert retrieved.title == "On disk"

    def test_fts_index_persists(self, tmp_path: Path) -> None:
        """FTS5 index survives adapter recreation."""
        db_file = tmp_path / "fts_test.db"
        adapter1 = SQLiteMemoryAdapter(db_path=db_file)
        adapter1.save(make_session(
            session_id="fts-persist",
            title="Persistent Searchable Title",
        ))

        adapter2 = SQLiteMemoryAdapter(db_path=db_file)
        results = adapter2.search("Searchable")
        assert len(results) == 1
        assert results[0].id == "fts-persist"


class TestGetOrCreate:
    """Tests for get_or_create()."""

    def test_get_or_create_returns_existing(
        self, adapter: SQLiteMemoryAdapter
    ) -> None:
        """get_or_create() returns existing session if ID exists."""
        adapter.save(make_session(session_id="existing", title="Original"))

        session = adapter.get_or_create("existing")
        assert session.id == "existing"
        assert session.title == "Original"

    def test_get_or_create_creates_new(self, adapter: SQLiteMemoryAdapter) -> None:
        """get_or_create() creates new session if ID doesn't exist."""
        session = adapter.get_or_create("new-session")
        assert session.id == "new-session"
        assert session.title == "New Chat"
        assert len(session.messages) == 0

        # Verify it was saved
        retrieved = adapter.get("new-session")
        assert retrieved is not None
