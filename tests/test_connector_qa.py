"""Round 22 QA (T78-T84): extra checks of the Database Connector handoff (service + pipe client).

Fakes only: no real pipe, no real process, no database. Fictional names and @example.test only.
"""

from __future__ import annotations

import json
import logging
import re
import string
import subprocess
import sys

import pytest

from test_connector_pipe_win import FakeApi, FakeClock as PipeClock  # noqa: E402 (tests dir is on sys.path)
from uat_tracker.config import ConnectorConfig, ConnectorMapping, load_config
from uat_tracker.services import connector_handoff as ch
from uat_tracker.services import connector_pipe_win as pw
from uat_tracker.services.connector_handoff import (ACK_STATUSES, MAX_ACK_BYTES, HandoffTarget, HandoffTimeouts,
                                                    Outcome, PipeConnectError, PipeNotFound, decode_ack,
                                                    encode_request, hand_off, launcher_problem, message_key,
                                                    target_for)
from uat_tracker.services.connector_pipe_win import (ERROR_FILE_NOT_FOUND, ERROR_PIPE_BUSY, WindowsPipeTransport)
from uat_tracker.ui import i18n

TARGET = HandoffTarget("UAT-Profile", "UAT Checks", "Check App-A")
RID = "rid0001"
CONTRACT_KEYS = {"version", "request_id", "profile_name", "group_name", "script_name"}


def ack(status, rid=RID, **extra):
    return json.dumps({"request_id": rid, "status": status, **extra}).encode()


class Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self):
        return self.now

    def sleep(self, s):
        assert s >= 0
        self.sleeps.append(s)
        self.now += s


class Conn:
    def __init__(self, reply=None, same_user=True):
        self.reply, self.same_user = reply, same_user
        self.events: list[str] = []
        self.written: list[bytes] = []
        self.read_args: list[tuple] = []
        self.closed = 0

    def server_is_current_user(self):
        self.events.append("sid")
        return self.same_user

    def allow_foreground(self):
        self.events.append("fg")

    def write(self, data):
        self.events.append("write")
        self.written.append(data)

    def read(self, max_bytes, timeout_s):
        self.events.append("read")
        self.read_args.append((max_bytes, timeout_s))
        return self.reply

    def close(self):
        self.closed += 1


class Transport:
    def __init__(self, *results, clock=None, cost=0.0):
        self.results, self.calls, self.clock, self.cost = list(results), [], clock, cost

    def connect(self, timeout_s):
        self.calls.append(timeout_s)
        if self.clock is not None:
            self.clock.now += self.cost
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, BaseException) or (isinstance(r, type) and issubclass(r, BaseException)):
            raise r
        return r


class Launcher:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def __call__(self, path):
        self.calls.append(path)
        if self.error:
            raise self.error


def run(transport, path=None, launcher=None, clock=None, target=TARGET, **kw):
    clock = clock or Clock()
    return hand_off(target, path, transport=transport, launcher=launcher or Launcher(), clock=clock,
                    sleep=clock.sleep, request_id_fn=lambda: RID, **kw)


@pytest.fixture
def exe(tmp_path):
    p = tmp_path / "Connector" / "DatabaseConnector.exe"
    p.parent.mkdir()
    p.write_bytes(b"")
    return p


# --------------------------------------------------------------------------- AC-H3 application matching
@pytest.mark.parametrize("cell", ["App  Delta\nPhase 1", "  app delta   phase 1 ", "APP DELTA\r\nPHASE 1",
                                  "App\u00a0Delta Phase\t1"])
def test_application_matched_with_collapse(cell):
    conn = ConnectorConfig(mappings=(ConnectorMapping("App Delta Phase 1", " P ", "G", "S "),))
    assert target_for(conn, cell) == HandoffTarget(" P ", "G", "S ")      # names exact, not trimmed


@pytest.mark.parametrize("cell", [None, "", "   ", "App Delta", "App Delta Phase 12"])
def test_application_no_partial_or_blank_match(cell):
    conn = ConnectorConfig(mappings=(ConnectorMapping("App Delta Phase 1", "P", "G", "S"),))
    assert target_for(conn, cell) is None


