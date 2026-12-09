"""T69 / T70 (review 2026-12-09): a reread after a date window change that could not run is done by the next
sync; Thai text points to the Thai menu name. Fictional data only."""

from __future__ import annotations

import dataclasses
import datetime as dt
import string

import pytest

from uat_tracker.domain.models import CHANNEL_IMPORT
from uat_tracker.excel.writer import OpenpyxlWorkbook
from uat_tracker.mail.sender import FakeSender
from uat_tracker.services import projects
from uat_tracker.services.importer import (S_PAUSED, S_REREAD, request_reread, reread_editor, run_import)
from uat_tracker.services.sync import SyncBusy, SyncService
from uat_tracker.ui import i18n

from test_date_window import (EDITOR, PERSON, _new_cfg, _task, appdb, base, qapp, screen,  # noqa: F401
                              today, w18)

d = dt.date


def _widen(base, appdb, repo, pid):
    """Window 2026-08-01..2027-12-31: Task 1 finish 10/05/2027 is inside again."""
    projects.set_window(base, appdb, PERSON, pid, d(2026, 8, 1), d(2027, 12, 31))
    return _new_cfg(base, appdb, repo, pid)


def _svc(cfg, repo):
    return SyncService(cfg, repo, opener=OpenpyxlWorkbook, sender=FakeSender())


def test_request_is_for_one_window(base, appdb, w18):
    pid, _path, repo = w18
    old = _new_cfg(base, appdb, repo, pid)
    new = _widen(base, appdb, repo, pid)
    assert reread_editor(repo, new) is None
    request_reread(repo, new, EDITOR)
    assert reread_editor(repo, new) == EDITOR
    assert reread_editor(repo, old) is None                    # a sync still on the old window: not its request


def test_next_sync_pull_reads_unchanged_file_once(base, appdb, w18):
    pid, _path, repo = w18
    cfg = _widen(base, appdb, repo, pid)
    request_reread(repo, cfg, EDITOR)
    svc = _svc(cfg, repo)
    assert not svc.file_changed()                              # same sha: a normal pull would read nothing
    runs_before = repo.last_ok_import()["id"]
    res = svc.pull()
    assert res is not None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert not [r for r in repo.open_reviews() if r["raw_value"] == "10/05/2027"]
    assert repo.get_setting(S_REREAD) is None
    run = repo.last_ok_import()
    assert run["id"] > runs_before and run["editor"] == EDITOR  # as the Settings reread: the user's import
    task = _task(repo, "Task 1")
    last = repo.audit_entries(task["id"])[-1]
    assert last["channel"] == CHANNEL_IMPORT and last["editor"] == EDITOR
    assert svc.pull() is None                                  # once only


def test_old_window_sync_does_not_take_the_request(base, appdb, w18):
    pid, _path, repo = w18
    old = _new_cfg(base, appdb, repo, pid)
    new = _widen(base, appdb, repo, pid)
    request_reread(repo, new, EDITOR)
    assert _svc(old, repo).pull() is None
    run_import(old, repo, editor="t")                          # an import with the old window: not the answer
    assert reread_editor(repo, new) == EDITOR
    assert _task(repo, "Task 1")["finish_date"] is None


def test_settings_reread_success_clears_request(base, appdb, w18):
    pid, _path, repo = w18
    cfg = _widen(base, appdb, repo, pid)
    request_reread(repo, cfg, EDITOR)
    assert projects.reread_after_window(cfg, repo, EDITOR) is not None
    assert repo.get_setting(S_REREAD) is None


def test_paused_keeps_request_until_import_from_excel(base, appdb, w18):
    pid, _path, repo = w18
    cfg = _widen(base, appdb, repo, pid)
    request_reread(repo, cfg, EDITOR)
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    assert projects.reread_after_window(cfg, repo, EDITOR) is None
    assert _svc(cfg, repo).pull() is None
    assert reread_editor(repo, cfg) == EDITOR
    run_import(cfg, repo, editor="Tester Two", force=True)    # "Import from Excel" un-pauses and reads it
    assert repo.get_setting(S_REREAD) is None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"


