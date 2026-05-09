# PyCloud Assistant

> CLI local para chat con **Gemma 4 E4B** + **Obsidian** como cerebro. Guardá sesiones, extraé conocimiento, y construí tu segunda memoria.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Demo

```
$ uv run pycloud repl --vault "mi-vault"
╔══════════════════════════════════════════════════════════════╗
║  PyCloud Assistant — Gemma4 E4B                              ║
║  Vault: mi-vault                                             ║
╚══════════════════════════════════════════════════════════════╝

You: Cómo uso dataclass frozen?
  Search Results for 'dataclass frozen'
  ┌──────────────────────┬──────────────────┬───────┐
  │ #                     │ Title           │ Score │
  ├───────────────────────┼─────────────────┼───────┤
  │ 1                     │ @dataclass      │ 18.1  │
  └───────────────────────┴─────────────────┴───────┘

  Gemma4: El uso de `frozen=True` en `@dataclass` es una
  característica que convierte tu clase en inmutable...

You: /export
  📤 Chat exportado a PyCloud Chats/
```

---

## Características

- **Chat local con Gemma 4 E4B** via Ollama (sin API keys, sin costos)
- **Knowledge base local** con búsqueda semántica
- **Obsidian como memoria externa** — notas exportadas con tags semánticos que colorean el grafo
- **NotebookLM sync** — importá source materials automáticamente
- **Ingest URL** — guardá contenido web como notas estructuradas
- **SQLite persistence** — sesiones guardadas con FTS5 search
- **Sistema de tags inteligente** — detecta Python, async, typing, testing, etc.

---

## Requisitos

- **Python 3.11+**
- **Ollama** instalado y corriendo
- Modelo **gemma4-e4b**:
  ```bash
  ollama create pycloud -f modelfile/pycloud.modelfile
  ```
- (Opcional) **Obsidian** vault + **NotebookLM** API token

---

## Instalación

```bash
# 1. Clonar el repo
git clone https://github.com/Ponce1969/Agente_Testing_Local.git
cd Agente_Testing_Local

# 2. Instalar dependencias
uv sync

# 3. Inicializar knowledge base
uv run pycloud init

# 4. Configurar variables de entorno (crear .env)
cat > .env << 'EOF'
# Vault de Obsidian (requerido para comandos --vault)
PYCLOUD_VAULT=/path/to/your/vault

# NotebookLM (opcional para sync)
NOTEBOOK_ID=tu_notebook_id
NOTEBOOKLM_TOKEN=tu_token
EOF

# 5. Login a NotebookLM (si usás sync)
notebooklm login
```

---

## Uso rápido

### Chat interactivo

```bash
uv run pycloud repl --vault "mi-vault"
```

### Comandos del REPL

| Comando | Acción |
|---------|--------|
| `/save` | Guardar sesión en SQLite |
| `/export` | Exportar chat a Obsidian |
| `/knowledge` | Extraer concepto clave a Obsidian |
| `/history` | Ver sesiones guardadas |
| `/load <id>` | Cargar sesión previa |
| `/search <q>` | Buscar en sesiones |
| `/clear` | Limpiar sesión actual |
| `/exit` | Salir (pregunta si guardar) |

### Chat one-shot

```bash
uv run pycloud chat "Explicame dataclass frozen"
```

### Buscar en knowledge base

```bash
uv run pycloud search "dataclass patterns"
```

### Importar URL a Obsidian

```bash
uv run pycloud ingest-url "https://docs.python.org/3/library/dataclasses.html" \
  --vault "mi-vault" \
  --tags "python,datatypes"
```

### Sync NotebookLM

```bash
uv run pycloud sync-notebooklm
```

---

## Workflow

```
1. Chat
   $ uv run pycloud repl --vault "mi-vault"
   You: Cómo uso dataclass frozen?
   Gemma4: [respuesta]

2. Guardar sesión
   You: /save
   💾 Sesión guardada en SQLite

3. Exportar a Obsidian
   You: /export
   📤 Chat en PyCloud Chats/

4. Extraer conocimiento clave
   You: /knowledge
   Title: Dataclass Frozen Pattern
   📤 Guardado en Knowledge/ (#unverified)

5. Verificar cuando lo probaste
   $ uv run pycloud verify "Dataclass Frozen Pattern"
   ✅ #unverified → #verified
```

---

## Configuración

### Variables de entorno

| Variable | Descripción | Requerido |
|----------|-------------|-----------|
| `PYCLOUD_VAULT` | Path al vault de Obsidian | Sí |
| `NOTEBOOK_ID` | ID del notebook de NotebookLM | No |
| `NOTEBOOKLM_TOKEN` | Token de NotebookLM API | No |

### Sistema de tags

Cada nota exportada lleva tags que colorean el grafo de Obsidian:

| Tag | Significado |
|-----|-------------|
| `#pycloud` | Origen (siempre) |
| `#ai-chat` | Chat exportado |
| `#knowledge` | Conocimiento extraído |
| `#source` | Fuente NotebookLM |
| `#unverified` | Por verificar 🔴 |
| `#verified` | Verificado 🟢 |
| `#python`, `#async`, `#testing`... | Temas detectados |

Para activar los colores del grafo: **Settings → Appearance → CSS Snippets** → copiar `obsidian-snippets/pycloud-graph.css`

---

## Desarrollo

```bash
# Tests
uv run pytest tests/ -v

# Lint
uv run ruff check src/

# Type check
uv run mypy src/ --strict
```

---

## Estructura

```
pycloud_assistant/
├── src/pycloud_assistant/
│   ├── application/          # ChatService, IngestService
│   ├── domain/              # Models, Ports (interfaces)
│   └── infrastructure/      # Adapters (SQLite, Ollama, Obsidian, etc.)
├── tests/                   # 111 tests
├── knowledge_base/          # SQLite DB + processed docs
├── obsidian-snippets/       # CSS para grafo
├── Docs/Spec/               # Specs y diseño
└── pyproject.toml
```

---

## Créditos

- **Gemma 4 E4B** — modelo local via [Ollama](https://ollama.com)
- **NotebookLM** — source materials
- **Obsidian** — PKM con grafo visual
- Inspirado en [Hipster Workflow](https://arg.ncrc.io/) para construcción de conocimiento