def test_two_apps_get_their_own_mapping():
    conn = ConnectorConfig(mappings=(ConnectorMapping("App-A", "P1", "G1", "S1"),
                                     ConnectorMapping("App-B", "P2", "G2", "S2")))
    assert target_for(conn, "app-b") == HandoffTarget("P2", "G2", "S2")
    assert target_for(conn, "APP-A") == HandoffTarget("P1", "G1", "S1")


# --------------------------------------------------------------------------- AC-H6 / AC-H9 payload
def test_payload_exactly_five_fields_exact_values():
    t = HandoffTarget(" Profile ไทย ", "Group\tX", "Script \"q\" é")
    msg = json.loads(encode_request(t, "abc_DEF-1"))
    assert set(msg) == CONTRACT_KEYS and len(msg) == 5
    assert msg == {"version": 1, "request_id": "abc_DEF-1", "profile_name": " Profile ไทย ",
                   "group_name": "Group\tX", "script_name": "Script \"q\" é"}


def test_config_unknown_keys_never_reach_request(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(
        '[connector]\nconnector_path = ""\npassword = "SecretTop1"\nhost = "db1.example.test"\n'
        '[[connector.mapping]]\napplication = "App-A"\nprofile_name = "UAT-Profile"\n'
        'group_name = "UAT Checks"\nscript_name = "Check App-A"\npassword = "SecretMap2"\n'
        'host = "db2.example.test"\nport = 1521\nuser = "scott"\ndsn = "DSN-X"\nsql = "select 1"\n'
        f'[storage]\ndata_dir = "{(tmp_path / "data").as_posix()}"\n', encoding="utf-8")
    cfg = load_config(p)
    assert cfg.connector.connector_path is None
    blob = repr(cfg.connector)
    for secret in ("SecretTop1", "SecretMap2", "db1.example.test", "db2.example.test", "scott", "DSN-X",
                   "select 1", "1521"):
        assert secret not in blob
    conn = Conn(reply=ack("ok"))
    res = run(Transport(conn), target=target_for(cfg.connector, "App-A"))
    assert res.outcome is Outcome.OK
    sent = conn.written[0].decode()
    assert set(json.loads(sent)) == CONTRACT_KEYS
    for secret in ("Secret", "example.test", "scott", "DSN", "select", "1521", "password", "host"):
        assert secret not in sent


def test_config_without_connector_section_loads(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(f'[storage]\ndata_dir = "{(tmp_path / "data").as_posix()}"\n', encoding="utf-8")
    cfg = load_config(p)
    assert cfg.connector == ConnectorConfig()
    assert target_for(cfg.connector, "App-A") is None


def test_too_large_request_is_error_and_nothing_connects(caplog):
    big = HandoffTarget("P", "G", "x" * (70 * 1024))
    t = Transport(Conn(reply=ack("ok")))
    launcher = Launcher()
    with caplog.at_level(logging.DEBUG, logger=ch.__name__):
        res = run(t, launcher=launcher, target=big)
    assert res.outcome is Outcome.ERROR and t.calls == [] and launcher.calls == []
    assert "xxxx" not in caplog.text


# --------------------------------------------------------------------------- AC-H7 / AC-H17 ACK
@pytest.mark.parametrize("data,expected", [
    (json.dumps({"request_id": None, "status": "invalid"}).encode(), Outcome.INVALID),
    (json.dumps({"request_id": None, "status": "busy"}).encode(), Outcome.BAD_REPLY),
    (json.dumps({"request_id": None, "status": "ok"}).encode(), Outcome.BAD_REPLY),
    (json.dumps({"status": "invalid"}).encode(), Outcome.BAD_REPLY),          # no request_id key
    (ack("invalid", rid="other"), Outcome.BAD_REPLY),
    (ack("ok", rid="other"), Outcome.BAD_REPLY),
    (ack("ok", rid=RID.upper()), Outcome.BAD_REPLY),
    (ack("ok", rid=1), Outcome.BAD_REPLY),
    (ack("OK"), Outcome.BAD_REPLY),
    (ack(" ok"), Outcome.BAD_REPLY),
    (ack("running"), Outcome.BAD_REPLY),
    (ack("success"), Outcome.BAD_REPLY),
    (json.dumps({"request_id": RID, "status": ["ok"]}).encode(), Outcome.BAD_REPLY),
    (json.dumps([{"request_id": RID, "status": "ok"}]).encode(), Outcome.BAD_REPLY),
    (b"\xff\xfe", Outcome.BAD_REPLY),
    (b"", Outcome.BAD_REPLY),
    (None, Outcome.BAD_REPLY),
    (b"ok", Outcome.BAD_REPLY),
    (ack("ok", extra="ignored"), Outcome.OK),
])
def test_decode_ack_cases(data, expected):
    assert decode_ack(data, RID) is expected


def test_ack_size_limit():
    def padded(n):
        base = ack("ok", pad="")
        return ack("ok", pad="x" * (n - len(base)))
    assert len(padded(MAX_ACK_BYTES)) == MAX_ACK_BYTES and decode_ack(padded(MAX_ACK_BYTES), RID) is Outcome.OK
    assert decode_ack(padded(MAX_ACK_BYTES + 1), RID) is Outcome.BAD_REPLY


def test_oversized_ack_through_hand_off_is_bad_reply():
    base = ack("ok", pad="")
    conn = Conn(reply=ack("ok", pad="x" * (MAX_ACK_BYTES + 1 - len(base))))
    res = run(Transport(conn))
    assert res.outcome is Outcome.BAD_REPLY
    assert conn.read_args == [(MAX_ACK_BYTES + 1, HandoffTimeouts().ack_s)]


@pytest.mark.parametrize("status", ACK_STATUSES)
def test_ack_status_one_request_one_read_closed(status):
    conn = Conn(reply=ack(status))
    t = Transport(conn)
    res = run(t)
    assert res.outcome is Outcome(status) and res.request_id == RID
    assert len(t.calls) == 1 and len(conn.written) == 1 and conn.events.count("read") == 1
    assert conn.closed == 1
    assert conn.events.index("sid") < conn.events.index("fg") < conn.events.index("write")


def test_null_id_ack_never_success():
    for status in ACK_STATUSES:
        assert decode_ack(json.dumps({"request_id": None, "status": status}).encode(), RID) is not Outcome.OK


# --------------------------------------------------------------------------- AC-H8 / AC-H11..H16 launch
def test_untrusted_on_first_connect_no_write_no_launch(exe):
    conn = Conn(reply=ack("ok"), same_user=False)
    launcher = Launcher()
    res = run(Transport(conn), path=exe, launcher=launcher)
    assert res.outcome is Outcome.UNTRUSTED and conn.written == [] and launcher.calls == []
    assert "fg" not in conn.events and conn.closed == 1


def test_untrusted_after_launch_no_write(exe):
    conn = Conn(reply=ack("ok"), same_user=False)
    launcher = Launcher()
    res = run(Transport(PipeNotFound(), conn), path=exe, launcher=launcher)
    assert res.outcome is Outcome.UNTRUSTED and conn.written == [] and len(launcher.calls) == 1


@pytest.mark.parametrize("name", ["DatabaseConnector.bat", "DatabaseConnector.cmd", "DatabaseConnector.py",
                                  "DatabaseConnector.lnk", "DatabaseConnector"])
def test_only_exe_is_launched(tmp_path, name):
    p = tmp_path / name
    p.write_bytes(b"")
    launcher = Launcher()
    res = run(Transport(PipeNotFound()), path=p, launcher=launcher)
    assert res.outcome is Outcome.PATH_NOT_FOUND and launcher.calls == []


def test_exe_suffix_case_and_directory(tmp_path):
    up = tmp_path / "Conn.EXE"
    up.write_bytes(b"")
    assert launcher_problem(up) is None
    d = tmp_path / "folder.exe"
    d.mkdir()
    assert launcher_problem(d) is Outcome.PATH_NOT_FOUND
    assert launcher_problem(tmp_path / "missing.exe") is Outcome.PATH_NOT_FOUND
    assert launcher_problem(None) is Outcome.NO_PATH


def test_launch_connector_popen_arguments(monkeypatch, exe):
    calls = []
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **kw: calls.append((a, kw)))
    ch.launch_connector(exe)
    assert len(calls) == 1
    args, kw = calls[0]
    assert args == ([str(exe)],)
    assert kw["shell"] is False and kw["cwd"] == str(exe.parent) and kw["close_fds"] is True
    assert kw["stdin"] == kw["stdout"] == kw["stderr"] == subprocess.DEVNULL
    if sys.platform == "win32":
        assert kw["creationflags"] == subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP


def test_hand_off_default_launcher_uses_popen_once_no_payload(monkeypatch, exe):
    calls = []
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **kw: calls.append((a, kw)))
    conn = Conn(reply=ack("ok"))
    clock = Clock()
    res = hand_off(TARGET, exe, transport=Transport(PipeNotFound(), PipeNotFound(), conn), clock=clock,
                   sleep=clock.sleep, request_id_fn=lambda: RID)
    assert res.outcome is Outcome.OK and res.launched is True and len(calls) == 1
    argv = calls[0][0][0]
    assert argv == [str(exe)]
    assert not any(s in " ".join(argv) for s in ("UAT", "Check", RID, "{"))


