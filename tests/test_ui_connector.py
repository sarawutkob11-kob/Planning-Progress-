"""Round 22 T82: 'Open in Database Connector' button on Test Progress (headless, fakes only).

hand_off / default_transport / run_in_worker / info / error are monkeypatched: no pipe, no process.
Fictional applications only (App-A mapped, App-B incomplete mapping, App-C no mapping).
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from conftest import PMO_ACTOR, add_test_user, build_workbook  # noqa: E402
from uat_tracker.config import AlertsConfig, ConnectorConfig, ConnectorMapping  # noqa: E402
from uat_tracker.excel.sheets import TEST_PROGRESS  # noqa: E402
from uat_tracker.services.connector_handoff import ACK_STATUSES, HandoffResult, HandoffTarget, Outcome  # noqa: E402
from uat_tracker.services.importer import run_import  # noqa: E402
from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui.context import Ctx  # noqa: E402
from uat_tracker.ui.main_window import MainWindow  # noqa: E402
from uat_tracker.ui.screens import test_progress as tp_mod  # noqa: E402
from uat_tracker.ui.widgets import QSS  # noqa: E402
from uat_tracker.ui.worker import wait_for_workers  # noqa: E402

D = dt.datetime
TP_ROWS = [
    [1, "App-A", "QA Alpha", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None, None, None],
    [2, "App-B", "QA Bravo", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None, None, None],
    [3, "App-C", "QA Charlie", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None, None, None],
]
CONNECTOR = ConnectorConfig(mappings=(
    ConnectorMapping("app-a", " UAT-Profile", "UAT Checks", "Check App-A "),      # names sent exactly
    ConnectorMapping("App-B", "UAT-Profile", "UAT Checks", "   "),               # incomplete
))
TARGET_A = HandoffTarget(" UAT-Profile", "UAT Checks", "Check App-A ")


@pytest.fixture
def workbook(tmp_path):
    return build_workbook(tmp_path / "Planning Test.xlsx", tp=TP_ROWS)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(QSS)
    return app


def make_win(cfg, repo, connector=CONNECTOR):
    c = dataclasses.replace(cfg, alerts=AlertsConfig(pmo_email="pmo@example.test"), connector=connector)
    run_import(c, repo, editor="t")
    ctx = Ctx(c, repo)
    ctx.actor = PMO_ACTOR
    ctx.as_of = dt.date(2026, 9, 15)
    return MainWindow(ctx, start_sync=False)


@pytest.fixture
def win(qapp, cfg, repo):
    w = make_win(cfg, repo)
    w.navigate("tp")
    yield w
    wait_for_workers()
    w.close()


class Spy:
    def __init__(self, result=None):
        self.calls = []
        self.result = result

    def __call__(self, *a, **kw):
        self.calls.append((a, kw))
        return self.result


@pytest.fixture
def fakes(monkeypatch):
    """hand_off spy + a run_in_worker that runs the job at once (or holds it when hold=True)."""
    state = {"hold": False, "pending": [], "outcome": Outcome.OK}
    hand = Spy()

    def fake_hand_off(target, path, *, transport):
        hand.calls.append((target, path, transport))
        return HandoffResult(state["outcome"], "rid1", False)

    def fake_worker(parent, text, fn, on_done=None, on_error=None, *, name="job"):
        assert name == "connector"
        if state["hold"]:
            state["pending"].append((fn, on_done, on_error))
            return
        on_done(fn())
    info, err = Spy(), Spy()
    monkeypatch.setattr(tp_mod, "hand_off", fake_hand_off)
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake-transport")
    monkeypatch.setattr(tp_mod, "run_in_worker", fake_worker)
    monkeypatch.setattr(tp_mod, "info", info)
    monkeypatch.setattr(tp_mod, "error", err)
    state.update(hand=hand, info=info, error=err)
    return state


def select(scr, item_id):
    row = next(i for i, r in enumerate(scr.rows) if r["id"] == item_id)
    scr.table.selectRow(row)


def test_button_position_and_text(win):
    scr = win.screens["tp"]
    top = scr.lay.itemAt(0).layout()
    widgets = [top.itemAt(i).widget() for i in range(top.count())]
    assert widgets.index(scr.form_btn) + 1 == widgets.index(scr.conn_btn) == widgets.index(scr.up_btn) - 1
    assert scr.conn_btn.text() == "Open in Database Connector"
    win.th_btn.click()
    assert scr.conn_btn.text() == "เปิดใน Database Connector"
    win.en_btn.click()
    assert scr.conn_btn.text() == "Open in Database Connector"


def test_no_selection_disabled(win, fakes):
    scr = win.screens["tp"]
    scr.table.clearSelection()
    assert not scr.conn_btn.isEnabled()
    assert scr.conn_btn.toolTip() == i18n.t("tp.select")
    scr._open_connector()
    assert fakes["hand"].calls == []


@pytest.mark.parametrize("item_id,app", [("TP-2", "App-B"), ("TP-3", "App-C")])
def test_no_or_incomplete_mapping_disabled(win, fakes, item_id, app):
    scr = win.screens["tp"]
    select(scr, item_id)
    assert not scr.conn_btn.isEnabled()
    assert app in scr.conn_btn.toolTip()
    scr._open_connector()
    assert fakes["hand"].calls == []


def test_mapped_row_sends_its_own_names(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-3")
    select(scr, "TP-1")
    assert scr.conn_btn.isEnabled()
    assert "Check App-A" in scr.conn_btn.toolTip()
    scr.conn_btn.click()
    assert fakes["hand"].calls == [(TARGET_A, None, "fake-transport")]
    assert len(fakes["info"].calls) == 1 and fakes["error"].calls == []


def test_selection_change_updates_button(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    assert scr.conn_btn.isEnabled()
    select(scr, "TP-3")
    assert not scr.conn_btn.isEnabled()
    select(scr, "TP-1")
    assert scr.conn_btn.isEnabled()


def test_second_click_while_running_ignored(win, fakes):
    scr = win.screens["tp"]
    fakes["hold"] = True
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert not scr.conn_btn.isEnabled()
    scr._open_connector()                                   # even a stale signal does nothing
    assert len(fakes["pending"]) == 1
    fn, done, _ = fakes["pending"].pop()
    done(fn())
    assert len(fakes["hand"].calls) == 1 and scr.conn_btn.isEnabled()
    scr.conn_btn.click()
    _, _, failed = fakes["pending"].pop()
    failed(RuntimeError("secret detail"))
    assert scr.conn_btn.isEnabled()
    msg = fakes["error"].calls[-1][0][1]
    assert msg == i18n.t("conn.error") and "secret" not in msg


@pytest.mark.parametrize("outcome", list(Outcome))
def test_each_outcome_message_and_no_data_change(win, fakes, outcome, cfg, monkeypatch):
    scr = win.screens["tp"]
    repo = win.ctx.repo
    refreshed = Spy()
    monkeypatch.setattr(win.ctx, "refresh_all", refreshed)
    before = (repo.load_items(TEST_PROGRESS), repo.all_pending(),
              hashlib.sha256(cfg.excel_path.read_bytes()).hexdigest())
    fakes["outcome"] = outcome
    select(scr, "TP-1")
    scr.conn_btn.click()
    expected = i18n.t(f"conn.{outcome.value}", profile=TARGET_A.profile_name, group=TARGET_A.group_name,
                      script=TARGET_A.script_name)
    box = fakes["info"] if outcome is Outcome.OK else fakes["error"]
    other = fakes["error"] if outcome is Outcome.OK else fakes["info"]
    assert box.calls[-1][0][1] == expected and other.calls == []
    after = (repo.load_items(TEST_PROGRESS), repo.all_pending(),
             hashlib.sha256(cfg.excel_path.read_bytes()).hexdigest())
    assert after == before and refreshed.calls == []


def test_ack_messages_distinct_on_screen(win, fakes):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    for s in ACK_STATUSES:
        fakes["outcome"] = Outcome(s)
        scr.conn_btn.click()
    shown = [c[0][1] for c in fakes["info"].calls + fakes["error"].calls]
    assert len(set(shown)) == len(ACK_STATUSES)


@pytest.mark.parametrize("role", ["Admin", "PMO", "QA", "User BU/PM"])
def test_every_role_can_use_it(win, fakes, role):
    win.ctx.actor = add_test_user(win.ctx.repo, f"{role.split()[0].lower()}1@example.test", role)
    win.refresh_current()
    scr = win.screens["tp"]
    select(scr, "TP-1")
    assert scr.conn_btn.isVisibleTo(win) and scr.conn_btn.isEnabled()
    scr.conn_btn.click()
    assert len(fakes["hand"].calls) == 1


def test_no_connector_section(qapp, cfg, repo, fakes):
    w = make_win(cfg, repo, connector=ConnectorConfig())
    try:
        w.navigate("tp")
        scr = w.screens["tp"]
        select(scr, "TP-1")
        assert not scr.conn_btn.isEnabled()
        scr._open_connector()
        assert fakes["hand"].calls == []
    finally:
        w.close()
