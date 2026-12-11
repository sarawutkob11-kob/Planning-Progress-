"""Round 22 code-review fix: the worker cannot start -> button usable again + generic error (headless, fakes)."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui.screens import test_progress as tp_mod  # noqa: E402

from test_ui_connector import fakes, qapp, select, win, workbook  # noqa: E402,F401 - fixtures


def test_conn_target_initialised(win):  # noqa: F811
    assert win.screens["tp"]._conn_target is None


def test_worker_start_failure_resets_button(win, fakes, monkeypatch):  # noqa: F811
    def broken_worker(*a, **k):
        raise RuntimeError("thread could not start: secret detail")
    monkeypatch.setattr(tp_mod, "run_in_worker", broken_worker)
    scr = win.screens["tp"]
    select(scr, "TP-1")
    scr.conn_btn.click()
    assert scr._conn_running is False and scr.conn_btn.isEnabled()
    msg = fakes["error"].calls[-1][0][1]
    assert msg == i18n.t("conn.error") and "secret" not in msg
    assert fakes["hand"].calls == []
    monkeypatch.setattr(tp_mod, "run_in_worker", lambda parent, text, fn, done, failed, *, name: done(fn()))
    scr.conn_btn.click()                                              # works again afterwards
    assert len(fakes["hand"].calls) == 1
