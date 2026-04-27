"""Tests for the Obsidian writer module."""

from __future__ import annotations

from pathlib import Path

import pytest

from pycloud_assistant.infrastructure.obsidian_writer import (
    ObsidianWriter,
    load_note_frontmatter,
)


@pytest.fixture
def temp_vault(tmp_path: Path) -> ObsidianWriter:
    """Create a temporary vault for testing."""
    return ObsidianWriter(tmp_path, create_dirs=True)


class TestObsidianWriterInit:
    """Tests for ObsidianWriter initialization."""

    def test_creates_directories(self, tmp_path: Path) -> None:
        """Creates PyCloud Chats, Knowledge, Daily Notes directories."""
        ObsidianWriter(tmp_path, create_dirs=True)

        assert (tmp_path / "PyCloud Chats").exists()
        assert (tmp_path / "Knowledge").exists()
        assert (tmp_path / "Daily Notes").exists()

    def test_does_not_create_dirs_if_disabled(self, tmp_path: Path) -> None:
        """Does not create directories if create_dirs=False."""
        ObsidianWriter(tmp_path, create_dirs=False)

        assert not (tmp_path / "PyCloud Chats").exists()
        assert not (tmp_path / "Knowledge").exists()

    def test_vault_path_property(self, tmp_path: Path) -> None:
        """vault_path returns the vault root path."""
        writer = ObsidianWriter(tmp_path)

        assert writer.vault_path == tmp_path.resolve()


class TestSaveChatSession:
    """Tests for save_chat_session()."""

    def test_creates_markdown_file(
        self,
        temp_vault: ObsidianWriter,
        tmp_path: Path,
    ) -> None:
        """Creates a .md file in PyCloud Chats directory."""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Test Chat",
            messages=messages,
        )

        assert path.exists()
        assert path.suffix == ".md"
        assert "PyCloud Chats" in str(path)

    def test_includes_pycloud_tag(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Frontmatter includes #pycloud origin tag."""
        messages = [{"role": "user", "content": "Hello"}]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Test Chat",
            messages=messages,
        )

        fm = load_note_frontmatter(path)
        assert "pycloud" in fm.get("tags", [])

    def test_includes_ai_chat_tag(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Frontmatter includes #ai-chat type tag."""
        messages = [{"role": "user", "content": "Hello"}]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Test Chat",
            messages=messages,
        )

        fm = load_note_frontmatter(path)
        assert "ai-chat" in fm.get("tags", [])

    def test_includes_metadata(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Frontmatter includes title, date, session_id, model."""
        messages = [{"role": "user", "content": "Hello"}]

        path = temp_vault.save_chat_session(
            session_id="abc-123",
            title="My Chat",
            messages=messages,
            model="custom-model",
        )

        fm = load_note_frontmatter(path)
        assert fm["title"] == "My Chat"
        assert fm["session_id"] == "abc-123"
        assert fm["model"] == "custom-model"
        assert "date" in fm

    def test_infers_topics_from_content(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Chat content with Python code gets #python topic."""
        code = "@dataclass\nclass MyClass:\n    name: str"
        messages = [
            {"role": "user", "content": "How do I use dataclasses?"},
            {"role": "assistant", "content": code},
        ]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Dataclass Tutorial",
            messages=messages,
        )

        fm = load_note_frontmatter(path)
        assert "python" in fm.get("tags", [])

    def test_custom_tags_appended(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Custom tags are added to frontmatter."""
        messages = [{"role": "user", "content": "Hello"}]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Test",
            messages=messages,
            custom_tags=["important", "review"],
        )

        fm = load_note_frontmatter(path)
        assert "important" in fm.get("tags", [])
        assert "review" in fm.get("tags", [])

    def test_chat_content_formatted(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Markdown content includes message roles and content."""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]

        path = temp_vault.save_chat_session(
            session_id="test-123",
            title="Test Chat",
            messages=messages,
        )

        content = path.read_text(encoding="utf-8")
        assert "# Test Chat" in content
        assert "👤 Tú" in content
        assert "🤖 Gemma 4" in content
        assert "Hello" in content
        assert "Hi there!" in content


