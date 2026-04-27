# Spec: PyCloud Assistant v2.1 — Tags Inteligentes para Grafo de Obsidian

## Filosofía de Tags

> **Cada nota generada por PyCloud lleva tags semánticos que permiten colorear automáticamente el grafo de Obsidian.**

Los tags actúan como **"neuronas etiquetadas"** en el cerebro visual:
- Identifican el **origen** (pycloud)
- Identifican el **tipo** (chat, knowledge, daily)
- Identifican el **estado** (unverified, verified, archived)
- Identifican el **tema** (python, devops, testing)

---

## Taxonomía de Tags

### Nivel 1: Origen (siempre presente)

| Tag | Significado | Color sugerido |
|-----|-------------|---------------|
| `#pycloud` | Generado por PyCloud Assistant | Azul (#4a90d9) |

### Nivel 2: Tipo de contenido

| Tag | Significado | Color sugerido | Cuándo se usa |
|-----|-------------|---------------|---------------|
| `#ai-chat` | Conversación completa con Gemma4 | Púrpura (#9b59b6) | `/export` |
| `#knowledge` | Fragmento de conocimiento extraído | Verde (#27ae60) | `/knowledge` |
| `#daily` | Nota diaria con referencias | Gris (#95a5a6) | Auto en daily note |
| `#source` | Material fuente de NotebookLM | Naranja (#e67e22) | Ingesta de fuentes |

### Nivel 3: Estado (para knowledge)

| Tag | Significado | Color sugerido | Transición |
|-----|-------------|---------------|------------|
| `#unverified` | Extraído de IA, no probado | Rojo (#e74c3c) | Default al crear |
| `#verified` | Código probado, documentado | Verde oscuro (#1e8449) | Manual por usuario |
| `#deprecated` | Obsoleto, mejor método existe | Gris oscuro (#7f8c8d) | Manual por usuario |
| `#archived` | Guardado para referencia histórica | Marrón (#a0522d) | Manual por usuario |

### Nivel 4: Tema técnico (inferido del contenido)

| Tag | Detectado por | Ejemplo |
|-----|---------------|---------|
| `#python` | Contiene `def`, `class`, `@dataclass` | "Cómo uso Self" |
| `#typing` | Contiene `TypeVar`, `Generic`, `Protocol` | "Type hints avanzados" |
| `#async` | Contiene `async def`, `await`, `asyncio` | "Explicame async/await" |
| `#testing` | Contiene `pytest`, `fixture`, `mock` | "Testing con pytest" |
| `#devops` | Contiene `docker`, `systemd`, `ssh` | "Cloudflare Tunnel" |
| `#fastapi` | Contiene `FastAPI`, `APIRouter`, `Depends` | "Dependencias en FastAPI" |
| `#cli` | Contiene `typer`, `click`, `argparse` | "Crear CLI con Typer" |

---

## Implementación: TagGenerator

```python
# infrastructure/tag_generator.py

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class TagSet:
    """Conjunto de tags calculados para una nota."""
    origin: list[str]      # Siempre: ["pycloud"]
    type: list[str]        # ["ai-chat"] | ["knowledge"] | ["source"]
    status: list[str]      # ["unverified"] | ["verified"] | etc.
    topic: list[str]       # Inferidos del contenido
    custom: list[str]      # Proporcionados por usuario
    
    def all_tags(self) -> list[str]:
        """Retorna todos los tags sin duplicados, ordenados."""
        combined = (
            self.origin + 
            self.type + 
            self.status + 
            self.topic + 
            self.custom
        )
        # Eliminar duplicados preservando orden
        seen = set()
        return [t for t in combined if not (t in seen or seen.add(t))]


class TagGenerator:
    """
    Genera tags inteligentes basados en contenido y contexto.
    Sin ML, solo heurísticas rápidas y confiables.
    """
    
    # Patrones de detección por tema
    TOPIC_PATTERNS = {
        "typing": [
            r'\bTypeVar\b', r'\bGeneric\b', r'\bProtocol\b',
            r'\bTypedDict\b', r'\bNotRequired\b', r'\bSelf\b',
            r'-> [A-Z][a-zA-Z0-9_]*\b',  # Return types
        ],
        "async": [
            r'\basync def\b', r'\bawait\b', r'\basyncio\b',
            r'\basync for\b', r'\basync with\b',
            r'\baiohttp\b', r'\bhttpx\b',
        ],
        "testing": [
            r'\bpytest\b', r'\bfixture\b', r'\bparametrize\b',
            r'\bmonkeypatch\b', r'\bmock\b', r'\bcoverage\b',
            r'\bassert\b.*\bis\b',  # assert style
        ],
        "devops": [
            r'\bdocker\b', r'\bsystemd\b', r'\bssh\b',
            r'\bnginx\b', r'\bcloudflared\b', r'\btunnel\b',
            r'\bkubernetes\b', r'\bkubectl\b', r'\bhelm\b',
        ],
        "fastapi": [
            r'\bFastAPI\b', r'\bAPIRouter\b', r'\bDepends\b',
            r'\bBaseModel\b', r'\bField\b', r'\bQuery\b',
        ],
        "cli": [
            r'\btyper\b', r'\bclick\b', r'\bargparse\b',
            r'\brich\b', r'\bconsole\b', r'\bPrompt\b',
        ],
        "dataclass": [
            r'@dataclass\b', r'\bfrozen=True\b', r'\bslots=True\b',
            r'\basdict\b', r'\bfield\b',
        ],
        "pattern-matching": [
            r'\bmatch\b', r'\bcase\b', r'\b_\b\s*:',  # wildcard pattern
        ],
    }
    
    def __init__(self):
        self._compiled = {
            topic: [re.compile(p, re.IGNORECASE) for p in patterns]
            for topic, patterns in self.TOPIC_PATTERNS.items()
        }
    
    def for_chat(
        self,
        title: str,
        messages: list[dict],
        custom_tags: Optional[list[str]] = None,
    ) -> TagSet:
        """
        Genera tags para nota de chat completo (/export).
        """
        # Extraer todo el texto de la conversación
        all_text = " ".join(
            m.get("content", "") 
            for m in messages 
            if m.get("role") in ("user", "assistant")
        )
        
        topics = self._detect_topics(all_text + " " + title)
        
        return TagSet(
            origin=["pycloud"],
            type=["ai-chat"],
            status=[],  # Los chats no tienen estado de verificación
            topic=topics,
            custom=custom_tags or [],
        )
    
    def for_knowledge(
        self,
        title: str,
        content: str,
        custom_tags: Optional[list[str]] = None,
    ) -> TagSet:
        """
        Genera tags para fragmento de conocimiento (/knowledge).
        Siempre marca como unverified hasta verificación humana.
        """
        topics = self._detect_topics(content + " " + title)
        
        return TagSet(
            origin=["pycloud"],
            type=["knowledge"],
            status=["unverified"],  # Requiere verificación
            topic=topics,
            custom=custom_tags or [],
        )
    
    def for_source(
        self,
        title: str,
        content: str,
        source_type: str = "notebooklm",
    ) -> TagSet:
        """
        Genera tags para material fuente ingestado.
        """
        topics = self._detect_topics(content + " " + title)
        
        return TagSet(
            origin=["pycloud"],
            type=["source"],
            status=[],
            topic=topics,
            custom=[source_type],  # notebooklm, pdf, url, etc.
        )
    
    def for_daily(
        self,
        date_str: str,
        references: list[str],
    ) -> TagSet:
        """
        Genera tags para daily note.
        """
        return TagSet(
            origin=["pycloud"],
            type=["daily"],
            status=[],
            topic=[],  # Los daily no inferen tema
            custom=[],
        )
    
    def _detect_topics(self, text: str) -> list[str]:
        """
        Detecta temas en texto usando patrones regex.
        """
        found = []
        text_lower = text.lower()
        
        for topic, patterns in self._compiled.items():
            if any(p.search(text) for p in patterns):
                found.append(topic)
        
        # Ordenar por relevancia (más específicos primero)
        priority = {
            "fastapi": 1, "cli": 1,  # Frameworks específicos
            "dataclass": 2, "pattern-matching": 2,  # Features específicas
            "typing": 3, "async": 3, "testing": 3,  # Áreas grandes
            "devops": 4, "python": 4,  # Generales
        }
        
        found.sort(key=lambda t: priority.get(t, 99))
        return found


# ─── Helper para transición de estado ───

def promote_to_verified(note_path: Path) -> None:
    """
    Cambia tag #unverified a #verified en una nota.
    El usuario lo ejecuta manualmente cuando verifica el código.
    """
    import yaml
    
    content = note_path.read_text(encoding='utf-8')
    
    # Extraer frontmatter
    if not content.startswith('---'):
        return
    
    parts = content.split('---', 2)
    if len(parts) < 3:
        return
    
    frontmatter = yaml.safe_load(parts[1])
    tags = frontmatter.get('tags', [])
    
    # Transición de estado
    if 'unverified' in tags:
        tags.remove('unverified')
        tags.append('verified')
        frontmatter['tags'] = tags
        frontmatter['verified_at'] = datetime.now().isoformat()
        frontmatter['verified_by'] = 'user'
        
        # Reconstruir nota
        new_yaml = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
        new_content = f"---\n{new_yaml}---\n{parts[2]}"
        
        note_path.write_text(new_content, encoding='utf-8')

Integración en ObsidianWriter
Python
Copy

# infrastructure/obsidian_writer.py — actualizado

from pycloud_assistant.infrastructure.tag_generator import TagGenerator, TagSet


class ObsidianWriter:
    def __init__(self, vault_path: Path):
        self.vault = Path(vault_path).expanduser()
        self.chats_dir = self.vault / "PyCloud Chats"
        self.knowledge_dir = self.vault / "Knowledge"
        self.daily_dir = self.vault / "Daily Notes"
        
        for d in [self.chats_dir, self.knowledge_dir, self.daily_dir]:
            d.mkdir(exist_ok=True)
        
        self.tag_gen = TagGenerator()
    
    def save_chat_session(
        self,
        session_id: str,
        title: str,
        messages: list[dict],
        summary: Optional[str] = None,
        custom_tags: Optional[list[str]] = None,
    ) -> Path:
        """Guarda chat con tags inteligentes."""
        
        # Generar tags automáticamente
        tag_set = self.tag_gen.for_chat(title, messages, custom_tags)
        
        frontmatter = {
            "title": title,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "time": datetime.now().strftime("%H:%M"),
            "source": "pycloud",
            "session_id": session_id,
            "tags": tag_set.all_tags(),  # ← Tags inteligentes
            "model": "gemma4-e4b",
            "exported_by": "user",
        }
        
        # ... resto igual ...
    
    def save_knowledge(
        self,
        title: str,
        content: str,
        source_session: Optional[str] = None,
        custom_tags: Optional[list[str]] = None,
    ) -> Path:
        """Guarda knowledge con tags y estado unverified."""
        
        tag_set = self.tag_gen.for_knowledge(title, content, custom_tags)
        
        frontmatter = {
            "title": title,
            "date": datetime.now().isoformat(),
            "source": "pycloud-extracted",
            "from_session": source_session,
            "tags": tag_set.all_tags(),  # ← Incluye #unverified
            "verified": False,
            "confidence": "medium",
        }
        
        # ... resto igual ...

CSS Snippet Recomendado para Obsidian
css
Copy

/* .obsidian/snippets/pycloud-graph.css */

/* === ORIGEN === */
.graph-view.color-fill-tag[data-tag="pycloud"] {
  color: #4a90d9;  /* Azul distintivo */
}

/* === TIPOS === */
.graph-view.color-fill-tag[data-tag="ai-chat"] {
  color: #9b59b6;  /* Púrpura */
}

.graph-view.color-fill-tag[data-tag="knowledge"] {
  color: #27ae60;  /* Verde */
}

.graph-view.color-fill-tag[data-tag="source"] {
  color: #e67e22;  /* Naranja */
}

.graph-view.color-fill-tag[data-tag="daily"] {
  color: #95a5a6;  /* Gris */
}

/* === ESTADOS === */
.graph-view.color-fill-tag[data-tag="unverified"] {
  color: #e74c3c;  /* Rojo: ¡atención! */
  stroke-width: 2px;
  stroke: #c0392b;
}

.graph-view.color-fill-tag[data-tag="verified"] {
  color: #1e8449;  /* Verde oscuro: confiable */
}

.graph-view.color-fill-tag[data-tag="deprecated"] {
  color: #7f8c8d;  /* Gris: obsoleto */
  opacity: 0.6;
}

.graph-view.color-fill-tag[data-tag="archived"] {
  color: #a0522d;  /* Marrón: histórico */
}

/* === TEMAS === */
.graph-view.color-fill-tag[data-tag="python"] {
  color: #f1c40f;  /* Amarillo Python */
}

.graph-view.color-fill-tag[data-tag="typing"] {
  color: #3498db;  /* Azul claro */
}

.graph-view.color-fill-tag[data-tag="async"] {
  color: #1abc9c;  /* Turquesa */
}

.graph-view.color-fill-tag[data-tag="testing"] {
  color: #2ecc71;  /* Verde claro */
}

.graph-view.color-fill-tag[data-tag="devops"] {
  color: #e67e22;  /* Naranja */
}

.graph-view.color-fill-tag[data-tag="fastapi"] {
  color: #009688;  /* Teal */
}

.graph-view.color-fill-tag[data-tag="cli"] {
  color: #607d8b;  /* Blue grey */
}

/* === EFECTOS ESPECIALES === */
/* Nodo unverified: pulsa para llamar atención */
@keyframes pulse-unverified {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.7; }
}

.graph-view.color-fill-tag[data-tag="unverified"] {
  animation: pulse-unverified 2s infinite;
}

/* Líneas de conexión */
.graph-view.color-line {
  color: #34495e;
  opacity: 0.4;
}

.graph-view.color-line-highlight {
  color: #4a90d9;
  opacity: 0.8;
}

Configuración de Grupos Nativos (alternativa al CSS)
Si el usuario prefiere no usar CSS, puede crear grupos en la UI de Obsidian:
plain
Copy

Settings → Core Plugins → Graph → Groups

Group 1: tag:#pycloud tag:#ai-chat
  Color: #9b59b6 (Púrpura)
  
Group 2: tag:#pycloud tag:#knowledge tag:#unverified
  Color: #e74c3c (Rojo)
  
Group 3: tag:#pycloud tag:#knowledge tag:#verified
  Color: #27ae60 (Verde)
  
Group 4: tag:#pycloud tag:#source
  Color: #e67e22 (Naranja)
  
Group 5: tag:#pycloud tag:#daily
  Color: #95a5a6 (Gris)

Flujo Visual del Grafo
plain
Copy

┌─────────────────────────────────────────┐
│           GRAFO DE OBSIDIAN              │
│                                         │
│    🔵 pycloud (origen, siempre)         │
│      │                                  │
│      ├── 🟣 ai-chat "Self en dataclass" │
│      │      └── 🔵 typing               │
│      │                                  │
│      ├── 🔴 knowledge "Cloudflare SSH"  │
│      │      └── 🟠 devops               │
│      │      [unverified → pulsa]        │
│      │                                  │
│      ├── 🟢 knowledge "Pytest Fixtures"│
│      │      └── 🟢 testing              │
│      │      [verified → sólido]         │
│      │                                  │
│      ├── 🟠 source "Python Fluido cap6" │
│      │      └── 🔵 python               │
│      │                                  │
│      └── ⚪ daily "2025-01-15"          │
│             [conexiones a chats]        │
│                                         │
└─────────────────────────────────────────┘

Comandos Adicionales para el CLI
Python
Copy

@app.command()
def verify(
    note_path: Path = typer.Argument(..., help="Nota de knowledge a verificar"),
):
    """Cambia estado de #unverified a #verified."""
    from pycloud_assistant.infrastructure.tag_generator import promote_to_verified
    
    if not note_path.exists():
        # Buscar en vault
        vault = Path("~/Obsidian/Vault").expanduser()
        candidates = list(vault.rglob(f"*{note_path}*.md"))
        if len(candidates) == 1:
            note_path = candidates[0]
        elif len(candidates) > 1:
            console.print("Múltiples coincidencias:")
            for i, c in enumerate(candidates, 1):
                console.print(f"  {i}. {c}")
            choice = int(Prompt.ask("Número")) - 1
            note_path = candidates[choice]
    
    promote_to_verified(note_path)
    console.print(f"✅ Verificado: {note_path.name}")


@app.command()
def tag_stats(
    vault_path: Path = typer.Option("~/Obsidian/Vault", "--vault"),
):
    """Estadísticas de tags en el vault de Obsidian."""
    from collections import Counter
    
    all_tags = Counter()
    for md_file in vault_path.expanduser().rglob("*.md"):
        content = md_file.read_text(encoding='utf-8')
        if content.startswith('---'):
            try:
                import yaml
                fm = yaml.safe_load(content.split('---', 2)[1])
                tags = fm.get('tags', [])
                all_tags.update(tags)
            except:
                pass
    
    console.print("[bold]Tags en tu vault:[/bold]")
    for tag, count in all_tags.most_common():
        color = {
            'verified': 'green',
            'unverified': 'red',
            'knowledge': 'cyan',
            'ai-chat': 'magenta',
        }.get(tag, 'white')
        console.print(f"  [{color}]#{tag}[/{color}]: {count}")

Reglas de Implementación
Table
#	Regla
1	Tags siempre en frontmatter YAML, nunca inline (#tag en el texto)
2	Orden jerárquico: origen → tipo → estado → tema → custom
3	#unverified obligatorio para todo knowledge nuevo
4	Transición #unverified → #verified solo manual vía pycloud verify o edición en Obsidian
5	CSS snippet opcional: el sistema funciona con grupos nativos de Obsidian
6	Inferencia de temas rápida: regex, no ML, <1ms por nota
