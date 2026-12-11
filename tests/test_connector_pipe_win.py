"""Round 22 T83: Windows named-pipe transport with a fake Win32 api (no real pipe; runs on any OS)."""

from __future__ import annotations

from pathlib import Path

import pytest

from uat_tracker.services import connector_pipe_win as pw
from uat_tracker.services.connector_handoff import PipeConnectError, PipeNotFound
from uat_tracker.services.connector_pipe_win import (ERROR_BROKEN_PIPE, ERROR_FILE_NOT_FOUND, ERROR_PIPE_BUSY,
                                                     WinApiError, WindowsPipeTransport, server_is_current_user)

ME = "S-1-5-21-1000-1000-1000-1001"
OTHER = "S-1-5-21-2000-2000-2000-2002"
PIPE = r"\\.\pipe\test_pipe"


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.now += s


class FakeApi:
    """Records calls; handles are ints. `create` = list of results (int handle or error code)."""

    def __init__(self, create=(10,), server_sid=ME, me=ME, wait_ok=True, fail=None, avail=(5,),
                 message=b"hello", session=3):
        self.create = list(create)
        self.server_sid, self.me, self.wait_ok, self.fail = server_sid, me, wait_ok, fail or set()
        self.avail, self.message, self.session = list(avail), message, session
        self.calls: list[tuple] = []
        self.open_handles: set = set()
        self.closed: list = []
        self._next = 100

    def _check(self, name):
        if name in self.fail:
            raise WinApiError(5, name)

    def _new(self):
        self._next += 1
        self.open_handles.add(self._next)
        return self._next

    def create_file(self, name):
        self.calls.append(("create", name))
        r = self.create.pop(0) if len(self.create) > 1 else self.create[0]
        if r < 10:
            raise WinApiError(r if r else ERROR_FILE_NOT_FOUND, "CreateFileW")
        if r == ERROR_PIPE_BUSY:
            raise WinApiError(r, "CreateFileW")
        self.open_handles.add(r)
        return r

    def wait_named_pipe(self, name, ms):
        self.calls.append(("wait", ms))
        return self.wait_ok

    def set_message_mode(self, h):
        self.calls.append(("mode", h))
        self._check("mode")

    def server_process_id(self, h):
        self._check("pid")
        return 4242

    def open_process(self, pid):
        self._check("open_process")
        return self._new()

    def process_token(self, proc):
        self._check("token")
        h = self._new()
        self.calls.append(("token", proc, h))
        return h

    def token_user_sid(self, token):
        self._check("sid")
        mine = any(c[0] == "token" and c[1] is None and c[2] == token for c in self.calls)
        return self.me if mine else self.server_sid

    def current_session_id(self):
        return self.session

    def close_handle(self, h):
        self.closed.append(h)
        self.open_handles.discard(h)

    def allow_set_foreground(self, pid):
        self.calls.append(("fg", pid))
        self._check("fg")
        return True

    def peek_available(self, h):
        self._check("peek")
        return self.avail.pop(0) if len(self.avail) > 1 else self.avail[0]

    def read_message(self, h, n):
        self.calls.append(("read", n))
        return self.message[:n]

    def write(self, h, data):
        self._check("write")
        self.calls.append(("write", data))
        return len(data)


def transport(api, clock=None, **kw):
    clock = clock or FakeClock()
    return WindowsPipeTransport(name_fn=lambda: PIPE, api=api, clock=clock, sleep=clock.sleep, **kw)


def test_default_pipe_name_contract():
    api = FakeApi(session=7)
    assert pw.default_pipe_name(api) == rf"\\.\pipe\OFSAA_DatabaseConnector_Handoff_v1_{ME}_7"
    assert api.open_handles == set()                                  # own token closed


def test_name_fn_used_and_message_mode_set():
    api = FakeApi(create=(55,))
    conn = transport(api).connect(2.0)
    assert ("create", PIPE) in api.calls and ("mode", 55) in api.calls
    conn.close()
    assert 55 in api.closed


def test_default_name_fn_uses_injected_api():
    api = FakeApi(create=(55,))
    WindowsPipeTransport(api=api).connect(1.0).close()
    assert ("create", rf"\\.\pipe\OFSAA_DatabaseConnector_Handoff_v1_{ME}_3") in api.calls


