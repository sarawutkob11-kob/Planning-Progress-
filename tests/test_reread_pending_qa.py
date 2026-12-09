"""QA T69 (review 2026-12-09 yellow 1): reread request after a date window change, with a real SyncService and
the real sync.lock. Fictional data only."""

from __future__ import annotations

import datetime as dt
import logging
import shutil

import pytest

from conftest import D, build_workbook
from uat_tracker.domain.models import CHANNEL_EXCEL_SYNC, CHANNEL_IMPORT
from uat_tracker.excel.writer import OpenpyxlWorkbook
from uat_tracker.mail.sender import FakeSender
from uat_tracker.services import projects
from uat_tracker.services import sync as sync_mod
from uat_tracker.services.importer import S_PAUSED, S_REREAD, request_reread, reread_editor, run_import
from uat_tracker.services.sync import SyncBusy, SyncService, file_lock

from test_date_window import (EDITOR, PERSON, _new_cfg, _task, _uat, _w18_workbook, appdb, base,  # noqa: F401
                              today, w18)

d = dt.date
SAVER = "Tester Two <two@example.com>"          # the user who saved Settings (not the fixture's importer "t")
NARROW = (d(2026, 8, 1), d(2027, 3, 31))         # Task 1 finish 10/05/2027 is outside
WIDE = (d(2026, 8, 1), d(2027, 12, 31))          # ... and inside again


def _svc(cfg, repo):
    return SyncService(cfg, repo, opener=OpenpyxlWorkbook, sender=FakeSender())


def _set(base, appdb, repo, pid, window):
    projects.set_window(base, appdb, PERSON, pid, *window)
    return _new_cfg(base, appdb, repo, pid)


def _finish_audits(repo, item_id):
    return [a for a in repo.audit_entries(item_id) if a["field"] == "finish_date"]


def _reviews(repo, item_id):
    return [dict(r) for r in repo.conn.execute(
        "SELECT * FROM review_queue WHERE item_id=? AND field='finish_date' AND problem='out_of_window' ORDER BY id",
        (item_id,))]


def _runs(repo):
    return [dict(r) for r in repo.conn.execute("SELECT * FROM import_run ORDER BY id")]


@pytest.fixture
def wide_project(base, appdb, today, tmp_path):
    """Imported with the Create window (few dates): Task 1 finish 2027-05-10 is read."""
    path = _w18_workbook(tmp_path / "x" / "Planning Progress App-A.xlsx")
    p = projects.import_project(base, appdb, PERSON, path=path)
    cfg, repo = projects.open_project(base, appdb.get_project(p["id"]))
    run_import(cfg, repo, editor="t")
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    yield p["id"], path, repo
    repo.close()


# --------------------------------------------------------------------------- check 3: integration

def test_integration_narrow_then_widen_while_lock_held_then_one_pull(base, appdb, wide_project):
    pid, path, repo = wide_project
    task_id = _task(repo, "Task 1")["id"]

    # narrow: the reread right after Save did not run; the sync with the new window reads the unchanged file
    narrow = _set(base, appdb, repo, pid, NARROW)
    request_reread(repo, narrow, SAVER)
    svc_narrow = _svc(narrow, repo)
    assert not svc_narrow.file_changed()
    assert svc_narrow.pull() is not None
    assert _task(repo, "Task 1")["finish_date"] is None
    [rev] = [r for r in _reviews(repo, task_id) if r["status"] == "open"]
    assert rev["raw_value"] == "10/05/2027"
    assert repo.get_setting(S_REREAD) is None
    assert svc_narrow.pull() is None

    # widen while another holder (daily job / old sync flush) holds sync.lock: the Settings job gets SyncBusy
    wide = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, wide, SAVER)
    runs_before = len(_runs(repo))
    audits_before = len(_finish_audits(repo, task_id))
    with file_lock(wide.data_dir / "sync.lock"):
        with pytest.raises(SyncBusy):
            with file_lock(wide.data_dir / "sync.lock"):        # what sync_locked(cfg) in the job does
                projects.reread_after_window(wide, repo, SAVER)
        assert svc_narrow.pull() is None                       # old SyncThread (old window) ignores it
    assert len(_runs(repo)) == runs_before                     # nothing read while busy
    assert reread_editor(repo, wide) == SAVER                  # request still there
    assert _task(repo, "Task 1")["finish_date"] is None

    # lock released: the new sync reads once
    svc = _svc(wide, repo)
    assert not svc.file_changed()
    res = svc.pull()
    assert res is not None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert repo.get_review(rev["id"])["status"] == "superseded"
    assert not [r for r in _reviews(repo, task_id) if r["status"] == "open"]
    assert sum(s.reviews_superseded for s in res.sheets.values()) >= 1
    assert repo.get_setting(S_REREAD) is None
    run = repo.last_ok_import()
    assert run["editor"] == SAVER and len(_runs(repo)) == runs_before + 1
    new_audits = _finish_audits(repo, task_id)[audits_before:]
    assert len(new_audits) == 1
    assert new_audits[0]["editor"] == SAVER and new_audits[0]["channel"] == CHANNEL_IMPORT
    assert new_audits[0]["new_value"] == "10-May-2027" and new_audits[0]["import_run_id"] == run["id"]
    assert repo.sync_events(1)[0]["kind"] == "pull" and repo.sync_events(1)[0]["result"] == "ok"
    assert repo.verify_audit_chain()

    # exactly once
    assert svc.pull() is None
    assert len(_runs(repo)) == runs_before + 1


