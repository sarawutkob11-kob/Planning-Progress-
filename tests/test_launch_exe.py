"""One-file .exe support: launch.app_command, scheduler command when frozen, PyInstaller entry argv."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from uat_tracker import launch
from uat_tracker.services import scheduler

ENTRY = Path(__file__).resolve().parents[1] / "packaging" / "planning_progress.py"


@pytest.fixture(scope="module")
def entry():
    spec = importlib.util.spec_from_file_location("planning_progress_entry", ENTRY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _old_pythonw() -> str:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w if w.exists() else exe)


# --------------------------------------------------------------------------- app_command

def test_app_command_not_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert launch.app_command() == (_old_pythonw(), ["-m", "uat_tracker"])


def test_app_command_not_frozen_prefers_pythonw(monkeypatch, tmp_path):
    monkeypatch.delattr(sys, "frozen", raising=False)
    (tmp_path / "python.exe").write_text("")
    (tmp_path / "pythonw.exe").write_text("")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    assert launch.app_command() == (str(tmp_path / "pythonw.exe"), ["-m", "uat_tracker"])


def test_app_command_not_frozen_without_pythonw(monkeypatch, tmp_path):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    assert launch.app_command() == (str(tmp_path / "python.exe"), ["-m", "uat_tracker"])


def test_app_command_frozen(monkeypatch, tmp_path):
    exe = str(tmp_path / "PlanningProgress.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)
    assert launch.app_command() == (exe, [])


# --------------------------------------------------------------------------- scheduler command

def test_scheduler_command_unchanged_when_not_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    cfg = Path("c.toml")
    expected = (f'"{_old_pythonw()}" -m uat_tracker --config "{cfg.resolve()}" --project p002 '
                f'run-daily --scheduled')
    assert scheduler.task_command(cfg, "p002") == expected
    assert scheduler.weekly_task_command(cfg) == \
        f'"{_old_pythonw()}" -m uat_tracker --config "{cfg.resolve()}" run-weekly --scheduled'
    assert scheduler._pythonw() == _old_pythonw()


def test_scheduler_command_frozen(monkeypatch, tmp_path):
    exe = str(tmp_path / "PlanningProgress.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)
    cfg = Path("c.toml")
    cmd = scheduler.task_command(cfg, "p002")
    assert "-m uat_tracker" not in cmd
    assert cmd == f'"{exe}" --config "{cfg.resolve()}" --project p002 run-daily --scheduled'
    args = scheduler.install_weekly_args(cfg, project_id="p002", project_name="RAMC UAT")
    assert "-m uat_tracker" not in args[-1] and args[-1].startswith(f'"{exe}" --config ')


# --------------------------------------------------------------------------- entry script argv

def test_build_argv_double_click(entry, tmp_path):
    assert entry.build_argv([], tmp_path) == ["--config", str(tmp_path / "config.toml"), "ui"]


def test_build_argv_keeps_given_config(entry, tmp_path):
    assert entry.build_argv(["--config", "x.toml"], tmp_path) == ["--config", "x.toml", "ui"]
    assert entry.build_argv(["--config=x.toml"], tmp_path) == ["--config=x.toml", "ui"]


def test_build_argv_project_only_adds_ui(entry, tmp_path):
    assert entry.build_argv(["--project", "p002"], tmp_path) == \
        ["--config", str(tmp_path / "config.toml"), "--project", "p002", "ui"]
    assert entry.build_argv(["--config", "x.toml", "--project=p002"], tmp_path) == \
        ["--config", "x.toml", "--project=p002", "ui"]


def test_build_argv_keeps_command(entry, tmp_path):
    scheduled = ["--config", "C:/a b/config.toml", "--project", "p002", "run-daily", "--scheduled"]
    assert entry.build_argv(scheduled, tmp_path) == scheduled
    assert entry.build_argv(["summary"], tmp_path) == \
        ["--config", str(tmp_path / "config.toml"), "summary"]
    assert entry.build_argv(["ui", "--no-sync"], tmp_path) == \
        ["--config", str(tmp_path / "config.toml"), "ui", "--no-sync"]


def test_build_argv_does_not_change_input(entry, tmp_path):
    argv: list[str] = []
    entry.build_argv(argv, tmp_path)
    assert argv == []


def test_app_dir(entry, monkeypatch, tmp_path):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.chdir(tmp_path)
    assert entry.app_dir() == tmp_path
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "dist" / "PlanningProgress.exe"))
    assert entry.app_dir() == tmp_path / "dist"


# --------------------------------------------------------------------------- entry script errors

def _fake_cli(monkeypatch, behaviour):
    import uat_tracker.cli as cli
    monkeypatch.setattr(cli, "main", behaviour)


def test_entry_error_shows_message_box(entry, monkeypatch, tmp_path):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])

    def boom(args):
        raise FileNotFoundError("config.toml not found")
    _fake_cli(monkeypatch, boom)
    assert entry.main() == 1
    assert shown == ["FileNotFoundError: config.toml not found"]


def test_entry_passes_built_args(entry, monkeypatch, tmp_path):
    got: list[list[str]] = []
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])
    _fake_cli(monkeypatch, lambda args: got.append(args) or 0)
    assert entry.main() == 0
    assert got == [["--config", str(tmp_path / "config.toml"), "ui"]]


@pytest.mark.parametrize("exc", [SystemExit(2), KeyboardInterrupt()])
def test_entry_does_not_swallow_exit(entry, monkeypatch, tmp_path, exc):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])

    def stop(args):
        raise exc
    _fake_cli(monkeypatch, stop)
    with pytest.raises(type(exc)):
        entry.main()
    assert shown == []
