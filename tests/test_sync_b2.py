"""B2 of "Sync bug fixes" (spec 2026-11-24, AC-8..AC-12): after Settings changes the date window or the Excel
path, the running sync uses the new value. Fictional data only, everything in tmp_path, no real Excel.

How "the sync that runs after Save" is found (works for any mechanism the code uses):
- SyncThread.start is replaced by a recorder, so no QThread starts; every SyncThread that was "started" is kept.
- The live sync = the started thread whose stop_event was not set (exactly one is expected).
- Its run() is called in the test thread with a scripted stop event, so the real watch loop (SyncService.watch)
  runs a known number of rounds. watchdog's Observer is a fake that records the scheduled folder and delivers
  file events only to handlers of that folder. The COM opener default is a recording OpenpyxlWorkbook.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import os
import types
from pathlib import Path

import openpyxl
import pytest

from conftest import PMO_ACTOR, TP_ROWS, WINDOW, add_test_user, build_workbook
from test_date_window import PERSON, _task, _w18_workbook
from test_sync import cell
from uat_tracker.config import AlertsConfig, Config, SyncConfig
from uat_tracker.domain.models import EDITED_IN_EXCEL
from uat_tracker.excel.writer import OpenpyxlWorkbook
from uat_tracker.mail.sender import FakeSender
from uat_tracker.services import projects
from uat_tracker.services.edits import edit_item
from uat_tracker.services.importer import run_import
from uat_tracker.services.sync import CHANNEL_EXCEL_SYNC, SyncService
from uat_tracker.storage.sqlite_repo import SqliteRepository

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

d = dt.date
TP = "Test Progress"
TODAY_TS = "2026-12-09T10:00:00+07:00"
W1 = (d(2026, 8, 1), d(2027, 3, 31))
W2 = (d(2026, 8, 1), d(2027, 12, 31))          # Task 1 finish 10/05/2027 is inside W2, outside W1
EDITOR = "Tester One <pmo@example.com>"


# --------------------------------------------------------------------------- helpers

def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _same(a, b) -> bool:
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def _touch_unread_sheet(path: Path, value: str) -> None:
    """Changes the file (new sha) without changing any data the app reads."""
    wb = openpyxl.load_workbook(path)
    wb["NLeadAccount"]["B1"] = value
    wb.save(path)


class ScriptStop:
    """Stands in for SyncThread.stop_event inside SyncService.watch: each stop.wait() runs the next step;
    when no step is left the loop ends."""

    def __init__(self, steps=()):
        self.steps = list(steps)
        self.done = False
        self.waits = 0

    def is_set(self) -> bool:
        return self.done

    def set(self) -> None:
        self.done = True

    def wait(self, timeout=None) -> bool:
        self.waits += 1
        if self.steps and self.waits < 50:
            self.steps.pop(0)()
        else:
            self.done = True
        return self.done


class FakeObservers:
    """watchdog.observers.Observer replacement; delivers a file event only to handlers of that folder."""

    def __init__(self):
        self.all = []
        outer = self

        class Obs:
            def __init__(self):
                self.watches, self.started, self.stopped = [], False, False
                outer.all.append(self)

            def schedule(self, handler, path, recursive=False):
                self.watches.append((handler, Path(path)))

            def start(self):
                self.started = True

            def stop(self):
                self.stopped = True

            def join(self, timeout=None):
                pass

        self.cls = Obs

    def folders(self) -> list[Path]:
        return [folder for o in self.all if o.started for _h, folder in o.watches]

    def fire(self, path: Path) -> None:
        from watchdog.events import FileModifiedEvent
        for o in self.all:
            if o.started and not o.stopped:
                for handler, folder in o.watches:
                    if _same(folder, Path(path).parent):
                        handler.on_any_event(FileModifiedEvent(str(path)))


def _live(started: list):
    live = [t for t in started if not t.stop_event.is_set()]
    assert len(live) == 1, f"expected exactly one running sync after Save, got {len(live)}"
    return live[0]


def _run_rounds(thread, steps=()) -> None:
    """Runs the thread's real run() (SyncService.watch) here; rounds = len(steps) + 1."""
    thread.stop_event = ScriptStop(steps)
    thread.run()


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def sync_env(monkeypatch):
    """No real thread / Observer / Outlook / COM. Records started threads, opened files and imported files."""
    import watchdog.observers
    from uat_tracker.services import sync as sync_mod
    from uat_tracker.ui import main_window as mw
    env = types.SimpleNamespace(started=[], opened=[], imports=[], observers=FakeObservers())
    monkeypatch.setattr(mw.SyncThread, "start", lambda self: env.started.append(self))
    monkeypatch.setattr(watchdog.observers, "Observer", env.observers.cls)
    monkeypatch.setattr(mw, "OutlookSender", lambda *a, **k: FakeSender())

    class RecordingOpener(OpenpyxlWorkbook):
        def __init__(self, path):
            env.opened.append(Path(path))
            super().__init__(path)
    monkeypatch.setitem(SyncService.__init__.__kwdefaults__, "opener", RecordingOpener)

    real_import = sync_mod.run_import

    def spy_import(cfg, repo, *a, **k):
        env.imports.append(Path(k.get("source") or cfg.excel_path))
        return real_import(cfg, repo, *a, **k)
    monkeypatch.setattr(sync_mod, "run_import", spy_import)
    return env


