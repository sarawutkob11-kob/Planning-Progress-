"""QA for T103 (review "Code Review — 2026-12-11" 🟢 items): filter without deprecated invalidateFilter,
app.db errors in the Connector flow, plain-text names, Excel path compare, ctx.restart_own_sync.

Fictional data only; everything in tmp_path; no real Connector, pipe, Excel or thread.
"""

from __future__ import annotations

import dataclasses
import os
import sqlite3
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QSortFilterProxyModel, Qt  # noqa: E402

from conftest import build_workbook  # noqa: E402
from test_sync_b2 import _same, screen_msgs, single, sync_env  # noqa: E402,F401 - pytest fixtures
from test_ui_connector_group import (GROUPS, TP_ROWS, appdb, fakes, make_exe, make_win, qapp,  # noqa: E402,F401
                                     select, tp_row)
from uat_tracker.config import ConnectorConfig  # noqa: E402
from uat_tracker.services.connector_groups import ConnectorGroup  # noqa: E402
from uat_tracker.storage.app_db import CONNECTOR_PATH_KEY  # noqa: E402
from uat_tracker.ui import connector_dialog as cd_mod  # noqa: E402
from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui.connector_dialog import GroupPickerDialog, _GroupFilter  # noqa: E402
from uat_tracker.ui.context import Ctx  # noqa: E402
from uat_tracker.ui.screens import settings as set_mod  # noqa: E402
from uat_tracker.ui.screens import test_progress as tp_mod  # noqa: E402
from uat_tracker.ui.worker import wait_for_workers  # noqa: E402

BOLD_APP = "<b>Bold App</b>"
ROWS = TP_ROWS + [tp_row(6, BOLD_APP)]
LOCKED = sqlite3.OperationalError("database is locked")


@pytest.fixture
def workbook(tmp_path):
    return build_workbook(tmp_path / "Planning Test.xlsx", tp=ROWS)


@pytest.fixture
def win(qapp, cfg, repo, appdb):  # noqa: F811
    w = make_win(cfg, repo, appdb)
    w.navigate("tp")
    yield w
    wait_for_workers()
    w.close()
    i18n.set_lang("en")


def _item_id(scr, application):
    return next(r["id"] for r in scr.rows if scr._items.get(r["id"], {}).get("application") == application)


@pytest.fixture
def dlg_env(qapp, appdb, tmp_path):  # noqa: F811
    exe = make_exe(tmp_path / "conn")
    appdb.set_setting(CONNECTOR_PATH_KEY, str(exe))
    made = []

    def make(application="App-C", current=None, conn=ConnectorConfig()):
        d = GroupPickerDialog(appdb, conn, application, current)
        made.append(d)
        return d
    yield SimpleNamespace(appdb=appdb, exe=exe, make=make)
    for d in made:
        d.deleteLater()


# =========================================================================== filter (invalidateFilter deprecated)

def test_filter_works_without_deprecation_warning_on_installed_pyside(dlg_env):
    import PySide6
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        d = dlg_env.make("Zulu")
        d.set_filter("app")
        assert [g.group_name for g in d.visible_groups()] == ["App-C", "App-C", "Checks for App-A"]
        assert d.combo.lineEdit().text() == "app"
        d.set_filter("DAILY")
        assert [g.group_name for g in d.visible_groups()] == ["Daily Jobs"]
        d.set_filter("nothing like it")
        assert d.visible_groups() == [] and d.selected() is None and not d.ok_btn.isEnabled()
        d.set_filter("")
        assert len(d.visible_groups()) == 4
        d.reload()
        assert len(d.visible_groups()) == 4
    assert PySide6.__version__


def test_filter_uses_begin_end_filter_change_when_available(dlg_env, monkeypatch):
    if not hasattr(QSortFilterProxyModel, "beginFilterChange"):
        pytest.skip("installed PySide6 has no beginFilterChange (fallback is tested below)")
    calls = []
    monkeypatch.setattr(_GroupFilter, "invalidateFilter", lambda self: calls.append("invalidate"))
    d = dlg_env.make("Zulu")
    d.set_filter("check")
    assert calls == []
    assert [g.group_name for g in d.visible_groups()] == ["Checks for App-A"]