class TestSaveKnowledge:
    """Tests for save_knowledge()."""

    def test_creates_markdown_file(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Creates a .md file in Knowledge directory."""
        path = temp_vault.save_knowledge(
            title="Python Tip",
            content="Use dataclasses for clean code.",
        )

        assert path.exists()
        assert path.suffix == ".md"
        assert "Knowledge" in str(path)

    def test_includes_unverified_status(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Knowledge always gets #unverified status."""
        path = temp_vault.save_knowledge(
            title="Python Tip",
            content="Use dataclasses for clean code.",
        )

        fm = load_note_frontmatter(path)
        assert "unverified" in fm.get("tags", [])
        assert fm.get("verified") is False

    def test_includes_source_session(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Records source session ID if provided."""
        path = temp_vault.save_knowledge(
            title="Python Tip",
            content="Use dataclasses.",
            source_session="session-abc",
        )

        fm = load_note_frontmatter(path)
        assert fm.get("from_session") == "session-abc"

    def test_infers_topic_from_content(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Detects #testing from pytest content."""
        content = """
        Para testing con pytest:

        def test_example():
            assert x == 1

        @pytest.fixture
        def setup():
            pass
        """

        path = temp_vault.save_knowledge(
            title="Pytest Fixtures",
            content=content,
        )

        fm = load_note_frontmatter(path)
        assert "testing" in fm.get("tags", [])


class TestSaveDaily:
    """Tests for save_daily()."""

    def test_creates_daily_note(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Creates note in Daily Notes directory with date as filename."""
        path = temp_vault.save_daily(
            date_str="2025-01-15",
            content="# Daily Note\n\nToday's work...",
        )

        assert path.exists()
        assert "Daily Notes" in str(path)
        assert "2025-01-15.md" in str(path)

    def test_includes_daily_tag(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """Daily note gets #daily type tag."""
        path = temp_vault.save_daily(
            date_str="2025-01-15",
            content="Content here",
        )

        fm = load_note_frontmatter(path)
        assert "daily" in fm.get("tags", [])

    def test_includes_references(
        self,
        temp_vault: ObsidianWriter,
    ) -> None:
        """References are stored in frontmatter."""
        refs = ["PyCloud Chats/test-chat.md", "Knowledge/python-tip.md"]

        path = temp_vault.save_daily(
            date_str="2025-01-15",
            content="Content",
            references=refs,
        )

        fm = load_note_frontmatter(path)
        assert fm.get("references") == refs


class TestSanitizeFilename:
    """Tests for _sanitize_filename()."""

    def test_replaces_special_chars(self, temp_vault: ObsidianWriter) -> None:
        """Replaces problematic filename characters."""
        result = temp_vault._sanitize_filename("Test: file/name?")  # type: ignore[attr-defined]

        assert ":" not in result
        assert "/" not in result
        assert "?" not in result

    def test_handles_whitespace(self, temp_vault: ObsidianWriter) -> None:
        """Replaces whitespace with underscores for filenames."""
        result = temp_vault._sanitize_filename("  Test Title  ")  # type: ignore[attr-defined]

        assert result == "Test_Title"

    def test_limits_length(self, temp_vault: ObsidianWriter) -> None:
        """Limits filename to 80 characters."""
        long_title = "A" * 100
        result = temp_vault._sanitize_filename(long_title)  # type: ignore[attr-defined]

        assert len(result) <= 80


class TestLoadNoteFrontmatter:
    """Tests for load_note_frontmatter()."""

    def test_raises_file_not_found(self) -> None:
        """FileNotFoundError when note doesn't exist."""
        with pytest.raises(FileNotFoundError):
            load_note_frontmatter(Path("nonexistent.md"))

    def test_raises_no_frontmatter(self, tmp_path: Path) -> None:
        """ValueError when note has no frontmatter."""
        note = tmp_path / "test.md"
        note.write_text("Just plain text", encoding="utf-8")

        with pytest.raises(ValueError, match="No frontmatter"):
            load_note_frontmatter(note)

    def test_returns_frontmatter_dict(self, tmp_path: Path) -> None:
        """Returns dictionary with frontmatter keys."""
        note = tmp_path / "test.md"
        content = "---\ntitle: Test\ntags: [python]\n---\nContent"
        note.write_text(content, encoding="utf-8")

        fm = load_note_frontmatter(note)

        assert fm["title"] == "Test"
        assert "python" in fm["tags"]


class TestIntegration:
    """Integration tests for full workflow."""

    def test_full_chat_export_flow(self, tmp_path: Path) -> None:
        """Test complete flow: create chat, export, verify tags."""
        writer = ObsidianWriter(tmp_path)

        messages = [
            {"role": "user", "content": "How do I use async in Python?"},
            {
                "role": "assistant",
                "content": "async def main():\n    await asyncio.sleep(1)\n\n"
                "This is how you do async operations.",
            },
        ]

        path = writer.save_chat_session(
            session_id="chat-abc",
            title="Async Python Guide",
            messages=messages,
            custom_tags=["beginner-friendly"],
        )

        # Verify file exists
        assert path.exists()

        # Verify frontmatter
        fm = load_note_frontmatter(path)
        assert "pycloud" in fm["tags"]
        assert "ai-chat" in fm["tags"]
        assert "async" in fm["tags"]  # Inferred from content
        assert "beginner-friendly" in fm["tags"]
        assert fm["session_id"] == "chat-abc"

        # Verify content
        content = path.read_text(encoding="utf-8")
        assert "# Async Python Guide" in content
        assert "async def main()" in content
        assert "👤 Tú" in content
        assert "🤖 Gemma 4" in content

    def test_full_knowledge_extract_flow(self, tmp_path: Path) -> None:
        """Test complete flow: extract knowledge, save, verify unverified."""
        writer = ObsidianWriter(tmp_path)

        code_snippet = """
        @pytest.fixture
        def database():
            return create_test_db()

        def test_db_query(database):
            assert len(database.query()) > 0
        """

        path = writer.save_knowledge(
            title="Pytest Database Fixtures",
            content=code_snippet,
            source_session="chat-xyz",
        )

        # Verify file exists
        assert path.exists()

        # Verify frontmatter
        fm = load_note_frontmatter(path)
        assert "pycloud" in fm["tags"]
        assert "knowledge" in fm["tags"]
        assert "unverified" in fm["tags"]
        assert "testing" in fm["tags"]
        assert fm["from_session"] == "chat-xyz"
        assert fm["verified"] is False

    def test_multiple_chat_sessions(self, tmp_path: Path) -> None:
        """Multiple chat sessions create separate files."""
        writer = ObsidianWriter(tmp_path)

        messages = [{"role": "user", "content": "Hello"}]

        path1 = writer.save_chat_session("session-1", "Chat A", messages)
        path2 = writer.save_chat_session("session-2", "Chat B", messages)

        assert path1 != path2
        assert path1.exists()
        assert path2.exists()

        # Verify separate frontmatter
        fm1 = load_note_frontmatter(path1)
        fm2 = load_note_frontmatter(path2)
        assert fm1["session_id"] == "session-1"
        assert fm2["session_id"] == "session-2"
