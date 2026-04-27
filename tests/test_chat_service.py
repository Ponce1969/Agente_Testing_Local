"""Tests for the chat service."""

from __future__ import annotations

from pathlib import Path
from typing import AsyncIterator
from unittest.mock import MagicMock

import pytest

from pycloud_assistant.application.chat_service import ChatService
from pycloud_assistant.domain.models import Conversation, Document, Message, SearchResult
from pycloud_assistant.domain.ports import KBPort, LLMPort, UIPort


class MockLLMPort:
    """Mock LLM port for testing."""

    def __init__(self, response: str = "Test response") -> None:
        self._response = response
        self.generate_stream_called_with: list[tuple[str, Conversation | None]] = []

    async def generate_stream(
        self,
        prompt: str,
        conversation: Conversation | None = None,
    ) -> AsyncIterator[str]:
        """Yield the configured response."""
        self.generate_stream_called_with.append((prompt, conversation))
        yield self._response

    async def health_check(self) -> bool:
        """Always healthy."""
        return True


class MockKBPort:
    """Mock KB port for testing."""

    def __init__(self, results: tuple[SearchResult, ...] = ()) -> None:
        self._results = results
        self.search_called_with: list[tuple[str, int]] = []

    async def search(
        self,
        query: str,
        *,
        top_k: int = 5,
    ) -> tuple[SearchResult, ...]:
        """Return configured results."""
        self.search_called_with.append((query, top_k))
        return self._results

    async def add_document(self, document: Document) -> None:
        """No-op for mock."""
        pass

    async def get_document(self, doc_id: str) -> Document | None:
        """No-op for mock."""
        return None

    async def list_documents(self) -> tuple[Document, ...]:
        """No-op for mock."""
        return ()

    async def get_document_content(self, doc_id: str) -> str:
        """No-op for mock."""
        return ""


class MockUIPort:
    """Mock UI port for testing."""

    def __init__(self) -> None:
        self.print_stream_called: list[str] = []
        self.print_message_called: list[tuple[str, str]] = []
        self.print_error_called: list[str] = []
        self.print_info_called: list[str] = []
        self.print_success_called: list[str] = []
        self.print_search_results_called: list[tuple[tuple[SearchResult, ...], str]] = []

    def print_stream(self, text: str) -> None:
        self.print_stream_called.append(text)

    def print_message(self, role: str, content: str) -> None:
        self.print_message_called.append((role, content))

    def print_error(self, message: str) -> None:
        self.print_error_called.append(message)

    def print_info(self, message: str) -> None:
        self.print_info_called.append(message)

    def print_success(self, message: str) -> None:
        self.print_success_called.append(message)

    def print_search_results(self, results: tuple[SearchResult, ...], query: str) -> None:
        self.print_search_results_called.append((results, query))


class TestChatService:
    """Tests for ChatService."""

    @pytest.fixture
    def mock_llm(self) -> MockLLMPort:
        return MockLLMPort(response="Mock LLM response")

    @pytest.fixture
    def mock_kb(self) -> MockKBPort:
        return MockKBPort()

    @pytest.fixture
    def mock_ui(self) -> MockUIPort:
        return MockUIPort()

    @pytest.fixture
    def service(
        self, mock_llm: MockLLMPort, mock_kb: MockKBPort, mock_ui: MockUIPort
    ) -> ChatService:
        return ChatService(llm=mock_llm, kb=mock_kb, ui=mock_ui)

    @pytest.mark.asyncio
    async def test_chat_without_kb(
        self,
        service: ChatService,
        mock_llm: MockLLMPort,
        mock_ui: MockUIPort,
    ) -> None:
        """Chat without KB search when use_kb=False."""
        chunks: list[str] = []
        async for chunk in service.chat("test query", use_kb=False):
            chunks.append(chunk)

        assert "".join(chunks) == "Mock LLM response"
        assert len(mock_llm.generate_stream_called_with) == 1
        prompt, conv = mock_llm.generate_stream_called_with[0]
        assert prompt == "test query"
        # Conversation is created for history tracking even without KB
        assert conv is not None
        # Messages are added after streaming completes
        assert len(service.conversation.messages) == 2

    @pytest.mark.asyncio
    async def test_chat_with_kb_search(
        self,
        service: ChatService,
        mock_llm: MockLLMPort,
        mock_kb: MockKBPort,
    ) -> None:
        """Chat with KB search when use_kb=True."""
        doc = Document(
            id="test-doc",
            path=Path("test.md"),
            title="Test Doc",
            tags=("test",),
        )
        result = SearchResult(
            document=doc,
            chunk=None,
            score=10.0,
            matched_text="matched content",
        )
        mock_kb._results = (result,)

        chunks: list[str] = []
        async for chunk in service.chat("test query", use_kb=True, top_k=3):
            chunks.append(chunk)

        assert len(mock_kb.search_called_with) == 1
        query, top_k = mock_kb.search_called_with[0]
        assert query == "test query"
        assert top_k == 3

    @pytest.mark.asyncio
    async def test_build_context_creates_format_string(
        self,
        service: ChatService,
    ) -> None:
        """_build_context creates proper context string."""
        doc = Document(
            id="doc-1",
            path=Path("async-python.md"),
            title="Async Python Guide",
            tags=("python", "async"),
        )
        result = SearchResult(
            document=doc,
            chunk=None,
            score=100.0,
            matched_text="async python patterns for concurrent programming",
        )

        context = service._build_context((result,))

        assert "CONTEXT FROM KNOWLEDGE BASE" in context
        assert "Async Python Guide" in context
        assert "python, async" in context
        assert "async python patterns" in context

    @pytest.mark.asyncio
    async def test_enrich_prompt_with_context(
        self,
        service: ChatService,
    ) -> None:
        """_enrich_prompt adds KB context to query."""
        query = "How do I use async?"
        context = "[CONTEXT]\nSome context text\n"

        enriched = service._enrich_prompt(query, context)

        assert context in enriched
        assert query in enriched
        assert enriched.startswith(context)

    @pytest.mark.asyncio
    async def test_enrich_prompt_without_context(
        self,
        service: ChatService,
    ) -> None:
        """_enrich_prompt returns query as-is when no context."""
        query = "Simple query"

        enriched = service._enrich_prompt(query, "")

        assert enriched == query

    @pytest.mark.asyncio
    async def test_conversation_tracking(
        self,
        service: ChatService,
        mock_llm: MockLLMPort,
    ) -> None:
        """Service tracks conversation history."""
        assert service.conversation is None

        service.start_conversation()
        assert service.conversation is not None

        async for _ in service.chat("first message", use_kb=False):
            pass

        assert len(service.conversation.messages) == 2
        assert service.conversation.messages[0].role == "user"
        assert service.conversation.messages[0].content == "first message"
        assert service.conversation.messages[1].role == "assistant"
        assert service.conversation.messages[1].content == "Mock LLM response"

    @pytest.mark.asyncio
    async def test_health_check(
        self,
        service: ChatService,
        mock_llm: MockLLMPort,
    ) -> None:
        """health_check delegates to LLM port."""
        result = await service.health_check()

        assert result is True