def test_start_deadline_bounded_single_launch(exe):
    clock = Clock()
    timeouts = HandoffTimeouts(connect_s=2.0, startup_deadline_s=10.0, retry_interval_s=0.5)
    t = Transport(PipeNotFound(), clock=clock, cost=0.3)
    launcher = Launcher()
    res = run(t, path=exe, launcher=launcher, clock=clock, timeouts=timeouts)
    assert res.outcome is Outcome.START_TIMEOUT and res.launched is True
    assert len(launcher.calls) == 1
    assert clock.now <= 0.3 + 10.0 + 1e-9                       # never past the deadline
    assert all(0 < c <= 2.0 for c in t.calls[1:])
    assert all(s <= 0.5 for s in clock.sleeps)
    assert len(t.calls) > 3                                      # it did retry


def test_start_deadline_connect_timeout_shrinks(exe):
    clock = Clock()
    timeouts = HandoffTimeouts(connect_s=2.0, startup_deadline_s=3.0, retry_interval_s=0.5)
    t = Transport(PipeConnectError(), clock=clock, cost=1.0)
    t.results.insert(0, PipeNotFound())
    res = run(t, path=exe, clock=clock, timeouts=timeouts)
    assert res.outcome is Outcome.START_TIMEOUT
    assert all(c <= 2.0 for c in t.calls)
    assert min(t.calls[1:]) < 2.0                                # last attempt limited to time left


