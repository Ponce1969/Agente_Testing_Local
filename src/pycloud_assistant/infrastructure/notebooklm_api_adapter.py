"""NotebookLM API adapter - Sync content from NotebookLM to local KB."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from dotenv import load_dotenv

if TYPE_CHECKING:
    from ..domain.models import Document

from ..domain.exceptions import KBError
from ..domain.ports import KBPort

# Load .env file if present
load_dotenv()


@dataclass(frozen=True, slots=True)
class NotebookLMConfig:
    """Configuration for NotebookLM API."""

    notebook_id: str
    token: str | None = None
    host: str | None = None


def _load_config_from_env() -> NotebookLMConfig:
    """Load configuration from environment variables.

    Reads:
        NOTEBOOK_ID - NotebookLM notebook ID
        NOTEBOOKLM_TOKEN - Authentication token
    """
    notebook_id = os.getenv("NOTEBOOK_ID", "")
    token = os.getenv("NOTEBOOKLM_TOKEN")

    if not notebook_id:
        raise KBError(
            "NOTEBOOK_ID not set. "
            "Get it from your NotebookLM notebook URL."
        )

    return NotebookLMConfig(notebook_id=notebook_id, token=token)


class NotebookLMAPISyncer:
    """Syncs content from NotebookLM API to local knowledge base.

    This is NOT a KBPort implementation. It downloads content from
    NotebookLM's API and saves it to local files that KBLocalAdapter
    can then search.

    Usage:
        syncer = NotebookLMAPISyncer()
        await syncer.sync_to_kb(kb_adapter)

    Or with custom config:
        config = NotebookLMConfig(notebook_id="...", token="...")
        syncer = NotebookLMAPISyncer(config)
    """

    def __init__(self, config: NotebookLMConfig | None = None) -> None:
        self._config = config or _load_config_from_env()

    async def list_sources(self) -> list[dict[str, object]]:
        """List all sources in the Notebook.

        Returns:
            List of source metadata dicts.

        Raises:
            KBError: If authentication fails or notebook not found.
        """
        from notebooklm import NotebookLMClient, RPCError

        try:
            async with await NotebookLMClient.from_storage() as client:
                try:
                    notebook = await client.notebooks.get(self._config.notebook_id)
                except RPCError as e:
                    raise KBError(
                        f"Notebook not found: {self._config.notebook_id}. "
                        f"Check your NOTEBOOK_ID in .env",
                        cause=e,
                    ) from e

                sources = await client.sources.list(notebook.id)
                return [
                    {
                        "id": s.id,
                        "name": s.title or "untitled",
                        "type": s.kind if hasattr(s, "kind") else "unknown",
                    }
                    for s in sources
                ]
        except FileNotFoundError as e:
            raise KBError(
                "Not authenticated. Run 'notebooklm login' first to authenticate.",
                cause=e,
            ) from e

    async def get_source_content(self, source_id: str) -> str:
        """Get the full text content of a source.

        Args:
            source_id: The source ID from NotebookLM.

        Returns:
            The full text content of the source.

        Raises:
            KBError: If authentication fails or source not found.
        """
        from notebooklm import NotebookLMClient

        try:
            async with await NotebookLMClient.from_storage() as client:
                guide = await client.sources.get_guide(
                    self._config.notebook_id, source_id
                )
                return guide.get("content", guide.get("summary", ""))
        except FileNotFoundError as e:
            raise KBError(
                "Not authenticated. Run 'notebooklm login' first to authenticate.",
                cause=e,
            ) from e

    async def sync_to_kb(
        self,
        kb: KBPort,
        ui: NotebookLMUISync | None = None,
    ) -> tuple[Document, ...]:
        """Sync all sources from NotebookLM to the local KB.

        Args:
            kb: The KBPort adapter to use for storage.
            ui: Optional UI for progress updates.

        Returns:
            Tuple of created Document objects.
        """
        import hashlib
        import uuid

        from ..domain.models import Document

        if ui:
            ui.print_info("Fetching sources from NotebookLM...")

        sources = await self.list_sources()

        if not sources:
            if ui:
                ui.print_info("No sources found in NotebookLM notebook.")
            return ()

        if ui:
            ui.print_info(f"Found {len(sources)} source(s)")

        documents: list[Document] = []

        for source in sources:
            source_id = source.get("id", "")
            name = source.get("name", "unknown")
            source_type_raw = source.get("type", "unknown")

            # Convert enum to string (no more ASCII stripping - let UI handle encoding)
            source_type = str(source_type_raw).replace("SourceType.", "")

            if ui:
                ui.print_info(f"Fetching: {name} ({source_type})")

            try:
                content = await self.get_source_content(source_id)
            except Exception as e:
                if ui:
                    ui.print_error(f"Failed to fetch {name}: {e}")
                continue

            doc_hash = hashlib.sha256(content.encode()).hexdigest()[:12]

            doc = Document(
                id=str(uuid.uuid4()),
                path=Path(f"notebooklm_{source_id[:8]}_{doc_hash}.md"),
                title=name,
                source=f"notebooklm:{source_type}",
                tags=(source_type,),
                hash=doc_hash,
            )

            try:
                await kb.add_document(doc)
                documents.append(doc)
                if ui:
                    ui.print_success(f"Synced: {name}")
            except Exception as e:
                if ui:
                    ui.print_error(f"Failed to save {name}: {e}")

        return tuple(documents)


class NotebookLMUISync:
    """UI interface for sync operations. Used by ChatService."""

    def print_info(self, message: str) -> None:
        """Print info message."""
        print(f"Info: {message}")

    def print_success(self, message: str) -> None:
        """Print success message."""
        print(f"OK: {message}")

    def print_error(self, message: str) -> None:
        """Print error message."""
        print(f"Error: {message}")
