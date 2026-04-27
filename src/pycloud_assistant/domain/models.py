"""Domain models - Pure domain, no infrastructure dependencies."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Annotated


@dataclass(frozen=True, slots=True)
class Document:
    """A document ingested from NotebookLM HTML export."""

    id: str
    path: Path
    title: str
    source: str = "notebooklm"
    tags: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=datetime.now)
    hash: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary for JSON storage."""
        return {
            "id": self.id,
            "path": str(self.path),
            "title": self.title,
            "source": self.source,
            "tags": list(self.tags),
            "created_at": self.created_at.isoformat(),
            "hash": self.hash,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Document:
        """Deserialize from dictionary."""
        return cls(
            id=data["id"],
            path=Path(data["path"]),
            title=data["title"],
            source=data.get("source", "notebooklm"),
            tags=tuple(data.get("tags", [])),
            created_at=datetime.fromisoformat(data["created_at"]),
            hash=data.get("hash"),
        )


@dataclass(frozen=True, slots=True)
class Chunk:
    """A chunk within a document for future RAG support."""

    id: str
    document_id: str
    start: int
    end: int
    text: str
    embedding: list[float] | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary for JSON storage."""
        return {
            "id": self.id,
            "document_id": self.document_id,
            "start": self.start,
            "end": self.end,
            "embedding": self.embedding,
        }


@dataclass(frozen=True, slots=True)
class Message:
    """A single message in a conversation."""

    role: Annotated[str, {"choices": ["user", "assistant"]}]
    content: str
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class Conversation:
    """A conversation session with context."""

    id: str
    messages: tuple[Message, ...] = ()
    created_at: datetime = field(default_factory=datetime.now)

    def add_message(
        self,
        role: Annotated[str, {"choices": ["user", "assistant"]}],
        content: str,
    ) -> Conversation:
        """Return a new Conversation with an appended message."""
        new_message = Message(role=role, content=content)
        return Conversation(
            id=self.id,
            messages=(*self.messages, new_message),
            created_at=self.created_at,
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary."""
        return {
            "id": self.id,
            "messages": [m.to_dict() for m in self.messages],
            "created_at": self.created_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class SearchResult:
    """A ranked search result from the knowledge base."""

    document: Document
    chunk: Chunk | None
    score: float
    matched_text: str

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary."""
        result: dict[str, object] = {
            "document": self.document.to_dict(),
            "score": self.score,
            "matched_text": self.matched_text,
        }
        if self.chunk:
            result["chunk"] = self.chunk.to_dict()
        return result


@dataclass(frozen=True, slots=True)
class ChatSession:
    """A persisted chat session stored in SQLite."""

    id: str
    title: str
    messages: tuple[Message, ...]
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    summary: str | None = None
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary for SQLite storage."""
        return {
            "id": self.id,
            "title": self.title,
            "messages": json.dumps([m.to_dict() for m in self.messages]),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "summary": self.summary,
            "tags": json.dumps(list(self.tags)),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> ChatSession:
        """Deserialize from dictionary."""
        raw_messages = json.loads(data["messages"])
        raw_tags = json.loads(data["tags"]) if data.get("tags") else []
        return cls(
            id=data["id"],
            title=data["title"],
            messages=tuple(Message(**m) for m in raw_messages),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            summary=data.get("summary"),
            tags=tuple(raw_tags),
        )

    def to_conversation(self) -> Conversation:
        """Convert to a Conversation domain model."""
        return Conversation(
            id=self.id,
            messages=self.messages,
            created_at=self.created_at,
        )