def test_launch_error_then_app_keeps_working(exe):
    res = run(Transport(PipeNotFound()), path=exe, launcher=Launcher(PermissionError("denied C:\\x")))
    assert res.outcome is Outcome.LAUNCH_FAILED and res.launched is False
    conn = Conn(reply=ack("ok"))
    assert run(Transport(conn)).outcome is Outcome.OK


def test_launcher_any_exception_is_launch_failed(exe):
    res = run(Transport(PipeNotFound()), path=exe, launcher=Launcher(RuntimeError("x")))
    assert res.outcome is Outcome.LAUNCH_FAILED


def test_running_connector_never_launched_even_with_path(exe):
    for status in ACK_STATUSES:
        launcher = Launcher()
        assert run(Transport(Conn(reply=ack(status))), path=exe, launcher=launcher).launched is False
        assert launcher.calls == []


def test_ack_timeout_no_resend():
    conn = Conn(reply=None)
    t = Transport(conn)
    res = run(t)
    assert res.outcome is Outcome.ACK_TIMEOUT and len(conn.written) == 1 and len(t.calls) == 1


def test_log_one_line_no_payload(caplog, exe):
    with caplog.at_level(logging.DEBUG, logger=ch.__name__):
        run(Transport(PipeNotFound(), Conn(reply=ack("not_found"))), path=exe)
    recs = [r for r in caplog.records if r.name == ch.__name__]
    assert len(recs) == 1
    text = recs[0].getMessage()
    assert RID in text and "not_found" in text
    for bad in ("UAT", "Check", "{", str(exe), "Connector\\", "DatabaseConnector.exe"):
        assert bad not in text


