# PyCloud Assistant

CLI local con **Gemma 4 E4B** + **Ollama** + **NotebookLM** integration. Chateá en español sobre Python y DevOps, guardá sesiones en SQLite, y exportá conocimiento estructurado a tu vault de **Obsidian**.

---

## Arquitectura

```
┌─────────────────────────────────────────────────────────┐
│                      PyCloud CLI                         │
├─────────────────────────────────────────────────────────┤
│  MemoryChatService                                       │
│  ┌───────────┐  ┌───────────┐  ┌─────────────────────┐  │
│  │  Ollama   │  │ KB Local  │  │  ObsidianWriter     │  │
│  │  (LLM)    │  │  Adapter  │  │  (TagGenerator)     │  │
│  └─────┬─────┘  └─────┬─────┘  └──────────┬──────────┘  │
│        │               │                    │             │
│        ▼               ▼                    ▼             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              SQLiteMemoryAdapter                   │   │
│  │   (chat_sessions + FTS5 full-text search)          │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## Cómo instalar

### Requisitos

- **Python 3.11+**
- **Ollama** instalado y corriendo (`ollama serve`)
- Modelo **gemma4-e4b** descargado:
  ```bash
  ollama create pycloud -f modelfile/pycloud.modelfile
  ```
- (Opcional) **Obsidian** con vault configurado

### Setup

```bash
# Clonar o entrar al proyecto
cd Agente_testing

# Instalar dependencias
uv sync

# Inicializar knowledge base
uv run pycloud init

# Opcional: configurar vault de Obsidian
# Editar src/pycloud_assistant/main.py → vault_path default o usar --vault
```

---

## Cómo usar

### Chat interactivo (REPL)

```bash
uv run pycloud repl --vault "C:/Users/tu_usuario/vault_obsidian"
```

**Comandos dentro del REPL:**

| Comando | Acción |
|---------|--------|
| `/save` | Guardar sesión actual en SQLite |
| `/export` | Exportar chat a Obsidian (PyCloud Chats/) |
| `/knowledge` | Extraer fragmento a Obsidian (Knowledge/) |
| `/clear` | Limpiar sesión actual (mantiene en SQLite) |
| `/history` | Ver sesiones guardadas |
| `/load <id>` | Cargar sesión previa |
| `/delete <id>` | Borrar sesión de SQLite |
| `/title <t>` | Cambiar título de sesión |
| `/search <q>` | Buscar en sesiones guardadas |
| `/help` | Mostrar ayuda |
| `/exit` | Salir (pregunta si guardar) |

### Chat one-shot

```bash
uv run pycloud chat "Cómo uso dataclass frozen?"
uv run pycloud chat "Explicame async/await" --no-kb
```

### Buscar en knowledge base

```bash
uv run pycloud search "dataclass patterns"
```

### Verificar conocimiento (cambia #unverified → #verified)

```bash
uv run pycloud verify "Python Dataclass Tip"
```

### Estadísticas de tags en vault

```bash
uv run pycloud tag-stats
```

---

## Sistema de Tags

Cada nota exportada a Obsidian lleva tags semánticos que colorean el grafo:

| Tag | Color | Significado |
|-----|-------|-------------|
| `#pycloud` | Azul | Origen (siempre presente) |
| `#ai-chat` | Púrpura | Chat exportado |
| `#knowledge` | Verde | Conocimiento extraído |
| `#source` | Naranja | Fuente NotebookLM |
| `#daily` | Gris | Daily notes |
| `#unverified` | Rojo 🔴 (pulsa) | No verificado |
| `#verified` | Verde oscuro | Verificado por usuario |
| `#python`, `#async`, `#testing`, etc. | Temas | Detectados automáticamente |

### Activar colores del grafo

1. Abrir Obsidian → **Settings → Appearance → CSS Snippets**
2. Click en "Open snippets folder"
3. Copiar `obsidian-snippets/pycloud-graph.css` a esa carpeta
4. Toggle enabled ✅

---

## Estructura de archivos

```
Agente_testing/
├── src/pycloud_assistant/
│   ├── application/
│   │   ├── chat_service.py          # Chat sin persistencia
│   │   └── memory_chat_service.py    # Chat con SQLite + Obsidian
│   ├── domain/
│   │   ├── models.py                # Document, Conversation, ChatSession, Message
│   │   └── ports.py                 # LLMPort, KBPort, UIPort
│   └── infrastructure/
│       ├── memory_adapter.py         # SQLite + FTS5
│       ├── obsidian_writer.py        # Exporta a vault
│       ├── tag_generator.py          # Tags inteligentes
│       ├── kb_local_adapter.py       # Knowledge base local
│       └── ollama_adapter.py         # LLM via Ollama
├── knowledge_base/
│   ├── memory.db                     # SQLite (sesiones)
│   ├── raw_exports/                  # HTML de NotebookLM
│   └── processed/                    # MD parsed de NotebookLM
├── obsidian-snippets/
│   └── pycloud-graph.css            # Colores para el grafo
├── tests/                           # 101 tests
├── run.py                           # Wrapper UTF-8 para Windows
└── pyproject.toml
```

---

## Workflow completo

```
1. Arrancás REPL
   $ uv run pycloud repl --vault "mi-vault"

2. Preguntás algo
   You: Cómo uso dataclass frozen?
   Gemma4: [responde]

3. Guardás en SQLite (backup local)
   You: /save
   💾 Guardado!

4. Extraés conocimiento importante
   You: /knowledge
   Title: Dataclass Frozen Pattern
   Content: [lo más importante]
   📤 Guardado en Knowledge/ (#unverified)

5. Verificás cuando lo probaste
   $ uv run pycloud verify "Dataclass Frozen Pattern"
   ✅ #unverified → #verified

6. Tu grafo cambia: 🔴 → 🟢
```

---

## Desarrollo

```bash
# Tests
uv run pytest tests/ -v

# Lint
uv run ruff check src/

# Type check
uv run mypy src/ --strict

# Un test específico
uv run pytest tests/test_memory_adapter.py -v
```

---

## Créditos

- **Gemma 4 E4B** — modelo local via [Ollama](https://ollama.com)
- **NotebookLM** — source materials para knowledge base
- **Obsidian** — PKM system con grafo visual
- Inspirado en el workflow de [Hipster Workflow](https://arg.ncrc.io/) para construcción de conocimiento

---

## Spec

El spec completo está en `Docs/Spec/Obsidian_implementacion.md` — define la taxonomía de tags, flujos de exportación, y comportamiento del grafo.
