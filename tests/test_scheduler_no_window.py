"""T54: every schtasks call passes creationflags=CREATE_NO_WINDOW (Windows) so the GUI never flashes a console."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from uat_tracker.services import scheduler


@pytest.fixture
def calls(monkeypatch):
    seen: list[tuple[list[str], dict]] = []

    def run(args, **kw):
        seen.append((args, kw))
        return SimpleNamespace(returncode=0, stdout="SUCCESS", stderr="")
    monkeypatch.setattr(scheduler.subprocess, "run", run)
    # short fake program path: the task command stays under the 261-character guard in any folder / venv
    monkeypatch.setattr(scheduler, "app_command", lambda: ("C:/py/pythonw.exe", ["-m", "uat_tracker"]))
    return seen


def test_no_window_flag_value():
    expected = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert scheduler.NO_WINDOW == expected
    if sys.platform == "win32":
        assert scheduler.NO_WINDOW == 0x08000000


def test_every_schtasks_call_hides_the_console(calls):
    cfg = Path(Path.cwd().anchor) / "pp" / "config.toml"             # short: independent of the test folder
    scheduler.install(cfg, "08:30", "p001", "Project A")
    scheduler.install_weekly(cfg, "09:00", "p001", "Project A")
    scheduler.remove("Project A")
    scheduler.remove_weekly("Project A")
    scheduler.remove_named("Some task")
    assert scheduler.exists("Some task")
    scheduler.show("Project A")
    scheduler.remove_old_tasks("Project A")
    assert len(calls) >= 7
    for args, kw in calls:
        assert args[0] == "schtasks"
        assert kw.get("creationflags") == scheduler.NO_WINDOW, args
        assert kw.get("capture_output") is True and kw.get("text") is True


def test_non_windows_falls_back_to_zero(monkeypatch):
    """getattr guard: a subprocess module without CREATE_NO_WINDOW gives 0 (no flag)."""
    import importlib
    monkeypatch.delattr(subprocess, "CREATE_NO_WINDOW", raising=False)
    try:
        mod = importlib.reload(scheduler)
        assert mod.NO_WINDOW == 0
    finally:
        monkeypatch.undo()
        importlib.reload(scheduler)
    assert scheduler.NO_WINDOW == getattr(subprocess, "CREATE_NO_WINDOW", 0)
