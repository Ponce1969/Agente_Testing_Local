# Spec: PyCloud Assistant CLI

## Visión

CLI local que conecta Gemma 4 E4B (vía Ollama) con conocimiento de NotebookLM
para asistencia en código Python moderno, testing, DevOps (Cloudflare, SSH).

**Filosofía:** Simple ahora, escalable después. Sin dependencias de APIs no
oficiales. 100% offline tras ingestión.

---

## Stack Tecnológico

| Capa | Herramienta | Justificación |
|---|---|---|
| Runtime | Python 3.11+ | Match con Gemma 4 capabilities |
| Gestor paquetes | `uv` | Rápido, moderno, reemplaza pip |
| Framework CLI | `typer` | Type hints nativo, autocompletion |
| UI Terminal | `rich` | Markdown, panels, spinners, pretty print |
| LLM Local | Ollama + Gemma 4 E4B | 4B params, 128K context, visión, audio |
| Embeddings (futuro) | `sentence-transformers` o Chroma | Búsqueda semántica local |
| Testing | `pytest` | Estándar |
| Lint/Format | `ruff` | Todo-en-uno, reemplaza flake8/black |
| Type Check | `mypy` | Código tipado estricto |

---

## Arquitectura: Hexagonal Simplificada
┌─────────────────────────────────────────┐
│           PRESENTATION                  │
│  ┌─────────┐  ┌─────────┐  ┌────────┐ │
│  │  Typer  │  │  Rich   │  │ File   │ │
│  │ Commands│  │ Render  │  │ Input  │ │
│  └────┬────┘  └────┬────┘  └───┬────┘ │
│       └─────────────┴───────────┘      │
│                   │                     │
│              ┌────┴────┐               │
│              │  PORTS  │  ← Interfaces │
│              │  (I/O)  │               │
│              └────┬────┘               │
└───────────────────┼─────────────────────┘
│
┌───────────────────┼─────────────────────┐
│              APPLICATION                │
│                   │                     │
│         ┌────────┴────────┐            │
│         │  Chat Service   │            │
│         │  (Orchestrator) │            │
│         └────────┬────────┘            │
│                  │                      │
│    ┌─────────────┼─────────────┐       │
│    │             │             │       │
│ ┌──┴──┐    ┌───┴───┐    ┌───┴───┐    │
│ │ RAG │    │Vision │    │Audio  │    │
│ │ KB  │    │Service│    │Service│    │
│ │(now)│    │(later)│    │(later)│    │
│ └──┬──┘    └───┬───┘    └───┬───┘    │
│    └─────────────┴─────────────┘       │
│                   │                    │
│              ┌────┴────┐               │
│              │  PORTS  │               │
│              │ (Infra) │               │
│              └────┬────┘               │
└───────────────────┼─────────────────────┘
│
┌───────────────────┼─────────────────────┐
│           INFRASTRUCTURE                │
│                                         │
│  ┌─────────┐  ┌─────────┐  ┌────────┐ │
│  │ Ollama  │  │Notebook │  │ Local  │ │
│  │ Adapter │  │LM Parser│  │ Files  │ │
│  │(Gemma4) │  │(HTML→MD)│  │        │ │
│  └─────────┘  └─────────┘  └────────┘ │
│                                         │
│  ┌─────────────────────────────────┐   │
│  │      KNOWLEDGE BASE LOCAL       │   │
│  │  ./knowledge_base/              │   │
│  │    ├── raw_exports/   (HTML)    │   │
│  │    ├── processed/     (MD)      │   │
│  │    └── index.json     (meta)    │   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘


**Regla de oro:** Las capas internas NO conocen las externas.
`Domain` no sabe de Typer, Rich, ni Ollama.

---

## Estructura de Directorios

