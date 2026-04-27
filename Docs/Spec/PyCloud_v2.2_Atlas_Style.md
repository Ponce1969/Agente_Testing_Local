# Spec: PyCloud v2.2 — Mejoras Atlas-style

## Motivación

PyCloud ya tiene:
- SQLite persistence (`chat_sessions`)
- Obsidian export con tags
- Knowledge extraction

**Falta:**
- Source tracking (de dónde vino cada conocimiento)
- Separación clara entre "mi chat" vs "referencia externa"
- Herramienta para importar contenido web

## Goals v2.2

1. Agregar `source_url` en metadata de notas knowledge
2. Separar búsquedas: KB local vs sesiones guardadas
3. Comando `/ingest-url` para importar contenido de URLs

---

## Feature 1: Source URL Tracking

### Problema actual

Cuando extraés knowledge con `/knowledge`, no queda registrado de dónde vino:
- ¿Fue de un paper que leíste?
- ¿Fue de una sesión de chat?
- ¿Fue de una documentación externa?

### Solución

Agregar `source_url` al frontmatter de notas knowledge:

```yaml
source_url: https://docs.python.org/3/library/dataclasses.html
```

Y al export de chat:

```yaml
source_url: session:cfbb1e4e-...
```

### Implementación

1. Modificar `TagSet` en `tag_generator.py` para incluir source
2. Modificar `ObsidianWriter.save_knowledge()` para aceptar source_url
3. Modificar `extract_knowledge()` en `MemoryChatService` para aceptar URL

### Casos de uso

| Tipo | source_url | Ejemplo |
|------|------------|--------|
| Chat session | `session:<uuid>` | `session:cfbb1e4e-...` |
| Web URL | `https://...` | `https://docs.python.org/...` |
| GitHub issue | `github:<owner>/<repo>#<number>` | `github:python/cpython#12345` |
| NotebookLM | `notebooklm:<id>` | `notebooklm:d59037c5_...` |

---

## Feature 2: Separación de Búsqueda

### Problema actual

`/search` busca en KB local (documentos procesados de NotebookLM).
`/history` lista sesiones de SQLite.

**No hay forma unificada** de buscar "todo lo que tengo sobre X".

### Solución

Dos búsquedas separadas con presentación clara:

```
$ pycloud search "dataclass"
  Buscando en knowledge base...
  [resultados de KB]

$ pycloud chat-history "dataclass"
  Buscando en sesiones guardadas...
  [resultados de SQLite]
```

O un comando `/find` que busque en ambos y separe visualmente:

```
$ pycloud find "async"
  ── 📚 KNOWLEDGE BASE ─────────────────────
  - Docs asyncio (score: 85)
  - Tutorial async Python (score: 62)

  ── 💬 MIS CHATS ────────────────────────
  - "Cómo uso asyncio gather" (2026-04-23)
  - "Explicame async/await" (2026-04-20)
```

### Implementación

1. Agregar método `search_local()` en `SQLiteMemoryAdapter` (ya existe como `search`)
2. Modificar comando `search` para aceptar `--source kb|sqlite|all`
3. Crear comando `/find` unificado

---

## Feature 3: Ingest de URLs

### Problema actual

Para agregar conocimiento externo, tenés que:
1. Usar NotebookLM (solo para PDFs/YouTube)
2. O copy-paste manual

No hay forma de decir "tomá esta URL y guardala como conocimiento".

### Solución

Comando `/ingest-url`:

```
$ pycloud repl
You: /ingest-url
URL: https://docs.python.org/3/library/dataclasses.html
Título: [auto-detect] Dataclasses — Python 3.13 documentation
Tags: [python, datatypes]  # auto-detect
Guardar? [Y/n]: Y
```

El comando:
1. Fetch del contenido de la URL
2. Clean de HTML a markdown
3. Generate de tags automático
4. Guardar en Knowledge con `source_url`

### Casos de uso

- Docs de Python, MDN, FastAPI
- GitHub READMEs
- Blog posts técnicos
- Papers (arXiv, etc.)

### Implementación

1. Crear `URLIngester` en `infrastructure/url_ingester.py`
2. Agregar comando `ingest-url` en `main.py`
3. Reuse `TagGenerator` para detectar temas
4. Clean de HTML con `markdownify` o similar

### Dependencias

```python
# pyproject.toml
requests = ">=2.31"
markdownify = {version = ">=0.12", extras = ["beautifulsoup"]}
```

---

## Arquitectura Propuesta

```
PyCloud v2.2
├── source_url mandatory en todas las notas
│   └── KB + SQLite + URLs
├── /find unificado
│   ├── KB (docs.pycloud.org, etc)
│   └── SQLite (chat sessions)
└── /ingest-url
    └── HTTP fetch → markdown → tags → Obsidian
```

---

## Commands Nuevos

| Comando | Acción |
|---------|--------|
| `/find <query>` | Busca en KB + SQLite, presenta separado |
| `/ingest-url` | Importa URL como knowledge |
| `/search --source sqlite` | Busca solo en sesiones |

---

## UI Preview

```
$ pycloud find "dataclass"

═══ Conocimiento Externo (Knowledge) ═══
# Dataclass Frozen Pattern
  Tags: #python #dataclass #unverified
  Source: https://docs.python.org/3/library/dataclasses.html
  Score: 92

═══ Tu Conversación (Chats) ═══
# Cómo uso dataclass frozen?
  Fecha: 2026-04-23 21:17
  Sesión: cfbb1e4e
```

---

## Backward Compatibility

- Notas existentes sin `source_url` quedan como están
- Default source = "unknown" para backward
- Tags actuales (#pycloud, #knowledge, etc) se mantienen

---

## Tasks

- [ ] 1. Agregar `source_url` a `TagSet` y frontmatter
- [ ] 2. Modificar `ObsidianWriter.save_knowledge()` para source_url
- [ ] 3. Agregar `source` param a `extract_knowledge()`
- [ ] 4. Crear comando `/find` unificado
- [ ] 5. Crear `URLIngester` con fetch + markdown
- [ ] 6. Agregar comando `ingest-url`
- [ ] 7. Tests para nuevas features
- [ ] 8. Update del README

---

## Priority

1. **source_url** — crítico para el workflow
2. **`/find` unificado** — UX mejoras
3. **`/ingest-url** — nice to have, más complejo

---

## Notes

- No usamos engram (Atlas requiere daemon externo)
- Mantenemos todo local con SQLite + Obsidian
- Inspiración solo en conceptos, no en implementación