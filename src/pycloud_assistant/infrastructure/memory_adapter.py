"""SQLite adapter for persisting chat sessions."""

from __future__ import annotations

import builtins
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..domain.models import ChatSession, Conversation


class SQLiteMemoryAdapter:
    """Persistencia explícita de sesiones de chat en SQLite.

    Usa una tabla chat_sessions para almacenar sesiones y FTS5 para
    búsqueda full-text en el contenido de los mensajes.
    """

    def __init__(self, db_path: Path | str = Path("./knowledge_base/memory.db")):
        self.db = Path(db_path)
        # Shared cache for in-memory databases to share schema across connections
        if str(db_path) == ":memory:":
            self._connection_uri = "file::memory:?cache=shared"
        else:
            self._connection_uri = str(db_path)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        if str(self.db) != ":memory:":
            self.db.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    messages TEXT NOT NULL,
                    summary TEXT,
                    tags TEXT
                )
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chat_fts USING fts5(
                    session_id UNINDEXED,
                    title,
                    messages,
                    tokenize='porter'
                )
            """)
            # Index for faster lookups
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_updated
                ON chat_sessions(updated_at DESC)
            """)

    def save(self, session: ChatSession) -> None:
        """Persist a chat session to SQLite.

        Args:
            session: The ChatSession to save.
        """
        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            data = session.to_dict()
            conn.execute("""
                INSERT OR REPLACE INTO chat_sessions
                (id, title, created_at, updated_at, messages, summary, tags)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data["id"],
                data["title"],
                data["created_at"],
                data["updated_at"],
                data["messages"],
                data["summary"],
                data["tags"],
            ))
            # Update FTS index
            conn.execute("""
                INSERT OR REPLACE INTO chat_fts (session_id, title, messages)
                VALUES (?, ?, ?)
            """, (
                session.id,
                session.title,
                " ".join(m.content for m in session.messages),
            ))

    def get(self, session_id: str) -> ChatSession | None:
        """Retrieve a session by ID.

        Args:
            session_id: The session UUID.

        Returns:
            ChatSession if found, None otherwise.
        """
        from ..domain.models import ChatSession

        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()

            if row is None:
                return None

            return ChatSession.from_dict(dict(row))

    def list(self, limit: int = 20) -> builtins.list[ChatSession]:
        """List recent sessions ordered by updated_at.

        Args:
            limit: Maximum number of sessions to return.

        Returns:
            List of ChatSession objects.
        """
        from ..domain.models import ChatSession

        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM chat_sessions
                ORDER BY updated_at DESC
                LIMIT ?
            """, (limit,)).fetchall()

            return [ChatSession.from_dict(dict(row)) for row in rows]

    def search(self, query: str, limit: int = 5) -> builtins.list[ChatSession]:
        """Full-text search across session titles and messages.

        Args:
            query: Search query string.
            limit: Maximum results to return.

        Returns:
            List of matching ChatSession objects.
        """
        from ..domain.models import ChatSession

        # Escape special FTS5 characters
        safe_query = query.replace('"', '""')

        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT s.* FROM chat_sessions s
                JOIN chat_fts f ON s.id = f.session_id
                WHERE chat_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (f'"{safe_query}"', limit)).fetchall()

            return [ChatSession.from_dict(dict(row)) for row in rows]

    def delete(self, session_id: str) -> bool:
        """Delete a session by ID.

        Args:
            session_id: The session UUID to delete.

        Returns:
            True if deleted, False if not found.
        """
        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            cursor = conn.execute(
                "DELETE FROM chat_sessions WHERE id = ?",
                (session_id,),
            )
            # Remove from FTS
            conn.execute("DELETE FROM chat_fts WHERE session_id = ?", (session_id,))
            return cursor.rowcount > 0

    def to_conversation(self, session: ChatSession) -> Conversation:
        """Convert a ChatSession to a Conversation for use with ChatService.

        Args:
            session: The ChatSession to convert.

        Returns:
            A Conversation domain model.
        """
        return session.to_conversation()

    def get_or_create(self, session_id: str | None = None) -> ChatSession:
        """Get existing session or create new one.

        Args:
            session_id: Optional existing session ID. If None, creates new.

        Returns:
            ChatSession (existing or newly created).
        """
        from ..domain.models import ChatSession

        if session_id:
            existing = self.get(session_id)
            if existing:
                return existing

        new_session = ChatSession(
            id=session_id or str(uuid.uuid4()),
            title="New Chat",
            messages=(),
        )
        self.save(new_session)
        return new_session

    def update_title(self, session_id: str, title: str) -> bool:
        """Update session title.

        Args:
            session_id: Session to update.
            title: New title.

        Returns:
            True if updated, False if not found.
        """
        with sqlite3.connect(self._connection_uri, uri=True) as conn:
            cursor = conn.execute("""
                UPDATE chat_sessions
                SET title = ?, updated_at = ?
                WHERE id = ?
            """, (title, datetime.now().isoformat(), session_id))
            # Update FTS title
            if cursor.rowcount > 0:
                conn.execute(
                    "UPDATE chat_fts SET title = ? WHERE session_id = ?",
                    (title, session_id),
                )
            return cursor.rowcount > 0
