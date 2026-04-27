"""Memory-aware chat service.

Extends ChatService with SQLite persistence and Obsidian export.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Annotated

from ..domain.models import ChatSession, Message, SearchResult
from ..domain.ports import KBPort, LLMPort, UIPort
from ..infrastructure.memory_adapter import SQLiteMemoryAdapter
from ..infrastructure.obsidian_writer import ObsidianWriter


class MemoryChatService:
    """Extends ChatService with SQLite memory and Obsidian export.

    Orchestrates:
    - In-memory conversation (current session)
    - SQLite persistence (save/load sessions)
    - Obsidian export (/export, /knowledge)
    """

    def __init__(
        self,
        llm: LLMPort,
        kb: KBPort,
        ui: UIPort,
        memory: SQLiteMemoryAdapter,
        obsidian: ObsidianWriter | None = None,
    ) -> None:
        self._llm = llm
        self._kb = kb
        self._ui = ui
        self._memory = memory
        self._obsidian = obsidian

        # Current in-memory session (may not be persisted yet)
        self._current: ChatSession | None = None

    @property
    def current_session(self) -> ChatSession | None:
        """Get the current session or None."""
        return self._current

    @property
    def session_id(self) -> str | None:
        """Get current session ID or None."""
        return self._current.id if self._current else None

    def start_new_session(self, title: str = "New Chat") -> ChatSession:
        """Start a new in-memory session (not yet saved to SQLite).

        Args:
            title: Optional title for the session.

        Returns:
            The newly created ChatSession.
        """
        self._current = ChatSession(
            id=str(uuid.uuid4()),
            title=title,
            messages=(),
        )
        return self._current

    def load_session(self, session_id: str) -> ChatSession | None:
        """Load a session from SQLite into memory.

        Args:
            session_id: The session UUID to load.

        Returns:
            The ChatSession if found, None otherwise.
        """
        loaded = self._memory.get(session_id)
        if loaded:
            self._current = loaded
        return loaded

    def save_to_memory(self) -> ChatSession:
        """Save current session to SQLite.

        Returns:
            The saved ChatSession.

        Raises:
            ValueError: If no current session exists.
        """
        if self._current is None:
            raise ValueError("No active session to save")

        self._current = ChatSession(
            id=self._current.id,
            title=self._current.title,
            messages=self._current.messages,
            created_at=self._current.created_at,
            updated_at=datetime.now(),
            summary=self._current.summary,
            tags=self._current.tags,
        )
        self._memory.save(self._current)
        return self._current

    def clear_memory(self) -> None:
        """Clear current in-memory session (does not delete from SQLite)."""
        self._current = None

    async def chat(
        self,
        query: str,
        *,
        use_kb: Annotated[bool, {"description": "Search KB for context"}] = True,
        top_k: Annotated[int, {"ge": 1, "le": 20}] = 5,
    ) -> AsyncIterator[str]:
        """Process a chat query with optional KB enrichment.

        Appends user message and assistant response to current session.
        Does NOT auto-save to SQLite - use save_to_memory() explicitly.

        Args:
            query: The user's query.
            use_kb: Whether to search the knowledge base.
            top_k: Number of KB results to fetch.

        Yields:
            Text chunks from the LLM response.
        """
        # Ensure we have a current session
        if self._current is None:
            self.start_new_session()
        assert self._current is not None

        context_text = ""
        if use_kb:
            results = await self._kb.search(query, top_k=top_k)
            if results:
                context_text = self._build_context(results)
                self._ui.print_search_results(results, query)

        prompt = self._enrich_prompt(query, context_text)

        # Convert current session to Conversation for LLM
        conversation = self._current.to_conversation()

        response_chunks: list[str] = []
        async for chunk in self._llm.generate_stream(prompt, conversation):  # type: ignore[misc]
            response_chunks.append(chunk)
            yield chunk

        full_response = "".join(response_chunks)

        # Append messages to current session
        user_msg = Message(role="user", content=query)
        assistant_msg = Message(role="assistant", content=full_response)

        self._current = ChatSession(
            id=self._current.id,
            title=self._current.title,
            messages=(*self._current.messages, user_msg, assistant_msg),
            created_at=self._current.created_at,
            updated_at=datetime.now(),
            summary=self._current.summary,
            tags=self._current.tags,
        )

    def update_title(self, title: str) -> bool:
        """Update current session title.

        Args:
            title: New title.

        Returns:
            True if updated, False if no session.
        """
        if self._current is None:
            return False
        self._current = ChatSession(
            id=self._current.id,
            title=title,
            messages=self._current.messages,
            created_at=self._current.created_at,
            updated_at=self._current.updated_at,
            summary=self._current.summary,
            tags=self._current.tags,
        )
        return True

    def export_to_obsidian(
        self, custom_title: str | None = None
    ) -> Path | None:
        """Export current session to Obsidian vault.

        Args:
            custom_title: Optional custom title override.

        Returns:
            Path to exported file, or None if no obsidian writer or no session.
        """
        if self._obsidian is None or self._current is None:
            return None

        messages = [
            {"role": m.role, "content": m.content}
            for m in self._current.messages
        ]

        title = custom_title or self._current.title
        path = self._obsidian.save_chat_session(
            session_id=self._current.id,
            title=title,
            messages=messages,  # type: ignore[arg-type]
            summary=self._current.summary,
            custom_tags=list(self._current.tags),
        )
        return path

    def extract_knowledge(
        self,
        title: str,
        content: str,
        source_session: str | None = None,
        tags: list[str] | None = None,
    ) -> Path | None:
        """Extract a knowledge fragment to Obsidian.

        Args:
            title: Knowledge note title.
            content: Content to save.
            source_session: Optional session ID this was extracted from.
            tags: Optional custom tags.

        Returns:
            Path to exported file, or None if no obsidian writer.
        """
        if self._obsidian is None:
            return None

        session_id = (
            source_session or self._current.id if self._current else None
        )
        path = self._obsidian.save_knowledge(
            title=title,
            content=content,
            source_session=session_id,
            custom_tags=tags,
        )
        return path

    def list_sessions(self, limit: int = 20) -> list[ChatSession]:
        """List saved sessions from SQLite.

        Args:
            limit: Maximum sessions to return.

        Returns:
            List of ChatSession objects.
        """
        return self._memory.list(limit=limit)

    def search_sessions(self, query: str, limit: int = 5) -> list[ChatSession]:
        """Search saved sessions by content.

        Args:
            query: Search query.
            limit: Maximum results.

        Returns:
            List of matching ChatSession objects.
        """
        return self._memory.search(query, limit=limit)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session from SQLite.

        Args:
            session_id: Session UUID to delete.

        Returns:
            True if deleted, False if not found.
        """
        deleted = self._memory.delete(session_id)
        if deleted and self._current and self._current.id == session_id:
            self.clear_memory()
        return deleted

    def _build_context(self, results: tuple[SearchResult, ...]) -> str:
        """Build context string from search results."""
        if not results:
            return ""

        sections = ["[CONTEXT FROM KNOWLEDGE BASE]\n"]
        for i, result in enumerate(results, 1):
            doc = result.document
            matched = result.matched_text[:200] + (
                "..." if len(result.matched_text) > 200 else ""
            )
            sections.append(f"\n## Source {i}: {doc.title}")
            if doc.tags:
                sections.append(f"Tags: {', '.join(doc.tags)}")
            sections.append(f"\n{matched}\n")

        return "\n".join(sections)

    def _enrich_prompt(self, query: str, context: str) -> str:
        """Enrich the user query with KB context."""
        if context:
            return f"{context}\n\n[USER QUERY]\n{query}"
        return query
