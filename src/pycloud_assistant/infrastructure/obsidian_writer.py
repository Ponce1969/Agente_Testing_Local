"""Obsidian writer - Saves PyCloud notes to Obsidian vault.

Creates Markdown files with YAML frontmatter containing intelligent tags.
Directory structure:
    vault/
        PyCloud Chats/     (exported chat sessions)
        Knowledge/         (extracted knowledge fragments)
        Daily Notes/       (daily notes)
        .obsidian/         (Obsidian config - preserved)
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml

from pycloud_assistant.infrastructure.tag_generator import TagGenerator


class ObsidianWriter:
    """Writes PyCloud notes to Obsidian vault with intelligent tags.

    Args:
        vault_path: Path to Obsidian vault root.
        create_dirs: If True, creates directory structure automatically.

    Example:
        writer = ObsidianWriter(Path("~/Obsidian/MyVault"))
        path = writer.save_chat_session(session_id, title, messages)
    """

    CHATS_DIR = "PyCloud Chats"
    KNOWLEDGE_DIR = "Knowledge"
    DAILY_DIR = "Daily Notes"

    def __init__(
        self,
        vault_path: Path,
        *,
        create_dirs: bool = True,
    ) -> None:
        self._vault = Path(vault_path).expanduser().resolve()
        self._chats_dir = self._vault / self.CHATS_DIR
        self._knowledge_dir = self._vault / self.KNOWLEDGE_DIR
        self._daily_dir = self._vault / self.DAILY_DIR

        if create_dirs:
            for d in (self._chats_dir, self._knowledge_dir, self._daily_dir):
                d.mkdir(parents=True, exist_ok=True)

        self._tag_gen = TagGenerator()

    @property
    def vault_path(self) -> Path:
        """Path to the vault root."""
        return self._vault

    def save_chat_session(
        self,
        session_id: str,
        title: str,
        messages: list[dict[str, object]],
        *,
        summary: str | None = None,
        custom_tags: list[str] | None = None,
        model: str = "gemma4-e4b",
    ) -> Path:
        """Guarda chat completo como nota de Obsidian.

        Args:
            session_id: ID único de la sesión.
            title: Título de la conversación.
            messages: Lista de mensajes con 'role' y 'content'.
            summary: Resumen opcional (primer mensaje o generado).
            custom_tags: Tags adicionales.
            model: Modelo usado (para metadata).

        Returns:
            Path al archivo creado.
        """
        tag_set = self._tag_gen.for_chat(title, messages, custom_tags)

        # Metadata del chat
        created = datetime.now()
        frontmatter: dict[str, object] = {
            "title": title,
            "date": created.strftime("%Y-%m-%d"),
            "time": created.strftime("%H:%M"),
            "source": "pycloud",
            "session_id": session_id,
            "tags": tag_set.all_tags(),
            "model": model,
            "exported_by": "user",
        }
        if summary:
            frontmatter["summary"] = summary

        # Construir contenido markdown
        md_content = self._build_chat_content(title, messages)

        # Guardar archivo
        safe_title = self._sanitize_filename(title)
        filename = f"{created.strftime('%Y%m%d_%H%M%S')}_{safe_title}.md"
        file_path = self._chats_dir / filename
        self._write_with_frontmatter(file_path, frontmatter, md_content)

        return file_path

    def save_knowledge(
        self,
        title: str,
        content: str,
        *,
        source_session: str | None = None,
        custom_tags: list[str] | None = None,
        confidence: str = "medium",
    ) -> Path:
        """Guarda fragmento de conocimiento como nota de Obsidian.

        Siempre marca como #unverified hasta verificación manual.

        Args:
            title: Título del fragmento.
            content: Contenido del fragmento.
            source_session: ID de sesión de origen (opcional).
            custom_tags: Tags adicionales.
            confidence: Nivel de confianza (low, medium, high).

        Returns:
            Path al archivo creado.
        """
        tag_set = self._tag_gen.for_knowledge(title, content, custom_tags)

        created = datetime.now()
        frontmatter: dict[str, object] = {
            "title": title,
            "date": created.isoformat(),
            "source": "pycloud-extracted",
            "tags": tag_set.all_tags(),
            "verified": False,
            "confidence": confidence,
        }
        if source_session:
            frontmatter["from_session"] = source_session

        # Construir markdown
        md_content = self._build_knowledge_content(title, content)

        # Guardar
        safe_title = self._sanitize_filename(title)
        filename = f"{created.strftime('%Y%m%d_%H%M%S')}_{safe_title}.md"
        file_path = self._knowledge_dir / filename
        self._write_with_frontmatter(file_path, frontmatter, md_content)

        return file_path

    def save_daily(
        self,
        date_str: str,
        content: str,
        *,
        references: list[str] | None = None,
    ) -> Path:
        """Guarda daily note.

        Args:
            date_str: Fecha en formato ISO.
            content: Contenido de la nota diaria.
            references: Lista de notas referenciadas.

        Returns:
            Path al archivo creado.
        """
        tag_set = self._tag_gen.for_daily(date_str, references)

        frontmatter: dict[str, object] = {
            "title": f"Daily Note - {date_str}",
            "date": date_str,
            "source": "pycloud",
            "tags": tag_set.all_tags(),
        }
        if references:
            frontmatter["references"] = references

        md_content = content

        # Daily notes use date as filename
        filename = f"{date_str}.md"
        file_path = self._daily_dir / filename
        self._write_with_frontmatter(file_path, frontmatter, md_content)

        return file_path

    def _sanitize_filename(self, title: str) -> str:
        """Convierte título a filename seguro.

        Args:
            title: Título original.

        Returns:
            Título sanitizado para usar como filename.
        """
        # Replace whitespace with underscores and remove unsafe chars
        safe = "_".join(title.split())
        safe = "".join(c if c.isalnum() or c in " _-." else "_" for c in safe)
        # Limitar longitud
        return safe[:80]

    def _build_chat_content(
        self,
        title: str,
        messages: list[dict[str, object]],
    ) -> str:
        """Construye contenido markdown del chat.

        Args:
            title: Título de la conversación.
            messages: Mensajes del chat.

        Returns:
            Contenido markdown formateado.
        """
        lines = [f"# {title}\n"]

        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            if role == "user":
                lines.append(f"## 👤 Tú\n{content}\n")
            elif role == "assistant":
                lines.append(f"## 🤖 Gemma 4\n{content}\n")
            else:
                lines.append(f"## {role}\n{content}\n")

        return "\n".join(lines)

    def _build_knowledge_content(self, title: str, content: str) -> str:
        """Construye contenido markdown de knowledge.

        Args:
            title: Título.
            content: Contenido.

        Returns:
            Contenido markdown.
        """
        return f"# {title}\n\n{content}\n"

    def _write_with_frontmatter(
        self,
        file_path: Path,
        frontmatter: dict[str, object],
        content: str,
    ) -> None:
        """Escribe archivo con frontmatter YAML.

        Args:
            file_path: Path al archivo.
            frontmatter: Metadata YAML.
            content: Contenido markdown.
        """
        yaml_str = yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False)
        full_content = f"---\n{yaml_str}---\n{content}"
        file_path.write_text(full_content, encoding="utf-8")


def load_note_frontmatter(note_path: Path) -> dict[str, object]:
    """Carga frontmatter YAML de una nota.

    Args:
        note_path: Path a la nota.

    Returns:
        Diccionario con el frontmatter.

    Raises:
        FileNotFoundError: Si la nota no existe.
        ValueError: Si no tiene frontmatter válido.
    """
    if not note_path.exists():
        raise FileNotFoundError(f"Note not found: {note_path}")

    content = note_path.read_text(encoding="utf-8")

    if not content.startswith("---"):
        raise ValueError(f"No frontmatter in {note_path}")

    parts = content.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"Invalid frontmatter in {note_path}")

    frontmatter = yaml.safe_load(parts[1])
    return dict(frontmatter) if frontmatter else {}