@pytest.fixture
def screen_msgs(monkeypatch):
    from uat_tracker.ui.screens import settings as set_mod
    shown = []
    monkeypatch.setattr(set_mod, "info", lambda _p, msg: shown.append(("info", msg)))
    monkeypatch.setattr(set_mod, "error", lambda _p, msg: shown.append(("error", msg)))
    monkeypatch.setattr(set_mod, "confirm", lambda *_a, **_k: True)
    return shown


# --------------------------------------------------------------------------- project mode (AC-8, AC-9, AC-12)

@pytest.fixture
def proj(qapp, tmp_path, monkeypatch, sync_env, screen_msgs):
    """Project with window W1 in app.db; Task 1 (finish 10/05/2027) was imported with W2, so the DB has the
    date. A SyncThread with the W1 config runs (AppController owns it). Settings screen with the real
    AppController as ctx.app."""
    from uat_tracker.services.auth import Actor
    from uat_tracker.ui.app import AppController
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import SyncThread
    from uat_tracker.ui.screens.settings import SettingsScreen
    from uat_tracker.ui.worker import wait_for_workers
    monkeypatch.setattr(projects, "now_iso", lambda: TODAY_TS)
    root = tmp_path / "root"
    base = Config(excel_path=None, data_dir=root, window_start=W1[0], window_end=W1[1],
                  profile_file=root / "profile.json",
                  sync=SyncConfig(debounce_s=0, poll_s=0, batch_quiet_s=0))
    appdb = projects.open_app_db(base)
    path = _w18_workbook(tmp_path / "x" / "Planning Progress App-B.xlsx")
    p = projects.import_project(base, appdb, PERSON, path=path)
    projects.set_window(base, appdb, PERSON, p["id"], *W1)
    cfg, repo = projects.open_project(base, appdb.get_project(p["id"]))
    run_import(dataclasses.replace(cfg, window_start=W2[0], window_end=W2[1]), repo, editor="t")
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"

    app = AppController(base, appdb, tmp_path / "config.toml", start_sync=True)
    app.person = PERSON
    ctx = Ctx(projects.project_config(base, appdb.get_project(p["id"])), repo)
    ctx.actor = Actor(PERSON.email, "Admin", "Tester One")
    ctx.refresh_all = lambda: screen_msgs.append(("refresh", ""))
    ctx.app = app
    app.ctx = ctx
    assert (ctx.cfg.window_start, ctx.cfg.window_end) == W1
    app.sync_thread = SyncThread(ctx.cfg)                # what open_project starts
    app.sync_thread.start()
    old = app.sync_thread
    scr = SettingsScreen(ctx)
    scr.refresh()
    yield types.SimpleNamespace(base=base, appdb=appdb, pid=p["id"], path=path, repo=repo, app=app, ctx=ctx,
                                scr=scr, old=old, env=sync_env, shown=screen_msgs)
    wait_for_workers()
    repo.close()
    appdb.close()


def _excel_sync_date_audits(repo, item_id) -> list[dict]:
    return [a for a in repo.audit_entries(item_id)
            if (a["editor"] or "").startswith(EDITED_IN_EXCEL) and a["field"] in ("start_date", "finish_date")]


def test_ac8_control_old_window_sync_would_clear_the_date(proj):
    """Control for AC-8: the scenario really triggers the bug - a sync still on W1 clears the date and writes
    a false "Edited in Excel" audit. (Shows the AC-8 assertions below can fail.)"""
    task = _task(proj.repo, "Task 1")
    SyncService(proj.old.cfg, proj.repo, opener=OpenpyxlWorkbook, sender=FakeSender()).pull(force=True)
    assert _task(proj.repo, "Task 1")["finish_date"] is None
    assert _excel_sync_date_audits(proj.repo, task["id"])


