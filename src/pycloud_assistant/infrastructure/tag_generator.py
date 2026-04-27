"""Tag generator - Intelligent semantic tags for Obsidian notes.

Generates tags for PyCloud notes based on content heuristics:
- Origin: always #pycloud
- Type: #ai-chat | #knowledge | #source | #daily
- Status: #unverified | #verified | #deprecated | #archived
- Topic: #python | #typing | #async | #testing | #devops | #fastapi | #cli | etc.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class TagSet:
    """Conjunto de tags calculados para una nota."""

    origin: list[str] = field(default_factory=lambda: ["pycloud"])
    type: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=list)
    topic: list[str] = field(default_factory=list)
    custom: list[str] = field(default_factory=list)

    def all_tags(self) -> list[str]:
        """Retorna todos los tags sin duplicados, ordenados por jerarquía."""
        combined = (
            self.origin
            + self.type
            + self.status
            + self.topic
            + self.custom
        )
        seen = set()
        return [t for t in combined if not (t in seen or seen.add(t))]


class TagGenerator:
    """Genera tags inteligentes basados en contenido y contexto.

    Sin ML, solo heurísticas rápidas y confiables (<1ms por nota).
    """

    # Patrones de detección por tema (ordenados por prioridad)
    TOPIC_PATTERNS: dict[str, list[str]] = {
        "typing": [
            r"\bTypeVar\b",
            r"\bGeneric\b",
            r"\bProtocol\b",
            r"\bTypedDict\b",
            r"\bNotRequired\b",
            r"\bSelf\b",
            r"-> [A-Z][a-zA-Z0-9_]*\b",  # Return types
        ],
        "async": [
            r"\basync def\b",
            r"\bawait\b",
            r"\basyncio\b",
            r"\basync for\b",
            r"\basync with\b",
            r"\baiohttp\b",
            r"\bhttpx\b",
        ],
        "testing": [
            r"\bpytest\b",
            r"\bfixture\b",
            r"\bparametrize\b",
            r"\bmonkeypatch\b",
            r"\bmock\b",
            r"\bcoverage\b",
            r"\bassert\b.*\bis\b",
        ],
        "devops": [
            r"\bdocker\b",
            r"\bsystemd\b",
            r"\bssh\b",
            r"\bnginx\b",
            r"\bcloudflared\b",
            r"\btunnel\b",
            r"\bkubernetes\b",
            r"\bkubectl\b",
            r"\bhelm\b",
        ],
        "fastapi": [
            r"\bFastAPI\b",
            r"\bAPIRouter\b",
            r"\bDepends\b",
            r"\bBaseModel\b",
            r"\bField\b",
            r"\bQuery\b",
        ],
        "cli": [
            r"\btyper\b",
            r"\bclick\b",
            r"\bargparse\b",
            r"\brich\b",
            r"\bconsole\b",
            r"\bPrompt\b",
        ],
        "dataclass": [
            r"@dataclass\b",
            r"\bfrozen=True\b",
            r"\bslots=True\b",
            r"\basdict\b",
            r"\bfield\b",
        ],
        "pattern-matching": [
            r"\bmatch\b",
            r"\bcase\b",
            r"_\s*:",  # wildcard pattern
        ],
        "python": [
            r"\bdef\b",
            r"\bclass\b",
            r"\bimport\b",
            r"\bfrom\b",
            r"\b__init__\b",
            r"\bself\b",
        ],
    }

    # Prioridad: menor = más específico primero
    TOPIC_PRIORITY: dict[str, int] = {
        "fastapi": 1,
        "cli": 1,
        "dataclass": 2,
        "pattern-matching": 2,
        "typing": 3,
        "async": 3,
        "testing": 3,
        "devops": 4,
        "python": 4,
    }

    def __init__(self) -> None:
        self._compiled: dict[str, list[re.Pattern[str]]] = {
            topic: [re.compile(p, re.IGNORECASE) for p in patterns]
            for topic, patterns in self.TOPIC_PATTERNS.items()
        }

    def for_chat(
        self,
        title: str,
        messages: list[dict[str, object]],
        custom_tags: list[str] | None = None,
    ) -> TagSet:
        """Genera tags para nota de chat completo (/export).

        Args:
            title: Título de la conversación.
            messages: Lista de mensajes con keys 'role' y 'content'.
            custom_tags: Tags adicionales proporcionados por usuario.

        Returns:
            TagSet con origin=#pycloud, type=#ai-chat.
        """
        all_text = " ".join(
            str(m.get("content", ""))
            for m in messages
            if m.get("role") in ("user", "assistant")
        )
        topics = self._detect_topics(all_text + " " + title)

        return TagSet(
            origin=["pycloud"],
            type=["ai-chat"],
            status=[],
            topic=topics,
            custom=custom_tags or [],
        )

    def for_knowledge(
        self,
        title: str,
        content: str,
        custom_tags: list[str] | None = None,
    ) -> TagSet:
        """Genera tags para fragmento de conocimiento (/knowledge).

        Siempre marca como #unverified hasta verificación humana.

        Args:
            title: Título del fragmento.
            content: Contenido del fragmento.
            custom_tags: Tags adicionales.

        Returns:
            TagSet con origin=#pycloud, type=#knowledge, status=#unverified.
        """
        topics = self._detect_topics(content + " " + title)

        return TagSet(
            origin=["pycloud"],
            type=["knowledge"],
            status=["unverified"],
            topic=topics,
            custom=custom_tags or [],
        )

    def for_source(
        self,
        title: str,
        content: str,
        source_type: str = "notebooklm",
    ) -> TagSet:
        """Genera tags para material fuente ingestado.

        Args:
            title: Título de la fuente.
            content: Contenido de la fuente.
            source_type: Tipo de fuente (notebooklm, pdf, url, etc).

        Returns:
            TagSet con origin=#pycloud, type=#source, custom=[source_type].
        """
        topics = self._detect_topics(content + " " + title)

        return TagSet(
            origin=["pycloud"],
            type=["source"],
            status=[],
            topic=topics,
            custom=[source_type],
        )

    def for_daily(
        self,
        date_str: str,
        references: list[str] | None = None,
    ) -> TagSet:
        """Genera tags para daily note.

        Args:
            date_str: Fecha en formato ISO.
            references: Lista de notas referenciadas.

        Returns:
            TagSet con origin=#pycloud, type=#daily.
        """
        return TagSet(
            origin=["pycloud"],
            type=["daily"],
            status=[],
            topic=[],
            custom=[],
        )

    def _detect_topics(self, text: str) -> list[str]:
        """Detecta temas en texto usando patrones regex.

        Args:
            text: Texto a analizar.

        Returns:
            Lista de topics detectados, ordenados por prioridad.
        """
        found = []

        for topic, patterns in self._compiled.items():
            if any(p.search(text) for p in patterns):
                found.append(topic)

        # Ordenar por prioridad
        found.sort(key=lambda t: self.TOPIC_PRIORITY.get(t, 99))
        return found


def promote_to_verified(note_path: Path) -> None:
    """Cambia tag #unverified a #verified en una nota.

    El usuario lo ejecuta manualmente cuando verifica el código.
    Debe existir frontmatter YAML.

    Args:
        note_path: Path a la nota de Obsidian.

    Raises:
        FileNotFoundError: Si la nota no existe.
        ValueError: Si el frontmatter no tiene tags.
    """
    try:
        import yaml
    except ImportError:
        msg = "pyyaml required: pip install pyyaml"
        raise ImportError(msg) from None

    if not note_path.exists():
        raise FileNotFoundError(f"Note not found: {note_path}")

    content = note_path.read_text(encoding="utf-8")

    if not content.startswith("---"):
        raise ValueError(f"No frontmatter in {note_path}")

    parts = content.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"Invalid frontmatter in {note_path}")

    frontmatter = yaml.safe_load(parts[1])
    if frontmatter is None:
        frontmatter = {}

    tags = frontmatter.get("tags", [])

    if "unverified" not in tags:
        raise ValueError("Note does not have #unverified tag")

    # Transición de estado
    tags.remove("unverified")
    tags.append("verified")
    frontmatter["tags"] = tags
    frontmatter["verified_at"] = datetime.now().isoformat()
    frontmatter["verified_by"] = "user"

    # Reconstruir nota
    new_yaml = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
    new_content = f"---\n{new_yaml}---\n{parts[2]}"

    note_path.write_text(new_content, encoding="utf-8")
