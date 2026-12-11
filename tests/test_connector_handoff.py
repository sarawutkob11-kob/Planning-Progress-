"""Round 22 T79-T81: Database Connector handoff client (pure parts + hand_off flow + i18n).

Fakes only: no real pipe, no real process, no database. Fictional names only.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
import string
import subprocess
import sys
from pathlib import Path

import pytest

from uat_tracker.config import ConnectorConfig, ConnectorMapping
from uat_tracker.services import connector_handoff as ch
from uat_tracker.services.connector_handoff import (ACK_STATUSES, MAX_ACK_BYTES, HandoffTarget, HandoffTimeouts,
                                                    Outcome, PipeConnectError, PipeNotFound, decode_ack,
                                                    encode_request, hand_off, launcher_problem, lookup_key,
                                                    message_key, new_request_id, target_for)
from uat_tracker.ui import i18n

TARGET = HandoffTarget("UAT-Profile", "UAT Checks", "Check App-A")
RID = "rid0001"
FORBIDDEN = {"sql", "query", "run", "auto_run", "execute", "action", "password", "host", "port", "user", "dsn"}


def mapping(app="App-A", profile="UAT-Profile", group="UAT Checks", script="Check App-A"):
    return ConnectorMapping(app, profile, group, script)


def ack(status, rid=RID):
    return json.dumps({"request_id": rid, "status": status}).encode()


# --------------------------------------------------------------------------- fakes
class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.now += s


class FakeConnection:
    def __init__(self, reply=None, same_user=True, write_error=None, read_error=None):
        self.reply, self.same_user = reply, same_user
        self.write_error, self.read_error = write_error, read_error
        self.written: list[bytes] = []
        self.reads = 0
        self.closed = False
        self.foreground = 0

    def server_is_current_user(self):
        return self.same_user

    def allow_foreground(self):
        self.foreground += 1

    def write(self, data):
        if self.write_error:
            raise self.write_error
        self.written.append(data)

    def read(self, max_bytes, timeout_s):
        self.reads += 1
        if self.read_error:
            raise self.read_error
        return self.reply

    def close(self):
        self.closed = True


class FakeTransport:
    """Scripted connect results: a FakeConnection or an exception (class or instance). Last one repeats."""

    def __init__(self, *results, clock: FakeClock | None = None, cost: float = 0.0):
        self.results = list(results)
        self.calls: list[float] = []
        self.clock, self.cost = clock, cost

    def connect(self, timeout_s):
        self.calls.append(timeout_s)
        if self.clock is not None:
            self.clock.now += self.cost
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, type) and issubclass(r, BaseException) or isinstance(r, BaseException):
            raise r
        return r


class LauncherSpy:
    def __init__(self, error=None):
        self.calls: list[Path] = []
        self.error = error

    def __call__(self, path):
        self.calls.append(path)
        if self.error:
            raise self.error


def run(transport, path=None, launcher=None, clock=None, **kw):
    clock = clock or FakeClock()
    return hand_off(TARGET, path, transport=transport, launcher=launcher or LauncherSpy(), clock=clock,
                    sleep=clock.sleep, request_id_fn=lambda: RID, **kw)


@pytest.fixture
def exe(tmp_path):
    p = tmp_path / "Connector" / "DatabaseConnector.exe"
    p.parent.mkdir()
    p.write_bytes(b"")
    return p


# --------------------------------------------------------------------------- T79 mapping / request / ACK
def test_lookup_key_ignores_spaces_and_case():
    assert lookup_key("  App   A ") == lookup_key("app a") == "app a"
    assert lookup_key(None) == ""


def test_target_for_exact_values_and_per_app():
    conn = ConnectorConfig(mappings=(mapping(profile=" UAT-Profile ", script="Check App-A "),
                                     mapping("App-B", script="Check App-B")))
    a = target_for(conn, "app-a")
    assert a == HandoffTarget(" UAT-Profile ", "UAT Checks", "Check App-A ")     # sent as written
    assert target_for(conn, "APP-B").script_name == "Check App-B"


def test_target_for_none_when_missing_or_incomplete():
    conn = ConnectorConfig(mappings=(mapping(script="  "),))
    assert target_for(conn, "App-A") is None
    assert target_for(conn, "App-Z") is None
    assert target_for(conn, None) is None
    assert target_for(ConnectorConfig(), "App-A") is None


def test_request_has_exactly_the_contract_fields():
    data = encode_request(HandoffTarget("Ünï Profile", "Grp ก", "Scr  X "), RID)
    msg = json.loads(data.decode("utf-8"))
    assert set(msg) == {"version", "request_id", "profile_name", "group_name", "script_name"}
    assert not set(msg) & FORBIDDEN
    assert msg == {"version": 1, "request_id": RID, "profile_name": "Ünï Profile", "group_name": "Grp ก",
                   "script_name": "Scr  X "}


def test_request_too_large_is_refused():
    with pytest.raises(ValueError):
        encode_request(HandoffTarget("P", "G", "S" * (64 * 1024)), RID)


def test_request_ids_unique_and_match_connector_pattern():
    a, b = new_request_id(), new_request_id()
    assert a != b
    for rid in (a, b):
        assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", rid)


@pytest.mark.parametrize("status", ACK_STATUSES)
def test_ack_statuses_map(status):
    assert decode_ack(ack(status), RID) is Outcome(status)


@pytest.mark.parametrize("data", [
    None, b"", b"not json", b"\xff\xfe", b"[]", b'"ok"', json.dumps({"request_id": RID}).encode(),
    ack("done"), ack(None), ack("OK"), ack("ok", rid="other"), ack("ok", rid=None), ack("busy", rid=None),
    ack("ok", rid=7), json.dumps({"status": "invalid"}).encode(),
    json.dumps({"request_id": RID, "status": "ok", "pad": "x" * MAX_ACK_BYTES}).encode(),
])
def test_bad_acks(data):
    assert decode_ack(data, RID) is Outcome.BAD_REPLY


def test_null_id_invalid_is_invalid():
    assert decode_ack(ack("invalid", rid=None), RID) is Outcome.INVALID


def test_message_key_for_every_outcome():
    assert {message_key(o) for o in Outcome} == {f"conn.{o.value}" for o in Outcome}


# --------------------------------------------------------------------------- T80 launcher checks
def test_launcher_problem(tmp_path, exe):
    assert launcher_problem(None) is Outcome.NO_PATH
    assert launcher_problem(tmp_path / "missing.exe") is Outcome.PATH_NOT_FOUND
    assert launcher_problem(exe.parent) is Outcome.PATH_NOT_FOUND                # a folder
    bat = tmp_path / "start.bat"
    bat.write_text("x")
    assert launcher_problem(bat) is Outcome.PATH_NOT_FOUND                       # .exe only
    assert launcher_problem(exe) is None


def test_launch_connector_argv_only_path(monkeypatch, exe):
    seen = {}

    def fake_popen(args, **kw):
        seen["args"], seen["kw"] = args, kw
    monkeypatch.setattr(ch.subprocess, "Popen", fake_popen)
    ch.launch_connector(exe)
    assert seen["args"] == [str(exe)]
    assert seen["kw"]["shell"] is False and seen["kw"]["cwd"] == str(exe.parent)
    if sys.platform == "win32":
        assert seen["kw"]["creationflags"] & subprocess.DETACHED_PROCESS


# --------------------------------------------------------------------------- T80 hand_off flow
def test_running_connector_no_launch(exe):
    conn = FakeConnection(ack("ok"))
    launcher = LauncherSpy()
    res = run(FakeTransport(conn), path=exe, launcher=launcher)
    assert res.outcome is Outcome.OK and res.request_id == RID and not res.launched
    assert launcher.calls == []
    assert len(conn.written) == 1 and conn.reads == 1 and conn.closed and conn.foreground == 1
    assert json.loads(conn.written[0])["script_name"] == "Check App-A"


@pytest.mark.parametrize("path_kind,expected", [("none", Outcome.NO_PATH), ("missing", Outcome.PATH_NOT_FOUND)])
def test_not_running_without_usable_path(tmp_path, path_kind, expected):
    path = None if path_kind == "none" else tmp_path / "nope.exe"
    launcher = LauncherSpy()
    t = FakeTransport(PipeNotFound)
    res = run(t, path=path, launcher=launcher)
    assert res.outcome is expected and not res.launched
    assert launcher.calls == [] and len(t.calls) == 1


def test_launch_then_connect(exe):
    clock = FakeClock()
    conn = FakeConnection(ack("ok"))
    launcher = LauncherSpy()
    t = FakeTransport(PipeNotFound, PipeNotFound, PipeConnectError, conn, clock=clock, cost=0.1)
    res = run(t, path=exe, launcher=launcher, clock=clock)
    assert res.outcome is Outcome.OK and res.launched
    assert launcher.calls == [exe]
    assert len(conn.written) == 1 and conn.closed
    assert len(t.calls) == 4 and len(clock.sleeps) == 2


def test_launch_then_start_timeout(exe):
    clock = FakeClock()
    launcher = LauncherSpy()
    t = FakeTransport(PipeNotFound, clock=clock, cost=0.2)
    res = run(t, path=exe, launcher=launcher, clock=clock, timeouts=HandoffTimeouts(startup_deadline_s=3))
    assert res.outcome is Outcome.START_TIMEOUT and res.launched
    assert launcher.calls == [exe]
    # deadline counts from the launch (after the first 0.2 s connect), never beyond it
    assert clock.now <= 0.2 + 3.0 + 1e-9 and all(c <= 2.0 for c in t.calls)
    assert len(t.calls) > 2


@pytest.mark.parametrize("err", [OSError("x"), PermissionError("denied"), RuntimeError("odd")])
def test_launch_failed(exe, err):
    conn = FakeConnection(ack("ok"))
    t = FakeTransport(PipeNotFound, conn)
    res = run(t, path=exe, launcher=LauncherSpy(err))
    assert res.outcome is Outcome.LAUNCH_FAILED and not res.launched
    assert conn.written == [] and len(t.calls) == 1


def test_untrusted_server_gets_nothing(exe):
    conn = FakeConnection(ack("ok"), same_user=False)
    launcher = LauncherSpy()
    res = run(FakeTransport(conn), path=exe, launcher=launcher)
    assert res.outcome is Outcome.UNTRUSTED
    assert conn.written == [] and conn.reads == 0 and conn.closed and launcher.calls == []


def test_connect_error_never_launches(exe):
    launcher = LauncherSpy()
    res = run(FakeTransport(PipeConnectError), path=exe, launcher=launcher)
    assert res.outcome is Outcome.CONNECT_FAILED and launcher.calls == []


def test_write_error_is_connect_failed():
    conn = FakeConnection(write_error=OSError("broken"))
    assert run(FakeTransport(conn)).outcome is Outcome.CONNECT_FAILED
    assert conn.closed


def test_ack_timeout_and_broken_read():
    conn = FakeConnection(None)
    assert run(FakeTransport(conn)).outcome is Outcome.ACK_TIMEOUT
    assert run(FakeTransport(FakeConnection(read_error=OSError("gone")))).outcome is Outcome.BAD_REPLY


@pytest.mark.parametrize("status", ACK_STATUSES)
def test_each_ack_sent_once_no_retry(status):
    conn = FakeConnection(ack(status))
    t = FakeTransport(conn)
    res = run(t)
    assert res.outcome is Outcome(status)
    assert len(conn.written) == 1 and conn.reads == 1 and len(t.calls) == 1      # no resend, no result wait


def test_unexpected_exception_is_error_logged_by_type(caplog):
    class Weird(Exception):
        pass

    class Boom(FakeConnection):
        def server_is_current_user(self):
            raise Weird("Check App-A secret")
    caplog.set_level(logging.DEBUG, logger=ch.__name__)
    res = run(FakeTransport(Boom()))
    assert res.outcome is Outcome.ERROR
    assert "Weird" in caplog.text and "secret" not in caplog.text


def test_log_has_no_names_payload_or_path(caplog, exe):
    caplog.set_level(logging.DEBUG, logger=ch.__name__)
    run(FakeTransport(FakeConnection(ack("ok"))), path=exe)
    run(FakeTransport(PipeNotFound), path=exe, launcher=LauncherSpy(OSError("x")))
    text = caplog.text
    assert RID in text and "ok" in text
    for bad in ("UAT-Profile", "UAT Checks", "Check App-A", "{", str(exe), exe.name):
        assert bad not in text
    assert len([r for r in caplog.records if r.levelno == logging.INFO]) == 2


def test_hand_off_takes_no_repo_or_config():
    params = set(inspect.signature(hand_off).parameters)
    assert params == {"target", "connector_path", "transport", "launcher", "timeouts", "clock", "sleep",
                      "request_id_fn"}


def test_default_transport_off_windows(monkeypatch):
    monkeypatch.setattr(ch.sys, "platform", "linux")
    with pytest.raises(PipeConnectError):
        ch.default_transport().connect(1.0)


# --------------------------------------------------------------------------- T81 i18n
CONN_KEYS = ["tp.connector", "tp.connector_tip", "tp.connector_no_map", "conn.working"] + \
            [message_key(o) for o in Outcome] + \
            [message_key(o, True) for o in Outcome if message_key(o, True) != message_key(o)] + \
            ["tp.conn_change", "tp.conn_line_group", "tp.conn_line_config", "tp.conn_line_none",   # Round 23
             "tp.connector_tip_group", "conn.pick_title", "conn.pick_label", "conn.pick_secondary",
             "conn.pick_browse", "conn.pick_browse_title", "conn.pick_missing", "conn.pick_unreadable",
             "conn.pick_empty"]


def fields(s: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


@pytest.mark.parametrize("key", CONN_KEYS)
def test_i18n_keys_present_both_languages(key):
    en, th = i18n.TEXT[key]
    assert en.strip() and th.strip()
    assert fields(en) == fields(th)
    for text in (en, th):
        assert "password" not in text.lower() and "SQL:" not in text and "{p}" not in text


def test_ack_messages_all_different():
    for lang in (0, 1):
        msgs = [i18n.TEXT[f"conn.{s}"][lang] for s in ACK_STATUSES]
        assert len(set(msgs)) == len(msgs)


def test_ok_message_says_nothing_ran():
    en, th = i18n.TEXT["conn.ok"]
    assert "Run Script" in en and "Run Script" in th
    assert " ran" not in en.lower() and "รันแล้ว" not in th and "success" not in en.lower()
    assert "{profile}" in i18n.TEXT["conn.profile_mismatch"][0]


def test_language_switch():
    try:
        i18n.set_lang("th")
        assert i18n.t("tp.connector") == "เปิดใน Database Connector"
        i18n.set_lang("en")
        assert i18n.t("tp.connector") == "Open in Database Connector"
    finally:
        i18n.set_lang("en")
