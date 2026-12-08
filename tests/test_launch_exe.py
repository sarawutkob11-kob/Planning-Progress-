"""One-file .exe support: launch.app_command, scheduler command when frozen, PyInstaller entry argv."""

from __future__ import annotations

import importlib.util
import logging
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


@pytest.mark.parametrize("argv", [[], ["--config", "c.toml", "--project", "p002", "run-daily", "--scheduled"]])
@pytest.mark.parametrize("exc", [SystemExit(2), KeyboardInterrupt()])
def test_entry_does_not_swallow_exit(entry, monkeypatch, tmp_path, exc, argv):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", *argv])

    def stop(args):
        raise exc
    _fake_cli(monkeypatch, stop)
    with pytest.raises(type(exc)):
        entry.main()
    assert shown == []


def _boom(args):
    raise RuntimeError("Sample App broke")


def _critical_records(caplog) -> list:
    return [r for r in caplog.records
            if r.name == "uat_tracker" and r.levelno == logging.CRITICAL]


def test_entry_error_logs_traceback_and_shows_box(entry, monkeypatch, tmp_path, caplog):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])
    _fake_cli(monkeypatch, _boom)
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert shown == ["RuntimeError: Sample App broke"]
    records = _critical_records(caplog)
    assert len(records) == 1
    assert records[0].getMessage() == "Uncaught error"
    assert records[0].exc_info is not None and records[0].exc_info[0] is RuntimeError


@pytest.mark.parametrize("argv", [
    ["--config", "C:/x/config.toml", "--project", "p002", "run-daily", "--scheduled"],
    ["run-weekly", "--scheduled"],
])
def test_entry_scheduled_error_only_logs(entry, monkeypatch, tmp_path, caplog, argv):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", *argv])
    _fake_cli(monkeypatch, _boom)
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert shown == []
    records = _critical_records(caplog)
    assert len(records) == 1 and records[0].exc_info is not None


def test_entry_error_logging_failure_never_raises(entry, monkeypatch, tmp_path):
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])
    _fake_cli(monkeypatch, _boom)

    real_get_logger = logging.getLogger

    def broken_get_logger(name=None):
        if name == "uat_tracker":
            raise OSError("log folder unavailable")
        return real_get_logger(name)
    monkeypatch.setattr(logging, "getLogger", broken_get_logger)
    assert entry.main() == 1
    assert shown == ["RuntimeError: Sample App broke"]


def test_is_scheduled(entry):
    assert entry.is_scheduled(["--config", "c.toml", "run-daily", "--scheduled"])
    assert not entry.is_scheduled(["--config", "c.toml", "ui"])


# --------------------------------------------------------------------------- T50 extra cases (QA)

def _split_command_line(cmd: str) -> list[str]:
    """Windows-style split of a schtasks /TR string (quoted paths may hold spaces and backslashes)."""
    import shlex
    return [a[1:-1] if len(a) >= 2 and a[0] == a[-1] == '"' else a for a in shlex.split(cmd, posix=False)]


