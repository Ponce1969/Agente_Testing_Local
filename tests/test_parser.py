"""Tests for the parser module."""

from __future__ import annotations

from pathlib import Path

import pytest

from pycloud_assistant.infrastructure.notebooklm_parser import (
    NotebookLMParser,
    ParsedBlock,
    extract_text,
    safe_find_title,
)


class TestExtractText:
    """Tests for extract_text function."""

    def test_extracts_multiple_paragraphs(self) -> None:
        """Multiple <p> tags are joined with spaces."""
        html = """
        <div>
            <p>Hello</p>
            <p>World</p>
        </div>
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        text = extract_text(soup)

        assert text == "Hello World"

    def test_extracts_from_li_elements(self) -> None:
        """List items are extracted."""
        html = """
        <div>
            <li>First item</li>
            <li>Second item</li>
        </div>
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        text = extract_text(soup)

        assert "First item" in text
        assert "Second item" in text


class TestSafeFindTitle:
    """Tests for safe_find_title function."""

    def test_finds_h2_title(self) -> None:
        """Finds title in h2 element."""
        html = """
        <div>
            <h2>Async Python Patterns</h2>
        </div>
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        title = safe_find_title(soup)

        assert title == "Async Python Patterns"

    def test_falls_back_to_untitled(self) -> None:
        """Returns 'untitled' when no heading found."""
        html = "<div><p>Some text</p></div>"
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        title = safe_find_title(soup)

        assert title == "untitled"

    def test_prefers_h1_over_h2(self) -> None:
        """H1 takes precedence over H2."""
        html = """
        <div>
            <h1>Main Title</h1>
            <h2>Subtitle</h2>
        </div>
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        title = safe_find_title(soup)

        assert title == "Main Title"


class TestNotebookLMParser:
    """Tests for NotebookLMParser class."""

    def test_parses_source_item_blocks(self) -> None:
        """Parses content from div.source-item blocks."""
        html = """
        <div class="notebook-content">
            <div class="source-item">
                <h2>Async Python Guide</h2>
                <div class="content">
                    <p>Asyncio allows concurrent code using coroutines.</p>
                    <p>Use async/await syntax for non-blocking IO.</p>
                </div>
                <div class="metadata">
                    <span class="tag">python</span>
                    <span class="tag">async</span>
                </div>
            </div>
        </div>
        """
        parser = NotebookLMParser()
        blocks = parser.parse(html)

        assert len(blocks) == 1
        assert blocks[0].title == "Async Python Guide"
        assert "Asyncio" in blocks[0].text
        assert "python" in blocks[0].tags
        assert "async" in blocks[0].tags

    def test_parses_multiple_blocks(self) -> None:
        """Parses multiple source-item blocks."""
        html = """
        <div class="notebook-content">
            <div class="source-item">
                <h2>First Document</h2>
                <div class="content">
                    <p>First document content here.</p>
                </div>
            </div>
            <div class="source-item">
                <h2>Second Document</h2>
                <div class="content">
                    <p>Second document content here.</p>
                </div>
            </div>
        </div>
        """
        parser = NotebookLMParser()
        blocks = parser.parse(html)

        assert len(blocks) == 2
        assert blocks[0].title == "First Document"
        assert blocks[1].title == "Second Document"

    def test_handles_missing_metadata(self) -> None:
        """Handles blocks without metadata gracefully."""
        html = """
        <div class="notebook-content">
            <div class="source-item">
                <h2>No Tags Document</h2>
                <div class="content">
                    <p>Content without metadata.</p>
                </div>
            </div>
        </div>
        """
        parser = NotebookLMParser()
        blocks = parser.parse(html)

        assert len(blocks) == 1
        assert blocks[0].tags == ()

    def test_returns_empty_tuple_for_empty_html(self) -> None:
        """Returns empty tuple for HTML with no content."""
        html = "<html><body></body></html>"
        parser = NotebookLMParser()
        blocks = parser.parse(html)

        assert blocks == ()


class TestParsedBlock:
    """Tests for ParsedBlock dataclass."""

    def test_to_dict_serializes_correctly(self) -> None:
        """to_dict produces correct output."""
        block = ParsedBlock(
            title="Test Title",
            text="Test content",
            tags=("tag1", "tag2"),
        )

        result = block.to_dict()

        assert result["title"] == "Test Title"
        assert result["text"] == "Test content"
        assert result["tags"] == ["tag1", "tag2"]

    def test_empty_tags_tuple(self) -> None:
        """Empty tags produce empty list in dict."""
        block = ParsedBlock(title="T", text="C")

        result = block.to_dict()

        assert result["tags"] == []