# --------------------------------------------------------------------------- check 1: race reasoning

def test_old_window_sync_reads_changed_file_but_keeps_request(base, appdb, w18, tmp_path):
    """The old SyncThread reads a changed file with its old window (excel_sync): not the answer to the request."""
    pid, path, repo = w18
    old = _new_cfg(base, appdb, repo, pid)
    new = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, new, SAVER)
    build_workbook(path, uat=_uat([(D(2026, 9, 2), "10/05/2027"), (D(2026, 10, 1), D(2027, 3, 15))]),
                   tp=[], defects=[[1]])                       # someone edits Excel: Task 1 start changes
    old_svc = _svc(old, repo)
    assert old_svc.file_changed()
    assert old_svc.pull() is not None
    assert repo.last_ok_import()["editor"] != SAVER
    assert _task(repo, "Task 1")["start_date"] == "2026-09-02"
    assert _task(repo, "Task 1")["finish_date"] is None        # old window
    assert reread_editor(repo, new) == SAVER                   # not consumed / cleared
    assert old_svc.pull() is None                              # and the old sync does not loop on it

    res = _svc(new, repo).pull()                               # same sha now: read only because of the request
    assert res is not None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert repo.get_setting(S_REREAD) is None


def test_immediate_reread_then_new_sync_reads_nothing(base, appdb, w18):
    pid, _path, repo = w18
    task_id = _task(repo, "Task 1")["id"]
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    runs = len(_runs(repo))
    with file_lock(cfg.data_dir / "sync.lock"):
        assert projects.reread_after_window(cfg, repo, SAVER) is not None
    assert repo.get_setting(S_REREAD) is None
    assert _svc(cfg, repo).pull() is None                      # new SyncThread: already done
    assert len(_runs(repo)) == runs + 1
    audits = [a for a in _finish_audits(repo, task_id) if a["new_value"] == "10-May-2027"]
    assert len(audits) == 1 and audits[0]["editor"] == SAVER and audits[0]["channel"] == CHANNEL_IMPORT


def test_new_sync_first_then_immediate_reread_no_double_audit(base, appdb, w18):
    pid, _path, repo = w18
    task_id = _task(repo, "Task 1")["id"]
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    assert _svc(cfg, repo).pull() is not None                  # new SyncThread won the race
    assert repo.get_setting(S_REREAD) is None
    projects.reread_after_window(cfg, repo, SAVER)             # the Settings job still reads (harmless)
    audits = [a for a in _finish_audits(repo, task_id) if a["new_value"] == "10-May-2027"]
    assert len(audits) == 1
    assert repo.verify_audit_chain()


def test_stale_flag_check_race_no_double_audit(base, appdb, w18, monkeypatch):
    """The sync saw the request just before the immediate reread committed: its import changes nothing."""
    pid, _path, repo = w18
    task_id = _task(repo, "Task 1")["id"]
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    projects.reread_after_window(cfg, repo, SAVER)
    assert repo.get_setting(S_REREAD) is None
    monkeypatch.setattr(sync_mod, "reread_editor", lambda *_a, **_k: SAVER)   # stale read of the flag
    assert _svc(cfg, repo).pull() is not None
    audits = [a for a in _finish_audits(repo, task_id) if a["new_value"] == "10-May-2027"]
    assert len(audits) == 1
    assert repo.get_setting(S_REREAD) is None
    assert not [r for r in _reviews(repo, task_id) if r["status"] == "open"]


def test_window_changed_again_before_read_only_latest_counts(base, appdb, w18):
    pid, _path, repo = w18
    first = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, first, SAVER)
    second = _set(base, appdb, repo, pid, (d(2026, 8, 1), d(2027, 6, 30)))
    request_reread(repo, second, EDITOR)
    assert reread_editor(repo, first) is None
    assert _svc(first, repo).pull() is None                    # a sync still on the first new window
    assert reread_editor(repo, second) == EDITOR
    assert _svc(second, repo).pull() is not None
    assert repo.last_ok_import()["editor"] == EDITOR
    assert repo.get_setting(S_REREAD) is None


def test_force_pull_with_matching_request_is_user_import(base, appdb, w18):
    """UI 'pull(force=True)' paths (conflicts / UAT plan) with the new window also answer the request."""
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    assert _svc(cfg, repo).pull(force=True) is not None
    assert repo.last_ok_import()["editor"] == SAVER
    assert repo.get_setting(S_REREAD) is None


def test_failed_reread_import_keeps_request(base, appdb, w18, monkeypatch):
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    from uat_tracker.services import importer

    def boom(*_a, **_k):
        raise RuntimeError("read failed")
    monkeypatch.setattr(importer, "read_sheets", boom)
    with pytest.raises(RuntimeError):
        _svc(cfg, repo).pull()
    assert reread_editor(repo, cfg) == SAVER                   # rolled back with the data: tried again later
    assert repo.sync_events(1)[0]["result"] == "failed"