def test_ac8_sync_after_settings_window_change_keeps_dates(proj):
    from uat_tracker.ui.worker import wait_for_workers
    repo = proj.repo
    task = _task(repo, "Task 1")
    audits_before = len(_excel_sync_date_audits(repo, task["id"]))
    proj.scr.win_to.setValue(W2[1].isoformat())
    proj.scr._save()                                     # projects.set_window + Save
    wait_for_workers()
    assert proj.appdb.get_project(proj.pid)["window_end"] == W2[1].isoformat()
    assert proj.old.stop_event.is_set(), "the sync created before the change must not keep running"
    live = _live(proj.env.started)
    _touch_unread_sheet(proj.path, "changed after Save")   # the next sync round has something to read
    proj.env.imports.clear()
    _run_rounds(live)                                    # one round of the real watch loop: poll -> pull
    assert proj.env.imports, "the sync did not read Excel again"
    run = repo.last_ok_import()
    assert run["source_sha256"] == _sha(proj.path)
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert len(_excel_sync_date_audits(repo, task["id"])) == audits_before
    # forced read by the same sync (pull(force=True)) keeps it too
    SyncService(live.cfg, repo, opener=OpenpyxlWorkbook, sender=FakeSender()).pull(force=True)
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert len(_excel_sync_date_audits(repo, task["id"])) == audits_before


def test_ac9_sync_import_gets_the_window_in_app_db(proj, monkeypatch):
    from uat_tracker.services import importer
    from uat_tracker.ui.worker import wait_for_workers
    proj.scr.win_to.setValue(W2[1].isoformat())
    proj.scr._save()
    wait_for_workers()                                   # the immediate reread (also W2) is done
    live = _live(proj.env.started)
    seen = []
    real = importer.DateWindow

    def spy(start, end):
        seen.append((start, end))
        return real(start, end)
    monkeypatch.setattr(importer, "DateWindow", spy)
    _touch_unread_sheet(proj.path, "next round")
    _run_rounds(live)
    stored = proj.appdb.get_project(proj.pid)
    in_db = (d.fromisoformat(stored["window_start"]), d.fromisoformat(stored["window_end"]))
    assert in_db == W2
    assert seen, "run_import was not called by the sync"
    assert set(seen) == {in_db}


def test_ac9_project_config_follows_app_db(proj, monkeypatch):
    """AC-9 at service level: a config made from app.db after the change carries W2 into run_import."""
    from uat_tracker.services import importer
    projects.set_window(proj.base, proj.appdb, PERSON, proj.pid, *W2)
    cfg = projects.project_config(proj.base, proj.appdb.get_project(proj.pid))
    seen = []
    real = importer.DateWindow
    monkeypatch.setattr(importer, "DateWindow", lambda s, e: seen.append((s, e)) or real(s, e))
    run_import(cfg, proj.repo, channel=CHANNEL_EXCEL_SYNC)
    assert seen == [W2]


def test_ac12_project_save_without_changes_keeps_the_sync(proj):
    from uat_tracker.ui.i18n import t
    from uat_tracker.ui.worker import wait_for_workers
    repo, ctx = proj.repo, proj.ctx
    restarts = []
    real_restart = proj.app.restart_sync
    proj.app.restart_sync = lambda: (restarts.append(1), real_restart())
    new_dry = not ctx.cfg.alerts.dry_run
    proj.scr.dry.setChecked(new_dry)
    proj.scr.fail.setValue(7.5)
    proj.scr.pmo.setText("pmo.new@example.com")
    proj.scr._save()                                     # window and Excel path unchanged
    wait_for_workers()
    assert restarts == []
    assert proj.env.started == [proj.old] and not proj.old.stop_event.is_set()
    assert proj.app.sync_thread is proj.old
    assert ("info", t("set.saved")) in proj.shown
    assert ctx.cfg.alerts.dry_run is new_dry and ctx.cfg.alerts.fail_threshold == pytest.approx(0.075)
    assert ctx.cfg.alerts.pmo_email == "pmo.new@example.com"
    assert proj.appdb.get_project(proj.pid)["window_end"] == W1[1].isoformat()
    # T5: the running sync (config from before Save) mails the PMO address saved now
    sender = FakeSender()
    SyncService(proj.old.cfg, repo, opener=OpenpyxlWorkbook, sender=sender)._alert("Test alert", "detail")
    assert [m.to for m in sender.sent] == ["pmo.new@example.com"]


# --------------------------------------------------------------------------- single-file mode (AC-10, AC-11, AC-12)

