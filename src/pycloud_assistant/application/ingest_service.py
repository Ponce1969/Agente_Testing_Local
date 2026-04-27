"""Ingest service - Parses HTML and stores to knowledge base."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..domain.ports import KBPort, UIPort
    from ..infrastructure.notebooklm_parser import NotebookLMParser

from ..domain.exceptions import KBError
from ..domain.models import Document


class IngestService:
    """Handles ingestion of NotebookLM HTML exports to the KB.

    Flow:
        1. Parse HTML with NotebookLMParser
        2. Create Document model
        3. Save processed markdown to KB
        4. Update index.json via KBPort
    """

    def __init__(
        self,
        kb: KBPort,
        ui: UIPort,
        parser: NotebookLMParser,
        raw_dir: Path,
        processed_dir: Path,
    ) -> None:
        self._kb = kb
        self._ui = ui
        self._parser = parser
        self._raw_dir = raw_dir
        self._processed_dir = processed_dir

    async def ingest_file(self, html_path: Path) -> Document:
        """Ingest a single HTML file from NotebookLM export.

        Args:
            html_path: Path to the HTML file.

        Returns:
            The created Document.

        Raises:
            KBError: If file cannot be read or KB operation fails.
        """
        self._ui.print_info(f"Ingesting: {html_path.name}")

        try:
            html_content = html_path.read_text(encoding="utf-8")
        except OSError as e:
            msg = f"Failed to read HTML file: {html_path}"
            raise KBError(msg, cause=e) from e

        blocks = self._parser.parse(html_content)

        if not blocks:
            raise KBError(f"No content blocks found in {html_path.name}")

        full_text = "\n\n".join(block.text for block in blocks)
        title = blocks[0].title if blocks else "untitled"

        doc_hash = hashlib.sha256(full_text.encode()).hexdigest()[:12]

        doc = Document(
            id=str(uuid.uuid4()),
            path=self._processed_dir / f"{doc_hash}.md",
            title=title,
            tags=tuple(tag for block in blocks for tag in block.tags),
            hash=doc_hash,
        )

        self._processed_dir.mkdir(parents=True, exist_ok=True)
        doc.path.write_text(full_text, encoding="utf-8")

        await self._kb.add_document(doc)
        self._ui.print_success(f"Ingested: {title}")

        return doc

    async def ingest_directory(self, directory: Path) -> tuple[Document, ...]:
        """Ingest all HTML files in a directory.

        Args:
            directory: Path to directory containing HTML files.

        Returns:
            A tuple of created Documents.
        """
        html_files = sorted(directory.glob("*.html"))
        if not html_files:
            self._ui.print_info(f"No HTML files found in {directory}")
            return ()

        self._ui.print_info(f"Found {len(html_files)} HTML file(s) to ingest")

        documents: list[Document] = []
        for html_path in html_files:
            try:
                doc = await self.ingest_file(html_path)
                documents.append(doc)
            except KBError as e:
                self._ui.print_error(f"Failed to ingest {html_path.name}: {e.message}")

        return tuple(documents)
