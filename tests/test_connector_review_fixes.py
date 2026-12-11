"""Round 22 code-review fixes (fakes only: no real pipe, no real process; fictional names)."""

from __future__ import annotations

import json
import os

import pytest

from uat_tracker.services import connector_handoff as ch
from uat_tracker.services.connector_handoff import (Outcome, PipeConnectError, decode_ack, hand_off,
                                                    launcher_problem, message_key)
from uat_tracker.services.connector_pipe_win import ERROR_FILE_NOT_FOUND, ERROR_PIPE_BUSY

from test_connector_handoff import TARGET, FakeClock, LauncherSpy, exe  # noqa: F401 - fixture
from test_connector_pipe_win import FakeApi, transport


# --------------------------------------------------------------------------- 1. busy, then gone
def test_busy_then_not_found_is_connect_error():
    with pytest.raises(PipeConnectError):
        transport(FakeApi(create=(ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND))).connect(2.0)


def test_busy_then_not_found_never_launches(exe):  # noqa: F811
    clock = FakeClock()
    launcher = LauncherSpy()
    res = hand_off(TARGET, exe, transport=transport(FakeApi(create=(ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND))),
                   launcher=launcher, clock=clock, sleep=clock.sleep, request_id_fn=lambda: "rid1")
    assert res.outcome is Outcome.CONNECT_FAILED and not res.launched
    assert launcher.calls == []
    assert message_key(res.outcome) == "conn.connect_failed"          # not conn.no_path / path_not_found


def test_busy_then_not_found_no_path_still_connect_failed():
    res = hand_off(TARGET, None, transport=transport(FakeApi(create=(ERROR_PIPE_BUSY, ERROR_FILE_NOT_FOUND))),
                   launcher=LauncherSpy(), request_id_fn=lambda: "rid1")
    assert res.outcome is Outcome.CONNECT_FAILED


# --------------------------------------------------------------------------- 3. deeply nested ACK
def test_deeply_nested_ack_is_bad_reply():
    data = b"[" * 2000 + b"]" * 2000                                  # within MAX_ACK_BYTES
    assert len(data) <= ch.MAX_ACK_BYTES
    assert decode_ack(data, "rid1") is Outcome.BAD_REPLY


def test_recursion_error_from_parser_is_bad_reply(monkeypatch):
    def deep(_):
        raise RecursionError("too deep")
    monkeypatch.setattr(ch.json, "loads", deep)
    assert decode_ack(json.dumps({"request_id": "rid1", "status": "ok"}).encode(), "rid1") is Outcome.BAD_REPLY


# --------------------------------------------------------------------------- 4. resolved launcher path
class FakeProc:
    def __init__(self, done=False):
        self.done = done

    def poll(self):
        return 0 if self.done else None


def test_dotdot_path_is_resolved_for_check_and_launch(monkeypatch, exe):  # noqa: F811
    odd = exe.parent / ".." / exe.parent.name / exe.name
    assert ".." in str(odd)
    assert launcher_problem(odd) is None
    seen = {}

    def fake_popen(args, **kw):
        seen["args"], seen["cwd"] = args, kw["cwd"]
        return FakeProc()
    monkeypatch.setattr(ch.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(ch, "_launched", [])
    ch.launch_connector(odd)
    assert seen["args"] == [str(exe.resolve())] and ".." not in seen["args"][0]
    assert seen["cwd"] == str(exe.resolve().parent)


def test_resolved_target_must_be_exe(tmp_path):
    bat = tmp_path / "start.bat"
    bat.write_text("x")
    link = tmp_path / "Connector.exe"
    try:
        os.symlink(bat, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not allowed on this PC")
    assert launcher_problem(link) is Outcome.PATH_NOT_FOUND           # the real file is a .bat


def test_missing_path_launch_raises_without_spawning(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **k: calls.append(a))
    with pytest.raises(OSError):
        ch.launch_connector(tmp_path / "gone.exe")
    assert calls == []


def test_launched_process_reference_kept_and_finished_dropped(monkeypatch, exe):  # noqa: F811
    procs = [FakeProc(), FakeProc()]
    monkeypatch.setattr(ch.subprocess, "Popen", lambda *a, **k: procs.pop(0))
    monkeypatch.setattr(ch, "_launched", [])
    ch.launch_connector(exe)
    first = ch._launched[0]
    first.done = True                                                 # that Connector has exited
    ch.launch_connector(exe)
    assert len(ch._launched) == 1 and ch._launched[0] is not first


def test_unavailable_transport_still_connect_error(monkeypatch):
    monkeypatch.setattr(ch.sys, "platform", "linux")
    with pytest.raises(PipeConnectError):
        ch.default_transport().connect(1.0)
