"""Domain ports - Contracts (Protocols) for dependency inversion.

These are pure interface definitions. No implementation here.
Domain must NOT know about Ollama, Rich, or any infrastructure.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Annotated

if TYPE_CHECKING:
    from .models import Conversation, Document, SearchResult


class LLMPort(ABC):
    """Port for LLM interaction. Implemented by OllamaAdapter."""

    @abstractmethod
    async def generate_stream(
        self, prompt: str, conversation: Conversation | None = None
    ) -> AsyncIterator[str]:
        """Generate a streaming response from the LLM.

        Args:
            prompt: The input prompt (may include context from KB).
            conversation: Optional conversation history.

        Yields:
            Text chunks as they are generated.

        Raises:
            LLMError: If the LLM fails to respond.
        """
        ...

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the LLM backend is available.

        Returns:
            True if the backend is healthy, False otherwise.
        """
        ...


class KBPort(ABC):
    """Port for knowledge base operations. Implemented by KBLocalAdapter."""

    @abstractmethod
    async def search(
        self,
        query: str,
        *,
        top_k: Annotated[int, {"ge": 1, "le": 100}] = 5,
    ) -> tuple[SearchResult, ...]:
        """Search the knowledge base for relevant documents.

        Args:
            query: The search query (case-insensitive, token-based).
            top_k: Maximum number of results to return (default 5).

        Returns:
            A tuple of SearchResult ordered by relevance score.

        Scoring:
            - Exact phrase match: 100 points
            - Word/token match: 10 points per match
            - Partial substring match: 1 point per match
            - Score normalized by document length
        """
        ...

    @abstractmethod
    async def add_document(self, document: Document) -> None:
        """Add a document to the knowledge base.

        Args:
            document: The document to add.

        Raises:
            KBError: If writing fails.
        """
        ...

    @abstractmethod
    async def get_document(self, doc_id: str) -> Document | None:
        """Retrieve a document by ID.

        Args:
            doc_id: The document ID.

        Returns:
            The Document if found, None otherwise.
        """
        ...

    @abstractmethod
    async def list_documents(self) -> tuple[Document, ...]:
        """List all documents in the knowledge base.

        Returns:
            A tuple of all documents.
        """
        ...

    @abstractmethod
    async def get_document_content(self, doc_id: str) -> str:
        """Get the full text content of a document.

        Args:
            doc_id: The document ID.

        Returns:
            The document text content.

        Raises:
            KBError: If the document cannot be read.
        """
        ...


class UIPort(ABC):
    """Port for UI rendering. Implemented by RichAdapter."""

    @abstractmethod
    def print_stream(self, text: str) -> None:
        """Print text with streaming effect (spinner, etc)."""
        ...

    @abstractmethod
    def print_message(self, role: str, content: str) -> None:
        """Print a chat message with formatting.

        Args:
            role: 'user' or 'assistant'
            content: The message content.
        """
        ...

    @abstractmethod
    def print_error(self, message: str) -> None:
        """Print an error message with styling."""
        ...

    @abstractmethod
    def print_info(self, message: str) -> None:
        """Print an info message."""
        ...

    @abstractmethod
    def print_success(self, message: str) -> None:
        """Print a success message."""
        ...

    @abstractmethod
    def print_search_results(
        self,
        results: tuple[SearchResult, ...],
        query: str,
    ) -> None:
        """Print search results with formatting."""
        ...
