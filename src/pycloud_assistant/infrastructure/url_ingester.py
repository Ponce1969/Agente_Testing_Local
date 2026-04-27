"""URL Ingester - Fetch and convert web content to Obsidian notes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx
from bs4 import BeautifulSoup


@dataclass
class IngestedContent:
    """Content fetched and parsed from a URL."""

    url: str
    title: str
    content: str
    source_type: str
    tags: list[str]
    fetched_at: datetime


class URLIngester:
    """Fetch URLs and convert to Obsidian-ready markdown."""

    def __init__(self):
        self._client = httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "PyCloud-Assistant/2.1 (https://github.com/cerra)",
            },
        )

    def ingest(self, url: str) -> IngestedContent:
        """Fetch URL and extract content.

        Args:
            url: The URL to fetch.

        Returns:
            IngestedContent with title, markdown content, and detected tags.

        Raises:
            ValueError: If URL is invalid or fetch fails.
        """
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"Invalid URL: {url}")

        response = self._client.get(url)
        response.raise_for_status()

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        title = self._extract_title(soup, url)
        content = self._extract_content(soup)
        source_type = self._detect_source_type(url)

        from .tag_generator import TagGenerator

        tag_gen = TagGenerator()
        tag_set = tag_gen.for_knowledge(title=title, content=content)

        return IngestedContent(
            url=url,
            title=title,
            content=content,
            source_type=source_type,
            tags=tag_set.all_tags(),
            fetched_at=datetime.now(),
        )

    def _extract_title(self, soup: BeautifulSoup, url: str) -> str:
        """Extract page title."""
        if soup.title:
            return str(soup.title.string or "Untitled")

        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)

        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            return og_title["content"]

        return url.split("/")[-1][:50] or "Untitled"

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract main content from HTML."""
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        text = ""
        main = soup.find("main") or soup.find("article")
        if main:
            text = main.get_text(separator="\n", strip=True)
        else:
            body = soup.find("body")
            text = body.get_text(separator="\n", strip=True) if body else ""

        lines = [line.strip() for line in text.split("\n") if line.strip() and len(line.strip()) > 10]

        return "\n\n".join(lines[:80])

    def _detect_source_type(self, url: str) -> str:
        """Detect the type of source from URL."""
        url_lower = url.lower()

        if "github.com" in url_lower:
            return "github"
        if "arxiv.org" in url_lower:
            return "arxiv"
        if "docs.python.org" in url_lower or "python.org" in url_lower:
            return "python-docs"
        if "mdn.io" in url_lower or "developer.mozilla.org" in url_lower:
            return "mdn"
        if "vercel.app" in url_lower:
            return "blog"
        if "youtube.com" in url_lower or "youtu.be" in url_lower:
            return "youtube"

        return "web"

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()