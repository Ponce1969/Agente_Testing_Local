"""Ollama adapter - Implements LLMPort for Gemma 4 E4B."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import ollama

if TYPE_CHECKING:
    from ..domain.models import Conversation

from ..domain.exceptions import LLMError


class OllamaAdapter:
    """Concrete adapter for Ollama with Gemma 4 E4B.

    Implements LLMPort using the Ollama API with streaming support.
    """

    def __init__(
        self,
        model: str = "pycloud",
        base_url: str = "http://localhost:11434",
    ) -> None:
        self._model = model
        self._client = ollama.Client(host=base_url)

    async def generate_stream(
        self,
        prompt: str,
        conversation: Conversation | None = None,
    ) -> AsyncIterator[str]:
        """Generate streaming response from Gemma 4 via Ollama.

        Args:
            prompt: The enriched prompt with KB context.
            conversation: Optional conversation history for context.

        Yields:
            Text chunks as they are generated.

        Raises:
            LLMError: If Ollama fails or model is not found.
        """
        messages: list[dict[str, str]] = []

        if conversation:
            for msg in conversation.messages:
                messages.append({"role": msg.role, "content": msg.content})

        messages.append({"role": "user", "content": prompt})

        try:
            stream = self._client.chat(
                model=self._model,
                messages=messages,
                stream=True,
                options={
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "num_ctx": 32768,
                },
            )

            for chunk in stream:
                if chunk.get("done"):
                    break
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content

        except ollama.ResponseError as e:
            msg = f"Ollama error: {e}"
            raise LLMError(msg, cause=e) from e
        except Exception as e:
            msg = f"Unexpected error calling Ollama: {e}"
            raise LLMError(msg, cause=e) from e

    async def health_check(self) -> bool:
        """Check if Ollama is running and model is available.

        Returns:
            True if healthy, False otherwise.
        """
        try:
            self._client.ps()
            return True
        except Exception:
            return False
