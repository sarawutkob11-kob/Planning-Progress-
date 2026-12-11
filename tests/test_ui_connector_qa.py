"""Round 22 QA (T82): Test Progress connector button with the REAL run_in_worker / hand_off (fake transport).

No real pipe, no real process (subprocess.Popen is replaced), no Connector DB. Fictional names only.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
import os
import threading

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from conftest import PMO_ACTOR, build_workbook  # noqa: E402
from uat_tracker.config import AlertsConfig, ConnectorConfig, ConnectorMapping  # noqa: E402
from uat_tracker.excel.sheets import TEST_PROGRESS  # noqa: E402
from uat_tracker.services import connector_handoff as ch  # noqa: E402
from uat_tracker.services.connector_handoff import (HandoffResult, HandoffTarget, Outcome,  # noqa: E402
                                                    PipeConnectError, PipeNotFound, target_for)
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
    [2, "App  Delta\nPhase 1", "QA Bravo", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None,
     None, None],
    [3, "App-C", "QA Charlie", 10, 5, 0.5, 5, 0, D(2026, 9, 1), D(2026, 9, 30), None, None, None, None, None],
]
CONNECTOR = ConnectorConfig(mappings=(
    ConnectorMapping("APP-A", "UAT-Profile", "UAT Checks", "Check App-A"),
    ConnectorMapping("app delta   phase 1", " UAT-Profile ", "UAT Checks", "Check Delta "),
))
TARGET_A = HandoffTarget("UAT-Profile", "UAT Checks", "Check App-A")
TARGET_D = HandoffTarget(" UAT-Profile ", "UAT Checks", "Check Delta ")


@pytest.fixture
def workbook(tmp_path):
    return build_workbook(tmp_path / "Planning Test.xlsx", tp=TP_ROWS)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(QSS)
    return app


@pytest.fixture
def win(qapp, cfg, repo):
    c = dataclasses.replace(cfg, alerts=AlertsConfig(pmo_email="pmo@example.test"), connector=CONNECTOR)
    run_import(c, repo, editor="t")
    ctx = Ctx(c, repo)
    ctx.actor = PMO_ACTOR
    ctx.as_of = dt.date(2026, 9, 15)
    w = MainWindow(ctx, start_sync=False)
    w.navigate("tp")
    yield w
    wait_for_workers()
    w.close()


class Spy:
    def __init__(self):
        self.calls = []

    def __call__(self, *a, **kw):
        self.calls.append((a, kw))


@pytest.fixture
def boxes(monkeypatch):
    info, err = Spy(), Spy()
    monkeypatch.setattr(tp_mod, "info", info)
    monkeypatch.setattr(tp_mod, "error", err)
    return info, err


@pytest.fixture(autouse=True)
def no_real_process(monkeypatch):
    popen = Spy()
    monkeypatch.setattr(ch.subprocess, "Popen", popen)
    return popen


def select(scr, item_id):
    row = next(i for i, r in enumerate(scr.rows) if r["id"] == item_id)
    scr.table.selectRow(row)


def expected_state(scr):
    """What the button must show for the row really selected in the table."""
    item_id = scr._selected_row_id()
    if item_id is None:
        return False
    return target_for(scr.ctx.cfg.connector, scr._items[item_id]["application"]) is not None


# --------------------------------------------------------------------------- AC-H5 real worker thread
def test_double_click_guard_with_real_worker(win, boxes, monkeypatch):
    scr = win.screens["tp"]
    gate, started = threading.Event(), threading.Event()
    calls = []

    def slow_hand_off(target, path, *, transport):
        calls.append(target)
        started.set()
        assert gate.wait(10)
        return HandoffResult(Outcome.OK, "rid", False)
    monkeypatch.setattr(tp_mod, "hand_off", slow_hand_off)
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake")
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert started.wait(10)
    assert not scr.conn_btn.isEnabled()
    scr.conn_btn.click()                                     # disabled button
    scr._open_connector()                                    # stale / queued signal
    QApplication.processEvents()
    assert len(calls) == 1
    gate.set()
    wait_for_workers()
    assert len(calls) == 1 and calls[0] == TARGET_A
    assert scr.conn_btn.isEnabled() and scr._conn_running is False
    info, err = boxes
    assert len(info.calls) == 1 and err.calls == []
    scr.conn_btn.click()                                     # usable again after it ended
    wait_for_workers()
    assert len(calls) == 2


def test_worker_exception_resets_button_and_hides_detail(win, boxes, monkeypatch):
    scr = win.screens["tp"]

    def boom(target, path, *, transport):
        raise RuntimeError(r"C:\secret\path payload {json}")
    monkeypatch.setattr(tp_mod, "hand_off", boom)
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake")
    select(scr, "TP-1")
    scr.conn_btn.click()
    wait_for_workers()
    info, err = boxes
    assert scr.conn_btn.isEnabled() and info.calls == []
    assert [c[0][1] for c in err.calls] == [i18n.t("conn.error")]


def test_ack_timeout_button_comes_back(win, boxes, monkeypatch):
    scr = win.screens["tp"]
    monkeypatch.setattr(tp_mod, "hand_off", lambda t, p, *, transport: HandoffResult(Outcome.ACK_TIMEOUT, "r", 0))
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake")
    select(scr, "TP-1")
    scr.conn_btn.click()
    wait_for_workers()
    assert scr.conn_btn.isEnabled()
    assert boxes[1].calls[-1][0][1] == i18n.t("conn.ack_timeout")


# --------------------------------------------------------------------------- AC-H3 / AC-H4 selection
def test_multiline_spaced_application_matched(win, boxes, monkeypatch):
    scr = win.screens["tp"]
    sent = []
    monkeypatch.setattr(tp_mod, "hand_off",
                        lambda t, p, *, transport: sent.append(t) or HandoffResult(Outcome.OK, "r", False))
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake")
    select(scr, "TP-2")
    assert scr.conn_btn.isEnabled()
    scr.conn_btn.click()
    wait_for_workers()
    assert sent == [TARGET_D]                                # exact names, of this row only


def test_no_map_tooltip_names_first_line(win):
    scr = win.screens["tp"]
    select(scr, "TP-3")
    assert not scr.conn_btn.isEnabled()
    assert scr.conn_btn.toolTip() == i18n.t("tp.connector_no_map", app="App-C")


def test_button_follows_table_across_search(win):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    assert scr.conn_btn.isEnabled()
    win.search.setText("App-C")
    win._search()
    assert [r["id"] for r in scr.rows] == ["TP-3"]
    assert scr._selected_row_id() != "TP-1"
    assert scr.conn_btn.isEnabled() is expected_state(scr)
    assert not scr.conn_btn.isEnabled()                      # TP-1 is not on screen any more
    win.search.setText("")                                   # clears -> refresh
    win._search()
    assert scr.conn_btn.isEnabled() is expected_state(scr)


def test_button_follows_table_reverse_search(win, boxes, monkeypatch):
    """Selected (unmapped) TP-3 is hidden by the search: the button must match what is highlighted."""
    scr = win.screens["tp"]
    sent = []
    monkeypatch.setattr(tp_mod, "hand_off",
                        lambda t, p, *, transport: sent.append(t) or HandoffResult(Outcome.OK, "r", False))
    monkeypatch.setattr(tp_mod, "default_transport", lambda: "fake")
    select(scr, "TP-3")
    assert not scr.conn_btn.isEnabled()
    win.search.setText("App-A")
    win._search()
    assert [r["id"] for r in scr.rows] == ["TP-1"]
    assert scr.conn_btn.isEnabled() is expected_state(scr)
    scr._open_connector()
    wait_for_workers()
    rid = scr._selected_row_id()
    if rid is None:
        assert sent == []
    else:
        assert rid == "TP-1" and sent == [TARGET_A]


def test_button_follows_table_across_filter(win):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    for k in ("follow", "incomplete", "complete", "all"):
        scr._pick(k)
        assert scr.conn_btn.isEnabled() is expected_state(scr), k
        if "TP-1" not in [r["id"] for r in scr.rows]:
            assert scr._selected_row_id() != "TP-1"


def test_button_after_refresh_all_and_clear(win):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    win.ctx.refresh_all()
    assert scr._selected_row_id() == "TP-1" and scr.conn_btn.isEnabled()
    scr.table.clearSelection()
    assert not scr.conn_btn.isEnabled() and scr.selected == "TP-1"   # stale self.selected not used
    win.ctx.refresh_all()
    assert scr.conn_btn.isEnabled() is expected_state(scr)


def test_language_switch_tooltip(win):
    scr = win.screens["tp"]
    select(scr, "TP-1")
    win.th_btn.click()
    try:
        assert scr.conn_btn.text() == "เปิดใน Database Connector"
        assert scr.conn_btn.isEnabled() is expected_state(scr)
    finally:
        win.en_btn.click()


# --------------------------------------------------------------------------- AC-H10 real hand_off, fake transport
class Conn:
    def __init__(self, reply=None, same_user=True):
        self.reply, self.same_user, self.written = reply, same_user, []

    def server_is_current_user(self):
        return self.same_user

    def allow_foreground(self):
        pass

    def write(self, data):
        self.written.append(data)

    def read(self, max_bytes, timeout_s):
        return self.reply(json.loads(self.written[0])["request_id"]) if callable(self.reply) else self.reply

    def close(self):
        pass


class Transport:
    def __init__(self, *results):
        self.results = list(results)

    def connect(self, timeout_s):
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, BaseException):
            raise r
        return r


def ack(status):
    return lambda rid: json.dumps({"request_id": rid, "status": status}).encode()


SCENARIOS = {
    **{s: (lambda s=s: Transport(Conn(ack(s))), None) for s in
       ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid", "busy")},
    "ack_timeout": (lambda: Transport(Conn(None)), None),
    "bad_reply": (lambda: Transport(Conn(b"not json")), None),
    "untrusted": (lambda: Transport(Conn(ack("ok"), same_user=False)), None),
    "connect_failed": (lambda: Transport(PipeConnectError()), None),
    "no_path": (lambda: Transport(PipeNotFound()), None),
    "path_not_found": (lambda: Transport(PipeNotFound()), "missing"),
    "launch_failed": (lambda: Transport(PipeNotFound()), "exe-fail"),
    "launched_ok": (lambda: Transport(PipeNotFound(), Conn(ack("ok"))), "exe"),
}


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_real_hand_off_changes_no_project_data(win, boxes, monkeypatch, cfg, tmp_path, no_real_process,
                                               caplog, name):
    make, path_kind = SCENARIOS[name]
    path = None
    if path_kind == "missing":
        path = tmp_path / "nowhere" / "DatabaseConnector.exe"
    elif path_kind in ("exe", "exe-fail"):
        path = tmp_path / "conn" / "DatabaseConnector.exe"
        path.parent.mkdir()
        path.write_bytes(b"")
        if path_kind == "exe-fail":
            def fail(*a, **kw):
                raise PermissionError("denied")
            monkeypatch.setattr(ch.subprocess, "Popen", fail)
    win.ctx.cfg = dataclasses.replace(win.ctx.cfg, connector=dataclasses.replace(CONNECTOR, connector_path=path))
    monkeypatch.setattr(tp_mod, "default_transport", make)
    refreshed = Spy()
    monkeypatch.setattr(win.ctx, "refresh_all", refreshed)
    repo = win.ctx.repo
    xl = cfg.excel_path
    before = (repo.load_items(TEST_PROGRESS), repo.all_pending(), hashlib.sha256(xl.read_bytes()).hexdigest(),
              xl.stat().st_mtime_ns)
    scr = win.screens["tp"]
    select(scr, "TP-1")
    scr.conn_btn.click()
    wait_for_workers()
    outcome = "ok" if name == "launched_ok" else name
    info, err = boxes
    shown = (info if outcome == "ok" else err).calls
    other = (err if outcome == "ok" else info).calls
    expected = i18n.t(f"conn.{outcome}", profile=TARGET_A.profile_name, group=TARGET_A.group_name,
                      script=TARGET_A.script_name)
    assert [c[0][1] for c in shown] == [expected] and other == []
    after = (repo.load_items(TEST_PROGRESS), repo.all_pending(), hashlib.sha256(xl.read_bytes()).hexdigest(),
             xl.stat().st_mtime_ns)
    assert after == before and refreshed.calls == []
    assert scr.conn_btn.isEnabled()
    if path_kind == "exe":
        assert len(no_real_process.calls) == 1 and no_real_process.calls[0][0] == ([str(path)],)
    elif path_kind != "exe-fail":
        assert no_real_process.calls == []
    assert str(tmp_path) not in expected


class _BrokenConn(Conn):
    def read(self, max_bytes, timeout_s):
        raise OSError("pipe closed")                       # Connector closed without an ACK


@pytest.mark.parametrize("conn_factory,outcome", [(lambda: _BrokenConn(), "bad_reply"),
                                                  (lambda: Conn(None), "ack_timeout"),
                                                  (lambda: Conn(b""), "bad_reply")])
def test_connector_closes_without_ack(win, boxes, monkeypatch, tmp_path, no_real_process, conn_factory, outcome):
    exe = tmp_path / "c" / "DatabaseConnector.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    win.ctx.cfg = dataclasses.replace(win.ctx.cfg, connector=dataclasses.replace(CONNECTOR, connector_path=exe))
    conn = conn_factory()
    connects = []

    class T:
        def connect(self, timeout_s):
            connects.append(timeout_s)
            return conn
    monkeypatch.setattr(tp_mod, "default_transport", T)
    scr = win.screens["tp"]
    select(scr, "TP-1")
    scr.conn_btn.click()
    wait_for_workers()
    info, err = boxes
    assert info.calls == [] and [c[0][1] for c in err.calls] == [i18n.t(f"conn.{outcome}")]
    assert len(connects) == 1 and len(conn.written) == 1 and no_real_process.calls == []
    assert scr.conn_btn.isEnabled() and scr._conn_running is False