# --------------------------------------------------------------------------- AC-H26 / AC-H27 messages
def _fmt(key, lang):
    return i18n.TEXT[key][lang].format(profile=TARGET.profile_name, group=TARGET.group_name,
                                       script=TARGET.script_name)


@pytest.mark.parametrize("lang", [0, 1])
def test_every_outcome_distinct_message(lang):
    msgs = [_fmt(message_key(o), lang) for o in Outcome]
    assert len(set(msgs)) == len(Outcome)


@pytest.mark.parametrize("o", list(Outcome))
def test_outcome_messages_no_leak_and_placeholders_known(o):
    for lang in (0, 1):
        raw = i18n.TEXT[message_key(o)][lang]
        assert {f for _, f, _, _ in string.Formatter().parse(raw) if f} <= {"profile", "group", "script"}
        text = _fmt(message_key(o), lang)
        assert "{" not in text and "}" not in text
        assert not re.search(r"[A-Za-z]:[\\/]|\\\\|%[A-Z]+%", text)          # no path
        for bad in ("request_id", "select ", "password", "SQL:", RID):
            assert bad not in text


@pytest.mark.parametrize("o", [o for o in Outcome if o is not Outcome.OK])
def test_non_ok_messages_do_not_claim_selection(o):
    en = _fmt(message_key(o), 0).lower()
    assert "has selected" not in en and "nothing has been run" not in en


# --------------------------------------------------------------------------- T83 pipe client (fake Win32)
PIPE_RE = re.compile(r"^\\\\\.\\pipe\\OFSAA_DatabaseConnector_Handoff_v1_S-1-5-[0-9-]+_[0-9]+$")


def test_pipe_name_format():
    name = pw.default_pipe_name(FakeApi(session=1))
    assert PIPE_RE.match(name), name
    assert name.startswith("\\\\.\\pipe\\") and name.count("\\") == 4


def _wt(api, clock=None):
    clock = clock or PipeClock()
    return WindowsPipeTransport(name_fn=lambda: r"\\.\pipe\qa_pipe", api=api, clock=clock, sleep=clock.sleep)


def test_busy_twice_then_connects_within_deadline():
    api = FakeApi(create=(ERROR_PIPE_BUSY, ERROR_PIPE_BUSY, 66))
    _wt(api).connect(2.0).close()
    waits = [c for c in api.calls if c[0] == "wait"]
    assert len(waits) == 2 and all(0 < ms <= 2000 for _, ms in waits)
    assert [c[0] for c in api.calls].count("create") == 3


def test_busy_wait_uses_remaining_time():
    clock = PipeClock()
    api = FakeApi(create=(ERROR_PIPE_BUSY, ERROR_PIPE_BUSY, 66))
    orig = api.wait_named_pipe

    def slow_wait(name, ms):
        clock.now += 0.8
        return orig(name, ms)
    api.wait_named_pipe = slow_wait
    _wt(api, clock).connect(2.0).close()
    waits = [ms for c, ms in (x for x in api.calls if x[0] == "wait")]
    assert waits[0] == 2000 and waits[1] <= 1200


def test_busy_past_deadline_is_connect_error_not_not_found():
    clock = PipeClock()
    api = FakeApi(create=(ERROR_PIPE_BUSY,))

    def wait(name, ms):
        clock.now += ms / 1000
        api.calls.append(("wait", ms))
        return True                                        # instance freed, but taken again (busy)
    api.wait_named_pipe = wait
    with pytest.raises(PipeConnectError) as ei:
        _wt(api, clock).connect(2.0)
    assert not isinstance(ei.value, PipeNotFound)
    assert clock.now <= 2.0 + 1e-9


