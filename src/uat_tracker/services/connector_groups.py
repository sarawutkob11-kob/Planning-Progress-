"""Read Database Connector's group list next to its exe (Round 23). Pure, no Qt.

script_groups.json is only read (read_bytes, never opened for writing). Only the profile name, the group
name and the number of scripts are kept: no query, no other field, and nothing from the file is logged.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Sequence

from ..parsing.text import collapse
from .connector_handoff import launcher_problem, lookup_key, resolve_launcher

SCRIPT_GROUPS_FILE = "script_groups.json"


class GroupListStatus(str, Enum):
    OK = "ok"
    NO_PATH = "no_path"                   # no exe path in app.db nor config.toml
    PATH_NOT_FOUND = "path_not_found"     # the path is not an existing .exe
    NO_FILE = "no_file"                   # no script_groups.json next to the exe
    UNREADABLE = "unreadable"             # cannot read / decode / parse, or wrong JSON shape
    EMPTY = "empty"                       # readable, but no usable group


@dataclass(frozen=True)
class ConnectorGroup:
    profile_name: str
    group_name: str
    script_count: int


@dataclass(frozen=True)
class GroupList:
    status: GroupListStatus
    groups: tuple[ConnectorGroup, ...] = ()


def _usable_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _group_from(item: Any) -> ConnectorGroup | None:
    """Same rule as Connector load_script_groups; also skips a group without a profile (design R5)."""
    if not isinstance(item, dict):
        return None
    name, profile = item.get("name"), item.get("profile")
    if not (_usable_text(name) and _usable_text(profile)):
        return None
    scripts = item.get("scripts")
    return ConnectorGroup(profile, name, len(scripts) if isinstance(scripts, list) else 0)


def _parse(data: bytes) -> GroupList:
    try:
        root = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return GroupList(GroupListStatus.UNREADABLE)
    if isinstance(root, dict):
        items = root.get("groups", [])
    elif isinstance(root, list):
        items = root
    else:
        return GroupList(GroupListStatus.UNREADABLE)
    if not isinstance(items, list):
        return GroupList(GroupListStatus.UNREADABLE)
    groups = tuple(g for g in (_group_from(i) for i in items) if g is not None)
    return GroupList(GroupListStatus.OK, groups) if groups else GroupList(GroupListStatus.EMPTY)


def read_groups(exe_path: Path | None) -> GroupList:
    """Groups of script_groups.json in the folder of the exe that would be launched. Never raises."""
    problem = launcher_problem(exe_path)
    if problem is not None:
        return GroupList(GroupListStatus(problem.value))
    real = resolve_launcher(exe_path)
    if real is None:
        return GroupList(GroupListStatus.PATH_NOT_FOUND)
    path = real.parent / SCRIPT_GROUPS_FILE
    try:
        if not path.is_file():
            return GroupList(GroupListStatus.NO_FILE)
        data = path.read_bytes()
    except OSError:
        return GroupList(GroupListStatus.UNREADABLE)
    return _parse(data)


def name_matches(group: ConnectorGroup, text: str) -> bool:
    """Type-to-filter rule: the group name contains the text, case ignored."""
    return text.casefold() in group.group_name.casefold()


def preselect_index(groups: Sequence[ConnectorGroup], application: str | None,
                    current: tuple[str, str] | None = None) -> int | None:
    """Current mapping if still listed; else first exact collapse match; else first containment match."""
    if current is not None:
        for i, g in enumerate(groups):
            if (g.profile_name, g.group_name) == current:
                return i
    key = lookup_key(application)
    if not key:
        return None
    names = [collapse(g.group_name) for g in groups]
    exact = next((i for i, n in enumerate(names) if n == key), None)
    if exact is not None:
        return exact
    return next((i for i, n in enumerate(names) if n and (key in n or n in key)), None)
