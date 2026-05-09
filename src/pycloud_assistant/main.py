"""PyCloud Assistant CLI - Entry point."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

import typer
import yaml
from dotenv import load_dotenv

load_dotenv()

from .application import ChatService, IngestService
from .domain.exceptions import DomainError
from .infrastructure import (
    KBLocalAdapter,
    NotebookLMAPISyncer,
    NotebookLMParser,
    ObsidianWriter,
    OllamaAdapter,
    RichAdapter,
    SQLiteMemoryAdapter,
    URLIngester,
    load_note_frontmatter,
    promote_to_verified,
)

app = typer.Typer(
    name="pycloud",
    help="PyCloud Assistant - CLI local con Gemma 4 E4B para asistencia Python/DevOps",
)


def get_kb_dir() -> Path:
    """Get the knowledge base directory."""
    return Path("knowledge_base")


def get_raw_dir() -> Path:
    """Get the raw exports directory."""
    return get_kb_dir() / "raw_exports"


def get_processed_dir() -> Path:
    """Get the processed markdown directory."""
    return get_kb_dir() / "processed"


@app.command()
def chat(
    query: str = typer.Argument(..., help="Your question or request"),
    no_kb: bool = typer.Option(False, "--no-kb", help="Disable knowledge base search"),
    top_k: int = typer.Option(5, "--top-k", help="Number of KB results to fetch"),
) -> None:
    """Chat with PyCloud Assistant.

    Example:
        pycloud chat "How do I use async/await in Python?"
    """
    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())
    llm = OllamaAdapter(model="pycloud")

    service = ChatService(llm=llm, kb=kb, ui=ui)

    ui.print_info("Connecting to PyCloud Assistant...")

    async def run() -> None:
        try:
            if not no_kb:
                health = await service.health_check()
                if not health:
                    ui.print_error("Ollama is not running or pycloud model not found.")
                    ui.print_info(
                        "Run: ollama create pycloud -f modelfile/pycloud.modelfile"
                    )
                    raise typer.Exit(code=1)

            ui.print_message("user", query)
            ui._console.print()

            response_parts: list[str] = []
            async for chunk in service.chat(query, use_kb=not no_kb, top_k=top_k):
                ui.print_stream(chunk)
                response_parts.append(chunk)

            ui._console.print()

        except DomainError as e:
            ui.print_error(f"Error: {e.message}")
            raise typer.Exit(code=1) from e

    try:
        import asyncio

        asyncio.run(run())
    except KeyboardInterrupt:
        ui._console.print("\n[yellow]Interrupted.[/yellow]")
        raise typer.Exit(code=130) from None


@app.command()
def ingest(
    path: Annotated[
        Path,
        typer.Argument(metavar="PATH", help="HTML file or directory to ingest"),
    ],
) -> None:
    """Ingest NotebookLM HTML export into the knowledge base.

    Example:
        pycloud ingest docs/export.html
        pycloud ingest docs/
    """
    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())
    parser = NotebookLMParser()

    service = IngestService(
        kb=kb,
        ui=ui,
        parser=parser,
        raw_dir=get_raw_dir(),
        processed_dir=get_processed_dir(),
    )

    async def run() -> None:
        try:
            if path.is_dir():
                docs = await service.ingest_directory(path)
                ui.print_success(f"Ingested {len(docs)} document(s)")
            else:
                doc = await service.ingest_file(path)
                ui.print_success(f"Ingested: {doc.title}")
        except DomainError as e:
            ui.print_error(f"Error: {e.message}")
            raise typer.Exit(code=1) from e

    import asyncio

    asyncio.run(run())


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    top_k: int = typer.Option(5, "--top-k", help="Number of results"),
) -> None:
    """Search the knowledge base.

    Example:
        pycloud search "async python patterns"
    """
    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())

    async def run() -> None:
        try:
            results = await kb.search(query, top_k=top_k)
            ui.print_search_results(results, query)
        except DomainError as e:
            ui.print_error(f"Error: {e.message}")
            raise typer.Exit(code=1) from e

    import asyncio

    asyncio.run(run())


@app.command()
def sync() -> None:
    """Sync sources from NotebookLM API to local knowledge base.

    Requires NOTEBOOK_ID and NOTEBOOKLM_TOKEN in environment or .env file.

    Example:
        pycloud sync
    """
    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())

    try:
        syncer = NotebookLMAPISyncer()
    except DomainError as e:
        ui.print_error(f"Configuration error: {e.message}")
        raise typer.Exit(code=1) from e

    async def run() -> None:
        try:
            docs = await syncer.sync_to_kb(kb, ui)
            if docs:
                ui.print_success(f"Synced {len(docs)} document(s) from NotebookLM")
            else:
                ui.print_info("No documents synced")
        except Exception as e:
            ui.print_error(f"Sync failed: {e}")
            raise typer.Exit(code=1) from e

    import asyncio

    asyncio.run(run())


@app.command()
def init(
    kb_dir: Annotated[
        Path,
        typer.Option(help="Knowledge base directory"),
    ] = None,
) -> None:
    """Initialize the knowledge base directory structure.

    Example:
        pycloud init
    """
    if kb_dir is None:
        kb_dir = get_kb_dir()
    ui = RichAdapter()

    kb_dir.mkdir(parents=True, exist_ok=True)
    (kb_dir / "raw_exports").mkdir(parents=True, exist_ok=True)
    (kb_dir / "processed").mkdir(parents=True, exist_ok=True)

    index_path = kb_dir / "index.json"
    if not index_path.exists():
        index_path.write_text('{"version": "1.0", "documents": []}', encoding="utf-8")

    ui.print_success(f"Initialized knowledge base at: {kb_dir}")


@app.command()
def export(
    session_id: str = typer.Option(..., "--session", "-s", help="Session ID to export"),
    vault_path: Annotated[
        Path,
        typer.Option(help="Obsidian vault path"),
    ] = Path(os.getenv("PYCLOUD_VAULT", "")),
    title: str = typer.Option("", "--title", "-t", help="Custom title for the note"),
) -> None:
    """Export a chat session to Obsidian vault.

    Requires session ID (from chat history) and Obsidian vault path.

    Example:
        pycloud export --session abc-123
        pycloud export --session abc-123 --title "My Custom Title"
    """
    from .application.chat_service import ChatService

    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())
    llm = OllamaAdapter(model="pycloud")
    writer = ObsidianWriter(vault_path)

    service = ChatService(llm=llm, kb=kb, ui=ui)

    async def run() -> None:
        try:
            messages = await service.get_conversation_history(session_id)
            if not messages:
                ui.print_error(f"No conversation found for session: {session_id}")
                raise typer.Exit(code=1) from None

            chat_title = title if title else f"Chat {session_id}"
            path = writer.save_chat_session(
                session_id=session_id,
                title=chat_title,
                messages=messages,
            )
            ui.print_success(f"Exported to Obsidian: {path.name}")

        except Exception as e:
            ui.print_error(f"Export failed: {e}")
            raise typer.Exit(code=1) from e

    import asyncio

    asyncio.run(run())


@app.command()
def verify(
    note_path: Annotated[
        Path,
        typer.Argument(metavar="NOTE", help="Path or name of note to verify"),
    ],
    vault_path: Annotated[
        Path,
        typer.Option(help="Obsidian vault path"),
    ] = Path(os.getenv("PYCLOUD_VAULT", "")),
) -> None:
    """Change #unverified to #verified in a knowledge note.

    Use when you've manually verified the code/content.

    Example:
        pycloud verify "Python Dataclass Tip"
        pycloud verify "20260423_204139_Python_Dataclass_Tip"
    """
    ui = RichAdapter()
    vault = vault_path / "Knowledge"
    search_term = str(note_path)

    # Try to find the note - multiple strategies
    candidates: list[Path] = []

    # 1. Exact filename match (note might be full filename)
    exact = vault / f"{search_term}.md"
    if exact.exists():
        candidates = [exact]

    # 2. Fuzzy match - replace spaces with underscores
    if not candidates:
        fuzzy = search_term.replace(" ", "_")
        candidates = list(vault.glob(f"*{fuzzy}*.md"))

    # 3. Partial match (any part of filename)
    if not candidates:
        candidates = list(vault.glob(f"*{search_term}*.md"))

    if not candidates:
        candidates = list(vault.glob(f"*{search_term.replace(' ', '_')}*.md"))

    if len(candidates) == 0:
        ui.print_error(f"Note not found: {note_path}")
        raise typer.Exit(code=1) from None
    if len(candidates) > 1:
        ui.print_info("Multiple matches found:")
        for i, c in enumerate(candidates, 1):
            ui.print_info(f"  {i}. {c.name}")
        raise typer.Exit(code=1) from None

    target = candidates[0]

    try:
        promote_to_verified(target)
        ui.print_success(f"Verified: {target.name}")
    except ValueError as e:
        ui.print_error(f"Cannot verify: {e}")
        raise typer.Exit(code=1) from e


@app.command("tag-stats")
def tag_stats(
    vault_path: Annotated[
        Path,
        typer.Option(help="Obsidian vault path"),
    ] = Path(os.getenv("PYCLOUD_VAULT", "")),
) -> None:
    """Show tag statistics from your Obsidian vault.

    Displays count of each tag found in PyCloud notes.

    Example:
        pycloud tag-stats
        pycloud tag-stats --vault "C:/Users/cerra/my-vault"
    """
    from collections import Counter

    ui = RichAdapter()
    kb_dir = get_kb_dir()

    # Collect tags from KB
    kb_tags: Counter[str] = Counter()
    for doc in kb_dir.glob("processed/*.md"):
        content = doc.read_text(encoding="utf-8")
        if content.startswith("---"):
            try:
                fm = yaml.safe_load(content.split("---", 2)[1])
                if fm and "tags" in fm:
                    kb_tags.update(fm["tags"])
            except Exception:
                pass

    # Collect tags from Obsidian vault
    vault_tags: Counter[str] = Counter()
    all_notes = list(vault_path.glob("**/*.md"))
    for note in all_notes:
        try:
            content = note.read_text(encoding="utf-8")
            if content.startswith("---"):
                fm = load_note_frontmatter(note)
                if "tags" in fm:
                    vault_tags.update(fm["tags"])
        except Exception:
            pass

    ui._console.print("\n[bold]PyCloud Vault Statistics[/bold]\n")

    if vault_tags:
        ui._console.print("[bold cyan]Obsidian Vault Tags:[/bold cyan]")
        for tag, count in vault_tags.most_common(20):
            ui._console.print(f"  #{tag}: {count}")

    if kb_tags:
        ui._console.print("\n[bold cyan]Knowledge Base Tags:[/bold cyan]")
        for tag, count in kb_tags.most_common(20):
            ui._console.print(f"  #{tag}: {count}")

    total_notes = len(list(vault_path.glob("**/*.md")))
    ui._console.print(f"\n[dim]Total notes in vault: {total_notes}[/dim]")


@app.command()
def repl(
    vault_path: Annotated[
        Path,
        typer.Option("--vault", help="Obsidian vault path"),
    ] = Path("C:/Users/cerra/obsidian_cerebro"),
    no_kb: bool = typer.Option(False, "--no-kb", help="Disable knowledge base search"),
    session_id: str | None = typer.Option(
        None, "--session", "-s", help="Load existing session"
    ),
) -> None:
    """Start interactive chat REPL with memory commands.

    Commands:
        /save       Save current session to SQLite
        /export     Export session to Obsidian vault
        /knowledge  Extract knowledge fragment to Obsidian
        /clear      Clear current session (keeps in SQLite)
        /history    Show saved sessions
        /load <id>  Load a saved session
        /delete <id> Delete a saved session
        /title <t>  Set session title
        /help       Show this help
        /exit       Exit (prompts to save)

    Example:
        pycloud repl
        pycloud repl --vault "C:/Users/cerra/my-vault"
        pycloud repl --session abc-123
    """
    import asyncio

    from .application.memory_chat_service import MemoryChatService

    ui = RichAdapter()
    kb = KBLocalAdapter(base_dir=get_kb_dir())
    llm = OllamaAdapter(model="pycloud")
    memory = SQLiteMemoryAdapter(db_path=get_kb_dir() / "memory.db")
    obsidian = ObsidianWriter(vault_path)

    service = MemoryChatService(
        llm=llm,
        kb=kb,
        ui=ui,
        memory=memory,
        obsidian=obsidian,
    )

    # Load existing session if specified
    if session_id:
        loaded = service.load_session(session_id)
        if loaded:
            ui.print_success(f"Loaded session: {loaded.title} ({loaded.id[:8]}...)")
        else:
            ui.print_error(f"Session not found: {session_id}")
            raise typer.Exit(code=1)
    else:
        service.start_new_session()
        ui.print_info("New session started")

    ui.print_info("Type /help for commands, /exit to quit")

    async def run_chat(query: str) -> None:
        response_parts: list[str] = []
        async for chunk in service.chat(query, use_kb=not no_kb):
            ui.print_stream(chunk)
            response_parts.append(chunk)
        ui._console.print()

    def run_sync(query: str) -> None:
        asyncio.run(run_chat(query))

    # REPL loop
    while True:
        try:
            user_input = ui._console.input("\n[bold cyan]You:[/bold cyan] ")
        except (KeyboardInterrupt, EOFError):
            ui._console.print()
            break

        if not user_input.strip():
            continue

        # Check for command
        if user_input.startswith("/"):
            parts = user_input.strip().split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""

            if cmd == "/exit" or cmd == "/quit":
                # Prompt to save
                if service.current_session and service.current_session.messages:
                    ui._console.print("\n[yellow]Save before exit?[/yellow]")
                    save_prompt = "  [s]=SQLite / [o]=Obsidian / [n]=None: "
                    choice = ui._console.input(save_prompt).strip().lower()
                    if choice == "s":
                        service.save_to_memory()
                        ui.print_success("Saved to SQLite")
                    elif choice == "o":
                        path = service.export_to_obsidian()
                        if path:
                            ui.print_success(f"Exported to Obsidian: {path.name}")
                ui.print_info("Goodbye!")
                break

            elif cmd == "/help":
                ui._console.print("""
