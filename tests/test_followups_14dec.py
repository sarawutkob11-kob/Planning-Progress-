"""QA for follow-ups 14-Dec: T102 (spec "Sync bug fixes" B5, AC-27..AC-35) and T104 (scheduler tests).

Fictional data only; everything in tmp_path. No real Excel / COM / Outlook. Sync threads are fake QThreads that
block until the test releases them (like a sync stuck in a busy-Excel wait), so "stop() timed out" is real.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import threading
import time
import types
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QThread  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from conftest import PMO_ACTOR, WINDOW, add_test_user, build_workbook  # noqa: E402
from uat_tracker import logs  # noqa: E402
from uat_tracker.config import AlertsConfig, Config, SyncConfig  # noqa: E402
from uat_tracker.excel import writer as W  # noqa: E402
from uat_tracker.excel.writer import OpenpyxlWorkbook, WorkbookBusy, com_call, com_stop_event  # noqa: E402
from uat_tracker.mail.sender import FakeSender  # noqa: E402
from uat_tracker.services import projects  # noqa: E402
from uat_tracker.services.edits import edit_item  # noqa: E402
from uat_tracker.services.importer import run_import  # noqa: E402
from uat_tracker.services.sync import SyncService  # noqa: E402
from uat_tracker.storage.sqlite_repo import SqliteRepository  # noqa: E402
from uat_tracker.ui import app as app_mod  # noqa: E402
from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui import main_window as mw  # noqa: E402
from uat_tracker.ui import sync_shutdown as ss  # noqa: E402

BUSY = -2147418111                       # RPC_E_CALL_REJECTED as pywin32 reports it (signed)
TP = "Test Progress"
PERSON = projects.Person("pmo@example.com", "Tester", "One")


class FakeComError(Exception):
    def __init__(self, hresult, text="Call was rejected by callee."):
        super().__init__(hresult, text, None, None)


# =========================================================================== helpers / fixtures

@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def pump(cond=lambda: False, timeout: float = 3.0) -> bool:
    """Runs the Qt event loop (queued signals, timers, deleteLater) until cond() or timeout."""
    end = time.monotonic() + timeout
    while True:
        QCoreApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        if cond():
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.01)


class BlockingThread(QThread):
    """Stands in for SyncThread: run() blocks until release (a sync stuck in Excel); stop(wait_ms) = set the
    stop event + QThread.wait (capped at 30 ms so tests stay fast)."""

    def __init__(self, cfg=None, block: bool = True):
        super().__init__()
        self.cfg = cfg
        self.stop_event = threading.Event()
        self.release = threading.Event()
        self.block = block
        self.stops: list[int | None] = []
        self.deleted = []
        if not block:
            self.release.set()

    def run(self):
        self.release.wait(20)

    def stop(self, wait_ms: int = mw.STOP_WAIT_MS) -> bool:
        self.stops.append(wait_ms)
        self.stop_event.set()
        return self.wait(min(wait_ms, 30))

    def deleteLater(self):  # noqa: N802 - records the real Qt call
        self.deleted.append(1)
        QThread.deleteLater(self)


@pytest.fixture
def threads(qapp, monkeypatch):
    """Factory for blocking fake sync threads, patched in as SyncThread of app.py and main_window.py.
    Teardown releases every thread and waits, so no QThread is destroyed while running."""
    env = types.SimpleNamespace(made=[], block=True)

    def make(cfg=None):
        th = BlockingThread(cfg, block=env.block)
        env.made.append(th)
        return th
    env.make = make
    monkeypatch.setattr(app_mod, "SyncThread", make)
    monkeypatch.setattr(mw, "SyncThread", make)
    quits = []
    monkeypatch.setattr(QApplication, "quit", lambda *a: quits.append(1))
    env.quits = quits
    yield env
    import shiboken6
    env.block = False                                    # a start deferred to teardown must not block
    for _round in range(5):                              # a release can trigger a deferred start: repeat
        for th in list(env.made):
            if shiboken6.isValid(th):
                th.release.set()
                th.wait(5000)
        n = len(env.made)
        pump(timeout=0.1)
        if len(env.made) == n:
            break
    for th in env.made:
        if shiboken6.isValid(th):
            th.wait(5000)


def started(env) -> list:
    import shiboken6
    return [th for th in env.made if shiboken6.isValid(th) and (th.isRunning() or th.isFinished())]


class FakeWin:
    def __init__(self):
        self.sync_thread = None
        self.statuses = 0

    def _status(self):
        self.statuses += 1


@pytest.fixture
def ctl(threads, monkeypatch):
    """AppController with a fake project (file present, not paused) and a fake window."""
    appdb = types.SimpleNamespace(get_project=lambda pid: {"id": pid})
    monkeypatch.setattr(app_mod.projects, "file_missing", lambda p: False)
    c = app_mod.AppController(None, appdb, Path("config.toml"), start_sync=True)
    closed = []
    c.ctx = types.SimpleNamespace(cfg=types.SimpleNamespace(project_id="p1", excel_path=None),
                                  repo=types.SimpleNamespace(get_setting=lambda k: None,
                                                             close=lambda: closed.append(1)))
    c.win = FakeWin()
    c._closed = closed
    return c


def _running(c, env):
    th = env.make()
    th.start()
    assert pump(th.isRunning)
    c.sync_thread = th
    if c.win is not None:
        c.win.sync_thread = th
    return th


def _kept(keeper, th) -> bool:
    return any(x is th for x in keeper.threads())


# =========================================================================== AC-27 / AC-28 / AC-35 AppController

def test_ac27_close_current_keeps_a_thread_that_did_not_stop(ctl, threads):
    th = _running(ctl, threads)
    ctl.win = None
    ctl._close_current()
    assert th.stop_event.is_set()
    assert th.stops == [mw.STOP_WAIT_MS]                 # the normal stop wait (then kept)
    assert ctl.sync_thread is None
    assert _kept(ctl.retired, th) and th.isRunning()
    assert ctl._closed == [1] and ctl.ctx is None
    # AC-28: when it ends it is let go and deleteLater'd
    th.release.set()
    assert pump(lambda: not ctl.retired.threads())
    assert th.deleted == [1]
    assert ctl.retired.running() == []


def test_ac27_restart_sync_keeps_old_thread_and_does_not_wait(ctl, threads):
    old = _running(ctl, threads)
    t0 = time.monotonic()
    ctl.restart_sync()
    assert time.monotonic() - t0 < 1.0
    assert old.stops == [mw.RESTART_WAIT_MS] == [0]      # no blocking wait on the UI thread
    assert _kept(ctl.retired, old) and old.isRunning()
    assert ctl.sync_thread is None and ctl.win.sync_thread is None
    assert len(threads.made) == 1, "a new sync must not start while the old one still runs"
    old.release.set()
    assert pump(lambda: len(threads.made) == 2 and threads.made[1].isRunning())
    new = threads.made[1]
    assert ctl.sync_thread is new and ctl.win.sync_thread is new and ctl.win.statuses >= 1
    assert old.deleted == [1] and ctl.retired.threads() == []
    pump(timeout=0.2)
    assert len(threads.made) == 2                         # started exactly once


def test_restart_sync_old_thread_stops_in_time_starts_at_once(ctl, threads):
    threads.block = False
    old = threads.make()
    old.start()
    assert pump(old.isFinished)
    ctl.sync_thread = old
    threads.block = True
    ctl.restart_sync()
    assert len(threads.made) == 2 and ctl.sync_thread is threads.made[1]
    assert ctl.retired.threads() == [] and not ctl._start_pending


def test_restart_sync_several_saves_in_a_row_start_once_after_old_finished(ctl, threads):
    old = _running(ctl, threads)
    ctl.restart_sync()
    ctl.restart_sync()
    ctl.restart_sync()
    assert old.isRunning()
    assert len(threads.made) == 1, (
        f"{len(threads.made) - 1} new sync thread(s) started while the old one still runs "
        "(two syncs on the project at the same time)")
    old.release.set()
    assert pump(lambda: len(threads.made) == 2)
    pump(timeout=0.2)
    assert len(threads.made) == 2 and ctl.sync_thread is threads.made[1]


def test_restart_then_switch_project_starts_nothing_later(ctl, threads):
    old = _running(ctl, threads)
    ctl.restart_sync()
    assert ctl._start_pending
    ctl.win = None
    ctl._close_current()                                 # project switched / closed while waiting
    old.release.set()
    assert pump(lambda: not ctl.retired.threads())
    pump(timeout=0.2)
    assert len(threads.made) == 1 and ctl.sync_thread is None


def test_restart_then_quit_starts_nothing_and_quits_when_done(ctl, threads):
    old = _running(ctl, threads)
    ctl.restart_sync()
    ctl.quit()
    assert isinstance(ctl._quit_dlg, ss.QuitWaitDialog) and threads.quits == []
    old.release.set()
    assert pump(lambda: threads.quits == [1])
    pump(timeout=0.3)
    assert len(threads.made) == 1 and ctl.sync_thread is None and threads.quits == [1]


# --------------------------------------------------------------------------- open_project (real projects)

@pytest.fixture
def two_projects(qapp, tmp_path, monkeypatch, threads):
    monkeypatch.setattr(projects, "now_iso", lambda: "2026-12-14T10:00:00+07:00")
    monkeypatch.setattr(mw, "OutlookSender", lambda *a, **k: FakeSender())
    root = tmp_path / "root"
    base = Config(excel_path=None, data_dir=root, window_start=WINDOW.start, window_end=WINDOW.end,
                  profile_file=root / "profile.json", sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    appdb = projects.open_app_db(base)
    ps = []
    for name in ("Plan Alpha", "Plan Beta"):
        (tmp_path / name).mkdir()
        path = build_workbook(tmp_path / name / f"{name}.xlsx")
        ps.append(projects.import_project(base, appdb, PERSON, path=path))
    from uat_tracker.services.profile import write_profile
    write_profile(base.profile_path, PERSON.email, first_name="Tester", last_name="One")
    c = app_mod.AppController(base, appdb, tmp_path / "config.toml", start_sync=True)
    c.person = PERSON
    yield types.SimpleNamespace(ctl=c, a=ps[0], b=ps[1], appdb=appdb)
    for th in threads.made:
        th.release.set()
    pump(lambda: not c.retired.threads(), timeout=2)
    if c.win is not None:
        c.win.on_closed = None
    c._close_current()
    appdb.close()


def test_ac27_open_project_switch_keeps_old_thread_and_window_close_waits(two_projects, threads):
    c = two_projects.ctl
    c.open_project(two_projects.a["id"])
    first = c.sync_thread
    assert first is threads.made[0] and pump(first.isRunning)
    c.open_project(two_projects.b["id"])                 # switch while A's sync is stuck
    assert first.stop_event.is_set() and first.isRunning()
    assert _kept(c.retired, first)
    second = c.sync_thread
    assert second is threads.made[1] and second is not first and c.win.sync_thread is second
    # closing the main window (project mode -> AppController.quit): please-wait, no quit yet
    c.win.close()
    assert isinstance(c._quit_dlg, ss.QuitWaitDialog) and c._quit_dlg.isVisible()
    assert threads.quits == []
    assert _kept(c.retired, second) and c.sync_thread is None
    first.release.set()
    pump(timeout=0.4)
    assert threads.quits == [], "quit before every sync thread finished"
    second.release.set()
    assert pump(lambda: threads.quits == [1])
    assert not c._quit_dlg.isVisible()
    assert c.retired.threads() == []


# =========================================================================== AC-29..AC-32 quit

def test_ac29_quit_when_idle_quits_at_once_no_dialog(ctl, threads):
    threads.block = False
    th = threads.make()
    th.start()
    assert pump(th.isFinished)
    ctl.sync_thread = th
    ctl.quit()
    assert threads.quits == [1] and ctl._quit_dlg is None
    assert ctl.retired.threads() == []


def test_ac29_quit_without_any_thread(ctl, threads):
    ctl.quit()
    assert threads.quits == [1] and ctl._quit_dlg is None


def test_ac30_quit_while_running_shows_please_wait_and_ui_not_blocked(ctl, threads):
    th = _running(ctl, threads)
    t0 = time.monotonic()
    ctl.quit()
    assert time.monotonic() - t0 < 1.0                   # no blocking wait()
    assert th.stops == [0]
    dlg = ctl._quit_dlg
    assert isinstance(dlg, ss.QuitWaitDialog) and dlg.isVisible()
    assert dlg.msg.text() == i18n.t("quit.wait")
    assert threads.quits == []
    assert _kept(ctl.retired, th) and ctl.sync_thread is None
    pump(timeout=0.5)                                    # event loop keeps running (UI responsive)
    assert threads.quits == [] and dlg.isVisible()
    ctl.quit()                                           # second quit request: ignored
    assert ctl._quit_dlg is dlg and threads.quits == []
    th.release.set()
    assert pump(lambda: threads.quits == [1])
    assert not dlg.isVisible()
    pump(timeout=0.3)
    assert threads.quits == [1]                          # quit once


def test_ac30_waits_for_thread_already_in_retiring_list(ctl, threads):
    th = _running(ctl, threads)
    ctl.win = None
    ctl._close_current()                                 # th kept, no current thread
    ctl.quit()
    assert isinstance(ctl._quit_dlg, ss.QuitWaitDialog) and threads.quits == []
    th.release.set()
    assert pump(lambda: threads.quits == [1])


@pytest.fixture
def fast_force(monkeypatch):
    monkeypatch.setattr(ss, "QUIT_FORCE_AFTER_S", 0.3)
    monkeypatch.setattr(ss, "QUIT_POLL_MS", 20)
    exits = []
    monkeypatch.setattr(ss, "_exit_now", lambda: exits.append(1))
    return exits


def test_ac31_force_button_only_after_n_seconds(ctl, threads, fast_force):
    assert ss.QUIT_FORCE_AFTER_S == 0.3
    th = _running(ctl, threads)
    ctl.quit()
    dlg = ctl._quit_dlg
    pump(timeout=0.1)
    assert not dlg.force_btn.isVisible() and not dlg.warn.isVisible()
    assert pump(dlg.force_btn.isVisible, timeout=2)
    assert dlg.warn.isVisible()
    assert dlg.force_btn.text() == i18n.t("quit.force")
    assert "EXCEL.EXE" in dlg.warn.text()
    assert threads.quits == [] and fast_force == []
    th.release.set()
    assert pump(lambda: threads.quits == [1])
    assert fast_force == []


def test_ac31_default_constant_is_15_seconds():
    assert ss.QUIT_FORCE_AFTER_S == 15


@pytest.mark.parametrize("key", ["quit.wait", "quit.force", "quit.force_warn"])
def test_ac31_texts_in_english_and_thai(key):
    en, th = i18n.TEXT[key]
    assert en.strip() and th.strip() and en != th
    import re
    assert re.search(r"[฀-๿]", th)
    if key == "quit.force_warn":
        assert "EXCEL.EXE" in en and "EXCEL.EXE" in th


def test_ac31_thai_dialog(ctl, threads, fast_force):
    i18n.set_lang("th")
    try:
        th = _running(ctl, threads)
        ctl.quit()
        dlg = ctl._quit_dlg
        assert dlg.msg.text() == i18n.TEXT["quit.wait"][1]
        assert pump(dlg.force_btn.isVisible, timeout=2)
        assert dlg.warn.text() == i18n.TEXT["quit.force_warn"][1]
        assert dlg.force_btn.text() == i18n.TEXT["quit.force"][1]
        th.release.set()
        assert pump(lambda: threads.quits == [1])
    finally:
        i18n.set_lang("en")


def test_ac32_force_close_exits_without_waiting_and_logs_warning(ctl, threads, fast_force, tmp_path):
    path = logs.setup(tmp_path, "app")
    try:
        th = _running(ctl, threads)
        ctl.quit()
        dlg = ctl._quit_dlg
        assert pump(dlg.force_btn.isVisible, timeout=2)
        dlg.force_btn.click()
        assert fast_force == [1]
        assert th.isRunning(), "force close must not wait for the thread"
        assert threads.quits == []
        logs._handler.flush()
        text = path.read_text(encoding="utf-8")
        assert "WARNING" in text and "Force close" in text and "sync" in text.lower()
        # after force no normal quit follows when the thread ends later
        th.release.set()
        pump(lambda: not ctl.retired.threads(), timeout=2)
        pump(timeout=0.2)
        assert threads.quits == []
    finally:
        lg = logging.getLogger(logs.LOGGER)
        for h in list(lg.handlers):
            lg.removeHandler(h)
            h.close()
        logs._handler = None


def test_ac30_esc_and_window_x_do_not_close_the_wait_window(ctl, threads, fast_force):
    th = _running(ctl, threads)
    ctl.quit()
    dlg = ctl._quit_dlg
    QTest.keyClick(dlg, Qt.Key_Escape)
    pump(timeout=0.05)
    assert dlg.isVisible()
    dlg.reject()
    assert dlg.isVisible()
    assert dlg.close() is False                          # X: closeEvent ignored
    pump(timeout=0.05)
    assert dlg.isVisible() and threads.quits == [] and fast_force == []
    th.release.set()
    assert pump(lambda: threads.quits == [1])


# =========================================================================== AC-28 RetiredSyncThreads directly

def test_ac28_keeper_ignores_finished_and_duplicate_threads(qapp, threads):
    keeper = ss.RetiredSyncThreads()
    released = []
    keeper.released.connect(lambda: released.append(1))
    threads.block = False
    done = threads.make()
    done.start()
    assert pump(done.isFinished)
    keeper.keep(done)
    assert keeper.threads() == [] and done.deleted == []
    threads.block = True
    th = threads.make()
    th.start()
    assert pump(th.isRunning)
    keeper.keep(th)
    keeper.keep(th)
    assert keeper.threads() == [th] and keeper.running() == [th]
    assert ss.retire(th, keeper, 0) is False and keeper.threads() == [th]
    th.release.set()
    assert pump(lambda: keeper.threads() == [])
    assert released == [1] and th.deleted == [1]


def test_ac27_retire_returns_true_when_thread_stops_in_time(qapp, threads):
    keeper = ss.RetiredSyncThreads()
    threads.block = False
    th = threads.make()
    th.start()
    assert pump(th.isFinished)
    assert ss.retire(th, keeper) is True
    assert th.stops == [mw.STOP_WAIT_MS] and keeper.threads() == []


# =========================================================================== AC-27/35 MainWindow (single-file)

@pytest.fixture
def single(qapp, tmp_path, threads, monkeypatch):
    monkeypatch.setattr(mw, "OutlookSender", lambda *a, **k: FakeSender())
    from uat_tracker.ui.context import Ctx
    (tmp_path / "one").mkdir()
    p1 = build_workbook(tmp_path / "one" / "Plan One.xlsx")
    cfg = Config(excel_path=p1, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                 profile_file=tmp_path / "profile" / "profile.json",
                 alerts=AlertsConfig(pmo_email="pmo@example.test"),
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_ACTOR.email, "PMO", first="Pim", last="Pmo")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = mw.MainWindow(ctx, start_sync=True)
    first = w.sync_thread
    assert first is threads.made[0] and w._owns_sync and pump(first.isRunning)
    yield types.SimpleNamespace(w=w, first=first, ctx=ctx, repo=repo)
    for th in threads.made:
        th.release.set()
    pump(lambda: not w.retired.threads(), timeout=2)
    w.on_closed = None
    w._closing = True
    w.close()
    repo.close()


def test_ac35_main_window_restart_keeps_old_and_defers_start(single, threads):
    w, first = single.w, single.first
    t0 = time.monotonic()
    w.restart_sync()
    assert time.monotonic() - t0 < 1.0
    assert first.stops == [0] and _kept(w.retired, first)
    assert w.sync_thread is None and len(threads.made) == 1
    first.release.set()
    assert pump(lambda: len(threads.made) == 2 and threads.made[1].isRunning())
    assert w.sync_thread is threads.made[1] and w._owns_sync
    assert first.deleted == [1] and w.retired.threads() == []
    pump(timeout=0.2)
    assert len(threads.made) == 2


def test_main_window_several_restarts_start_once_after_old_finished(single, threads):
    w, first = single.w, single.first
    w.restart_sync()
    w.restart_sync()
    assert first.isRunning()
    assert len(threads.made) == 1, "a new sync thread started while the old one still runs"
    first.release.set()
    assert pump(lambda: len(threads.made) == 2)
    pump(timeout=0.2)
    assert len(threads.made) == 2


def test_ac30_main_window_close_while_owning_sync_waits(single, threads):
    w, first = single.w, single.first
    t0 = time.monotonic()
    w.close()
    assert time.monotonic() - t0 < 1.0
    assert first.stops == [0] and _kept(w.retired, first)
    assert w.sync_thread is None and not w._owns_sync
    assert isinstance(w._quit_dlg, ss.QuitWaitDialog) and w._quit_dlg.isVisible()
    assert threads.quits == []
    first.release.set()
    assert pump(lambda: threads.quits == [1])
    assert len(threads.made) == 1                         # nothing restarted while closing


def test_main_window_close_while_restart_pending_starts_nothing(single, threads):
    w, first = single.w, single.first
    w.restart_sync()
    w.close()
    first.release.set()
    assert pump(lambda: threads.quits == [1])
    pump(timeout=0.2)
    assert len(threads.made) == 1


def test_ac29_main_window_close_idle_no_dialog(single, threads):
    w, first = single.w, single.first
    first.release.set()
    assert pump(first.isFinished)
    w.close()
    assert w._quit_dlg is None and w.retired.threads() == []


def test_ac35_main_window_close_does_not_stop_controllers_thread(qapp, tmp_path, threads, monkeypatch):
    """Project mode: the window does not own the thread; closing it hands over to on_closed only."""
    from uat_tracker.ui.context import Ctx
    monkeypatch.setattr(mw, "OutlookSender", lambda *a, **k: FakeSender())
    cfg = Config(excel_path=build_workbook(tmp_path / "Plan.xlsx"), data_dir=tmp_path / "data",
                 window_start=WINDOW.start, window_end=WINDOW.end, profile_file=tmp_path / "p" / "profile.json",
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_ACTOR.email, "PMO", first="Pim", last="Pmo")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    owned = threads.make()
    owned.start()
    closed = []
    w = mw.MainWindow(ctx, start_sync=False, sync_thread=owned, on_closed=lambda: closed.append(1))
    try:
        w.close()
        assert closed == [1] and not owned.stop_event.is_set() and w._quit_dlg is None
    finally:
        owned.release.set()
        owned.wait(5000)
        repo.close()


# =========================================================================== AC-33 / AC-34 com_call stop event

@pytest.fixture
def slept(monkeypatch):
    s = []
    monkeypatch.setattr(W, "_sleep", s.append)
    return s


def _always_busy(calls):
    def fn():
        calls.append(1)
        raise FakeComError(BUSY)
    return fn


def test_ac33_stop_already_set_no_sleep(slept):
    ev = threading.Event()
    ev.set()
    calls = []
    with com_stop_event(ev), pytest.raises(WorkbookBusy):
        com_call(_always_busy(calls))
    assert slept == [] and calls == [1]


def test_ac33_stop_set_during_wait_ends_after_one_delay(monkeypatch):
    ev = threading.Event()
    slept = []
    monkeypatch.setattr(W, "_sleep", lambda d: (slept.append(d), ev.set()))
    calls = []
    with com_stop_event(ev), pytest.raises(WorkbookBusy):
        com_call(_always_busy(calls))
    assert slept == [0.5] and calls == [1], "Excel called again / slept again after stop"


def test_ac33_stop_set_after_some_retries(monkeypatch):
    ev = threading.Event()
    slept = []

    def sleep(d):
        slept.append(d)
        if len(slept) == 3:
            ev.set()
    monkeypatch.setattr(W, "_sleep", sleep)
    calls = []
    with com_stop_event(ev), pytest.raises(WorkbookBusy):
        com_call(_always_busy(calls))
    assert slept == [0.5, 1.0, 2.0] and calls == [1, 1, 1]


def test_ac33_not_set_keeps_normal_budget(slept):
    ev = threading.Event()
    calls = []
    with com_stop_event(ev), pytest.raises(WorkbookBusy, match="Excel is busy"):
        com_call(_always_busy(calls))
    assert 20 <= sum(slept) <= 30


def test_ac33_success_after_busy_not_affected(slept):
    ev = threading.Event()
    n = []

    def fn():
        n.append(1)
        if len(n) < 2:
            raise FakeComError(BUSY)
        return "ok"
    with com_stop_event(ev):
        assert com_call(fn) == "ok"
    assert slept == [0.5]


def test_ac33_stop_event_is_per_thread_and_restored(slept):
    ev = threading.Event()
    ev.set()
    seen = {}

    def other():
        calls = []
        try:
            com_call(_always_busy(calls))
        except WorkbookBusy as exc:
            seen["msg"] = str(exc)
    with com_stop_event(ev):
        t = threading.Thread(target=other)
        t.start()
        t.join(5)
    assert "Excel is busy" in seen["msg"]               # other thread: normal budget, not stopped
    slept.clear()
    calls = []
    with pytest.raises(WorkbookBusy, match="Excel is busy"):   # outside the block: event gone
        com_call(_always_busy(calls))
    assert sum(slept) >= 20


def test_ac33_non_busy_error_not_turned_into_busy(slept):
    ev = threading.Event()
    ev.set()

    def broken():
        raise FakeComError(-2146827284, "Exception occurred.")
    with com_stop_event(ev), pytest.raises(FakeComError):
        com_call(broken)


def test_ac33_sync_thread_run_installs_its_stop_event(monkeypatch, tmp_path):
    cfg = Config(excel_path=build_workbook(tmp_path / "P.xlsx"), data_dir=tmp_path / "d", window_start=WINDOW.start,
                 window_end=WINDOW.end, profile_file=tmp_path / "pf.json")
    cfg.data_dir.mkdir(parents=True)
    SqliteRepository(cfg.db_path).close()
    monkeypatch.setattr(mw, "OutlookSender", lambda *a, **k: FakeSender())
    seen = []

    def fake_watch(self, stop, on_event=None):
        seen.append(W._stop_requested())
        stop.set()
        seen.append(W._stop_requested())
    monkeypatch.setattr(mw.SyncService, "watch", fake_watch)
    th = mw.SyncThread(cfg)
    th.run()                                             # in this thread
    assert seen == [False, True]
    assert W._stop_requested() is False                  # restored after run


class StoppingBook(OpenpyxlWorkbook):
    """Openpyxl workbook whose save() is a COM call to a busy Excel; records close()."""
    closes: list = []
    on_sleep = None

    def save(self):
        com_call(_always_busy([]))

    def close(self):
        StoppingBook.closes.append(1)
        super().close()


@pytest.mark.parametrize("when", ["before", "during"])
def test_ac34_cancelled_flush_closes_book_and_keeps_queue(cfg, repo, monkeypatch, when):
    scfg = dataclasses.replace(cfg, alerts=AlertsConfig(pmo_email="pmo@example.test"))
    run_import(scfg, repo, editor="t")
    SyncService(scfg, repo, opener=OpenpyxlWorkbook, sender=FakeSender()).init_ids()
    edit_item(scfg, repo, TP, "TP-38", {"remark": "queued"}, actor=PMO_ACTOR)
    before = [(p["item_id"] if "item_id" in p.keys() else None) for p in repo.all_pending()]
    assert before
    ev = threading.Event()
    slept = []
    if when == "before":
        ev.set()
        monkeypatch.setattr(W, "_sleep", slept.append)
    else:
        monkeypatch.setattr(W, "_sleep", lambda d: (slept.append(d), ev.set()))
    StoppingBook.closes = []
    with com_stop_event(ev):
        res = SyncService(scfg, repo, opener=StoppingBook, sender=FakeSender()).flush(force=True)
    assert StoppingBook.closes == [1]
    assert res.result == "retry"
    assert len(slept) <= 1 and sum(slept) <= 0.5
    pend = repo.all_pending()
    assert len(pend) == len(before)
    assert all(p["status"] != "failed" for p in pend)


# =========================================================================== T104 scheduler tests

def test_t104_scheduler_tests_do_not_depend_on_folder_length():
    """The fixed tests use a fake short program path and a short config path (the 261 guard is kept)."""
    here = Path(__file__).parent
    for name in ("test_hardening.py", "test_scheduler_no_window.py"):
        text = (here / name).read_text(encoding="utf-8")
        assert 'monkeypatch.setattr(scheduler, "app_command"' in text
        assert 'Path(Path.cwd().anchor) / "pp" / "config.toml"' in text or "SHORT_CONFIG" in text
    from uat_tracker.services import scheduler
    src = Path(scheduler.__file__).read_text(encoding="utf-8")
    assert "> 261" in src                                 # guard not removed


def test_t104_guard_still_rejects_a_long_path(monkeypatch):
    from uat_tracker.services import scheduler
    ran = []
    monkeypatch.setattr(scheduler.subprocess, "run", lambda *a, **k: ran.append(a))
    monkeypatch.setattr(scheduler, "app_command", lambda: ("C:/py/pythonw.exe", ["-m", "uat_tracker"]))
    long_cfg = Path(Path.cwd().anchor) / ("x" * 250) / "config.toml"
    with pytest.raises(ValueError, match="261"):
        scheduler.install(long_cfg, "08:30", "p001", "Project A")
    assert ran == []


# =========================================================================== T102 round 1: several old threads

def test_restart_three_times_old_threads_finish_at_different_times(ctl, threads):
    """Two retired threads (A, then B) + three restarts: exactly one start, only after the LAST one finished."""
    a = _running(ctl, threads)
    ctl.restart_sync()                                   # A retired, start deferred
    b = threads.make()                                   # B: a thread that ran meanwhile (also gets stuck)
    b.start()
    assert pump(b.isRunning)
    ctl.sync_thread = b
    ctl.restart_sync()                                   # B retired too
    ctl.restart_sync()                                   # third Save: nothing to retire, still waiting
    assert _kept(ctl.retired, a) and _kept(ctl.retired, b)
    assert len(threads.made) == 2 and ctl.sync_thread is None and ctl._start_pending
    b.release.set()                                      # B finishes first
    assert pump(lambda: not _kept(ctl.retired, b))
    pump(timeout=0.3)
    assert len(threads.made) == 2 and ctl.sync_thread is None, "started before every old thread finished"
    a.release.set()                                      # the last one finishes
    assert pump(lambda: len(threads.made) == 3)
    pump(timeout=0.3)
    assert len(threads.made) == 3 and ctl.sync_thread is threads.made[2] and ctl.win.sync_thread is ctl.sync_thread
    assert threads.made[2].isRunning() and ctl.retired.threads() == []


def test_three_restarts_one_old_thread_start_once(ctl, threads):
    """Three Saves while one old thread runs: no start until it finished, then exactly one."""
    a = _running(ctl, threads)
    ctl.restart_sync()
    ctl.restart_sync()
    ctl.restart_sync()
    assert len(threads.made) == 1
    a.release.set()
    assert pump(lambda: len(threads.made) == 2)
    pump(timeout=0.3)
    assert len(threads.made) == 2


@pytest.mark.parametrize("how", ["switch", "quit"])
def test_three_restarts_then_switch_or_quit_starts_nothing(ctl, threads, how):
    a = _running(ctl, threads)
    for _ in range(3):
        ctl.restart_sync()
    if how == "switch":
        ctl.win = None
        ctl._close_current()
    else:
        ctl.quit()
    a.release.set()
    assert pump(lambda: not ctl.retired.threads())
    pump(timeout=0.3)
    assert len(threads.made) == 1 and ctl.sync_thread is None
    assert threads.quits == ([1] if how == "quit" else [])


def test_main_window_three_restarts_two_old_threads(single, threads):
    w, a = single.w, single.first
    w.restart_sync()
    b = threads.make()
    b.start()
    assert pump(b.isRunning)
    w.sync_thread, w._owns_sync = b, True
    w.restart_sync()
    w.restart_sync()
    assert len(threads.made) == 2 and w.sync_thread is None
    a.release.set()
    assert pump(lambda: not _kept(w.retired, a))
    pump(timeout=0.3)
    assert len(threads.made) == 2
    b.release.set()
    assert pump(lambda: len(threads.made) == 3)
    pump(timeout=0.3)
    assert len(threads.made) == 3 and w.sync_thread is threads.made[2] and w._owns_sync


def test_main_window_three_restarts_then_close_starts_nothing(single, threads):
    w, a = single.w, single.first
    for _ in range(3):
        w.restart_sync()
    w.close()
    assert isinstance(w._quit_dlg, ss.QuitWaitDialog)
    a.release.set()
    assert pump(lambda: threads.quits == [1])
    pump(timeout=0.3)
    assert len(threads.made) == 1