def test_request_json_shape(base, appdb, w18):
    import json
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, "ผู้ทดสอบ หนึ่ง <one@example.com>")
    val = json.loads(repo.get_setting(S_REREAD))
    assert val == {"editor": "ผู้ทดสอบ หนึ่ง <one@example.com>", "start": "2026-08-01", "end": "2027-12-31"}
    assert reread_editor(repo, cfg) == "ผู้ทดสอบ หนึ่ง <one@example.com>"


@pytest.mark.parametrize("raw", ['[1, 2]', '"text"', '{}'])
def test_odd_request_values_do_not_read_and_are_cleared(base, appdb, w18, raw):
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    with repo.transaction():
        repo.set_setting(S_REREAD, raw)
    assert reread_editor(repo, cfg) is None
    assert _svc(cfg, repo).pull() is None
    run_import(cfg, repo, editor="t")
    assert repo.get_setting(S_REREAD) is None


def test_request_for_another_window_is_kept_and_never_reads(base, appdb, w18):
    """A readable request whose window is not cfg's (incl. a partial one) is another window's: kept, no read."""
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    with repo.transaction():
        repo.set_setting(S_REREAD, '{"start": "2026-08-01"}')
    assert reread_editor(repo, cfg) is None
    svc = _svc(cfg, repo)
    assert svc.pull() is None and svc.pull() is None
    run_import(cfg, repo, editor="t")
    assert repo.get_setting(S_REREAD) == '{"start": "2026-08-01"}'


# --------------------------------------------------------------------------- check 2: paused / missing file

def test_paused_pending_request_no_reads_no_log_spam(base, appdb, w18, caplog):
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    svc = _svc(cfg, repo)
    events, runs = len(repo.sync_events(1000)), len(_runs(repo))
    with caplog.at_level(logging.WARNING):
        for _ in range(5):
            assert svc.pull() is None
        assert svc.flush().result == "blocked"                 # as before: paused
    assert len(repo.sync_events(1000)) == events and len(_runs(repo)) == runs
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert svc.status()["state"] == "paused"
    assert reread_editor(repo, cfg) == SAVER


def test_missing_file_pending_request_no_log_spam_then_relink_reads(base, appdb, w18, tmp_path, caplog,
                                                                    monkeypatch):
    pid, path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    moved = tmp_path / "moved" / "Planning Progress App-A.xlsx"
    moved.parent.mkdir()
    shutil.move(str(path), str(moved))
    svc = _svc(cfg, repo)
    events, runs = len(repo.sync_events(1000)), len(_runs(repo))
    with caplog.at_level(logging.WARNING):
        for _ in range(5):
            assert svc.pull() is None
    assert len(repo.sync_events(1000)) == events and len(_runs(repo)) == runs
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert reread_editor(repo, cfg) == SAVER

    ids = {i for s in ("UAT Plan", "Test Progress", "Defect List") for i in repo.load_items(s)}
    monkeypatch.setattr(projects, "_ids", lambda *_a, **_k: ids)   # file has the project's App IDs
    projects.relink(base, appdb, PERSON, pid, moved)
    relinked = _new_cfg(base, appdb, repo, pid)
    assert relinked.excel_path == moved
    assert _svc(relinked, repo).pull() is not None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert repo.get_setting(S_REREAD) is None
    assert repo.last_ok_import()["editor"] == SAVER


def test_import_from_excel_clears_request_as_its_own_import(base, appdb, w18):
    """'Import from Excel' (force=True, its own editor) answers the request; the audit is that import's editor."""
    pid, _path, repo = w18
    cfg = _set(base, appdb, repo, pid, WIDE)
    request_reread(repo, cfg, SAVER)
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    run_import(cfg, repo, editor=EDITOR, force=True)
    assert repo.get_setting(S_REREAD) is None and repo.get_setting(S_PAUSED) is None
    task = _task(repo, "Task 1")
    assert task["finish_date"] == "2027-05-10"
    last = _finish_audits(repo, task["id"])[-1]
    assert last["editor"] == EDITOR and last["channel"] == CHANNEL_IMPORT
    assert _svc(cfg, repo).pull() is None


def test_normal_sync_without_request_unchanged(base, appdb, w18):
    """No request: an unchanged file is not read; a changed file is read as excel_sync (as before T69)."""
    pid, path, repo = w18
    cfg = _new_cfg(base, appdb, repo, pid)
    svc = _svc(cfg, repo)
    assert svc.pull() is None
    build_workbook(path, uat=_uat([(D(2026, 9, 3), "10/05/2027"), (D(2026, 10, 1), D(2027, 3, 15))]),
                   tp=[], defects=[[1]])
    assert svc.pull() is not None
    task = _task(repo, "Task 1")
    last = [a for a in repo.audit_entries(task["id"]) if a["field"] == "start_date"][-1]
    assert last["channel"] == CHANNEL_EXCEL_SYNC
