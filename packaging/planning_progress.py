"""PyInstaller entry for the one-file Planning Progress .exe (--onefile --noconsole).

Double-click (no arguments) opens the desktop app with config.toml from the folder of the .exe.
Scheduled tasks / the Desktop shortcut pass "--config ... <command>" and run that command as usual.
There is no console, so an unexpected error is logged and shown in a Windows message box
(exit code 1); scheduled runs (--scheduled) only log it so the process never waits on a dialog.
An error before logging is set up (e.g. config.toml missing) goes to the default data folder's
logs/jobs.log (scheduled) or logs/app.log."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

APP_TITLE = "Planning Progress"
CONFIG_NAME = "config.toml"
_VALUE_OPTIONS = ("--config", "--project")


def app_dir() -> Path:
    """Folder of the .exe when frozen, else the current folder."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path.cwd()


def _has_option(argv: list[str], name: str) -> bool:
    return any(a == name or a.startswith(name + "=") for a in argv)


def _without_value_options(argv: list[str]) -> list[str]:
    """argv minus "--config X", "--config=X", "--project X" and "--project=X"."""
    rest: list[str] = []
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a in _VALUE_OPTIONS:
            skip = True
        elif not a.startswith(tuple(o + "=" for o in _VALUE_OPTIONS)):
            rest.append(a)
    return rest


def build_argv(argv: list[str], exe_dir: Path) -> list[str]:
    """CLI arguments: default --config next to the .exe, default command "ui"."""
    args = list(argv)
    if not _has_option(args, "--config"):
        args = ["--config", str(Path(exe_dir) / CONFIG_NAME), *args]
    if not _without_value_options(args):
        args.append("ui")
    return args


def show_error(message: str) -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, APP_TITLE, 0x10)   # MB_ICONERROR
    except Exception:                                                        # not Windows / no user32
        if sys.stderr is not None:
            print(f"{APP_TITLE}: {message}", file=sys.stderr)


def is_scheduled(argv: list[str]) -> bool:
    """True for a Task Scheduler run (no user is watching, so no message box)."""
    return "--scheduled" in argv


def _has_real_handler(logger: logging.Logger) -> bool:
    """True if a record from this logger reaches a handler other than NullHandler."""
    current: logging.Logger | None = logger
    while current is not None:
        if any(not isinstance(h, logging.NullHandler) for h in current.handlers):
            return True
        if not current.propagate:
            return False
        current = current.parent
    return False


def ensure_fallback_log(kind: str) -> None:
    """The error came before cli.main ran logs.setup (bad / missing config.toml): send the log to
    <default data dir>/logs/<kind>.log so a scheduled run leaves a trace. Never raises."""
    try:
        if _has_real_handler(logging.getLogger("uat_tracker")):
            return
        from uat_tracker import config, logs
        logs.setup(config._expand(config.DEFAULT_DATA_DIR), kind)
    except Exception:
        pass


def log_uncaught(kind: str = "app") -> None:
    """Log the current exception with traceback; never raises (logging may not be set up)."""
    ensure_fallback_log(kind)
    try:
        logging.getLogger("uat_tracker").critical("Uncaught error", exc_info=True)
    except Exception:
        pass


def main() -> int:
    args = build_argv(sys.argv[1:], app_dir())
    try:
        from uat_tracker.cli import main as cli_main
        return cli_main(args)
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as e:
        log_uncaught("jobs" if is_scheduled(args) else "app")
        if not is_scheduled(args):
            show_error(f"{type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
