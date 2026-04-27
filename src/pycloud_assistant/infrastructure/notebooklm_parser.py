"""NotebookLM HTML parser - Tolerant parser for NotebookLM exports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bs4 import BeautifulSoup


@dataclass(frozen=True, slots=True)
class ParsedBlock:
    """A parsed content block from NotebookLM HTML."""

    title: str
    text: str
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Serialize to dictionary."""
        return {
            "title": self.title,
            "text": self.text,
            "tags": list(self.tags),
        }


class NotebookLMParser:
    """Tolerant parser for NotebookLM HTML exports.

    NotebookLM doesn't have a stable API, so we parse HTML exports
    with resilient selectors that handle minor structure changes.

    Strategy:
        1. Find content blocks (div.source-item or similar)
        2. Extract title from h1/h2/h3 with fallback
        3. Extract paragraphs, joining with spaces
        4. Extract tags from metadata div if present
        5. Be tolerant: use safe_find with fallback chains
    """

    CONTENT_BLOCK_SELECTORS = [
        "div.source-item",
        "div.notebook-content",
        "article.note-article",
        "article.content",
        "article",
        "div.content",
        "section",
    ]

    TITLE_TAGS = ["h1", "h2", "h3", "h4"]
    PARAGRAPH_TAGS = ["p", "li", "span"]
    METADATA_TAG = "div.metadata"

    def __init__(self) -> None:
        from bs4 import BeautifulSoup

        self._BeautifulSoup = BeautifulSoup

    def parse(self, html: str) -> tuple[ParsedBlock, ...]:
        """Parse NotebookLM HTML into structured blocks.

        Args:
            html: Raw HTML content from NotebookLM export.

        Returns:
            A tuple of ParsedBlock objects.
        """
        soup = self._BeautifulSoup(html, "html.parser")
        blocks: list[ParsedBlock] = []

        for selector in self.CONTENT_BLOCK_SELECTORS:
            elements = soup.select(selector)
            if elements:
                for element in elements:
                    # If element has sections as children, parse each section
                    sections = element.select("section")
                    if sections:
                        for section in sections:
                            block = self._parse_block(section)
                            if block and block.text.strip():
                                blocks.append(block)
                    else:
                        block = self._parse_block(element)
                        if block and block.text.strip():
                            blocks.append(block)
                break

        if not blocks:
            # Fallback: try to find any h2-h4 grouped content
            for tag in ["section", "div"]:
                elements = soup.find_all(tag)
                for element in elements:
                    if self._safe_find_title(element) != "untitled":
                        block = self._parse_block(element)
                        if block and block.text.strip():
                            blocks.append(block)

        return tuple(blocks)

    def _parse_block(self, element: BeautifulSoup) -> ParsedBlock | None:
        """Parse a single content block element.

        Args:
            element: A BeautifulSoup element representing a content block.

        Returns:
            A ParsedBlock or None if parsing fails.
        """
        title = self._safe_find_title(element)
        text = self._extract_text(element)
        tags = self._extract_tags(element)

        if not text.strip():
            return None

        return ParsedBlock(title=title, text=text, tags=tags)

    def _safe_find_title(self, element: BeautifulSoup) -> str:
        """Find title with fallback chain.

        Args:
            element: The element to search within.

        Returns:
            The title text or 'untitled' if not found.
        """
        for tag in self.TITLE_TAGS:
            title_elem = element.find(tag)
            if title_elem:
                text = title_elem.get_text(strip=True)
                if text:
                    return text
        return "untitled"

    def _extract_text(self, element: BeautifulSoup) -> str:
        """Extract text content from paragraphs.

        Args:
            element: The element to extract text from.

        Returns:
            Space-joined text of all paragraph elements.
        """
        paragraphs: list[str] = []
        for para in element.find_all(["p", "li", "span"]):
            text = self._extract_para_text(para)
            if text and len(text) > 10:
                paragraphs.append(text)

        return " ".join(paragraphs)

    def _extract_para_text(self, para: BeautifulSoup) -> str:
        """Extract text from a paragraph element, preserving structure.

        Args:
            para: A paragraph element.

        Returns:
            Text content with proper spacing.
        """
        parts: list[str] = []
        for child in para.children:
            if isinstance(child, str):
                text = child.strip()
                if text:
                    parts.append(text)
            elif child.name in ("code", "pre"):
                code_text = child.get_text(strip=True)
                if code_text:
                    parts.append(code_text)
            elif child.name == "strong":
                text = child.get_text(strip=True)
                if text:
                    parts.append(text)
            else:
                text = child.get_text(strip=True)
                if text:
                    parts.append(text)

        return " ".join(parts)

    def _extract_tags(self, element: BeautifulSoup) -> tuple[str, ...]:
        """Extract tags from metadata section if present.

        Args:
            element: The element to search within.

        Returns:
            A tuple of tag strings.
        """
        metadata = element.find("div", class_="metadata")
        if not metadata:
            metadata = element.find("div", class_="tags")
        if not metadata:
            return ()

        tag_elems = metadata.find_all("span", class_="tag")
        if not tag_elems:
            tag_elems = metadata.find_all("span")
        if not tag_elems:
            tag_elems = metadata.find_all("li")

        return tuple(
            tag.get_text(strip=True) for tag in tag_elems if tag.get_text(strip=True)
        )


def extract_text(block: BeautifulSoup) -> str:
    """Standalone function for extracting text from a block.

    This is the resilient version that doesn't rely on specific selectors.

    Args:
        block: A BeautifulSoup element.

    Returns:
        Space-joined text of all paragraph-like elements.
    """
    paragraphs: list[str] = []
    for tag in ["p", "li", "span"]:
        for para in block.find_all(tag):
            text = para.get_text(strip=True)
            if text:
                paragraphs.append(text)
    return " ".join(paragraphs)


def safe_find_title(block: BeautifulSoup) -> str:
    """Standalone function for safe title extraction.

    Args:
        block: A BeautifulSoup element.

    Returns:
        Title text from first h1/h2/h3 or 'untitled'.
    """
    for tag in ["h1", "h2", "h3", "h4"]:
        h = block.find(tag)
        if h:
            text = h.get_text(strip=True)
            if text:
                return text
    return "untitled"
