"""Tests for the tag generator module."""

from __future__ import annotations

from pathlib import Path

import pytest

from pycloud_assistant.infrastructure.tag_generator import (
    TagGenerator,
    TagSet,
    promote_to_verified,
)


class TestTagSet:
    """Tests for TagSet dataclass."""

    def test_all_tags_returns_combined(self) -> None:
        """all_tags() returns origin + type + status + topic + custom."""
        tag_set = TagSet(
            origin=["pycloud"],
            type=["ai-chat"],
            status=[],
            topic=["python", "async"],
            custom=["custom1"],
        )

        result = tag_set.all_tags()

        assert result == ["pycloud", "ai-chat", "python", "async", "custom1"]

    def test_all_tags_removes_duplicates(self) -> None:
        """Duplicates are removed preserving first occurrence."""
        tag_set = TagSet(
            origin=["pycloud"],
            type=["pycloud"],  # duplicate
            status=["python"],  # this won't duplicate since not in combined yet
            topic=["python"],  # duplicate from status
            custom=[],
        )

        result = tag_set.all_tags()

        assert result == ["pycloud", "python"]

    def test_default_origin_is_pycloud(self) -> None:
        """Default origin is ['pycloud']."""
        tag_set = TagSet()

        assert tag_set.origin == ["pycloud"]
        assert "pycloud" in tag_set.all_tags()

    def test_empty_lists_by_default(self) -> None:
        """Type, status, topic, custom default to empty lists."""
        tag_set = TagSet()

        assert tag_set.type == []
        assert tag_set.status == []
        assert tag_set.topic == []
        assert tag_set.custom == []


