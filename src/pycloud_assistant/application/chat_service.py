"""Chat service - Orchestrates KB search + LLM generation."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from ..domain.models import Conversation, SearchResult
from ..domain.ports import KBPort, LLMPort, UIPort


class ChatService:
    """Orchestrates the chat flow: KB search → enrich prompt → LLM stream.

    This is the main application service. It coordinates the ports
    without knowing their concrete implementations.
    """

    def __init__(
        self,
        llm: LLMPort,
        kb: KBPort,
        ui: UIPort,
    ) -> None:
        self._llm = llm
        self._kb = kb
        self._ui = ui
        self._conversation: Conversation | None = None

    @property
    def conversation(self) -> Conversation | None:
        """Get the current conversation or None."""
        return self._conversation

    def start_conversation(self) -> Conversation:
        """Start a new conversation."""
        self._conversation = Conversation(id=str(uuid.uuid4()))
        return self._conversation

    async def chat(
        self,
        query: str,
        *,
        use_kb: Annotated[bool, {"description": "Search KB for context"}] = True,
        top_k: Annotated[int, {"ge": 1, "le": 20}] = 5,
    ) -> AsyncIterator[str]:
        """Process a chat query with optional KB enrichment.

        Args:
            query: The user's query.
            use_kb: Whether to search the knowledge base.
            top_k: Number of KB results to fetch.

        Yields:
            Text chunks from the LLM response.

        Flow:
            1. Search KB if use_kb=True
            2. Enrich prompt with KB context
            3. Stream LLM response
        """
        context_text = ""
        if use_kb:
            results = await self._kb.search(query, top_k=top_k)
            if results:
                context_text = self._build_context(results)
                self._ui.print_search_results(results, query)

        prompt = self._enrich_prompt(query, context_text)

        if self._conversation is None:
            self.start_conversation()

        response_chunks: list[str] = []
        async for chunk in self._llm.generate_stream(prompt, self._conversation):
            response_chunks.append(chunk)
            yield chunk

        full_response = "".join(response_chunks)
        if self._conversation:
            self._conversation = self._conversation.add_message("user", query)
            self._conversation = self._conversation.add_message(
                "assistant", full_response
            )

    def _build_context(self, results: tuple[SearchResult, ...]) -> str:
        """Build context string from search results.

        Args:
            results: Search results ordered by relevance.

        Returns:
            A formatted context string for the LLM prompt.
        """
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
        """Enrich the user query with KB context.

        Args:
            query: The original user query.
            context: The KB context string (empty if no KB).

        Returns:
            The enriched prompt for the LLM.
        """
        if context:
            return f"{context}\n\n[USER QUERY]\n{query}"
        return query

    async def health_check(self) -> bool:
        """Check if the LLM backend is healthy."""
        return await self._llm.health_check()
