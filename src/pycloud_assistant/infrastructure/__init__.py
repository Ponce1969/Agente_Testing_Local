"""Infrastructure layer - Concrete adapters implementing domain ports."""

from .kb_local_adapter import KBLocalAdapter
from .memory_adapter import SQLiteMemoryAdapter
from .notebooklm_api_adapter import NotebookLMAPISyncer
from .notebooklm_parser import (
    NotebookLMParser,
    ParsedBlock,
    extract_text,
    safe_find_title,
)
from .obsidian_writer import ObsidianWriter, load_note_frontmatter
from .ollama_adapter import OllamaAdapter
from .rich_adapter import RichAdapter
from .tag_generator import TagGenerator, TagSet, promote_to_verified

__all__ = [
    "KBLocalAdapter",
    "NotebookLMAPISyncer",
    "NotebookLMParser",
    "OllamaAdapter",
    "ObsidianWriter",
    "ParsedBlock",
    "RichAdapter",
    "SQLiteMemoryAdapter",
    "TagGenerator",
    "TagSet",
    "extract_text",
    "load_note_frontmatter",
    "promote_to_verified",
    "safe_find_title",
]