def test_filter_fallback_for_older_pyside(dlg_env, monkeypatch):
    """Older PySide6 (no beginFilterChange): invalidateFilter() still filters."""
    def missing(self):
        raise AttributeError("beginFilterChange")
    monkeypatch.setattr(_GroupFilter, "beginFilterChange", property(missing), raising=False)
    with warnings.catch_warnings():                     # deprecated on new Qt: only this fallback uses it
        warnings.simplefilter("ignore", DeprecationWarning)
        d = dlg_env.make("Zulu")
        assert not hasattr(d._proxy, "beginFilterChange")
        d.set_filter("app-c")
        assert [g.group_name for g in d.visible_groups()] == ["App-C", "App-C"]
        d.set_filter("")
    assert len(d.visible_groups()) == 4


# =========================================================================== sqlite3.Error in app.db

def test_browse_locked_app_db_shows_error_and_keeps_dialog(dlg_env, monkeypatch, tmp_path):
    d = dlg_env.make("App-C")
    other = make_exe(tmp_path / "other", groups={"version": 1, "groups": []})
    monkeypatch.setattr(cd_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (str(other), ""))
    shown = []
    monkeypatch.setattr(cd_mod, "error", lambda parent, msg: shown.append((parent, msg)))

    def locked(key, value):
        raise LOCKED
    monkeypatch.setattr(dlg_env.appdb, "set_setting", locked)
    reloads = []
    monkeypatch.setattr(d, "reload", lambda: reloads.append(1))
    d._browse()                                          # must not raise out of the slot
    assert shown == [(d, i18n.t("conn.db_error"))]
    assert reloads == []
    assert d.selected() == ConnectorGroup("UAT-Profile", "App-C", 2)   # list unchanged, still usable
    assert dlg_env.appdb.get_setting(CONNECTOR_PATH_KEY) == str(dlg_env.exe)


def test_browse_other_errors_are_not_swallowed(dlg_env, monkeypatch, tmp_path):
    d = dlg_env.make("App-C")
    monkeypatch.setattr(cd_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (str(tmp_path / "x.exe"), ""))
    monkeypatch.setattr(dlg_env.appdb, "set_setting", lambda *a: (_ for _ in ()).throw(ValueError("bug")))
    with pytest.raises(ValueError):
        d._browse()


def test_send_locked_app_db_read_shows_error_buttons_not_stuck(win, fakes, monkeypatch):  # noqa: F811
    scr = win.screens["tp"]
    appdb = scr._appdb()
    appdb.set_connector_group("app-c", "UAT-Profile", "App-C")
    select(scr, _item_id(scr, "App-C"))
    real_get = appdb.get_setting

    def get_setting(key):
        if key == CONNECTOR_PATH_KEY:
            raise LOCKED
        return real_get(key)
    monkeypatch.setattr(appdb, "get_setting", get_setting)
    scr._open_connector()
    assert fakes["hand"] == [], "nothing may be sent when the exe path could not be read"
    assert [c[0][1] for c in fakes["error"].calls] == [i18n.t("conn.db_error")]
    assert scr._conn_running is False
    assert scr.conn_btn.isEnabled() and scr.conn_change_btn.isEnabled()
    # app.db free again -> the next press works
    monkeypatch.setattr(appdb, "get_setting", real_get)
    scr._open_connector()
    assert len(fakes["hand"]) == 1 and fakes["hand"][0][0].group_name == "App-C"
    assert scr.conn_btn.isEnabled()


