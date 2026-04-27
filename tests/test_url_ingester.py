"""Tests for the URL ingester module."""

from __future__ import annotations

from pathlib import Path

import pytest

from pycloud_assistant.infrastructure.url_ingester import (
    IngestedContent,
    URLIngester,
)


@pytest.fixture
def ingester() -> URLIngester:
    return URLIngester()


class TestIngestedContent:
    def test_dataclass_fields(self) -> None:
        content = IngestedContent(
            url="https://example.com",
            title="Test Title",
            content="Test content",
            source_type="web",
            tags=["pycloud", "knowledge"],
            fetched_at=None,
        )
        assert content.url == "https://example.com"
        assert content.title == "Test Title"
        assert content.content == "Test content"
        assert content.source_type == "web"
        assert content.tags == ["pycloud", "knowledge"]


class TestURLIngester:
    def test_detect_source_type_github(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://github.com/user/repo") == "github"

    def test_detect_source_type_arxiv(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://arxiv.org/abs/1234.5678") == "arxiv"

    def test_detect_source_type_python_docs(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://docs.python.org/3/") == "python-docs"

    def test_detect_source_type_mdn(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://developer.mozilla.org/en-US/") == "mdn"

    def test_detect_source_type_youtube(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://youtube.com/watch?v=abc") == "youtube"
        assert ingester._detect_source_type("https://youtu.be/abc") == "youtube"

    def test_detect_source_type_vercel_blog(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://example.vercel.app/post") == "blog"

    def test_detect_source_type_unknown(self, ingester: URLIngester) -> None:
        assert ingester._detect_source_type("https://unknown-site.com/") == "web"

    def test_invalid_url_raises(self, ingester: URLIngester) -> None:
        with pytest.raises(ValueError, match="Invalid URL"):
            ingester.ingest("not-a-url")

    def test_invalid_url_ftp(self, ingester: URLIngester) -> None:
        with pytest.raises(ValueError, match="Invalid URL"):
            ingester.ingest("ftp://example.com")