def test_busy_in_hand_off_is_connect_failed_never_launch(exe):
    api = FakeApi(create=(ERROR_PIPE_BUSY,), wait_ok=False)
    launcher = Launcher()
    res = run(_wt(api), path=exe, launcher=launcher)
    assert res.outcome is Outcome.CONNECT_FAILED and launcher.calls == []


def test_busy_then_free_in_hand_off_sends_once(exe):
    reply = ack("ok")
    api = FakeApi(create=(ERROR_PIPE_BUSY, 66), avail=(len(reply),), message=reply)
    launcher = Launcher()
    res = run(_wt(api), path=exe, launcher=launcher)
    assert res.outcome is Outcome.OK and launcher.calls == []
    writes = [c for c in api.calls if c[0] == "write"]
    assert len(writes) == 1 and set(json.loads(writes[0][1])) == CONTRACT_KEYS
    names = [c[0] for c in api.calls]
    assert names.index("fg") < names.index("write")          # AllowSetForegroundWindow before sending
    assert ("fg", 4242) in api.calls and 66 in api.closed


def test_not_found_in_hand_off_launches_once(exe):
    reply = ack("ok")
    api = FakeApi(create=(ERROR_FILE_NOT_FOUND, ERROR_FILE_NOT_FOUND, 66), avail=(len(reply),), message=reply)
    launcher = Launcher()
    res = run(_wt(api), path=exe, launcher=launcher)
    assert res.outcome is Outcome.OK and launcher.calls == [exe] and res.launched is True


def test_foreground_failure_still_sends():
    reply = ack("busy")
    api = FakeApi(avail=(len(reply),), message=reply, fail={"fg"})
    res = run(_wt(api))
    assert res.outcome is Outcome.BUSY
    assert len([c for c in api.calls if c[0] == "write"]) == 1


def test_untrusted_pipe_server_gets_nothing_real_sid_check():
    api = FakeApi(server_sid="S-1-5-21-9-9-9-9999")
    res = run(_wt(api))
    assert res.outcome is Outcome.UNTRUSTED
    assert not [c for c in api.calls if c[0] in ("write", "fg")]
    assert api.open_handles == set()                         # every handle closed


def test_stalled_exchange_is_ack_timeout():
    api = FakeApi(avail=(0,))
    clock = Clock()
    res = hand_off(TARGET, None, transport=_wt(api), clock=clock, sleep=clock.sleep,
                   request_id_fn=lambda: RID, timeouts=HandoffTimeouts(ack_s=0.2))
    assert res.outcome is Outcome.ACK_TIMEOUT


# --------------------------------------------------------------------------- QA after review fixes
def test_busy_busy_then_not_found_is_connect_error_no_launch(exe):
    api = FakeApi(create=(ERROR_PIPE_BUSY, ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND))
    with pytest.raises(PipeConnectError) as ei:
        _wt(api).connect(2.0)
    assert not isinstance(ei.value, PipeNotFound)
    api2 = FakeApi(create=(ERROR_PIPE_BUSY, ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND))
    launcher = Launcher()
    res = run(_wt(api2), path=exe, launcher=launcher)
    assert res.outcome is Outcome.CONNECT_FAILED and launcher.calls == [] and res.launched is False


def test_not_found_first_still_means_no_listener():
    with pytest.raises(PipeNotFound):
        _wt(FakeApi(create=(ERROR_FILE_NOT_FOUND, ERROR_PIPE_BUSY))).connect(2.0)


def test_relative_connector_path_resolved_against_cwd(monkeypatch, tmp_path):
    (tmp_path / "bin").mkdir()
    real = tmp_path / "bin" / "DatabaseConnector.exe"
    real.write_bytes(b"")
    other = tmp_path / "elsewhere"
    other.mkdir()
    calls = []
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **kw: calls.append((a, kw)))
    monkeypatch.chdir(tmp_path)
    rel = ch.Path("bin") / "DatabaseConnector.exe"
    assert launcher_problem(rel) is None
    ch.launch_connector(rel)
    assert calls[0][0] == ([str(real.resolve())],) and calls[0][1]["cwd"] == str(real.resolve().parent)
    monkeypatch.chdir(other)                                   # same text, other cwd -> not found, no spawn
    assert launcher_problem(rel) is Outcome.PATH_NOT_FOUND
    res = run(Transport(PipeNotFound()), path=rel, launcher=Launcher())
    assert res.outcome is Outcome.PATH_NOT_FOUND


