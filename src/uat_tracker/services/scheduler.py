"""Windows Task Scheduler entries (approved: Mon-Fri, only when the user is logged on, "run missed task" OFF ->
no backfill; the job itself skips bank holidays and late starts).

Multi-project (approved 10-Nov-2026): one daily-alerts task and one weekly-report task PER PROJECT, named
"Planning Progress - Daily Alerts - <project>" / "Planning Progress - Weekly Report - <project>", each
running the job with --project <id> at that project's own send time (weekly: 09:00 for every project)."""

from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path

from ..launch import app_command, pythonw

log = logging.getLogger(__name__)

PREFIX = "Planning Progress"
DAILY = "Daily Alerts"
WEEKLY = "Weekly Report"
WEEKLY_TIME = "09:00"
# Names used before the rename. Removed when a project's tasks are installed (Hardening E).
LEGACY_TASKS = ("UAT Tracker - Daily Alerts", "UAT Tracker - Weekly Report")
# Single-project names (CLI without --project, tests). Before multi-project they ran without --project;
# once a project's own tasks are installed they are removed too.
TASK_NAME = f"{PREFIX} - {DAILY}"
WEEKLY_TASK_NAME = f"{PREFIX} - {WEEKLY}"


def task_name(kind: str, project_name: str | None = None) -> str:
    base = f"{PREFIX} - {kind}"
    if not project_name:
        return base
    safe = re.sub(r'[/\\:*?"<>|]', "-", project_name).strip(" .")
    return f"{base} - {safe}"


def _pythonw() -> str:
    return pythonw()


def _cmd(config_path: Path, job: str, project_id: str | None) -> str:
    program, lead = app_command()
    prefix = "".join(f" {a}" for a in lead)
    proj = f" --project {project_id}" if project_id else ""
    return f'"{program}"{prefix} --config "{Path(config_path).resolve()}"{proj} {job} --scheduled'


def task_command(config_path: Path, project_id: str | None = None) -> str:
    return _cmd(config_path, "run-daily", project_id)


def weekly_task_command(config_path: Path, project_id: str | None = None) -> str:
    return _cmd(config_path, "run-weekly", project_id)


def _create_args(name: str, at: str, command: str) -> list[str]:
    # /IT = run only when the user is logged on (Outlook is in that session).
    # schtasks never sets "run task as soon as possible after a scheduled start is missed".
    return ["schtasks", "/Create", "/F", "/TN", name, "/SC", "WEEKLY",
            "/D", "MON,TUE,WED,THU,FRI", "/ST", at, "/IT", "/TR", command]


def install_args(config_path: Path, at: str = "08:30", project_id: str | None = None,
                 project_name: str | None = None) -> list[str]:
    return _create_args(task_name(DAILY, project_name), at, task_command(config_path, project_id))


def install_weekly_args(config_path: Path, at: str = WEEKLY_TIME, project_id: str | None = None,
                        project_name: str | None = None) -> list[str]:
    # Mon-Fri at 09:00: the job itself decides the day (Monday, or the first workday after a Monday holiday).
    return _create_args(task_name(WEEKLY, project_name), at, weekly_task_command(config_path, project_id))


# Windows only: no console window flashes when the GUI runs schtasks (0 = no flag on other OSes).
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _schtasks(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, creationflags=NO_WINDOW)


def _run(args: list[str]) -> subprocess.CompletedProcess:
    if len(args[-1]) > 261:                                 # schtasks /TR limit
        raise ValueError("Task command is longer than 261 characters; move config.toml to a shorter path")
    return _schtasks(args)


def install(config_path: Path, at: str = "08:30", project_id: str | None = None,
            project_name: str | None = None) -> subprocess.CompletedProcess:
    return _run(install_args(config_path, at, project_id, project_name))


def install_weekly(config_path: Path, at: str = WEEKLY_TIME, project_id: str | None = None,
                   project_name: str | None = None) -> subprocess.CompletedProcess:
    return _run(install_weekly_args(config_path, at, project_id, project_name))


def remove(project_name: str | None = None) -> subprocess.CompletedProcess:
    return _schtasks(["schtasks", "/Delete", "/F", "/TN", task_name(DAILY, project_name)])


def remove_weekly(project_name: str | None = None) -> subprocess.CompletedProcess:
    return _schtasks(["schtasks", "/Delete", "/F", "/TN", task_name(WEEKLY, project_name)])


def remove_named(name: str) -> subprocess.CompletedProcess:
    return _schtasks(["schtasks", "/Delete", "/F", "/TN", name])


def old_task_names(project_name: str | None) -> tuple[str, ...]:
    """Tasks that the new per-project tasks replace."""
    return LEGACY_TASKS + ((TASK_NAME, WEEKLY_TASK_NAME) if project_name else ())


def exists(name: str) -> bool:
    return _schtasks(["schtasks", "/Query", "/TN", name]).returncode == 0


def remove_old_tasks(project_name: str | None) -> list[str]:
    """After the new tasks were created: delete the old-named ones that still exist. Returns the names removed."""
    removed = []
    for name in old_task_names(project_name):
        if exists(name):
            r = remove_named(name)
            if r.returncode == 0:
                removed.append(name)
                log.info("Removed old scheduled task %r", name)
            else:
                log.warning("Could not remove old scheduled task %r: %s", name, (r.stderr or r.stdout).strip())
    return removed


def show(project_name: str | None = None) -> subprocess.CompletedProcess:
    return _schtasks(["schtasks", "/Query", "/TN", task_name(DAILY, project_name), "/V", "/FO", "LIST"])
