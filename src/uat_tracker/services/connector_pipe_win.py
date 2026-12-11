"""Windows named-pipe client for the Database Connector handoff (ctypes, standard library only).

Contract shared with Database Connector (2026-12-09):
- pipe name  \\\\.\\pipe\\OFSAA_DatabaseConnector_Handoff_v1_<user SID>_<session id> (no install folder in it)
- message-type pipe: open with CreateFileW + SQOS identification, switch to PIPE_READMODE_MESSAGE,
  check the server process runs as the current Windows user (fail closed), write ONE request message,
  read ONE ACK message, close.

All Win32 calls go through an `api` object, so tests pass a fake and never touch a real pipe. The real
api (_Win32Api) is created lazily: importing this module works on any OS.
"""

from __future__ import annotations

import time
from typing import Callable

from .connector_handoff import PipeConnectError, PipeNotFound

PIPE_PREFIX = "\\\\.\\pipe\\"
PIPE_BASE_NAME = "OFSAA_DatabaseConnector_Handoff_v1_"
READ_MODE_MESSAGE: bool = True            # Connector creates a PIPE_TYPE_MESSAGE pipe
READ_POLL_S = 0.05

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
SECURITY_SQOS_PRESENT = 0x00100000
SECURITY_IDENTIFICATION = 0x00010000      # SecurityIdentification << 16
PIPE_READMODE_MESSAGE = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_USER_CLASS = 1                      # TOKEN_INFORMATION_CLASS.TokenUser

ERROR_FILE_NOT_FOUND = 2
ERROR_BROKEN_PIPE = 109
ERROR_PIPE_BUSY = 231
ERROR_MORE_DATA = 234


class WinApiError(OSError):
    """A failed Win32 call; `code` is the GetLastError() value (portable, unlike OSError.winerror)."""

    def __init__(self, code: int, what: str) -> None:
        super().__init__(f"{what} failed (error {code})")
        self.code = code