[bold]Available Commands:[/bold]
  /save           Save current session to SQLite
  /export         Export session to Obsidian vault
  /knowledge      Extract knowledge fragment to Obsidian
  /clear          Clear current session (keeps in SQLite)
  /history        Show saved sessions
  /load <id>      Load a saved session
  /delete <id>    Delete a saved session
  /title <t>      Set session title
  /search <q>     Search saved sessions
  /help           Show this help
  /exit           Exit (prompts to save)
""")

            elif cmd == "/save":
                try:
                    service.save_to_memory()
                    ui.print_success("Session saved to SQLite")
                except ValueError:
                    ui.print_error("No active session")

            elif cmd == "/export":
                if service.current_session and service.current_session.messages:
                    path = service.export_to_obsidian()
                    if path:
                        ui.print_success(f"Exported to Obsidian: {path.name}")
                    else:
                        ui.print_error("Export failed (no session or no vault)")
                else:
                    ui.print_error("No messages to export")

            elif cmd == "/knowledge":
                if not (service.current_session and service.current_session.messages):
                    ui.print_error("No messages to extract")
                    continue
                title = ui._console.input("  Title: ").strip()
                if not title:
                    ui.print_error("Title required")
                    continue
                content = ui._console.input("  Content: ").strip()
                if not content:
                    ui.print_error("Content required")
                    continue
                path = service.extract_knowledge(title, content)
                if path:
                    ui.print_success(f"Saved to Knowledge: {path.name}")
                else:
                    ui.print_error("Failed (no vault configured)")

            elif cmd == "/clear":
                service.clear_memory()
                service.start_new_session()
                ui.print_info("Session cleared")

            elif cmd == "/history":
                sessions = service.list_sessions(limit=20)
                if not sessions:
                    ui.print_info("No saved sessions")
                else:
                    ui._console.print("\n[bold]Saved Sessions:[/bold]")
                    for s in sessions:
                        msg_count = len(s.messages)
                        date_str = s.updated_at.strftime("%Y-%m-%d %H:%M")
                        ui._console.print(
                            f"  [cyan]{s.id[:8]}[/cyan] | {s.title} "
                            f"({msg_count} msgs) [{date_str}]"
                        )

            elif cmd == "/load":
                if not arg:
                    ui.print_error("Usage: /load <session_id>")
                    continue
                loaded = service.load_session(arg)
                if loaded:
                    ui.print_success(f"Loaded: {loaded.title}")
                else:
                    ui.print_error(f"Session not found: {arg}")

            elif cmd == "/delete":
                if not arg:
                    ui.print_error("Usage: /delete <session_id>")
                    continue
                if service.delete_session(arg):
                    ui.print_success("Deleted")
                else:
                    ui.print_error(f"Not found: {arg}")

            elif cmd == "/title":
                if not arg:
                    ui.print_error("Usage: /title <new title>")
                    continue
                if service.update_title(arg):
                    ui.print_success(f"Title set: {arg}")
                else:
                    ui.print_error("No active session")

            elif cmd == "/search":
                if not arg:
                    ui.print_error("Usage: /search <query>")
                    continue
                results = service.search_sessions(arg)
                if not results:
                    ui.print_info("No matches")
                else:
                    ui._console.print(f"\n[bold]Found {len(results)} sessions:[/bold]")
                    for s in results:
                        ui._console.print(
                            f"  [cyan]{s.id[:8]}[/cyan] | {s.title} "
                            f"({len(s.messages)} msgs)"
                        )

            else:
                ui.print_error(f"Unknown command: {cmd}")

            continue

        # Regular chat message
        try:
            asyncio.run(run_chat(user_input))
        except Exception as e:
            ui.print_error(f"Error: {e}")


if __name__ == "__main__":
    app()


@app.command()
def ingest_url(
    url: str = typer.Argument(..., help="URL to ingest as knowledge"),
    vault_path: Annotated[
        Path,
        typer.Option("--vault", help="Obsidian vault path"),
    ] = Path("C:/Users/cerra/obsidian_cerebro"),
    title: str = typer.Option(None, "--title", "-t", help="Custom title (auto-detect if not provided)"),
    tags: str = typer.Option(None, "--tags", help="Comma-separated tags (auto-detect if not provided)"),
) -> None:
    """Ingest a URL as knowledge note in Obsidian.

    Fetches the URL, extracts content, and saves to Knowledge folder.
    Automatically detects tags from content.

    Example:
        pycloud ingest-url "https://docs.python.org/3/library/dataclasses.html"
        pycloud ingest-url "https://github.com/cerra/agent" --tags "python,cli"
    """
    import asyncio
        
    ui = RichAdapter()
    writer = ObsidianWriter(vault_path)
    
    try:
        ui.print_info(f"Fetching: {url}")
        
        ingester = URLIngester()
        try:
            content = ingester.ingest(url)
        finally:
            ingester.close()
        
        note_title = title or content.title
        custom_tags = tags.split(",") if tags else content.tags

        ui.print_info(f"Title: {content.title}")
        ui.print_info(f"Source type: {content.source_type}")
        ui.print_info(f"Tags: {custom_tags}")

        preview_content = f"Source: {url}\n\n" + content.content[:2000] + "\n\n[...content truncated, see original URL for full content...]"
        custom_tags = [t.strip() for t in custom_tags if t.strip()]

        path = writer.save_knowledge(
            title=note_title,
            content=preview_content,
            source_session=None,
            custom_tags=custom_tags,
        )
        
        ui.print_success(f"Saved to: {path.name}")
        
    except Exception as e:
        ui.print_error(f"Failed to ingest: {e}")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