@pytest.fixture
def single(qapp, tmp_path, monkeypatch, sync_env, screen_msgs):
    """No project: MainWindow owns the sync (start_sync=True) on P1; P2 exists in another folder and differs
    from P1 only in TP-38 Remark."""
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    p1 = build_workbook(tmp_path / "one" / "Plan One.xlsx")
    tp2 = [list(r) for r in TP_ROWS]
    row38 = next(r for r in tp2 if r and r[0] == 38)
    row38.extend([None] * (16 - len(row38)))
    row38[15] = "From Plan Two"                          # TP_HEADER[15] = "Remark"
    p2 = build_workbook(tmp_path / "two" / "Plan Two.xlsx", tp=tp2)
    cfg = Config(excel_path=p1, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                 profile_file=tmp_path / "profile" / "profile.json",
                 alerts=AlertsConfig(pmo_email="pmo@example.test"),
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_ACTOR.email, "PMO", first="Pim", last="Pmo")
    run_import(cfg, repo, editor="t")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=True)
    assert len(sync_env.started) == 1 and _same(sync_env.started[0].cfg.excel_path, p1)
    w.navigate("settings")
    scr = w.screens["settings"]
    assert scr.excel is not None and _same(scr.excel.text(), p1)
    yield types.SimpleNamespace(w=w, scr=scr, ctx=ctx, repo=repo, p1=p1, p2=p2, env=sync_env, shown=screen_msgs)
    wait_for_workers()
    w.on_closed = None
    w.close()
    repo.close()


def _save_path(single, path: Path) -> None:
    from uat_tracker.ui.worker import wait_for_workers
    single.scr.excel.setText(str(path))
    single.scr._save()
    wait_for_workers()
    assert _same(single.ctx.cfg.excel_path, path)        # Settings stored it (the app shows the new file)


def test_ac10_new_excel_path_sync_reads_and_writes_the_new_file(single):
    repo, p1, p2, env = single.repo, single.p1, single.p2, single.env
    sha1, mtime1 = _sha(p1), p1.stat().st_mtime_ns
    _save_path(single, p2)
    live = _live(env.started)
    edit_item(single.ctx.cfg, repo, TP, "TP-38", {"executed": 130}, actor=PMO_ACTOR, reason="b2")
    sha2 = _sha(p2)
    env.imports.clear()
    env.opened.clear()
    backups_before = {b["id"] for b in repo.backups()}
    _run_rounds(live)                                    # one round: flush -> pull -> backup -> write
    assert env.imports and all(_same(x, p2) for x in env.imports), \
        f"sync read {[str(x) for x in env.imports]} instead of {p2}"
    assert repo.get_item(TP, "TP-38")["remark"] == "From Plan Two"
    assert env.opened and all(_same(x, p2) for x in env.opened), \
        f"sync opened {[str(x) for x in env.opened]} for writing instead of {p2}"
    assert cell(p2, TP, "TP-38", "No. of TC Execution") == 130
    assert repo.all_pending() == []
    new = [b for b in repo.backups() if b["id"] not in backups_before]
    assert len(new) == 1
    assert Path(new[0]["path"]).name.startswith("Plan Two_") and new[0]["sha256"] == sha2
    assert _sha(p1) == sha1 and p1.stat().st_mtime_ns == mtime1


def test_ac11_new_excel_path_watch_follows_the_new_file(single, monkeypatch):
    env, p1, p2 = single.env, single.p1, single.p2
    _save_path(single, p2)
    live = _live(env.started)
    pulls, marks = [], []
    real_pull = SyncService.pull

    def spy_pull(self, force=False):
        pulls.append(self.path)
        return real_pull(self, force)
    monkeypatch.setattr(SyncService, "pull", spy_pull)
    env.observers.all.clear()
    _run_rounds(live, [lambda: env.observers.fire(p1),
                       lambda: (marks.append(len(pulls)), env.observers.fire(p2))])
    folders = env.observers.folders()
    assert folders and all(_same(f, p2.parent) for f in folders), \
        f"watching {[str(f) for f in folders]} instead of {p2.parent}"
    assert marks == [0], "an event of the old file P1 made a pull"
    assert len(pulls) == 1 and _same(pulls[0], p2), "an event of the new file P2 did not make a pull"
    assert all(o.stopped for o in env.observers.all)


def test_ac12_single_file_save_without_changes_keeps_the_sync(single):
    from uat_tracker.ui.i18n import t
    from uat_tracker.ui.worker import wait_for_workers
    env, ctx = single.env, single.ctx
    first = env.started[0]
    new_dry = not ctx.cfg.alerts.dry_run
    single.scr.dry.setChecked(new_dry)
    single.scr.fail.setValue(12.5)
    single.scr._save()                                   # Excel path text unchanged
    wait_for_workers()
    assert env.started == [first] and not first.stop_event.is_set()
    assert single.w.sync_thread is first
    assert ("info", t("set.saved")) in single.shown
    assert _same(ctx.cfg.excel_path, single.p1)
    assert ctx.cfg.alerts.dry_run is new_dry and ctx.cfg.alerts.fail_threshold == pytest.approx(0.125)
    assert single.repo.get_setting("settings.excel_path") is None      # nothing new stored for the path
