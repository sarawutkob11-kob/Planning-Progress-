"""How to start this app again from outside (scheduled tasks, Desktop shortcut).

From source: pythonw.exe (no console) next to the running Python, with "-m uat_tracker".
From the one-file .exe built by PyInstaller (sys.frozen): the .exe itself, no extra arguments."""

from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def pythonw() -> str:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w if w.exists() else exe)


def app_command() -> tuple[str, list[str]]:
    """(program path, leading arguments) that run the uat_tracker CLI."""
    if is_frozen():
        return sys.executable, []
    return pythonw(), ["-m", "uat_tracker"]