# --------------------------------------------------------------------------- real Win32 api (lazy)
class _Win32Api:
    """Thin ctypes wrapper. Every method raises WinApiError on failure."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes as w
        self._c = ctypes
        self._w = w
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        adv = ctypes.WinDLL("advapi32", use_last_error=True)
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        lp_dword = ctypes.POINTER(w.DWORD)
        sig = {
            (k32, "CreateFileW"): (w.HANDLE, [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD,
                                               w.HANDLE]),
            (k32, "WaitNamedPipeW"): (w.BOOL, [w.LPCWSTR, w.DWORD]),
            (k32, "SetNamedPipeHandleState"): (w.BOOL, [w.HANDLE, lp_dword, lp_dword, lp_dword]),
            (k32, "GetNamedPipeServerProcessId"): (w.BOOL, [w.HANDLE, ctypes.POINTER(w.ULONG)]),
            (k32, "OpenProcess"): (w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]),
            (k32, "GetCurrentProcess"): (w.HANDLE, []),
            (k32, "GetCurrentProcessId"): (w.DWORD, []),
            (k32, "ProcessIdToSessionId"): (w.BOOL, [w.DWORD, lp_dword]),
            (k32, "CloseHandle"): (w.BOOL, [w.HANDLE]),
            (k32, "PeekNamedPipe"): (w.BOOL, [w.HANDLE, w.LPVOID, w.DWORD, lp_dword, lp_dword, lp_dword]),
            (k32, "ReadFile"): (w.BOOL, [w.HANDLE, w.LPVOID, w.DWORD, lp_dword, w.LPVOID]),
            (k32, "WriteFile"): (w.BOOL, [w.HANDLE, w.LPCVOID, w.DWORD, lp_dword, w.LPVOID]),
            (k32, "LocalFree"): (w.HLOCAL, [w.HLOCAL]),
            (adv, "OpenProcessToken"): (w.BOOL, [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]),
            (adv, "GetTokenInformation"): (w.BOOL, [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, lp_dword]),
            (adv, "ConvertSidToStringSidW"): (w.BOOL, [w.LPVOID, ctypes.POINTER(w.LPWSTR)]),
            (u32, "AllowSetForegroundWindow"): (w.BOOL, [w.DWORD]),
        }
        for (dll, name), (res, args) in sig.items():
            fn = getattr(dll, name)
            fn.restype, fn.argtypes = res, args
        self._k32, self._adv, self._u32 = k32, adv, u32
        self._invalid = ctypes.c_void_p(-1).value

    def _fail(self, what: str) -> WinApiError:
        return WinApiError(self._c.get_last_error(), what)

    def _handle_ok(self, h) -> bool:
        return h is not None and h != 0 and h != self._invalid

    def create_file(self, name: str) -> int:
        h = self._k32.CreateFileW(name, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING,
                                  SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION, None)
        if not self._handle_ok(h):
            raise self._fail("CreateFileW")
        return h

    def wait_named_pipe(self, name: str, timeout_ms: int) -> bool:
        return bool(self._k32.WaitNamedPipeW(name, max(1, int(timeout_ms))))

    def set_message_mode(self, handle: int) -> None:
        mode = self._w.DWORD(PIPE_READMODE_MESSAGE)
        if not self._k32.SetNamedPipeHandleState(handle, self._c.byref(mode), None, None):
            raise self._fail("SetNamedPipeHandleState")

    def server_process_id(self, handle: int) -> int:
        pid = self._w.ULONG(0)
        if not self._k32.GetNamedPipeServerProcessId(handle, self._c.byref(pid)):
            raise self._fail("GetNamedPipeServerProcessId")
        return int(pid.value)

    def open_process(self, pid: int) -> int:
        h = self._k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not self._handle_ok(h):
            raise self._fail("OpenProcess")
        return h

    def process_token(self, process: int | None) -> int:
        """Token of `process` (None = this process). Caller closes it."""
        proc = self._k32.GetCurrentProcess() if process is None else process
        token = self._w.HANDLE()
        if not self._adv.OpenProcessToken(proc, TOKEN_QUERY, self._c.byref(token)):
            raise self._fail("OpenProcessToken")
        return token.value

    def token_user_sid(self, token: int) -> str:
        """The token's user SID as a string ("S-1-5-21-...")."""
        c = self._c
        size = self._w.DWORD(0)
        self._adv.GetTokenInformation(token, TOKEN_USER_CLASS, None, 0, c.byref(size))
        if not size.value:
            raise self._fail("GetTokenInformation")
        buf = c.create_string_buffer(size.value)
        if not self._adv.GetTokenInformation(token, TOKEN_USER_CLASS, buf, size, c.byref(size)):
            raise self._fail("GetTokenInformation")
        sid_ptr = c.cast(buf, c.POINTER(c.c_void_p))[0]      # TOKEN_USER.User.Sid
        out = self._w.LPWSTR()
        if not self._adv.ConvertSidToStringSidW(sid_ptr, c.byref(out)):
            raise self._fail("ConvertSidToStringSidW")
        try:
            return str(out.value)
        finally:
            self._k32.LocalFree(c.cast(out, self._w.HLOCAL))

    def current_session_id(self) -> int:
        sid = self._w.DWORD(0)
        if not self._k32.ProcessIdToSessionId(self._k32.GetCurrentProcessId(), self._c.byref(sid)):
            raise self._fail("ProcessIdToSessionId")
        return int(sid.value)

    def close_handle(self, handle: int) -> None:
        self._k32.CloseHandle(handle)

    def allow_set_foreground(self, pid: int) -> bool:
        return bool(self._u32.AllowSetForegroundWindow(pid))

    def peek_available(self, handle: int) -> int:
        avail = self._w.DWORD(0)
        if not self._k32.PeekNamedPipe(handle, None, 0, None, self._c.byref(avail), None):
            raise self._fail("PeekNamedPipe")
        return int(avail.value)

    def read_message(self, handle: int, max_bytes: int) -> bytes:
        buf = self._c.create_string_buffer(max_bytes)
        n = self._w.DWORD(0)
        if not self._k32.ReadFile(handle, buf, max_bytes, self._c.byref(n), None):
            raise self._fail("ReadFile")                    # ERROR_MORE_DATA: message bigger than max_bytes
        return buf.raw[:n.value]

    def write(self, handle: int, data: bytes) -> int:
        n = self._w.DWORD(0)
        if not self._k32.WriteFile(handle, data, len(data), self._c.byref(n), None):
            raise self._fail("WriteFile")
        return int(n.value)


_API: _Win32Api | None = None


def _win_api() -> _Win32Api:
    global _API
    if _API is None:
        _API = _Win32Api()
    return _API


# --------------------------------------------------------------------------- identity / name
def _close_quietly(api, handle) -> None:
    if handle is None:
        return
    try:
        api.close_handle(handle)
    except Exception:                                    # noqa: BLE001 - closing never raises
        pass


def current_user_sid(api=None) -> str:
    api = api or _win_api()
    token = api.process_token(None)
    try:
        return api.token_user_sid(token)
    finally:
        _close_quietly(api, token)


def current_session_id(api=None) -> int:
    return (api or _win_api()).current_session_id()