class _Proc:
    def __init__(self):
        self.done = False

    def poll(self):
        return 0 if self.done else None


def test_launched_list_stays_bounded(monkeypatch, exe):
    monkeypatch.setattr(ch, "_launched", [])
    made = []

    def popen(*a, **kw):
        p = _Proc()
        made.append(p)
        return p
    monkeypatch.setattr(ch.subprocess, "Popen", popen)
    for _ in range(50):
        ch.launch_connector(exe)
        made[-1].done = True                                   # each Connector exits before the next press
    assert len(ch._launched) <= 1
    made[-1].done = False
    ch.launch_connector(exe)                                   # finished ones pruned, running kept
    assert all(p.poll() is None for p in ch._launched) and len(ch._launched) == 2


def test_popen_returning_none_not_kept(monkeypatch, exe):
    monkeypatch.setattr(ch, "_launched", [])
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **kw: None)
    ch.launch_connector(exe)
    assert ch._launched == []


# --------------------------------------------------------------------------- Connector closes without an ACK
class _CountingTransport(WindowsPipeTransport):
    def __init__(self, api, clock):
        super().__init__(name_fn=lambda: r"\.\pipe\qa_pipe", api=api, clock=clock, sleep=clock.sleep)
        self.connects = 0

    def connect(self, timeout_s):
        self.connects += 1
        return super().connect(timeout_s)


def _no_ack_run(api, exe):
    clock = PipeClock()
    t = _CountingTransport(api, clock)
    launcher = Launcher()
    hclock = Clock()
    res = hand_off(TARGET, exe, transport=t, launcher=launcher, clock=hclock, sleep=hclock.sleep,
                   request_id_fn=lambda: RID)
    assert t.connects == 1 and launcher.calls == [] and res.launched is False
    assert len([c for c in api.calls if c[0] == "write"]) == 1
    return res, clock


def test_server_closes_before_ack_broken_pipe_on_peek(exe):
    api = FakeApi()

    def broken(h):
        raise pw.WinApiError(pw.ERROR_BROKEN_PIPE, "PeekNamedPipe")
    api.peek_available = broken
    res, _ = _no_ack_run(api, exe)
    assert res.outcome in (Outcome.BAD_REPLY, Outcome.ACK_TIMEOUT)
    assert 66 not in api.open_handles and api.open_handles <= set()


def test_server_closes_before_ack_broken_pipe_on_read(exe):
    api = FakeApi(avail=(5,))

    def broken(h, n):
        raise pw.WinApiError(pw.ERROR_BROKEN_PIPE, "ReadFile")
    api.read_message = broken
    res, _ = _no_ack_run(api, exe)
    assert res.outcome in (Outcome.BAD_REPLY, Outcome.ACK_TIMEOUT)


def test_server_closes_with_zero_bytes(exe):
    api = FakeApi(avail=(1,), message=b"")
    res, _ = _no_ack_run(api, exe)
    assert res.outcome in (Outcome.BAD_REPLY, Outcome.ACK_TIMEOUT)


def test_no_ack_within_5_seconds(exe):
    api = FakeApi(avail=(0,))
    res, clock = _no_ack_run(api, exe)
    assert res.outcome is Outcome.ACK_TIMEOUT
    assert 5.0 <= clock.now < 5.1                               # waited the default ack_s, then gave up


@pytest.mark.parametrize("o", [Outcome.BAD_REPLY, Outcome.ACK_TIMEOUT])
def test_no_ack_messages_do_not_claim_selection(o):
    en, th = (_fmt(message_key(o), 0), _fmt(message_key(o), 1))
    assert "selected" not in en.lower() and "Run Script" not in en
    assert "เลือก Script" not in th and "ไว้แล้ว" not in th
    assert "Nothing is confirmed" in en and "ยังไม่ยืนยันผล" in th