Agente_testing/
├── pyproject.toml              # uv, dependencies, scripts
├── README.md                   # Setup y uso
├── .python-version             # "3.13"
│
├── src/
│   └── pycloud_assistant/
│       ├── init.py         # version
│       │
│       ├── main.py             # Entry point Typer
│       │
│       ├── domain/             # CORAZÓN: puro, sin dependencias
│       │   ├── init.py
│       │   ├── models.py       # Message, Conversation, Document
│       │   ├── ports.py        # Protocols (LLMPort, KBPort, UIPort)
│       │   └── exceptions.py   # DomainError, KBError, LLMError
│       │
│       ├── application/        # Casos de uso
│       │   ├── init.py
│       │   ├── chat_service.py # Orquesta conversación
│       │   └── ingest_service.py # Ingesta documentos
│       │
│       └── infrastructure/     # Adaptadores concretos
│           ├── init.py
│           ├── ollama_adapter.py      # Habla con Gemma4
│           ├── notebooklm_parser.py   # HTML → Markdown
│           ├── kb_local_adapter.py    # KB filesystem
│           └── rich_adapter.py        # Render terminal
│
├── knowledge_base/             # DATOS (gitignored opcional)
│   ├── raw_exports/            # HTML copiado de NotebookLM
│   ├── processed/              # Markdown limpio
│   └── index.json              # Índice de documentos
│
├── modelfile/                  # Definición de Gemma4
│   └── pycloud.modelfile
│
└── tests/
├── init.py
├── test_parser.py
└── test_chat_service.py


| Fase | Feature                                                         | Cuándo                                 |
| ---- | --------------------------------------------------------------- | -------------------------------------- |
| 1.1  | Visión OCR con Gemma 4 (`--image` flag)                         | Cuando necesites analizar capturas     |
| 1.2  | Audio input/output                                              | Cuando quieras hablar con el asistente |
| 1.3  | Embeddings locales (Chroma/sentence-transformers)               | Cuando keyword search no alcance       |
| 1.4  | Function calling básico (ejecutar código, buscar en filesystem) | Cuando quieras agente activo           |
| 2.0  | Integrar `notebooklm-py` si madura                              | Si copiar/pegar es molesto             |


Patrones Recurrentes en Respuestas
Gemma4 debe seguir estos patrones cuando el contexto lo permite:
| Patrón                       | Ejemplo                                                       |
| ---------------------------- | ------------------------------------------------------------- |
| **Dataclasses con slots**    | `@dataclass(frozen=True, slots=True)`                         |
| **Path sobre str**           | `Path("./data")` en vez de `"./data"`                         |
| **Self en factories**        | `def from_json(cls, ...) -> Self`                             |
| **Protocol para DI**         | `class HttpClient(Protocol)`                                  |
| **Type hints estrictas**     | `def f(x: int) -> list[str]`                                  |
| **Ruff/mypy mentions**       | "Esto pasa ruff check porque..."                              |
| **Test incluido**            | Cada snippet tiene `if __name__ == "__main__"` con aserciones |
| **Error handling explícito** | `try/except` con mensajes útiles, no bare `except`            |
| **Docstrings Google style**  | `Args:`, `Returns:`, `Raises:`                                |


Anti-patrones a Evitar
Gemma4 NO debe generar:

# ❌ No usar
from typing import Dict, List          # Obsoleto en 3.9+
def f() -> None: ...                  # Sin type hints
class Config:                          # Sin dataclass
    def __init__(self): ...
os.path.join("a", "b")                 # Path existe
requests.get(url)                      # Bloqueante, no async

# ✅ Sí usar
dict[str, int]                         # Built-in generics
def f(x: int) -> str: ...              # Tipado completo
@dataclass(frozen=True, slots=True)      # Dataclass moderna
Path("a") / "b"                        # Path operator
aiohttp.ClientSession()                # Async HTTP


Reglas para Desarrolladores

    Domain primero: Nunca importar Typer, Rich, Ollama en domain/
    Puertos son Protocols: Solo definir interfaces, no implementaciones
    Inyección manual: No usar frameworks de DI, pasar en constructores
    Async everywhere: Todos los puertos I/O son async
    Tipado estricto: mypy --strict debe pasar siempre
    Ruff format: Pre-commit con ruff format + ruff check
    Tests mínimos: Cada adapter tiene test con mock