@pytest.mark.parametrize("project_id", [None, "p002"])
@pytest.mark.parametrize("weekly", [False, True])
def test_t50_scheduler_built_command_never_shows_box(entry, monkeypatch, tmp_path, caplog, project_id, weekly):
    """The exact /TR the scheduler builds in frozen mode (--config "<path with spaces>" [--project id] job
    --scheduled): an error is logged with traceback, no MessageBox, exit code 1."""
    exe = str(tmp_path / "dist dir" / "PlanningProgress.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)
    cfg = tmp_path / "my folder" / "config.toml"
    cmd = (scheduler.weekly_task_command if weekly else scheduler.task_command)(cfg, project_id)
    argv = _split_command_line(cmd)
    assert argv[0] == exe and argv[-1] == "--scheduled"
    assert entry.build_argv(argv[1:], tmp_path) == argv[1:]           # nothing added (config + job given)

    shown: list[str] = []
    got: list[list[str]] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(sys, "argv", argv)

    def boom(args):
        got.append(args)
        raise RuntimeError("Sample App broke")
    _fake_cli(monkeypatch, boom)
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert got == [argv[1:]]
    assert shown == []
    records = _critical_records(caplog)
    assert len(records) == 1 and records[0].getMessage() == "Uncaught error"
    assert records[0].exc_info is not None and records[0].exc_info[0] is RuntimeError


@pytest.mark.parametrize("argv", [
    ["--scheduled", "run-daily"],                                           # before the subcommand
    ["--scheduled", "--config", "C:/a b/config.toml", "--project", "p002", "run-daily"],
    ["--config", "C:/a b/config.toml", "--scheduled", "--project=p002", "run-weekly"],
    ["--config=C:/a b/config.toml", "--project", "p002", "run-daily", "--scheduled"],
])
def test_t50_scheduled_anywhere_only_logs(entry, monkeypatch, tmp_path, caplog, argv):
    assert entry.is_scheduled(argv)
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", *argv])
    _fake_cli(monkeypatch, _boom)
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert shown == []
    assert len(_critical_records(caplog)) == 1


@pytest.mark.parametrize("argv", [
    [],
    ["--config", "C:/a b/config.toml", "--project", "p002"],
    ["ui", "--no-sync"],
    ["--config", "C:/scheduled/--scheduled.toml", "ui"],                    # only the exact token counts
    ["--project", "--scheduled-x", "ui"],
    ["run-daily"],                                                           # by hand, no --scheduled
])
def test_t50_not_scheduled_shows_box_and_logs(entry, monkeypatch, tmp_path, caplog, argv):
    assert not entry.is_scheduled(entry.build_argv(argv, tmp_path))
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", *argv])
    _fake_cli(monkeypatch, _boom)
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert shown == ["RuntimeError: Sample App broke"]
    assert len(_critical_records(caplog)) == 1


def test_t50_is_scheduled_edge_cases(entry):
    assert not entry.is_scheduled([])
    assert not entry.is_scheduled(["--Scheduled"])                         # argparse is case-sensitive too
    assert not entry.is_scheduled(["--scheduled-run"])
    assert entry.is_scheduled(["--scheduled"])


def test_t50_import_error_of_cli_is_logged_and_shown(entry, monkeypatch, tmp_path, caplog):
    """A broken install (uat_tracker.cli cannot be imported) is inside the try too."""
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe"])
    monkeypatch.setitem(sys.modules, "uat_tracker.cli", None)              # -> ImportError on import
    with caplog.at_level(logging.CRITICAL, logger="uat_tracker"):
        assert entry.main() == 1
    assert len(shown) == 1 and shown[0].startswith(("ImportError", "ModuleNotFoundError"))
    assert len(_critical_records(caplog)) == 1


@pytest.fixture
def no_log_setup(monkeypatch, tmp_path):
    """State of a --noconsole exe before cli.main ran logs.setup: 'uat_tracker' has no handler, nothing
    propagates, sys.stderr is None. The default data dir points at tmp_path/data; the fallback handler,
    logger level and excepthooks are restored afterwards."""
    import threading
    from uat_tracker import config, logs
    logger = logging.getLogger("uat_tracker")
    monkeypatch.setattr(logger, "handlers", [])
    monkeypatch.setattr(logger, "propagate", False)
    monkeypatch.setattr(logger, "level", logger.level)
    monkeypatch.setattr(logs, "_handler", None)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    monkeypatch.setattr(sys, "stderr", None)
    data = tmp_path / "data"
    monkeypatch.setattr(config, "DEFAULT_DATA_DIR", str(data))
    yield data
    if logs._handler is not None:
        logs._handler.close()


def _only_handlers(monkeypatch, handlers: list | None = None) -> None:
    """pytest >= 9 attaches its capture handlers to non-propagating loggers when the test call starts
    (after fixtures ran), so drop them again inside the test to really have "no handler"."""
    monkeypatch.setattr(logging.getLogger("uat_tracker"), "handlers", list(handlers or []))


def _run_entry_boom(entry, monkeypatch, tmp_path, argv, handlers: list | None = None) -> list[str]:
    _only_handlers(monkeypatch, handlers)
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", *argv])
    _fake_cli(monkeypatch, _boom)
    assert entry.main() == 1
    return shown


@pytest.mark.parametrize("argv, kind, boxes", [
    (["--config", "C:/a b/config.toml", "--project", "p002", "run-daily", "--scheduled"], "jobs", 0),
    (["run-weekly", "--scheduled"], "jobs", 0),
    ([], "app", 1),
])
def test_t51_error_before_log_setup_goes_to_fallback_log(entry, monkeypatch, tmp_path, no_log_setup,
                                                         argv, kind, boxes):
    """Review 2026-12-08 (2) item 1: an error before logs.setup (no console) is written to
    <default data dir>/logs/<jobs|app>.log with traceback."""
    shown = _run_entry_boom(entry, monkeypatch, tmp_path, argv)
    assert len(shown) == boxes
    text = (no_log_setup / "logs" / f"{kind}.log").read_text(encoding="utf-8")
    assert "Uncaught error" in text
    assert "Traceback (most recent call last)" in text and "RuntimeError: Sample App broke" in text
    other = "app" if kind == "jobs" else "jobs"
    assert not (no_log_setup / "logs" / f"{other}.log").exists()


def test_t51_real_load_config_failure_reaches_jobs_log(entry, monkeypatch, tmp_path, no_log_setup):
    """The real cli.main with a config.toml that no longer exists (moved exe folder): jobs.log has it."""
    missing = tmp_path / "gone folder" / "config.toml"
    _only_handlers(monkeypatch)
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", "--config", str(missing), "run-daily", "--scheduled"])
    assert entry.main() == 1
    assert shown == []
    text = (no_log_setup / "logs" / "jobs.log").read_text(encoding="utf-8")
    assert "Uncaught error" in text and "Traceback (most recent call last)" in text


def test_t51_existing_handler_skips_fallback(entry, monkeypatch, tmp_path, no_log_setup, caplog):
    """When logging is already set up (or a handler is reachable) no fallback file is created."""
    _run_entry_boom(entry, monkeypatch, tmp_path, ["run-daily", "--scheduled"], handlers=[caplog.handler])
    assert not (no_log_setup / "logs").exists()
    assert len(_critical_records(caplog)) == 1


def test_t51_null_handler_is_not_a_real_handler(entry):
    logger = logging.Logger("sample")
    logger.addHandler(logging.NullHandler())
    logger.propagate = False
    assert not entry._has_real_handler(logger)
    logger.addHandler(logging.StreamHandler())
    assert entry._has_real_handler(logger)


@pytest.mark.parametrize("argv, boxes", [(["run-daily", "--scheduled"], 0), ([], 1)])
def test_t51_fallback_setup_failure_never_raises(entry, monkeypatch, tmp_path, no_log_setup, argv, boxes):
    """logs.setup itself fails (cannot create the logs folder): still exit 1, box only for UI runs."""
    from uat_tracker import logs

    def broken_setup(root, kind="app", level=logging.INFO):
        raise PermissionError("cannot create logs folder")
    monkeypatch.setattr(logs, "setup", broken_setup)
    assert len(_run_entry_boom(entry, monkeypatch, tmp_path, argv)) == boxes
    assert not (no_log_setup / "logs").exists()


def test_t51_fallback_data_dir_is_a_file_never_raises(entry, monkeypatch, tmp_path, no_log_setup):
    """Real logs.setup failing (data dir path is a file -> mkdir raises): no exception escapes."""
    no_log_setup.write_text("not a folder")
    assert _run_entry_boom(entry, monkeypatch, tmp_path, ["run-daily", "--scheduled"]) == []


def test_t50_traceback_reaches_jobs_log_file(entry, monkeypatch, tmp_path):
    """Review item 1: after logs.setup (as cli.main does) the traceback is in <root>/logs/jobs.log."""
    import threading
    from uat_tracker import logs
    logger = logging.getLogger("uat_tracker")
    monkeypatch.setattr(logs, "_handler", None)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    monkeypatch.setattr(logger, "level", logger.level)
    shown: list[str] = []
    monkeypatch.setattr(entry, "show_error", shown.append)
    monkeypatch.setattr(entry, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["PlanningProgress.exe", "--config", "c.toml", "run-daily", "--scheduled"])

    def job(args):
        logs.setup(tmp_path, "jobs")
        raise RuntimeError("Sample App broke in the job")
    _fake_cli(monkeypatch, job)
    try:
        assert entry.main() == 1
    finally:
        h = logs._handler
        if h is not None:
            logger.removeHandler(h)
            h.close()
    text = (tmp_path / "logs" / "jobs.log").read_text(encoding="utf-8")
    assert "CRITICAL" in text and "Uncaught error" in text
    assert "Traceback (most recent call last)" in text and "RuntimeError: Sample App broke in the job" in text
    assert shown == []


# --------------------------------------------------------------------------- T52 create_shortcut

class _FakeShortcut:
    def __init__(self, path: str) -> None:
        self.path = path
        self.TargetPath = self.Arguments = self.WorkingDirectory = self.Description = None
        self.saved = 0

    def Save(self) -> None:
        self.saved += 1


class _FakeShell:
    def __init__(self, desktop: Path) -> None:
        self.desktop = desktop
        self.shortcuts: list[_FakeShortcut] = []

    def SpecialFolders(self, name: str) -> str:
        assert name == "Desktop"
        return str(self.desktop)

    def CreateShortCut(self, path: str) -> _FakeShortcut:
        sc = _FakeShortcut(path)
        self.shortcuts.append(sc)
        return sc


@pytest.fixture
def fake_shell(monkeypatch, tmp_path):
    """win32com.client.Dispatch("WScript.Shell") -> a fake that records the shortcut (no pywin32 needed)."""
    import types
    desktop = tmp_path / "Desk top"
    desktop.mkdir()
    shell = _FakeShell(desktop)
    dispatched: list[str] = []

    def dispatch(prog_id: str) -> _FakeShell:
        dispatched.append(prog_id)
        return shell
    client = types.ModuleType("win32com.client")
    client.Dispatch = dispatch
    pkg = types.ModuleType("win32com")
    pkg.client = client
    monkeypatch.setitem(sys.modules, "win32com", pkg)
    monkeypatch.setitem(sys.modules, "win32com.client", client)
    shell.dispatched = dispatched
    return shell


def _config_with_spaces(tmp_path: Path) -> Path:
    cfg = tmp_path / "Sample Folder" / "config.toml"
    cfg.parent.mkdir()
    cfg.write_text("")
    return cfg


def _check_common(shell: _FakeShell, lnk: Path, cfg: Path) -> _FakeShortcut:
    assert shell.dispatched == ["WScript.Shell"]
    assert lnk == shell.desktop / "Planning Progress.lnk"
    assert len(shell.shortcuts) == 1
    sc = shell.shortcuts[0]
    assert sc.path == str(lnk) and sc.saved == 1
    assert sc.WorkingDirectory == str(cfg.resolve().parent)
    assert sc.Description == "Planning Progress"
    return sc


def test_t52_create_shortcut_not_frozen(monkeypatch, tmp_path, fake_shell):
    from uat_tracker.ui.app import create_shortcut
    monkeypatch.delattr(sys, "frozen", raising=False)
    (tmp_path / "python.exe").write_text("")
    (tmp_path / "pythonw.exe").write_text("")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    cfg = _config_with_spaces(tmp_path)
    sc = _check_common(fake_shell, create_shortcut(cfg), cfg)
    assert sc.TargetPath == str(tmp_path / "pythonw.exe")
    assert sc.Arguments == f'-m uat_tracker --config "{cfg.resolve()}" ui'


def test_t52_create_shortcut_not_frozen_without_pythonw(monkeypatch, tmp_path, fake_shell):
    from uat_tracker.ui.app import create_shortcut
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    cfg = _config_with_spaces(tmp_path)
    sc = _check_common(fake_shell, create_shortcut(cfg), cfg)
    assert sc.TargetPath == str(tmp_path / "python.exe")
    assert sc.Arguments == f'-m uat_tracker --config "{cfg.resolve()}" ui'


def test_t52_create_shortcut_frozen(monkeypatch, tmp_path, fake_shell):
    from uat_tracker.ui.app import create_shortcut
    exe = str(tmp_path / "dist dir" / "PlanningProgress.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe)
    cfg = _config_with_spaces(tmp_path)
    sc = _check_common(fake_shell, create_shortcut(cfg), cfg)
    assert sc.TargetPath == exe
    assert sc.Arguments == f'--config "{cfg.resolve()}" ui'
    assert "-m uat_tracker" not in sc.Arguments


def test_t52_create_shortcut_relative_config_is_made_absolute(monkeypatch, tmp_path, fake_shell):
    from uat_tracker.ui.app import create_shortcut
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "PlanningProgress.exe"))
    cfg = _config_with_spaces(tmp_path)
    monkeypatch.chdir(cfg.parent)
    sc = _check_common(fake_shell, create_shortcut(Path("config.toml")), cfg)
    assert sc.Arguments == f'--config "{cfg.resolve()}" ui'
    assert Path(sc.WorkingDirectory).is_absolute()


def test_t52_create_shortcut_removes_old_uat_tracker_link(monkeypatch, tmp_path, fake_shell):
    from uat_tracker.ui.app import create_shortcut
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "PlanningProgress.exe"))
    old = fake_shell.desktop / "UAT Tracker.lnk"
    old.write_text("")
    create_shortcut(_config_with_spaces(tmp_path))
    assert not old.exists()