def test_not_found_maps_to_pipe_not_found():
    with pytest.raises(PipeNotFound):
        transport(FakeApi(create=(ERROR_FILE_NOT_FOUND,))).connect(2.0)


def test_busy_waits_then_connects():
    api = FakeApi(create=(ERROR_PIPE_BUSY, 66))
    transport(api).connect(2.0).close()
    assert [c for c in api.calls if c[0] == "wait"] == [("wait", 2000)]


def test_busy_until_timeout_is_connect_error():
    with pytest.raises(PipeConnectError):
        transport(FakeApi(create=(ERROR_PIPE_BUSY,), wait_ok=False)).connect(2.0)


def test_other_error_is_connect_error():
    with pytest.raises(PipeConnectError):
        transport(FakeApi(create=(5,))).connect(2.0)


def test_message_mode_failure_closes_handle():
    api = FakeApi(create=(77,), fail={"mode"})
    with pytest.raises(PipeConnectError):
        transport(api).connect(2.0)
    assert 77 in api.closed


def test_name_failure_is_connect_error():
    def bad():
        raise WinApiError(5, "token")
    t = WindowsPipeTransport(name_fn=bad, api=FakeApi())
    with pytest.raises(PipeConnectError):
        t.connect(1.0)


def test_sid_same_user_true_and_handles_closed():
    api = FakeApi()
    assert server_is_current_user(10, api) is True
    assert api.open_handles == set()


@pytest.mark.parametrize("api", [
    FakeApi(server_sid=OTHER), FakeApi(server_sid=""), FakeApi(fail={"pid"}), FakeApi(fail={"open_process"}),
    FakeApi(fail={"token"}), FakeApi(fail={"sid"}),
])
def test_sid_check_fails_closed(api):
    assert server_is_current_user(10, api) is False
    assert api.open_handles == set()


def test_connection_uses_injected_sid_check_and_fails_closed():
    api = FakeApi()
    assert transport(api, sid_check=lambda h: False).connect(1.0).server_is_current_user() is False

    def boom(h):
        raise RuntimeError("x")
    assert transport(api, sid_check=boom).connect(1.0).server_is_current_user() is False
    assert transport(FakeApi(server_sid=OTHER)).connect(1.0).server_is_current_user() is False
    assert transport(FakeApi()).connect(1.0).server_is_current_user() is True


def test_write_read_and_foreground():
    api = FakeApi(avail=(0, 0, 5), message=b"hello")
    conn = transport(api).connect(1.0)
    conn.allow_foreground()
    conn.write(b"req")
    assert conn.read(4097, 5.0) == b"hello"
    assert ("fg", 4242) in api.calls and ("write", b"req") in api.calls


def test_foreground_failure_ignored():
    transport(FakeApi(fail={"fg"})).connect(1.0).allow_foreground()


def test_read_timeout_returns_none():
    clock = FakeClock()
    conn = transport(FakeApi(avail=(0,)), clock=clock).connect(1.0)
    assert conn.read(4097, 0.5) is None
    assert 0.5 <= clock.now < 0.6


def test_read_broken_pipe_raises_oserror():
    api = FakeApi()
    conn = transport(api).connect(1.0)

    def broken(h):
        raise WinApiError(ERROR_BROKEN_PIPE, "PeekNamedPipe")
    api.peek_available = broken
    with pytest.raises(OSError):
        conn.read(4097, 1.0)


def test_reply_bigger_than_max_raises():
    conn = transport(FakeApi(avail=(5000,))).connect(1.0)
    with pytest.raises(OSError):
        conn.read(4097, 1.0)


def test_short_write_raises_and_close_is_idempotent():
    api = FakeApi()
    api.write = lambda h, data: len(data) - 1
    conn = transport(api).connect(1.0)
    with pytest.raises(OSError):
        conn.write(b"abc")
    conn.close()
    conn.close()
    with pytest.raises(OSError):
        conn.write(b"abc")


def test_module_has_no_process_spawning():
    src = Path(pw.__file__).read_text(encoding="utf-8")
    assert "subprocess" not in src and "shell" not in src.lower() and "os.system" not in src
