"""Rich adapter - Implements UIPort using Rich library."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt
from rich.table import Table

if TYPE_CHECKING:
    from ..domain.models import SearchResult


# Detect if stdout supports UTF-8 natively (Unix, modern Windows Terminal, etc.)
_IS_UTF8_CONSOLE: bool | None = None


def _is_utf8_console() -> bool:
    """Detect if the console supports UTF-8 natively.

    Checks sys.stdout.encoding to determine if we can pass unicode
    directly or need to fallback to cp1252.

    Returns:
        True if UTF-8 or compatible encoding detected.
    """
    global _IS_UTF8_CONSOLE
    if _IS_UTF8_CONSOLE is None:
        encoding = sys.stdout.encoding or ""
        _IS_UTF8_CONSOLE = encoding.lower().startswith(("utf", "utf8"))
    return _IS_UTF8_CONSOLE


class RichAdapter:
    """Rich-based UI adapter for terminal output.

    Implements UIPort using Rich for markdown rendering,
    tables, panels, and progress indicators.

    Encoding strategy:
        - UTF-8 native consoles: pass text as-is (no degradation)
        - Legacy consoles (cp1252): use cp1252 fallback to preserve
          accented chars while safely replacing only incompatible ones
    """

    def __init__(self, console: Console | None = None) -> None:
        self._console = console or Console(
            force_terminal=True,
            legacy_windows=False,
        )
        self._progress: Progress | None = None
        self._stream_buffer: list[str] = []

    def _safe_text(self, text: str) -> str:
        """Prepare text for console output, handling encoding gracefully.

        On UTF-8 consoles: return text as-is (no degradation).
        On legacy consoles: use cp1252 fallback (preserves accented chars).

        Args:
            text: Input text that may contain unicode chars.

        Returns:
            Console-safe text with only incompatible chars replaced.
        """
        if _is_utf8_console():
            return text
        # cp1252 fallback: preserve accented chars, replace only emojis/incompatibles
        try:
            text.encode("cp1252")
            return text
        except UnicodeEncodeError:
            return text.encode("cp1252", errors="replace").decode("cp1252")

    def print_stream(self, text: str) -> None:
        """Print text with streaming effect (live updates).

        Args:
            text: Text to print (appended to current line).
        """
        self._stream_buffer.append(text)
        safe_text = self._safe_text(text)
        self._console.print(safe_text, end="", soft_wrap=True)

    def print_message(self, role: str, content: str) -> None:
        """Print a chat message with formatting.

        Args:
            role: 'user' or 'assistant'
            content: The message content (supports markdown).
        """
        self._stream_buffer = []  # Reset buffer for new message
        safe_content = self._safe_text(content)

        if role == "user":
            panel = Panel(
                safe_content,
                title="[bold blue]You[/bold blue]",
                border_style="blue",
                expand=False,
            )
        else:
            panel = Panel(
                Markdown(safe_content),
                title="[bold green]PyCloud[/bold green]",
                border_style="green",
                expand=False,
            )

        self._console.print(panel)

    def print_error(self, message: str) -> None:
        """Print an error message with styling.

        Args:
            message: The error message.
        """
        safe_message = self._safe_text(message)
        self._console.print(f"[bold red]Error:[/bold red] {safe_message}")

    def print_info(self, message: str) -> None:
        """Print an info message.

        Args:
            message: The info message.
        """
        safe_message = self._safe_text(message)
        self._console.print(f"[bold cyan]Info:[/bold cyan] {safe_message}")

    def print_success(self, message: str) -> None:
        """Print a success message.

        Args:
            message: The success message.
        """
        safe_message = self._safe_text(message)
        self._console.print(f"[bold green]OK[/bold green] {safe_message}")

    def print_search_results(
        self, results: tuple[SearchResult, ...], query: str
    ) -> None:
        """Print search results as a formatted table.

        Args:
            results: Search results ordered by relevance.
            query: The original search query.
        """
        safe_query = self._safe_text(query)

        if not results:
            self._console.print(f"[yellow]No results found for:[/yellow] {safe_query}")
            return

        table = Table(
            title=f"Search Results for '[bold]{safe_query}[/bold]'",
            show_header=True,
            header_style="bold magenta",
        )
        table.add_column("#", style="dim", width=3)
        table.add_column("Title", style="cyan")
        table.add_column("Score", justify="right", style="yellow")
        table.add_column("Matched Text", style="white")

        for i, result in enumerate(results, 1):
            doc = result.document
            safe_title = self._safe_text(doc.title)
            safe_matched = self._safe_text(result.matched_text[:60])
            matched = safe_matched + ("..." if len(result.matched_text) > 60 else "")
            table.add_row(
                str(i),
                safe_title,
                f"{result.score:.1f}",
                matched,
            )

        self._console.print(table)

    def start_spinner(self, text: str) -> None:
        """Start a progress spinner.

        Args:
            text: Text to display next to spinner.
        """
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self._console,
        )
        self._progress.start()
        self._progress.add_task(description=text, total=None)

    def stop_spinner(self) -> None:
        """Stop the current spinner."""
        if self._progress:
            self._progress.stop()
            self._progress = None

    def input(self, prompt: str = "") -> str:
        """Get user input from console.

        Args:
            prompt: The prompt to display.

        Returns:
            The user's input string.
        """
        safe_prompt = self._safe_text(prompt)
        return Prompt.ask(safe_prompt) if prompt else Prompt.ask()
