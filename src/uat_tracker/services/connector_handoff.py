"""Hand off the selected Test Progress application to Database Connector (Round 22).

Pure client side of the Connector's named-pipe contract: find the mapping, build the request (an allow-list
of 5 fields), check the ACK, and run the whole flow in hand_off() with the transport, launcher, clock and
request id injected so tests use fakes only. Nothing here reads or writes tracker.db or the Excel file, and
nothing sends SQL, credentials or a run command: the user always presses Run Script in Connector.
Round 23: a group chosen in the app (app.db) is sent as a group-only request (no script_name field); the
config.toml mapping stays as the Round 22 fallback.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Protocol

from ..config import ConnectorConfig, ConnectorMapping
from ..parsing.text import cell_text, collapse

log = logging.getLogger(__name__)

PROTOCOL_VERSION: int = 1                 # Connector handoff_protocol.PROTOCOL_VERSION
VERSION_FIELD = "version"
ACK_STATUSES = ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid", "busy")
MAX_ACK_BYTES = 4096
MAX_REQUEST_BYTES = 64 * 1024             # Connector rejects bigger request messages


class Outcome(str, Enum):
    OK = "ok"
    NOT_FOUND = "not_found"
    AMBIGUOUS = "ambiguous"
    PROFILE_MISMATCH = "profile_mismatch"
    INVALID = "invalid"
    BUSY = "busy"                         # the 6 ACK statuses (D7)
    NO_PATH = "no_path"                   # not running + connector_path not set (AC-H12)
    PATH_NOT_FOUND = "path_not_found"     # not running + path missing / not a file / not .exe (AC-H13)
    LAUNCH_FAILED = "launch_failed"       # launcher raised (AC-H16)
    START_TIMEOUT = "start_timeout"       # launched, pipe not ready before the deadline (AC-H15)
    CONNECT_FAILED = "connect_failed"     # pipe exists but cannot be used
    UNTRUSTED = "untrusted"               # pipe server is not the current Windows user (AC-H8)
    ACK_TIMEOUT = "ack_timeout"           # no ACK in time (AC-H18)
    BAD_REPLY = "bad_reply"               # unreadable / wrong ACK (AC-H17)
    ERROR = "error"                       # anything unexpected (logged by type name only)


@dataclass(frozen=True)
class HandoffTarget:
    profile_name: str
    group_name: str
    script_name: str | None = None        # None = group-only request (Round 23)

    @property
    def group_only(self) -> bool:
        return self.script_name is None


@dataclass(frozen=True)
class HandoffTimeouts:
    connect_s: float = 2.0                # one connect attempt (WaitNamedPipe)
    startup_deadline_s: float = 10.0      # after launch, keep retrying until this
    retry_interval_s: float = 0.5         # sleep between attempts while Connector starts
    ack_s: float = 5.0                    # > Connector's ~2 s main-thread wait, so we get its 'busy'


@dataclass(frozen=True)
class HandoffResult:
    outcome: Outcome
    request_id: str | None
    launched: bool


class PipeNotFound(Exception):
    """No listener (ERROR_FILE_NOT_FOUND): Connector is not running -> may launch it."""


class PipeConnectError(Exception):
    """A listener exists but the connection failed -> never launch."""


class PipeConnection(Protocol):
    def server_is_current_user(self) -> bool: ...          # owner SID check (D5); fail closed
    def allow_foreground(self) -> None: ...                 # best effort, never raises
    def write(self, data: bytes) -> None: ...               # OSError on failure
    def read(self, max_bytes: int, timeout_s: float) -> bytes | None: ...   # None = timeout
    def close(self) -> None: ...


class PipeTransport(Protocol):
    def connect(self, timeout_s: float) -> PipeConnection: ...   # PipeNotFound / PipeConnectError


# --------------------------------------------------------------------------- mapping
def lookup_key(application: str | None) -> str:
    """Match key of an application name: spaces and case do not matter (same rule as the importer)."""
    return collapse(cell_text(application))


def find_mapping(conn: ConnectorConfig, application: str | None) -> ConnectorMapping | None:
    key = lookup_key(application)
    if not key:
        return None
    return next((m for m in conn.mappings if lookup_key(m.application) == key), None)


def target_for(conn: ConnectorConfig, application: str | None) -> HandoffTarget | None:
    """The Connector names for this application; None = no mapping or an incomplete one."""
    m = find_mapping(conn, application)
    if m is None or not m.complete:
        return None
    return HandoffTarget(m.profile_name, m.group_name, m.script_name)


def connector_exe_path(stored: str | None, conn: ConnectorConfig) -> Path | None:
    """The exe chosen with Browse... (app.db) wins over config.toml connector_path. The same value is used to
    read script_groups.json and to launch Connector."""
    if stored is not None and stored.strip():
        return Path(stored)
    return conn.connector_path


def choose_target(stored: tuple[str, str] | None, conn: ConnectorConfig,
                  application: str | None) -> tuple[HandoffTarget | None, str]:
    """(target, source): the app.db group (group-only, 'app_db') wins; else the config.toml mapping as in
    Round 22 ('config'); else (None, '')."""
    if stored is not None:
        return HandoffTarget(stored[0], stored[1]), "app_db"
    target = target_for(conn, application)
    return (target, "config") if target is not None else (None, "")


# --------------------------------------------------------------------------- request / ACK
def new_request_id() -> str:
    return uuid.uuid4().hex                # 32 chars of [0-9a-f], fits Connector's [A-Za-z0-9_-]{1,64}


def encode_request(target: HandoffTarget, request_id: str) -> bytes:
    """One UTF-8 JSON message: 5 fields (same bytes as Round 22), or 4 without the script_name key for a
    group-only target (Round 23). ValueError if it is over MAX_REQUEST_BYTES."""
    msg = {VERSION_FIELD: PROTOCOL_VERSION, "request_id": request_id, "profile_name": target.profile_name,
           "group_name": target.group_name}
    if not target.group_only:
        msg["script_name"] = target.script_name
    data = json.dumps(msg, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_REQUEST_BYTES:
        raise ValueError("handoff request too large")
    return data


def decode_ack(data: bytes | None, request_id: str) -> Outcome:
    """ACK {"request_id", "status"} -> Outcome. Anything malformed or for another request -> BAD_REPLY.
    Only exception: {"request_id": null, "status": "invalid"} (Connector could not read our id) -> INVALID."""
    if not data or len(data) > MAX_ACK_BYTES:
        return Outcome.BAD_REPLY
    try:
        ack = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):     # RecursionError: deeply nested JSON
        return Outcome.BAD_REPLY
    if not isinstance(ack, dict):
        return Outcome.BAD_REPLY
    status = ack.get("status")
    if not isinstance(status, str) or status not in ACK_STATUSES:
        return Outcome.BAD_REPLY
    rid = ack.get("request_id")
    if rid is None and status == Outcome.INVALID.value and "request_id" in ack:
        return Outcome.INVALID
    if not isinstance(rid, str) or rid != request_id:
        return Outcome.BAD_REPLY
    return Outcome(status)


GROUP_MESSAGE_OUTCOMES = (Outcome.OK, Outcome.NOT_FOUND, Outcome.AMBIGUOUS,
                          Outcome.PROFILE_MISMATCH, Outcome.INVALID)


def message_key(outcome: Outcome, group_only: bool = False) -> str:
    """i18n key of the result: group-only requests get 'conn.group.<status>' for the Connector answers that
    talk about the target; everything else keeps the Round 22 'conn.<outcome>'."""
    if group_only and outcome in GROUP_MESSAGE_OUTCOMES:
        return f"conn.group.{outcome.value}"
    return f"conn.{outcome.value}"


# --------------------------------------------------------------------------- launch
def resolve_launcher(path: Path | None) -> Path | None:
    """The real file behind connector_path (links / '..' resolved); None if it cannot be resolved."""
    if path is None:
        return None
    try:
        return path.resolve(strict=True)
    except (OSError, RuntimeError):
        return None


def launcher_problem(path: Path | None) -> Outcome | None:
    """NO_PATH / PATH_NOT_FOUND, or None when the path can be launched. Never searches for an exe.
    The .exe / is-a-file checks apply to the resolved path (the one that is started)."""
    if path is None:
        return Outcome.NO_PATH
    real = resolve_launcher(path)
    try:
        usable = real is not None and real.suffix.lower() == ".exe" and real.is_file()
    except OSError:
        usable = False
    return None if usable else Outcome.PATH_NOT_FOUND


# Started Connector processes: kept so the Popen object is not garbage-collected while the child runs
# (which raises ResourceWarning "subprocess N is still running"). Finished ones are dropped on the next launch.
_launched: list[subprocess.Popen] = []


def launch_connector(path: Path) -> None:
    """Start Connector detached, no arguments (no payload on the command line), no shell, no wait."""
    real = resolve_launcher(path)
    if real is None:
        raise FileNotFoundError("connector_path not found")
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    _launched[:] = [p for p in _launched if p.poll() is None]
    proc = subprocess.Popen([str(real)], shell=False, cwd=str(real.parent), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                            creationflags=flags)
    if callable(getattr(proc, "poll", None)):
        _launched.append(proc)


# --------------------------------------------------------------------------- transport
class _UnavailableTransport:
    """Not Windows / pipe client not available: every connect fails (never launches)."""

    def connect(self, timeout_s: float) -> PipeConnection:
        raise PipeConnectError("named pipes are not available on this platform")


def default_transport() -> PipeTransport:
    if sys.platform != "win32":
        return _UnavailableTransport()
    try:
        from .connector_pipe_win import WindowsPipeTransport
    except Exception:                                    # noqa: BLE001 - fall back, never crash the UI
        return _UnavailableTransport()
    return WindowsPipeTransport()


# --------------------------------------------------------------------------- flow
def _connect_after_launch(transport: PipeTransport, timeouts: HandoffTimeouts,
                          clock: Callable[[], float], sleep: Callable[[float], None]) -> PipeConnection | None:
    """Retry until the pipe answers or the startup deadline passes (None)."""
    deadline = clock() + timeouts.startup_deadline_s
    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            return None
        try:
            return transport.connect(min(timeouts.connect_s, remaining))
        except (PipeNotFound, PipeConnectError):
            remaining = deadline - clock()
            if remaining <= 0:
                return None
            sleep(min(timeouts.retry_interval_s, remaining))


def _exchange(conn: PipeConnection, request: bytes, request_id: str, ack_s: float) -> Outcome:
    """Owner check, then one request and one ACK. Nothing is written to an untrusted server."""
    if not conn.server_is_current_user():
        return Outcome.UNTRUSTED
    conn.allow_foreground()
    try:
        conn.write(request)
    except OSError:
        return Outcome.CONNECT_FAILED
    try:
        data = conn.read(MAX_ACK_BYTES + 1, ack_s)
    except OSError:
        return Outcome.BAD_REPLY
    if data is None:
        return Outcome.ACK_TIMEOUT
    return decode_ack(data, request_id)


def _run(target: HandoffTarget, connector_path: Path | None, transport: PipeTransport,
         launcher: Callable[[Path], None], timeouts: HandoffTimeouts, clock: Callable[[], float],
         sleep: Callable[[float], None], request_id: str) -> tuple[Outcome, bool]:
    request = encode_request(target, request_id)
    launched = False
    try:
        conn = transport.connect(timeouts.connect_s)
    except PipeConnectError:
        return Outcome.CONNECT_FAILED, launched
    except PipeNotFound:
        problem = launcher_problem(connector_path)
        if problem is not None:
            return problem, launched
        try:
            launcher(connector_path)
        except Exception:                                # noqa: BLE001 - OSError, permission, ...
            return Outcome.LAUNCH_FAILED, launched
        launched = True
        conn = _connect_after_launch(transport, timeouts, clock, sleep)
        if conn is None:
            return Outcome.START_TIMEOUT, launched
    try:
        return _exchange(conn, request, request_id, timeouts.ack_s), launched
    finally:
        conn.close()


def hand_off(target: HandoffTarget, connector_path: Path | None, *, transport: PipeTransport,
             launcher: Callable[[Path], None] = launch_connector,
             timeouts: HandoffTimeouts = HandoffTimeouts(),
             clock: Callable[[], float] = time.monotonic,
             sleep: Callable[[float], None] = time.sleep,
             request_id_fn: Callable[[], str] = new_request_id) -> HandoffResult:
    """Send one selection request to Connector (launching it at most once). Never raises, never retries
    after an ACK, never waits for an execution result. Logs one line: request id + outcome."""
    rid: str | None = None
    launched = False
    try:
        rid = request_id_fn()
        outcome, launched = _run(target, connector_path, transport, launcher, timeouts, clock, sleep, rid)
    except Exception as exc:                             # noqa: BLE001 - shown as a generic error
        log.warning("connector handoff %s failed: %s", rid, type(exc).__name__)
        outcome = Outcome.ERROR
    log.info("connector handoff %s: %s (launched=%s)", rid, outcome.value, launched)
    return HandoffResult(outcome, rid, launched)