def default_pipe_name(api=None) -> str:
    """\\\\.\\pipe\\OFSAA_DatabaseConnector_Handoff_v1_<user SID>_<session id> (shared contract)."""
    api = api or _win_api()
    return f"{PIPE_PREFIX}{PIPE_BASE_NAME}{current_user_sid(api)}_{current_session_id(api)}"


def server_is_current_user(handle: int, api=None) -> bool:
    """True only if the pipe server process runs as this Windows user. Any failure -> False."""
    proc = token = None
    try:
        api = api or _win_api()
        pid = api.server_process_id(handle)
        proc = api.open_process(pid)
        token = api.process_token(proc)
        server_sid = api.token_user_sid(token)
        return bool(server_sid) and server_sid == current_user_sid(api)
    except Exception:                                    # noqa: BLE001 - fail closed
        return False
    finally:
        if api is not None:
            _close_quietly(api, token)
            _close_quietly(api, proc)


# --------------------------------------------------------------------------- transport / connection
class WindowsPipeConnection:
    """One open pipe: owner check, one request, one ACK, close."""

    def __init__(self, handle: int, api, sid_check: Callable[[int], bool],
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._h: int | None = handle
        self._api, self._sid_check = api, sid_check
        self._clock, self._sleep = clock, sleep

    def _handle(self) -> int:
        if self._h is None:
            raise OSError("pipe is closed")
        return self._h

    def server_is_current_user(self) -> bool:
        try:
            return bool(self._sid_check(self._handle()))
        except Exception:                                # noqa: BLE001 - fail closed
            return False

    def allow_foreground(self) -> None:
        try:
            self._api.allow_set_foreground(self._api.server_process_id(self._handle()))
        except Exception:                                # noqa: BLE001 - best effort only
            pass

    def write(self, data: bytes) -> None:
        if self._api.write(self._handle(), data) != len(data):
            raise OSError("short write to the pipe")

    def read(self, max_bytes: int, timeout_s: float) -> bytes | None:
        """One message. None = nothing arrived in time; OSError = pipe broken or message too large."""
        h = self._handle()
        deadline = self._clock() + timeout_s
        while True:
            avail = self._api.peek_available(h)
            if avail > 0:
                break
            if self._clock() >= deadline:
                return None
            self._sleep(READ_POLL_S)
        if avail > max_bytes:
            raise OSError("reply too large")
        return self._api.read_message(h, max_bytes)

    def close(self) -> None:
        h, self._h = self._h, None
        _close_quietly(self._api, h)


class WindowsPipeTransport:
    """Opens the Connector pipe. PipeNotFound = no listener; PipeConnectError = listener but unusable."""

    def __init__(self, name_fn: Callable[[], str] | None = None,
                 sid_check: Callable[[int], bool] | None = None, api=None,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._name_fn, self._sid_check, self._api = name_fn, sid_check, api
        self._clock, self._sleep = clock, sleep

    def _get_api(self):
        if self._api is None:
            self._api = _win_api()
        return self._api

    def _open(self, api, name: str, timeout_s: float) -> int:
        deadline = self._clock() + timeout_s
        busy_seen = False                         # a listener answered "busy": Connector IS running
        while True:
            try:
                return api.create_file(name)
            except WinApiError as exc:
                if exc.code == ERROR_FILE_NOT_FOUND:
                    if busy_seen:                 # it was there a moment ago -> never launch a second one
                        raise PipeConnectError("pipe went away while busy") from None
                    raise PipeNotFound() from None
                busy_seen = busy_seen or exc.code == ERROR_PIPE_BUSY
                if exc.code != ERROR_PIPE_BUSY:
                    raise PipeConnectError(f"open failed (error {exc.code})") from None
            remaining_ms = int((deadline - self._clock()) * 1000)
            if remaining_ms <= 0 or not api.wait_named_pipe(name, remaining_ms):
                raise PipeConnectError("all pipe instances are busy")

    def connect(self, timeout_s: float) -> WindowsPipeConnection:
        try:
            api = self._get_api()
            name = self._name_fn() if self._name_fn else default_pipe_name(api)
        except Exception:                                # noqa: BLE001 - no api / no identity
            raise PipeConnectError("pipe client unavailable") from None
        handle = self._open(api, name, timeout_s)
        if READ_MODE_MESSAGE:
            try:
                api.set_message_mode(handle)
            except Exception:                            # noqa: BLE001
                _close_quietly(api, handle)
                raise PipeConnectError("could not set message mode") from None
        check = self._sid_check or (lambda h: server_is_current_user(h, api))
        return WindowsPipeConnection(handle, api, check, self._clock, self._sleep)
