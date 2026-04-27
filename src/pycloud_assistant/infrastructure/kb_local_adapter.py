"""KB Local adapter - Implements KBPort with filesystem-based keyword search."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

if TYPE_CHECKING:
    from ..domain.models import Document, SearchResult

from ..domain.exceptions import KBError
from ..domain.models import Chunk, Document, SearchResult


class KBLocalAdapter:
    """Filesystem-based knowledge base with keyword search.

    Implements KBPort for local storage with scoring-based search.
    Directory structure:
        knowledge_base/
            raw_exports/   (HTML input)
            processed/     (Markdown output)
            index.json     (document metadata)
    """

    EXACT_PHRASE_SCORE = 100

    def __init__(
        self,
        base_dir: Path,
        *,
        top_k_default: Annotated[int, {"ge": 1, "le": 100}] = 5,
    ) -> None:
        self._base_dir = base_dir
        self._index_path = base_dir / "index.json"
        self._processed_dir = base_dir / "processed"
        self._top_k_default = top_k_default

    async def search(
        self,
        query: str,
        *,
        top_k: Annotated[int, {"ge": 1, "le": 100}] = 5,
    ) -> tuple[SearchResult, ...]:
        """Search knowledge base with keyword scoring.

        Args:
            query: Case-insensitive search query.
            top_k: Maximum results to return.

        Returns:
            Tuple of SearchResult ordered by relevance score.

        Scoring:
            - Exact phrase match: 100 points
            - Word/token match: 10 points per match
            - Partial substring match: 1 point per match
            - Score normalized by document length
        """
        query_lower = query.lower()
        tokens = self._tokenize(query_lower)
        phrase_score = (
            self.EXACT_PHRASE_SCORE if f" {query_lower} " in query_lower else 0
        )

        results: list[SearchResult] = []
        documents = await self.list_documents()

        for doc in documents:
            content = await self.get_document_content(doc.id)
            content_lower = content.lower()

            score = self._calculate_score(
                query_lower, tokens, content_lower, phrase_score
            )

            if score > 0:
                matched = self._find_matched_text(query_lower, content_lower, content)
                chunk = Chunk(
                    id=f"{doc.id}-0",
                    document_id=doc.id,
                    start=0,
                    end=min(len(content), 512),
                    text=matched[:512],
                )
                results.append(
                    SearchResult(
                        document=doc,
                        chunk=chunk,
                        score=score,
                        matched_text=matched,
                    )
                )

        results.sort(key=lambda r: r.score, reverse=True)
        return tuple(results[:top_k])

    def _tokenize(self, text: str) -> tuple[str, ...]:
        """Tokenize text into words for matching.

        Args:
            text: Lowercase text to tokenize.

        Returns:
            Tuple of word tokens.
        """
        return tuple(word for word in re.split(r"\W+", text) if word)

    def _calculate_score(
        self,
        query: str,
        tokens: tuple[str, ...],
        content: str,
        phrase_score: int,
    ) -> float:
        """Calculate relevance score for a document.

        Args:
            query: Original lowercase query.
            tokens: Tokenized query words.
            content: Lowercase document content.
            phrase_score: Bonus for exact phrase match.

        Returns:
            Normalized score (0 if no match).
        """
        word_matches = sum(1 for token in tokens if token in content)
        partial_matches = sum(
            1
            for token in tokens
            if token not in content and any(token in word for word in content.split())
        )

        raw_score = phrase_score + (word_matches * 10) + partial_matches

        if raw_score == 0:
            return 0.0

        length_normalizer = min(len(content) / 1000, 1.0)
        return raw_score / length_normalizer

    def _find_matched_text(
        self,
        query: str,
        content_lower: str,
        content: str,
    ) -> str:
        """Find the best matching text snippet.

        Args:
            query: Lowercase query.
            content_lower: Lowercase content.
            content: Original content.

        Returns:
            Text snippet around the best match.
        """
        idx = content_lower.find(query)
        if idx == -1:
            for token in query.split():
                idx = content_lower.find(token)
                if idx != -1:
                    break

        if idx == -1:
            return content[:200]

        start = max(0, idx - 50)
        end = min(len(content), idx + len(query) + 150)
        snippet = content[start:end]

        if start > 0:
            snippet = "..." + snippet
        if end < len(content):
            snippet = snippet + "..."

        return snippet

    async def add_document(self, document: Document) -> None:
        """Add a document to the knowledge base index.

        Args:
            document: The document to add.

        Raises:
            KBError: If index update fails.
        """
        index = await self._load_index()

        # Check for existing document by hash to avoid duplicates
        existing = [
            d for d in index.get("documents", [])
            if d.get("hash") == document.hash
        ]
        if existing:
            return

        index.setdefault("documents", []).append(document.to_dict())

        try:
            self._index_path.parent.mkdir(parents=True, exist_ok=True)
            self._index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
        except OSError as e:
            msg = f"Failed to update index: {e}"
            raise KBError(msg, cause=e) from e

    async def get_document(self, doc_id: str) -> Document | None:
        """Retrieve a document by ID.

        Args:
            doc_id: The document ID.

        Returns:
            Document if found and file exists, None otherwise.
        """
        index = await self._load_index()
        for doc_data in index.get("documents", []):
            if doc_data["id"] == doc_id:
                doc = Document.from_dict(doc_data)
                if doc.path.exists():
                    return doc
                print(f"[yellow]Skipping missing file: {doc.path.name}[/yellow]")
                return None
        return None

    async def list_documents(self) -> tuple[Document, ...]:
        """List all documents in the knowledge base.

        Returns:
            Tuple of all documents whose files exist on disk.
        """
        index = await self._load_index()
        result = []
        for doc_data in index.get("documents", []):
            doc = Document.from_dict(doc_data)
            if doc.path.exists():
                result.append(doc)
            else:
                print(f"[yellow]Skipping missing file: {doc.path.name}[/yellow]")
        return tuple(result)

    async def get_document_content(self, doc_id: str) -> str:
        """Get full text content of a document.

        Args:
            doc_id: The document ID.

        Returns:
            Document text content.

        Raises:
            KBError: If document cannot be read.
        """
        doc = await self.get_document(doc_id)
        if not doc:
            raise KBError(f"Document not found: {doc_id}")

        if not doc.path.exists():
            raise KBError(f"Document file missing: {doc.path}")

        try:
            return doc.path.read_text(encoding="utf-8")
        except OSError as e:
            msg = f"Failed to read document: {e}"
            raise KBError(msg, cause=e) from e

    async def _load_index(self) -> dict[str, object]:
        """Load the index.json file.

        Returns:
            The index data as a dict.
        """
        if not self._index_path.exists():
            return {"version": "1.0", "documents": []}

        try:
            text = self._index_path.read_text(encoding="utf-8")
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise KBError("Corrupted index.json", cause=e) from e
        except OSError as e:
            raise KBError(f"Failed to read index: {e}", cause=e) from e
