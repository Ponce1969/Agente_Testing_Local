"""Wrapper script that forces UTF-8 encoding for all Python output.

Usage:
    python run.py sync
    python run.py chat

This ensures proper Unicode handling (Spanish accented chars, emojis)
on Windows consoles that default to cp1252.
"""
from __future__ import annotations

import sys

# Force UTF-8 mode BEFORE any other imports
# This must be done before stdio is used
if sys.platform == "win32":
    # Reconfigure stdout/stderr to UTF-8 on Windows
    # This ensures proper Unicode handling
    try:
        if sys.stdout.encoding and not sys.stdout.encoding.lower().startswith("utf"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        if sys.stderr.encoding and not sys.stderr.encoding.lower().startswith("utf"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Now run the actual CLI
from pycloud_assistant.main import app

if __name__ == "__main__":
    app()