def test_missing_file_keeps_request_without_error(base, appdb, w18, tmp_path):
    pid, _path, repo = w18
    cfg = _widen(base, appdb, repo, pid)
    request_reread(repo, cfg, EDITOR)
    gone = dataclasses.replace(cfg, excel_path=tmp_path / "gone" / "Planning Progress App-A.xlsx")
    assert _svc(gone, repo).pull() is None
    assert reread_editor(repo, cfg) == EDITOR


def test_unreadable_request_is_cleared_by_next_import(base, appdb, w18):
    pid, _path, repo = w18
    cfg = _new_cfg(base, appdb, repo, pid)
    with repo.transaction():
        repo.set_setting(S_REREAD, "not json")
    assert reread_editor(repo, cfg) is None
    run_import(cfg, repo, editor="t")
    assert repo.get_setting(S_REREAD) is None


# UI (offscreen Qt)

def test_settings_save_success_clears_request(screen):
    from uat_tracker.ui.worker import wait_for_workers
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert screen.ctx.repo.get_setting(S_REREAD) is None
    assert ("info", i18n.t("set.saved")) in screen.shown


def test_settings_save_busy_then_next_sync_reads(screen, monkeypatch):
    from uat_tracker.ui.worker import wait_for_workers
    repo = screen.ctx.repo

    def busy(*_a, **_k):
        raise SyncBusy("busy")
    monkeypatch.setattr(projects, "reread_after_window", busy)
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert ("info", i18n.t("proj.window_reread_later")) in screen.shown
    assert not [m for k, m in screen.shown if k == "error"]
    assert reread_editor(repo, screen.ctx.cfg) == screen.ctx.editor
    assert _task(repo, "Task 1")["finish_date"] is None
    assert _svc(screen.ctx.cfg, repo).pull() is not None      # the next sync, file unchanged
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert repo.get_setting(S_REREAD) is None


def test_settings_save_busy_but_sync_already_read(screen, monkeypatch):
    from uat_tracker.ui.worker import wait_for_workers
    def sync_read_first_then_busy(_cfg, job_repo, _editor):   # the new SyncThread took the request first
        with job_repo.transaction():
            job_repo.set_setting(S_REREAD, None)
        raise SyncBusy("busy")
    monkeypatch.setattr(projects, "reread_after_window", sync_read_first_then_busy)
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert ("info", i18n.t("set.saved")) in screen.shown
    assert ("info", i18n.t("proj.window_reread_later")) not in screen.shown


def test_request_stored_before_sync_restart(screen, monkeypatch):
    from uat_tracker.ui.worker import wait_for_workers
    seen = []
    screen.ctx.app.restart_sync = lambda: seen.append(reread_editor(screen.ctx.repo, screen.ctx.cfg))
    monkeypatch.setattr(projects, "reread_after_window", lambda *a, **k: None)
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert seen == [screen.ctx.editor]


def test_same_window_stores_no_request(screen):
    from uat_tracker.ui.worker import wait_for_workers
    screen._save()
    wait_for_workers()
    assert screen.ctx.repo.get_setting(S_REREAD) is None


# i18n

def _fields(text: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


@pytest.fixture
def lang():
    old = i18n.get_lang()
    yield i18n.set_lang
    i18n.set_lang(old)


def test_reread_later_text_en_th(lang):
    en, th = i18n.TEXT["proj.window_reread_later"]
    assert en.strip() and th.strip() and _fields(en) == _fields(th) == set()
    assert "automatically" in en and "next sync" in en and "try again" not in en
    assert "อัตโนมัติ" in th and "ซิงก์รอบถัดไป" in th and "ลองใหม่" not in th


def test_window_out_th_names_thai_menu_t70(lang):
    lang("th")
    th = i18n.t("proj.window_out", field="F", date="D", start="S", end="E")
    assert f"{i18n.t('nav.settings')} (Settings) > {i18n.t('proj.label')}" in th
    assert "Settings" in th                                    # AC-W16
    lang("en")
    assert i18n.t("proj.window_out", field="F", date="D", start="S", end="E").endswith("Settings > Project.")
