"""Round 23 T95 (UI part): Test Progress button / info line / Change group with app.db, and GroupPickerDialog.

ctx.app = SimpleNamespace(appdb=AppDb(tmp_path / "app.db"), ...) turns on the Round 23 rules. hand_off /
default_transport / run_in_worker / info / error / GroupPickerDialog / QFileDialog are faked: no pipe, no
process, no real Database Connector, no registry, no Excel COM. Fictional names only.
AC-G6..G13, G16, G18..G23, G25, G26.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QDialog  # noqa: E402

from conftest import PMO_ACTOR, add_test_user, build_workbook  # noqa: E402
from uat_tracker.config import AlertsConfig, ConnectorConfig, ConnectorMapping  # noqa: E402
from uat_tracker.excel.sheets import TEST_PROGRESS  # noqa: E402
from uat_tracker.services.connector_groups import ConnectorGroup  # noqa: E402
from uat_tracker.services.connector_handoff import (ACK_STATUSES, HandoffResult, HandoffTarget,  # noqa: E402
                                                    Outcome, lookup_key, message_key)
from uat_tracker.services.importer import run_import  # noqa: E402
from uat_tracker.storage.app_db import CONNECTOR_PATH_KEY, AppDb  # noqa: E402
from uat_tracker.ui import connector_dialog as cd_mod  # noqa: E402
from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui.connector_dialog import SECONDARY_ROLE, GroupPickerDialog  # noqa: E402
from uat_tracker.ui.context import Ctx  # noqa: E402
from uat_tracker.ui.main_window import MainWindow  # noqa: E402
from uat_tracker.ui.screens import test_progress as tp_mod  # noqa: E402
from uat_tracker.ui.widgets import QSS  # noqa: E402
from uat_tracker.ui.worker import wait_for_workers  # noqa: E402

D = dt.datetime


def tp_row(no, app):
    return [no, app, "QA Tester", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None, None, None]


TP_ROWS = [tp_row(1, "App-A"), tp_row(2, "App-B"), tp_row(3, "App-C"), tp_row(4, "App  Delta\nPhase 1"),
           tp_row(5, "App-D")]
CONNECTOR = ConnectorConfig(mappings=(
    ConnectorMapping("app-b", " UAT-Profile", "UAT Checks", "Check App-B "),     # config.toml fallback
    ConnectorMapping("App-D", "UAT-Profile", "UAT Checks", "   "),               # incomplete = none
))
TARGET_B = HandoffTarget(" UAT-Profile", "UAT Checks", "Check App-B ")
GROUPS = {"version": 1, "groups": [
    {"name": "Daily Jobs", "profile": "UAT-Profile", "scripts": [{"name": "s1", "query": "SELECT 1"}]},
    {"name": "App-C", "profile": "UAT-Profile", "scripts": [{"name": "a"}, {"name": "b"}]},
    {"name": "App-C", "profile": "Second-Profile", "scripts": []},
    {"name": "Checks for App-A", "profile": " Spaced Profile ", "scripts": [{}, {}, {}]},
]}


@pytest.fixture
def workbook(tmp_path):
    return build_workbook(tmp_path / "Planning Test.xlsx", tp=TP_ROWS)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(QSS)
    return app


@pytest.fixture
def appdb(tmp_path):
    db = AppDb(tmp_path / "pc" / "app.db")
    yield db
    db.close()


def fake_app(appdb):
    """Enough of AppController for MainWindow (no projects in app.db -> manager)."""
    return SimpleNamespace(appdb=appdb, visible_projects=lambda: [], base=None,
                           person=SimpleNamespace(email=PMO_ACTOR.email), restart_sync=lambda: None)


def make_win(cfg, repo, appdb, connector=CONNECTOR):
    c = dataclasses.replace(cfg, alerts=AlertsConfig(pmo_email="pmo@example.test"), connector=connector)
    run_import(c, repo, editor="t")
    ctx = Ctx(c, repo)
    ctx.actor = PMO_ACTOR
    ctx.as_of = dt.date(2026, 9, 15)
    ctx.app = fake_app(appdb)
    return MainWindow(ctx, start_sync=False)


@pytest.fixture
def win(qapp, cfg, repo, appdb):
    w = make_win(cfg, repo, appdb)
    w.navigate("tp")
    yield w
    wait_for_workers()
    w.close()
    i18n.set_lang("en")


class Spy:
    def __init__(self):
        self.calls = []

    def __call__(self, *a, **kw):
        self.calls.append((a, kw))


class FakePicker:
    """Stands in for GroupPickerDialog on the screen: records how it was opened, returns the scripted answer."""
    made: list["FakePicker"] = []
    result = QDialog.Accepted
    choice: ConnectorGroup | None = ConnectorGroup("UAT-Profile", "Daily Jobs", 1)

    def __init__(self, appdb, conn, application, current=None, parent=None):
        self.args = (appdb, conn, application, current, parent)
        self.execs = 0
        FakePicker.made.append(self)

    def exec(self):
        self.execs += 1
        return self.result

    def selected(self):
        return self.choice


@pytest.fixture
def fakes(monkeypatch):
    state = {"hold": False, "pending": [], "outcome": Outcome.OK}
    hand = []

    def fake_hand_off(target, path, *, transport):
        hand.append((target, path, transport))
        return HandoffResult(state["outcome"], "rid1", False)

    def fake_worker(parent, text, fn, on_done=None, on_error=None, *, name="job"):
        assert name == "connector"
        if state["hold"]:
            state["pending"].append((fn, on_done, on_error))
            return
        on_done(fn())
    info, err = Spy(), Spy()
    FakePicker.made = []
    FakePicker.result = QDialog.Accepted
    FakePicker.choice = ConnectorGroup("UAT-Profile", "Daily Jobs", 1)
    monkeypatch.setattr(tp_mod, "hand_off", fake_hand_off)
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake-transport")
    monkeypatch.setattr(tp_mod, "run_in_worker", fake_worker)
    monkeypatch.setattr(tp_mod, "info", info)
    monkeypatch.setattr(tp_mod, "error", err)
    monkeypatch.setattr(tp_mod, "GroupPickerDialog", FakePicker)
    state.update(hand=hand, info=info, error=err, picker=FakePicker)
    return state


def select(scr, item_id):
    row = next(i for i, r in enumerate(scr.rows) if r["id"] == item_id)
    scr.table.selectRow(row)


def mapping_rows(appdb):
    return [tuple(r) for r in appdb.conn.execute("SELECT * FROM connector_group ORDER BY app_key")]


def make_exe(folder, groups=GROUPS):
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / "DatabaseConnector.exe"
    exe.write_bytes(b"")
    if groups is not None:
        (folder / "script_groups.json").write_text(json.dumps(groups), encoding="utf-8")
    return exe


# =========================================================================== AC-G19 button
def test_conn_row_under_top(win):
    scr = win.screens["tp"]
    row = scr.lay.itemAt(1).layout()
    widgets = [row.itemAt(i).widget() for i in range(row.count())]
    assert scr.conn_info in widgets and scr.conn_change_btn in widgets
    assert scr.conn_change_btn.text() == "Change group"


@pytest.mark.parametrize("item_id", ["TP-1", "TP-2", "TP-3", "TP-4", "TP-5"])
def test_enabled_for_any_application_with_or_without_mapping(win, fakes, item_id):
    scr = win.screens["tp"]
    select(scr, item_id)
    assert scr.conn_btn.isEnabled() and scr.conn_change_btn.isEnabled()


@pytest.mark.parametrize("role", ["Admin", "PMO", "QA", "User BU/PM"])
def test_every_role_can_choose_and_send(win, fakes, role):
    win.ctx.actor = add_test_user(win.ctx.repo, f"{role.split()[0].lower()}9@example.test", role)
    win.refresh_current()
    scr = win.screens["tp"]
    select(scr, "TP-3")                                          # no mapping anywhere
    assert scr.conn_btn.isVisibleTo(win) and scr.conn_btn.isEnabled()
    assert scr.conn_change_btn.isVisibleTo(win) and scr.conn_change_btn.isEnabled()
    scr.conn_btn.click()
    assert len(fakes["picker"].made) == 1 and len(fakes["hand"]) == 1
    assert win.ctx.app.appdb.connector_group(lookup_key("App-C")) == ("UAT-Profile", "Daily Jobs")
    scr.conn_change_btn.click()
    assert len(fakes["picker"].made) == 2 and len(fakes["hand"]) == 2


def test_no_selection_disabled_tooltip_and_blank_line(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    scr.table.clearSelection()
    assert not scr.conn_btn.isEnabled() and scr.conn_btn.toolTip() == i18n.t("tp.select")
    assert scr.conn_info.text() == "" and not scr.conn_change_btn.isEnabled()
    scr._open_connector()
    scr._change_group()
    assert fakes["picker"].made == [] and fakes["hand"] == []


def test_blank_application_disabled(qapp, cfg, repo, appdb, fakes, monkeypatch):
    w = make_win(cfg, repo, appdb)
    try:
        w.navigate("tp")
        scr = w.screens["tp"]
        select(scr, "TP-1")
        monkeypatch.setitem(scr._items["TP-1"], "application", "  \n ")      # blank application cell
        scr._update_conn_btn()
        assert not scr.conn_btn.isEnabled() and scr.conn_btn.toolTip() == i18n.t("tp.select")
        assert scr.conn_info.text() == "" and not scr.conn_change_btn.isEnabled()
        scr._open_connector()
        assert fakes["picker"].made == [] and fakes["hand"] == []
    finally:
        w.close()


def test_running_blocks_second_press_and_change_group(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "P", "G")
    fakes["hold"] = True
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert not scr.conn_btn.isEnabled() and not scr.conn_change_btn.isEnabled()
    scr._open_connector()
    scr._change_group()
    assert len(fakes["pending"]) == 1 and fakes["picker"].made == []
    fn, done, _ = fakes["pending"].pop()
    done(fn())
    assert scr.conn_btn.isEnabled() and scr.conn_change_btn.isEnabled()
    assert len(fakes["hand"]) == 1


# =========================================================================== AC-G20 no mapping -> dialog
def test_no_mapping_opens_dialog_ok_saves_and_sends_once(win, fakes):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    select(scr, "TP-3")
    scr.conn_btn.click()
    [dlg] = fakes["picker"].made
    assert dlg.args[0] is appdb and dlg.args[1] == win.ctx.cfg.connector
    assert dlg.args[2] == "App-C" and dlg.args[3] is None and dlg.execs == 1
    assert mapping_rows(appdb) == [(lookup_key("App-C"), "UAT-Profile", "Daily Jobs")]
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget("UAT-Profile", "Daily Jobs")]
    assert fakes["hand"][0][0].group_only
    assert scr.conn_info.text() == i18n.t("tp.conn_line_group", app="App-C", group="Daily Jobs",
                                          profile="UAT-Profile")


@pytest.mark.parametrize("result,choice", [(QDialog.Rejected, ConnectorGroup("P", "G", 1)),
                                           (QDialog.Accepted, None)])
def test_cancel_or_nothing_chosen_writes_and_sends_nothing(win, fakes, result, choice):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    appdb.set_connector_group(lookup_key("Other"), "P0", "G0")
    before = mapping_rows(appdb)
    fakes["picker"].result, fakes["picker"].choice = result, choice
    select(scr, "TP-3")
    scr.conn_btn.click()
    assert len(fakes["picker"].made) == 1
    assert mapping_rows(appdb) == before and fakes["hand"] == []
    assert fakes["info"].calls == [] and fakes["error"].calls == []
    assert scr.conn_btn.isEnabled()


def test_incomplete_config_mapping_counts_as_none(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-5")
    assert scr.conn_info.text() == i18n.t("tp.conn_line_none", app="App-D")
    assert scr.conn_btn.toolTip() == i18n.t("tp.connector_no_map", app="App-D")
    scr.conn_btn.click()
    assert len(fakes["picker"].made) == 1
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget("UAT-Profile", "Daily Jobs")]


# =========================================================================== AC-G21 / G22 / G6
def test_app_db_mapping_sends_at_once_group_only(win, fakes, tmp_path):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    appdb.set_connector_group(lookup_key(" app-a "), " Spaced Profile ", "Checks for App-A")
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert fakes["picker"].made == []
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget(" Spaced Profile ", "Checks for App-A")]


def test_app_db_beats_config_mapping(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-B"), "UAT-Profile", "Daily Jobs")
    select(scr, "TP-2")
    scr.conn_btn.click()
    assert fakes["picker"].made == []
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget("UAT-Profile", "Daily Jobs")]


def test_config_fallback_round22_no_dialog(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-2")
    assert scr.conn_btn.toolTip() == i18n.t("tp.connector_tip", script=TARGET_B.script_name,
                                            group=TARGET_B.group_name, profile=TARGET_B.profile_name)
    scr.conn_btn.click()
    assert fakes["picker"].made == []
    assert [h[0] for h in fakes["hand"]] == [TARGET_B]
    assert mapping_rows(win.ctx.app.appdb) == []                 # fallback is not imported


class _Conn:
    def __init__(self):
        self.written = []

    def server_is_current_user(self):
        return True

    def allow_foreground(self):
        pass

    def write(self, data):
        self.written.append(data)

    def read(self, max_bytes, timeout_s):
        rid = json.loads(self.written[-1])["request_id"]
        return json.dumps({"request_id": rid, "status": "ok"}).encode()

    def close(self):
        pass


@pytest.fixture
def real_hand_off(win, monkeypatch, fakes):
    """Real hand_off / encode_request over a fake transport (no pipe, no process)."""
    from uat_tracker.services import connector_handoff as ch
    conn = _Conn()
    monkeypatch.setattr(tp_mod, "hand_off", ch.hand_off)
    monkeypatch.setattr(tp_mod, "default_transport", lambda: SimpleNamespace(connect=lambda timeout_s: conn))
    monkeypatch.setattr(ch.subprocess, "Popen", Spy())
    return conn


def test_request_bytes_group_only_four_fields(win, real_hand_off):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), " Spaced Profile ", "Checks for App-A")
    select(scr, "TP-1")
    scr.conn_btn.click()
    [data] = real_hand_off.written
    msg = json.loads(data)
    assert list(msg) == ["version", "request_id", "profile_name", "group_name"]
    assert msg["version"] == 1 and msg["profile_name"] == " Spaced Profile " \
        and msg["group_name"] == "Checks for App-A"
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", msg["request_id"])
    for bad in (b"query", b"SELECT", b"password", b"script"):
        assert bad not in data


def test_request_bytes_config_fallback_unchanged(win, real_hand_off):
    scr = win.screens["tp"]
    select(scr, "TP-2")
    scr.conn_btn.click()
    [data] = real_hand_off.written
    rid = json.loads(data)["request_id"]
    assert data == json.dumps({"version": 1, "request_id": rid, "profile_name": " UAT-Profile",
                               "group_name": "UAT Checks", "script_name": "Check App-B "},
                              ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def test_exe_path_from_app_db_wins_over_config(qapp, cfg, repo, appdb, fakes, tmp_path):
    chosen = make_exe(tmp_path / "chosen")
    cfg_exe = make_exe(tmp_path / "cfgexe")
    appdb.set_setting(CONNECTOR_PATH_KEY, str(chosen))
    appdb.set_connector_group(lookup_key("App-A"), "P", "G")
    w = make_win(cfg, repo, appdb, connector=dataclasses.replace(CONNECTOR, connector_path=cfg_exe))
    try:
        w.navigate("tp")
        scr = w.screens["tp"]
        select(scr, "TP-1")
        scr.conn_btn.click()
        select(scr, "TP-2")                                       # config fallback uses the same path
        scr.conn_btn.click()
        assert [h[1] for h in fakes["hand"]] == [chosen, chosen]
        appdb.set_setting(CONNECTOR_PATH_KEY, "   ")
        scr.conn_btn.click()
        assert fakes["hand"][-1][1] == cfg_exe
    finally:
        w.close()


def test_dialog_and_launch_use_same_path(qapp, cfg, repo, appdb, fakes, tmp_path, monkeypatch):
    """The real dialog reads groups from the exe that is then launched (AC-G6)."""
    chosen = make_exe(tmp_path / "chosen", {"groups": [{"name": "Chosen", "profile": "P", "scripts": []}]})
    cfg_exe = make_exe(tmp_path / "cfgexe", {"groups": [{"name": "FromCfg", "profile": "P", "scripts": []}]})
    appdb.set_setting(CONNECTOR_PATH_KEY, str(chosen))
    seen = []

    class AutoPick(GroupPickerDialog):
        def exec(self):
            seen.append([g.group_name for g in self.visible_groups()])
            self.combo.setCurrentIndex(0)
            return QDialog.Accepted
    monkeypatch.setattr(tp_mod, "GroupPickerDialog", AutoPick)
    w = make_win(cfg, repo, appdb, connector=dataclasses.replace(CONNECTOR, connector_path=cfg_exe))
    try:
        w.navigate("tp")
        scr = w.screens["tp"]
        select(scr, "TP-3")
        scr.conn_btn.click()
        assert seen == [["Chosen"]]
        assert fakes["hand"] == [(HandoffTarget("P", "Chosen"), chosen, "fake-transport")]
        assert appdb.connector_group(lookup_key("App-C")) == ("P", "Chosen")
    finally:
        w.close()


# =========================================================================== AC-G23 messages
@pytest.mark.parametrize("outcome", list(Outcome))
def test_group_only_message_for_every_outcome(win, fakes, outcome, tmp_path):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    exe = make_exe(tmp_path / "secret_folder")
    appdb.set_setting(CONNECTOR_PATH_KEY, str(exe))
    appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    fakes["outcome"] = outcome
    select(scr, "TP-1")
    scr.conn_btn.click()
    expected = i18n.t(message_key(outcome, True), profile="UAT-Profile", group="Daily Jobs", script="")
    box = fakes["info"] if outcome is Outcome.OK else fakes["error"]
    other = fakes["error"] if outcome is Outcome.OK else fakes["info"]
    assert len(box.calls) == 1 and other.calls == []
    msg = box.calls[0][0][1]
    assert msg == expected
    assert "{" not in msg and "}" not in msg
    assert str(exe) not in msg and "secret_folder" not in msg and "rid1" not in msg
    assert "SELECT" not in msg and "request_id" not in msg


@pytest.mark.parametrize("status", ACK_STATUSES)
def test_group_only_ack_messages_text(win, fakes, status):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    fakes["outcome"] = Outcome(status)
    select(scr, "TP-1")
    scr.conn_btn.click()
    msg = (fakes["info"].calls + fakes["error"].calls)[0][0][1]
    if status != "busy":
        assert msg == i18n.t(f"conn.group.{status}", profile="UAT-Profile", group="Daily Jobs")
    else:
        assert msg == i18n.t("conn.busy", profile="UAT-Profile", group="Daily Jobs", script="")
    if status in ("ok", "not_found", "ambiguous", "profile_mismatch"):
        assert "Daily Jobs" in msg and "UAT-Profile" in msg
    if status == "ok":
        assert "Run Group" in msg and "Connect" in msg
    if status == "not_found":
        assert "Change group" in msg
    if status == "invalid":
        assert "older version" in msg


def test_group_only_ack_messages_distinct_on_screen(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    select(scr, "TP-1")
    for s in ACK_STATUSES:
        fakes["outcome"] = Outcome(s)
        scr.conn_btn.click()
    shown = [c[0][1] for c in fakes["info"].calls + fakes["error"].calls]
    assert len(shown) == len(ACK_STATUSES) == len(set(shown))


def test_config_fallback_keeps_round22_messages(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-2")
    for s in ACK_STATUSES:
        fakes["outcome"] = Outcome(s)
        scr.conn_btn.click()
    shown = [c[0][1] for c in fakes["info"].calls + fakes["error"].calls]
    assert shown[0] == i18n.t("conn.ok", profile=TARGET_B.profile_name, group=TARGET_B.group_name,
                              script=TARGET_B.script_name)
    assert all(not m.startswith("Database Connector has selected profile") for m in shown)


def test_group_only_message_thai(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    win.th_btn.click()
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert fakes["info"].calls[0][0][1] == i18n.TEXT["conn.group.ok"][1].format(profile="UAT-Profile",
                                                                               group="Daily Jobs")


# =========================================================================== AC-G25 info line
def test_info_line_three_kinds_and_follows_selection(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    win.refresh_current()
    select(scr, "TP-1")
    assert scr.conn_info.text() == "App-A opens group Daily Jobs (profile UAT-Profile)"
    assert scr.conn_btn.toolTip() == i18n.t("tp.connector_tip_group", group="Daily Jobs", profile="UAT-Profile")
    select(scr, "TP-2")
    assert scr.conn_info.text() == i18n.t("tp.conn_line_config", app="App-B", group="UAT Checks",
                                          script="Check App-B ", profile=" UAT-Profile")
    assert "config.toml" in scr.conn_info.text()
    select(scr, "TP-3")
    assert scr.conn_info.text() == i18n.t("tp.conn_line_none", app="App-C")
    assert scr.conn_btn.toolTip() == i18n.t("tp.connector_no_map", app="App-C")
    select(scr, "TP-4")                                           # multi-line cell: first line only
    assert scr.conn_info.text() == i18n.t("tp.conn_line_none", app="App  Delta")
    scr.table.clearSelection()
    assert scr.conn_info.text() == "" and not scr.conn_change_btn.isEnabled()


def test_info_line_thai(win, fakes):
    scr = win.screens["tp"]
    win.ctx.app.appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    win.th_btn.click()
    select(scr, "TP-1")
    assert scr.conn_info.text() == "App-A เปิด group Daily Jobs (profile UAT-Profile)"
    assert scr.conn_change_btn.text() == i18n.TEXT["tp.conn_change"][1]
    win.en_btn.click()
    assert scr.conn_change_btn.text() == "Change group"


def test_mapping_found_from_other_project_same_pc(qapp, cfg, repo, appdb, fakes, tmp_path):
    """AC-G16: a choice saved for " app-a " (another project) is used for App-A here."""
    appdb.set_connector_group(lookup_key("  APP-a "), "UAT-Profile", "Daily Jobs")
    w = make_win(cfg, repo, appdb)
    try:
        w.navigate("tp")
        scr = w.screens["tp"]
        select(scr, "TP-1")
        assert scr.conn_info.text() == "App-A opens group Daily Jobs (profile UAT-Profile)"
        scr.conn_btn.click()
        assert fakes["picker"].made == [] and [h[0] for h in fakes["hand"]] == [
            HandoffTarget("UAT-Profile", "Daily Jobs")]
    finally:
        w.close()


# =========================================================================== AC-G26 Change group
def test_change_group_ok_replaces_updates_line_and_sends(win, fakes):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    select(scr, "TP-1")
    fakes["picker"].choice = ConnectorGroup("Second-Profile", "App-C", 0)
    scr.conn_change_btn.click()
    [dlg] = fakes["picker"].made
    assert dlg.args[2] == "App-A" and dlg.args[3] == ("UAT-Profile", "Daily Jobs")
    assert mapping_rows(appdb) == [(lookup_key("App-A"), "Second-Profile", "App-C")]
    assert scr.conn_info.text() == "App-A opens group App-C (profile Second-Profile)"
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget("Second-Profile", "App-C")]


def test_change_group_cancel_keeps_mapping_sends_nothing(win, fakes):
    scr = win.screens["tp"]
    appdb = win.ctx.app.appdb
    appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")
    select(scr, "TP-1")
    line = scr.conn_info.text()
    fakes["picker"].result = QDialog.Rejected
    scr.conn_change_btn.click()
    assert len(fakes["picker"].made) == 1
    assert mapping_rows(appdb) == [(lookup_key("App-A"), "UAT-Profile", "Daily Jobs")]
    assert fakes["hand"] == [] and scr.conn_info.text() == line


def test_change_group_over_config_fallback(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-2")
    scr.conn_change_btn.click()
    [dlg] = fakes["picker"].made
    assert dlg.args[3] == (TARGET_B.profile_name, TARGET_B.group_name)
    assert win.ctx.app.appdb.connector_group(lookup_key("App-B")) == ("UAT-Profile", "Daily Jobs")
    assert [h[0] for h in fakes["hand"]] == [HandoffTarget("UAT-Profile", "Daily Jobs")]
    assert scr.conn_info.text() == "App-B opens group Daily Jobs (profile UAT-Profile)"
    scr.conn_btn.click()                                         # next press: app.db, no dialog
    assert len(fakes["picker"].made) == 1 and fakes["hand"][-1][0] == HandoffTarget("UAT-Profile", "Daily Jobs")


def test_change_group_without_mapping_current_none(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-3")
    scr.conn_change_btn.click()
    assert fakes["picker"].made[0].args[3] is None and len(fakes["hand"]) == 1


def test_second_press_after_ok_no_dialog(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-3")
    scr.conn_btn.click()
    scr.conn_btn.click()
    assert len(fakes["picker"].made) == 1 and len(fakes["hand"]) == 2


# =========================================================================== AC-G18 no project data change
def test_no_project_data_or_config_written(win, fakes, cfg, monkeypatch, tmp_path):
    scr = win.screens["tp"]
    repo = win.ctx.repo
    toml = tmp_path / "config.toml"
    toml.write_text("[connector]\n", encoding="utf-8")
    refreshed = Spy()
    monkeypatch.setattr(win.ctx, "refresh_all", refreshed)

    def snap():
        return (repo.load_items(TEST_PROGRESS), repo.all_pending(),
                hashlib.sha256(cfg.excel_path.read_bytes()).hexdigest(), toml.read_bytes(),
                cfg.excel_path.stat().st_mtime_ns)
    before = snap()
    select(scr, "TP-3")
    scr.conn_btn.click()                                          # dialog OK + save + send
    scr.conn_change_btn.click()                                   # change + send
    select(scr, "TP-2")
    scr.conn_btn.click()                                          # config fallback
    assert snap() == before and refreshed.calls == []
    assert len(fakes["hand"]) == 3


# =========================================================================== GroupPickerDialog (real)
@pytest.fixture
def dlg_env(qapp, appdb, tmp_path):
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


def test_dialog_lists_groups_with_secondary_text(dlg_env):
    d = dlg_env.make()
    assert len(d.findChildren(QComboBox)) == 1 and d.combo.isEditable()
    names = [d.combo.itemText(i) for i in range(d.combo.count())]
    assert names == ["Daily Jobs", "App-C", "App-C", "Checks for App-A"]
    second = [d.combo.model().index(i, 0).data(SECONDARY_ROLE) for i in range(d.combo.count())]
    assert second == ["1 scripts · profile UAT-Profile", "2 scripts · profile UAT-Profile",
                      "0 scripts · profile Second-Profile", "3 scripts · profile  Spaced Profile "]
    assert [(g.profile_name, g.group_name) for g in d.visible_groups()][1:3] == [
        ("UAT-Profile", "App-C"), ("Second-Profile", "App-C")]
    assert not d.message.isVisibleTo(d)
    assert d.windowTitle() == i18n.t("conn.pick_title")


def test_dialog_preselect_exact_first_in_file(dlg_env):
    d = dlg_env.make("app-c")
    assert d.selected() == ConnectorGroup("UAT-Profile", "App-C", 2)
    assert d.ok_btn.isEnabled() and d.combo.currentText() == "App-C"
    assert d.detail.text() == "2 scripts · profile UAT-Profile"


def test_dialog_preselect_containment(dlg_env):
    d = dlg_env.make("App-A")
    assert d.selected() == ConnectorGroup(" Spaced Profile ", "Checks for App-A", 3)


def test_dialog_no_preselect_ok_disabled_until_chosen(dlg_env):
    d = dlg_env.make("Zulu")
    assert d.selected() is None and not d.ok_btn.isEnabled()
    assert d.combo.currentText() == ""
    d.combo.setCurrentIndex(0)
    assert d.selected() == ConnectorGroup("UAT-Profile", "Daily Jobs", 1) and d.ok_btn.isEnabled()


def test_dialog_current_mapping_preselected(dlg_env):
    d = dlg_env.make("App-C", current=("Second-Profile", "App-C"))
    assert d.selected() == ConnectorGroup("Second-Profile", "App-C", 0)
    d = dlg_env.make("App-C", current=("Gone", "Removed"))
    assert d.selected() == ConnectorGroup("UAT-Profile", "App-C", 2)


def test_filter_by_set_filter(dlg_env):
    d = dlg_env.make("Zulu")
    d.set_filter("APP-")
    assert [g.group_name for g in d.visible_groups()] == ["App-C", "App-C", "Checks for App-A"]
    assert d.combo.currentText() == "APP-"                       # typed text kept
    assert d.selected() is None and not d.ok_btn.isEnabled()      # half-typed is not a choice
    d.set_filter("zzz")
    assert d.visible_groups() == [] and d.selected() is None and not d.ok_btn.isEnabled()
    d.set_filter("")
    assert len(d.visible_groups()) == 4


def test_filter_by_typing_then_choose_from_list(dlg_env):
    d = dlg_env.make("App-C")
    assert d.ok_btn.isEnabled()                                   # pre-selected
    le = d.combo.lineEdit()
    le.selectAll()
    QTest.keyClicks(le, "daily")
    assert le.text() == "daily"
    assert [g.group_name for g in d.visible_groups()] == ["Daily Jobs"]
    assert d.selected() is None and not d.ok_btn.isEnabled() and d.detail.text() == ""
    d.combo.showPopup()                                           # picked from the list
    view = d.combo.view()
    view.setCurrentIndex(view.model().index(0, 0))
    QTest.keyClick(view, Qt.Key_Return)
    assert le.text() == "Daily Jobs"
    assert d.selected() == ConnectorGroup("UAT-Profile", "Daily Jobs", 1) and d.ok_btn.isEnabled()


def test_filter_activated_from_popup_selects(dlg_env):
    d = dlg_env.make("Zulu")
    le = d.combo.lineEdit()
    QTest.keyClicks(le, "checks")
    assert [g.group_name for g in d.visible_groups()] == ["Checks for App-A"]
    d.combo.showPopup()
    view = d.combo.view()
    idx = view.model().index(0, 0)
    view.setCurrentIndex(idx)
    QTest.keyClick(view, Qt.Key_Return)
    assert d.combo.currentText() == "Checks for App-A"
    assert d.selected() == ConnectorGroup(" Spaced Profile ", "Checks for App-A", 3) and d.ok_btn.isEnabled()


def test_typed_full_name_selected_consistent(dlg_env):
    d = dlg_env.make("Zulu")
    QTest.keyClicks(d.combo.lineEdit(), "Daily Jobs")
    g = d.selected()
    assert d.ok_btn.isEnabled() is (g is not None)
    if g is not None:
        assert g.group_name == d.combo.lineEdit().text()


def test_typing_after_preselect_disables_ok(dlg_env):
    d = dlg_env.make("App-C")
    QTest.keyClicks(d.combo.lineEdit(), "x")                     # "App-Cx" no longer a group name
    assert d.selected() is None and not d.ok_btn.isEnabled()


@pytest.mark.parametrize("setup,key", [("no_path", "conn.pick_missing"), ("path_not_found", "conn.pick_missing"),
                                       ("no_file", "conn.pick_missing"), ("unreadable", "conn.pick_unreadable"),
                                       ("empty", "conn.pick_empty")])
def test_dialog_status_messages(qapp, appdb, tmp_path, setup, key):
    folder = tmp_path / "c"
    if setup == "path_not_found":
        appdb.set_setting(CONNECTOR_PATH_KEY, str(folder / "Missing.exe"))
    elif setup == "no_file":
        appdb.set_setting(CONNECTOR_PATH_KEY, str(make_exe(folder, None)))
    elif setup == "unreadable":
        exe = make_exe(folder, None)
        (folder / "script_groups.json").write_bytes(b'{"groups": "SELECT secret FROM t"')
        appdb.set_setting(CONNECTOR_PATH_KEY, str(exe))
    elif setup == "empty":
        appdb.set_setting(CONNECTOR_PATH_KEY, str(make_exe(folder, {"version": 1, "groups": []})))
    d = GroupPickerDialog(appdb, ConnectorConfig(), "App-C")
    try:
        assert d.message.isVisibleTo(d) and d.message.text() == i18n.t(key)
        assert d.combo.count() == 0 and d.selected() is None and not d.ok_btn.isEnabled()
        assert d.browse_btn.isEnabled() and d.cancel_btn.isEnabled()
        assert str(tmp_path) not in d.message.text() and "SELECT" not in d.message.text()
        assert appdb.connector_group(lookup_key("App-C")) is None
    finally:
        d.deleteLater()


def test_browse_saves_path_and_reloads(qapp, appdb, tmp_path, monkeypatch):
    exe = make_exe(tmp_path / "picked")
    calls = []

    def fake_open(parent, title, folder, flt):
        calls.append((title, flt))
        return str(exe), flt
    monkeypatch.setattr(cd_mod.QFileDialog, "getOpenFileName", staticmethod(fake_open))
    d = GroupPickerDialog(appdb, ConnectorConfig(), "App-C")
    try:
        assert d.message.text() == i18n.t("conn.pick_missing") and not d.ok_btn.isEnabled()
        d.browse_btn.click()
        assert calls == [(i18n.t("conn.pick_browse_title"), "DatabaseConnector (*.exe)")]
        assert appdb.get_setting(CONNECTOR_PATH_KEY) == str(exe)
        assert d.combo.count() == 4 and not d.message.isVisibleTo(d)
        assert d.selected() == ConnectorGroup("UAT-Profile", "App-C", 2) and d.ok_btn.isEnabled()
        d.reject()                                                # AC-G13: path stays, no mapping
        assert appdb.get_setting(CONNECTOR_PATH_KEY) == str(exe)
        assert mapping_rows(appdb) == []
    finally:
        d.deleteLater()


def test_browse_cancelled_changes_nothing(qapp, appdb, tmp_path, monkeypatch):
    monkeypatch.setattr(cd_mod.QFileDialog, "getOpenFileName", staticmethod(lambda *a: ("", "")))
    d = GroupPickerDialog(appdb, ConnectorConfig(), "App-C")
    try:
        d.browse_btn.click()
        assert appdb.get_setting(CONNECTOR_PATH_KEY) is None
        assert d.message.text() == i18n.t("conn.pick_missing")
    finally:
        d.deleteLater()


def test_browse_from_unreadable_to_good(qapp, appdb, tmp_path, monkeypatch):
    bad = make_exe(tmp_path / "bad", None)
    (bad.parent / "script_groups.json").write_bytes(b"{")
    good = make_exe(tmp_path / "good")
    appdb.set_setting(CONNECTOR_PATH_KEY, str(bad))
    monkeypatch.setattr(cd_mod.QFileDialog, "getOpenFileName", staticmethod(lambda *a: (str(good), "")))
    d = GroupPickerDialog(appdb, ConnectorConfig(), "Zulu")
    try:
        assert d.message.text() == i18n.t("conn.pick_unreadable")
        d.browse_btn.click()
        assert d.combo.count() == 4 and not d.message.isVisibleTo(d)
        assert d.selected() is None and not d.ok_btn.isEnabled()      # "Zulu": nothing pre-selected
    finally:
        d.deleteLater()


def test_dialog_config_path_used_when_no_app_db_path(qapp, appdb, tmp_path):
    exe = make_exe(tmp_path / "cfg", {"groups": [{"name": "FromCfg", "profile": "P", "scripts": []}]})
    d = GroupPickerDialog(appdb, ConnectorConfig(connector_path=exe), "Zulu")
    try:
        assert [g.group_name for g in d.visible_groups()] == ["FromCfg"]
    finally:
        d.deleteLater()


def test_dialog_ok_cancel_never_write_mapping(dlg_env):
    for action in ("accept", "reject", "close"):
        d = dlg_env.make("App-C", current=("UAT-Profile", "Daily Jobs"))
        getattr(d, action)()
        assert mapping_rows(dlg_env.appdb) == []
    assert d.result() == QDialog.Rejected


def test_dialog_ok_button_accepts(dlg_env):
    d = dlg_env.make("App-C")
    d.ok_btn.click()
    assert d.result() == QDialog.Accepted
    d = dlg_env.make("App-C")
    d.cancel_btn.click()
    assert d.result() == QDialog.Rejected


def test_dialog_does_not_change_script_groups_file(dlg_env):
    f = dlg_env.exe.parent / "script_groups.json"
    before = (f.read_bytes(), f.stat().st_mtime_ns)
    d = dlg_env.make()
    d.reload()
    d.set_filter("app")
    assert (f.read_bytes(), f.stat().st_mtime_ns) == before


def test_dialog_thai_texts(dlg_env):
    i18n.set_lang("th")
    try:
        d = dlg_env.make("App-C")
        assert d.windowTitle() == i18n.TEXT["conn.pick_title"][1]
        assert d.detail.text() == "2 scripts · profile UAT-Profile"
    finally:
        i18n.set_lang("en")