def test_pick_and_send_locked_app_db_write_sends_nothing(win, fakes, monkeypatch):  # noqa: F811
    scr = win.screens["tp"]
    appdb = scr._appdb()
    select(scr, _item_id(scr, "App-C"))                  # no mapping yet -> picker -> OK -> save -> send

    def locked(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(appdb, "set_connector_group", locked)
    scr._open_connector()
    assert len(fakes["picker"].made) == 1
    assert fakes["hand"] == []
    assert [c[0][1] for c in fakes["error"].calls] == [i18n.t("conn.db_error")]
    assert scr._conn_running is False and scr.conn_btn.isEnabled() and scr.conn_change_btn.isEnabled()
    assert appdb.connector_group("app-c") is None


def test_change_group_locked_app_db_keeps_old_mapping(win, fakes, monkeypatch):  # noqa: F811
    scr = win.screens["tp"]
    appdb = scr._appdb()
    appdb.set_connector_group("app-c", "UAT-Profile", "App-C")
    select(scr, _item_id(scr, "App-C"))
    monkeypatch.setattr(appdb, "set_connector_group",
                        lambda *a, **k: (_ for _ in ()).throw(sqlite3.DatabaseError("disk I/O error")))
    scr._change_group()
    assert fakes["hand"] == []
    assert [c[0][1] for c in fakes["error"].calls] == [i18n.t("conn.db_error")]
    assert scr.conn_btn.isEnabled()


@pytest.mark.parametrize("key", ["conn.db_error"])
def test_db_error_text_en_th(key):
    en, th = i18n.TEXT[key]
    assert en.strip() and th.strip() and en != th
    assert "{" not in en and "{" not in th


# =========================================================================== PlainText names

def test_info_line_shows_markup_in_application_name_literally(win, fakes):  # noqa: F811
    scr = win.screens["tp"]
    assert scr.conn_info.textFormat() == Qt.PlainText
    select(scr, _item_id(scr, BOLD_APP))
    assert BOLD_APP in scr.conn_info.text()
    scr._appdb().set_connector_group("<b>bold app</b>", "<i>Prof</i>", "<u>Grp</u>")
    scr._update_conn_btn()
    text = scr.conn_info.text()
    assert "<i>Prof</i>" in text and "<u>Grp</u>" in text and BOLD_APP in text
    assert scr.conn_info.textFormat() == Qt.PlainText


def test_dialog_labels_plain_text(qapp, appdb, tmp_path):  # noqa: F811
    groups = {"version": 1, "groups": [{"name": "<i>Grp</i>", "profile": "<b>Prof</b>", "scripts": [{}]}]}
    exe = make_exe(tmp_path / "conn", groups=groups)
    appdb.set_setting(CONNECTOR_PATH_KEY, str(exe))
    d = GroupPickerDialog(appdb, ConnectorConfig(), BOLD_APP)
    try:
        for lab in (d.title, d.detail, d.message):
            assert lab.textFormat() == Qt.PlainText
        assert BOLD_APP in d.title.text()
        d.combo.setCurrentIndex(0)
        assert d.selected() == ConnectorGroup("<b>Prof</b>", "<i>Grp</i>", 1)
        assert "<b>Prof</b>" in d.detail.text()
    finally:
        d.deleteLater()


# =========================================================================== _same_path

@pytest.mark.parametrize("text, path, same", [
    ("C:/Data/Plan One.xlsx", Path(r"C:\Data\Plan One.xlsx"), True),
    (r"c:\data\PLAN ONE.XLSX", Path(r"C:\Data\Plan One.xlsx"), os.name == "nt"),
    ("C:/Data/./sub/../Plan One.xlsx", Path(r"C:\Data\Plan One.xlsx"), True),
    ("C:/Data/Plan Two.xlsx", Path(r"C:\Data\Plan One.xlsx"), False),
    ("C:/Data/Plan One.xlsx", None, False),
])
def test_same_path(text, path, same):
    assert set_mod._same_path(text, path) is same


def test_same_path_relative_against_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert set_mod._same_path("Plan.xlsx", tmp_path / "Plan.xlsx")
    assert set_mod._same_path(str(tmp_path / "Plan.xlsx"), Path("Plan.xlsx"))


@pytest.mark.parametrize("variant", ["slashes", "case"])
def test_settings_same_file_other_spelling_no_restart(single, variant):  # noqa: F811
    p1 = Path(single.ctx.cfg.excel_path)
    text = str(p1).replace("\\", "/") if variant == "slashes" else str(p1).swapcase()
    if variant == "case" and os.name != "nt":
        pytest.skip("case-insensitive paths only on Windows")
    restarts = []
    real = single.w.restart_sync
    single.ctx.restart_own_sync = lambda: (restarts.append(1), real())
    single.scr.excel.setText(text)
    single.scr._save()
    wait_for_workers()
    assert restarts == []
    assert len(single.env.started) == 1 and not single.env.started[0].stop_event.is_set()
    assert ("info", i18n.t("set.saved")) in single.shown


def test_settings_really_new_file_still_restarts(single):  # noqa: F811
    restarts = []
    real = single.w.restart_sync
    single.ctx.restart_own_sync = lambda: (restarts.append(1), real())
    single.scr.excel.setText(str(single.p2).replace("\\", "/"))
    single.scr._save()
    wait_for_workers()
    assert restarts == [1]
    assert _same(single.ctx.cfg.excel_path, single.p2)


# =========================================================================== ctx.restart_own_sync

def test_ctx_restart_renamed():
    fields = {f.name for f in dataclasses.fields(Ctx)}
    assert "restart_own_sync" in fields and "restart_sync" not in fields
    src = Path(set_mod.__file__).parents[1]
    for py in src.rglob("*.py"):
        assert "ctx.restart_sync" not in py.read_text(encoding="utf-8"), py


def test_main_window_sets_restart_own_sync(single):  # noqa: F811
    assert single.ctx.restart_own_sync == single.w.restart_sync