class TestTagGeneratorForChat:
    """Tests for TagGenerator.for_chat()."""

    def test_chat_has_pycloud_origin(self) -> None:
        """Chat always gets #pycloud origin."""
        gen = TagGenerator()
        messages = [{"role": "user", "content": "Hello"}]

        tag_set = gen.for_chat("Test Chat", messages)

        assert "pycloud" in tag_set.origin
        assert "pycloud" in tag_set.all_tags()

    def test_chat_has_ai_chat_type(self) -> None:
        """Chat gets #ai-chat type."""
        gen = TagGenerator()
        messages = [{"role": "user", "content": "Hello"}]

        tag_set = gen.for_chat("Test Chat", messages)

        assert "ai-chat" in tag_set.type
        assert "ai-chat" in tag_set.all_tags()

    def test_chat_has_no_status(self) -> None:
        """Chat does not have status tags."""
        gen = TagGenerator()
        messages = [{"role": "user", "content": "Hello"}]

        tag_set = gen.for_chat("Test Chat", messages)

        assert tag_set.status == []

    def test_chat_detects_python_topic(self) -> None:
        """Chat with Python code detects #python topic."""
        gen = TagGenerator()
        code = "class MyClass:\n    def __init__(self): pass"
        messages = [
            {"role": "user", "content": "How do I define a class in Python?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Python Class Tutorial", messages)

        assert "python" in tag_set.topic
        assert "python" in tag_set.all_tags()

    def test_chat_detects_async_topic(self) -> None:
        """Chat with async code detects #async topic."""
        gen = TagGenerator()
        code = "async def main():\n    await asyncio.sleep(1)"
        messages = [
            {"role": "user", "content": "How do I use async in Python?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Async Python", messages)

        assert "async" in tag_set.topic

    def test_chat_detects_typing_topic(self) -> None:
        """Chat with type hints detects #typing topic."""
        gen = TagGenerator()
        code = "class MyProtocol(Protocol):\n    def method(self) -> None: ..."
        messages = [
            {"role": "user", "content": "How do I use Protocol?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Type Hints Advanced", messages)

        assert "typing" in tag_set.topic

    def test_chat_detects_testing_topic(self) -> None:
        """Chat with pytest detects #testing topic."""
        gen = TagGenerator()
        code = (
            "def test_example():\n"
            "    assert x == 1\n"
            "\n"
            "@pytest.fixture\n"
            "def setup(): pass"
        )
        messages = [
            {"role": "user", "content": "How do I write tests?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Testing with pytest", messages)

        assert "testing" in tag_set.topic

    def test_chat_detects_fastapi_topic(self) -> None:
        """Chat with FastAPI detects #fastapi topic."""
        gen = TagGenerator()
        code = (
            "app = FastAPI()\n"
            "router = APIRouter()\n"
            "\n"
            "@router.get('/items/{item_id}')"
        )
        messages = [
            {"role": "user", "content": "How do I create an API?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("FastAPI Tutorial", messages)

        assert "fastapi" in tag_set.topic

    def test_chat_detects_devops_topic(self) -> None:
        """Chat with docker/kubernetes detects #devops topic."""
        gen = TagGenerator()
        code = "FROM python:3.13\ndocker build .\ndocker run"
        messages = [
            {"role": "user", "content": "How do I deploy with docker?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Docker Deployment", messages)

        assert "devops" in tag_set.topic

    def test_chat_detects_cli_topic(self) -> None:
        """Chat with typer/click detects #cli topic."""
        gen = TagGenerator()
        code = (
            "import typer\n"
            "app = typer.Typer()\n"
            "\n"
            "@app.command()\n"
            "def main(): pass"
        )
        messages = [
            {"role": "user", "content": "How do I create a CLI?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Building CLI with Typer", messages)

        assert "cli" in tag_set.topic

    def test_chat_detects_dataclass_topic(self) -> None:
        """Chat with dataclass detects #dataclass topic."""
        gen = TagGenerator()
        code = "@dataclass(frozen=True, slots=True)\nclass MyData:\n    name: str"
        messages = [
            {"role": "user", "content": "What are dataclasses?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Dataclasses in Python", messages)

        assert "dataclass" in tag_set.topic

    def test_chat_custom_tags_appended(self) -> None:
        """Custom tags are appended at the end."""
        gen = TagGenerator()
        messages = [{"role": "user", "content": "Hello"}]

        tag_set = gen.for_chat("Test", messages, custom_tags=["important", "review"])

        assert "important" in tag_set.all_tags()
        assert "review" in tag_set.all_tags()
        # Custom tags come last (after origin and type)
        assert tag_set.all_tags()[-2:] == ["important", "review"]


class TestTagGeneratorForKnowledge:
    """Tests for TagGenerator.for_knowledge()."""

    def test_knowledge_has_pycloud_origin(self) -> None:
        """Knowledge always gets #pycloud origin."""
        gen = TagGenerator()
        content = "This is a knowledge fragment about Python."

        tag_set = gen.for_knowledge("Python Tip", content)

        assert "pycloud" in tag_set.origin

    def test_knowledge_has_knowledge_type(self) -> None:
        """Knowledge gets #knowledge type."""
        gen = TagGenerator()
        content = "This is a knowledge fragment."

        tag_set = gen.for_knowledge("Test Knowledge", content)

        assert "knowledge" in tag_set.type
        assert "knowledge" in tag_set.all_tags()

    def test_knowledge_has_unverified_status(self) -> None:
        """Knowledge always gets #unverified status."""
        gen = TagGenerator()
        content = "This is a knowledge fragment."

        tag_set = gen.for_knowledge("Test Knowledge", content)

        assert "unverified" in tag_set.status
        assert "unverified" in tag_set.all_tags()

    def test_knowledge_infers_topic_from_content(self) -> None:
        """Knowledge infers topic from content."""
        gen = TagGenerator()
        content = """
        Para testing con pytest usa:
        @pytest.fixture
        def mock_db():
            return Database()
        """

        tag_set = gen.for_knowledge("Pytest Fixtures", content)

        assert "testing" in tag_set.topic


class TestTagGeneratorForSource:
    """Tests for TagGenerator.for_source()."""

    def test_source_has_pycloud_origin(self) -> None:
        """Source gets #pycloud origin."""
        gen = TagGenerator()

        tag_set = gen.for_source("My Document", "content", "pdf")

        assert "pycloud" in tag_set.origin

    def test_source_has_source_type(self) -> None:
        """Source gets #source type."""
        gen = TagGenerator()

        tag_set = gen.for_source("My Document", "content", "pdf")

        assert "source" in tag_set.type

    def test_source_custom_includes_source_type(self) -> None:
        """Source type (notebooklm, pdf, url) goes in custom."""
        gen = TagGenerator()

        tag_set = gen.for_source("My Document", "content", "pdf")

        assert "pdf" in tag_set.custom

    def test_source_has_no_status(self) -> None:
        """Source does not have status tags."""
        gen = TagGenerator()

        tag_set = gen.for_source("My Document", "content", "notebooklm")

        assert tag_set.status == []


class TestTagGeneratorForDaily:
    """Tests for TagGenerator.for_daily()."""

    def test_daily_has_pycloud_origin(self) -> None:
        """Daily note gets #pycloud origin."""
        gen = TagGenerator()

        tag_set = gen.for_daily("2025-01-15", [])

        assert "pycloud" in tag_set.origin

    def test_daily_has_daily_type(self) -> None:
        """Daily note gets #daily type."""
        gen = TagGenerator()

        tag_set = gen.for_daily("2025-01-15", [])

        assert "daily" in tag_set.type

    def test_daily_has_no_topics(self) -> None:
        """Daily notes don't infer topics."""
        gen = TagGenerator()

        tag_set = gen.for_daily("2025-01-15", [])

        # Daily notes don't infer topics even if content has code
        assert tag_set.topic == []


class TestTopicPriority:
    """Tests for topic detection priority ordering."""

    def test_fastapi_has_priority_over_python(self) -> None:
        """FastAPI-specific patterns take priority over general python."""
        gen = TagGenerator()
        code = "class MyClass:\n    def method(self): pass\n\napp = FastAPI()"
        messages = [
            {"role": "user", "content": "How do I use FastAPI?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("FastAPI and Classes", messages)

        topics = tag_set.topic
        # FastAPI should come before python (lower priority number = first)
        assert topics.index("fastapi") < topics.index("python")

    def test_specific_topics_first(self) -> None:
        """More specific topics (low priority number) come first."""
        gen = TagGenerator()
        messages = [
            {
                "role": "assistant",
                "content": """
                @dataclass
                class MyProtocol(Protocol):
                    async def method(self) -> Self: pass
                """
            }
        ]

        tag_set = gen.for_chat("Complex Type Hints", messages)

        topics = tag_set.topic
        # Priority order: dataclass=2, typing=3, async=3, python=4
        assert topics.index("dataclass") < topics.index("python")
        assert topics.index("typing") < topics.index("python")


class TestPromoteToVerified:
    """Tests for promote_to_verified function."""

    def test_raises_when_file_not_found(self) -> None:
        """FileNotFoundError when note doesn't exist."""
        with pytest.raises(FileNotFoundError):
            promote_to_verified(Path("nonexistent.md"))

    def test_raises_when_no_frontmatter(self, tmp_path: Path) -> None:
        """ValueError when note has no frontmatter."""
        note = tmp_path / "test.md"
        note.write_text("Just plain text without frontmatter", encoding="utf-8")

        with pytest.raises(ValueError, match="No frontmatter"):
            promote_to_verified(note)

    def test_raises_when_no_unverified_tag(self, tmp_path: Path) -> None:
        """ValueError when note doesn't have #unverified tag."""
        note = tmp_path / "test.md"
        note.write_text("---\ntags: [pycloud, python]\n---\nContent", encoding="utf-8")

        with pytest.raises(ValueError, match="does not have #unverified"):
            promote_to_verified(note)

    def test_replaces_unverified_with_verified(self, tmp_path: Path) -> None:
        """#unverified is replaced with #verified."""
        note = tmp_path / "test.md"
        frontmatter = "tags: [pycloud, knowledge, unverified]"
        note.write_text(
            f"---\n{frontmatter}\n---\n# Content\nSome code here",
            encoding="utf-8",
        )

        promote_to_verified(note)

        content = note.read_text(encoding="utf-8")
        assert "verified" in content
        assert "unverified" not in content

    def test_adds_verified_metadata(self, tmp_path: Path) -> None:
        """Adds verified_at and verified_by to frontmatter."""
        note = tmp_path / "test.md"
        note.write_text("---\ntags: [unverified]\n---\nContent", encoding="utf-8")

        promote_to_verified(note)

        content = note.read_text(encoding="utf-8")
        assert "verified_at:" in content
        assert "verified_by: user" in content


class TestPatternMatching:
    """Tests for pattern matching edge cases."""

    def test_no_false_positives_on_plain_text(self) -> None:
        """Plain text without code doesn't trigger topics."""
        gen = TagGenerator()
        messages = [
            {"role": "user", "content": "Hello, how are you today?"},
            {"role": "assistant", "content": "I'm doing great, thanks for asking!"},
        ]

        tag_set = gen.for_chat("Casual Chat", messages)

        # Should only have origin and type tags, no topic inferred
        assert tag_set.topic == []

    def test_case_insensitive_detection(self) -> None:
        """Pattern matching is case insensitive."""
        gen = TagGenerator()
        code = "ASYNC DEF main():\n    AWAIT something()"
        messages = [
            {"role": "user", "content": "How do I use ASYNC DEF?"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Async Case Test", messages)

        assert "async" in tag_set.topic

    def test_multiple_topics_detected(self) -> None:
        """Multiple topics can be detected in same content."""
        gen = TagGenerator()
        code = (
            "async def test():\n"
            "    await asyncio.sleep(1)\n"
            "\n"
            "@pytest.fixture\n"
            "def mock(): pass"
        )
        messages = [
            {"role": "user", "content": "I need async tests with pytest"},
            {"role": "assistant", "content": code},
        ]

        tag_set = gen.for_chat("Async Testing", messages)

        assert "async" in tag_set.topic
        assert "testing" in tag_set.topic
