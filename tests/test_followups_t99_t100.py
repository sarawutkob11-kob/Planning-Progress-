"""QA for follow-ups 11-Dec: T99 (conn.no_path / conn.path_not_found text) and T100 (sync B2 single-file).

Fictional data only; everything in tmp_path; no real thread, Observer, Outlook or COM (fixtures of
test_sync_b2 replace them)."""

from __future__ import annotations

import os
import re
import types
from pathlib import Path

import pytest

from conftest import PMO_ACTOR, WINDOW, add_test_user, build_workbook
from test_sync_b2 import _live, _same, qapp, screen_msgs, single, sync_env  # noqa: F401 - pytest fixtures
from uat_tracker.config import AlertsConfig, Config, SyncConfig
from uat_tracker.services.connector_handoff import Outcome, message_key
from uat_tracker.storage.sqlite_repo import SqliteRepository
from uat_tracker.ui import i18n

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

PLACEHOLDER = re.compile(r"\{[a-z_]*\}")


def _table() -> dict:
    for value in vars(i18n).values():
        if isinstance(value, dict) and "conn.no_path" in value:
            return value
    raise AssertionError("i18n table with conn.no_path not found")


def _text(key: str, lang: str) -> str:
    en, th = _table()[key]
    return en if lang == "en" else th


# --------------------------------------------------------------------------- T99

@pytest.mark.parametrize("key", ["conn.no_path", "conn.path_not_found"])
def test_t99_en_mentions_every_way_out(key):
    en = _text(key, "en")
    assert en.strip()
    assert "Open Database Connector yourself" in en
    assert '"Change group"' in en
    assert "Browse…" in en
    assert "connector_path" in en and "config.toml" in en
    assert ".exe" in en
    assert not PLACEHOLDER.search(en), "no placeholder expected"


@pytest.mark.parametrize("key", ["conn.no_path", "conn.path_not_found"])
def test_t99_th_mentions_every_way_out(key):
    th = _text(key, "th")
    assert th.strip()
    assert re.search(r"[฀-๿]", th), "TH text must be Thai"
    assert "Database Connector เอง" in th                # open it yourself
    assert '"เปลี่ยน group"' in th
    assert "Browse…" in th
    assert "connector_path" in th and "config.toml" in th
    assert ".exe" in th
    assert not PLACEHOLDER.search(th), "no placeholder expected"


def test_t99_button_names_in_text_match_the_real_labels():
    """The text tells the user to press buttons: their names must be the real button / dialog labels."""
    change_en, change_th = _table()["tp.conn_change"]
    browse_en, browse_th = _table()["conn.pick_browse"]
    for key in ("conn.no_path", "conn.path_not_found"):
        en, th = _table()[key]
        assert f'"{change_en}"' in en and browse_en in en
        assert f'"{change_th}"' in th and browse_th in th


def test_t99_texts_differ_and_t_renders_without_kwargs():
    assert _text("conn.no_path", "en") != _text("conn.path_not_found", "en")
    assert _text("conn.no_path", "th") != _text("conn.path_not_found", "th")
    assert "not set" in _text("conn.no_path", "en")
    assert "not found" in _text("conn.path_not_found", "en")
    assert i18n.t("conn.no_path") and i18n.t("conn.path_not_found")


@pytest.mark.parametrize("group_only", [False, True])
def test_t99_no_path_outcomes_use_the_new_keys(group_only):
    assert message_key(Outcome.NO_PATH, group_only) == "conn.no_path"
    assert message_key(Outcome.PATH_NOT_FOUND, group_only) == "conn.path_not_found"


# --------------------------------------------------------------------------- T101 seen from Planning Progress

@pytest.mark.parametrize("group_only", [False, True])
def test_t101_busy_ack_shows_conn_busy(group_only):
    """Connector answers 'busy' when the profile switch failed: Planning Progress shows conn.busy
    (no group-only variant), and that text tells the user to try again."""
    assert message_key(Outcome.BUSY, group_only) == "conn.busy"
    en, th = _table()["conn.busy"]
    assert "Try again" in en and "ลองใหม่" in th
    assert "conn.group.busy" not in _table()


# --------------------------------------------------------------------------- T100 set.restart text

def test_t100_set_restart_text_says_sync_switches_on_save():
    en, th = _table()["set.restart"]
    assert en.strip() and th.strip()
    assert "restart" not in en.lower(), "old text asked to restart the app"
    assert "Save" in en and "new file" in en
    assert "บันทึก" in th and "ไฟล์ใหม่" in th
    assert "เปิดแอปใหม่" not in th
    assert not PLACEHOLDER.search(en) and not PLACEHOLDER.search(th)


# --------------------------------------------------------------------------- T100 behaviour

def test_t100_second_save_after_path_change_does_not_restart_again(single):
    """AC-12 after an AC-10 change: the field is rebuilt from the saved path, so a plain Save does not
    restart the sync a second time."""
    from uat_tracker.ui.worker import wait_for_workers
    env = single.env
    single.scr.excel.setText(str(single.p2))
    single.scr._save()
    wait_for_workers()
    live = _live(env.started)
    assert len(env.started) == 2
    single.w.navigate("settings")                       # what the user sees after Save
    scr = single.w.screens["settings"]
    assert _same(scr.excel.text(), single.p2)
    scr._save()
    wait_for_workers()
    assert len(env.started) == 2 and not live.stop_event.is_set()
    assert single.w.sync_thread is live


def test_t100_old_thread_stopped_and_new_one_owned(single):
    from uat_tracker.ui.worker import wait_for_workers
    env = single.env
    first = env.started[0]
    single.scr.excel.setText(str(single.p2))
    single.scr._save()
    wait_for_workers()
    assert first.stop_event.is_set()
    live = _live(env.started)
    assert live is not first and single.w.sync_thread is live and single.w._owns_sync is True
    assert _same(live.cfg.excel_path, single.p2)


@pytest.fixture
def no_path(qapp, tmp_path, sync_env, screen_msgs):  # noqa: F811
    """Single-file mode, no Excel file set yet: MainWindow starts no sync."""
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    (tmp_path / "one").mkdir()
    p1 = build_workbook(tmp_path / "one" / "Plan One.xlsx")
    cfg = Config(excel_path=None, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                 profile_file=tmp_path / "profile" / "profile.json",
                 alerts=AlertsConfig(pmo_email="pmo@example.test"),
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_ACTOR.email, "PMO", first="Pim", last="Pmo")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=True)
    assert sync_env.started == [] and w.sync_thread is None
    w.navigate("settings")
    scr = w.screens["settings"]
    assert scr.excel is not None and scr.excel.text() == ""
    yield types.SimpleNamespace(w=w, scr=scr, ctx=ctx, repo=repo, p1=p1, env=sync_env, shown=screen_msgs)
    wait_for_workers()
    w.on_closed = None
    w.close()
    repo.close()


def test_t100_first_path_in_single_file_mode_starts_the_sync(no_path):
    from uat_tracker.ui.i18n import t
    from uat_tracker.ui.worker import wait_for_workers
    no_path.scr.excel.setText(str(no_path.p1))
    no_path.scr._save()
    wait_for_workers()
    assert _same(no_path.ctx.cfg.excel_path, no_path.p1)
    live = _live(no_path.env.started)
    assert len(no_path.env.started) == 1
    assert _same(live.cfg.excel_path, no_path.p1)
    assert no_path.w.sync_thread is live and no_path.w._owns_sync is True
    assert ("info", t("set.saved")) in no_path.shown


def test_t100_blank_path_save_starts_nothing(no_path):
    from uat_tracker.ui.worker import wait_for_workers
    no_path.scr._save()
    wait_for_workers()
    assert no_path.env.started == [] and no_path.w.sync_thread is None
    assert no_path.ctx.cfg.excel_path is None


def test_t100_restart_does_nothing_when_controller_owns_the_sync(qapp, tmp_path, sync_env):  # noqa: F811
    """Project mode: MainWindow gets the controller's thread; its restart_sync must not stop / replace it."""
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow, SyncThread
    from uat_tracker.ui.worker import wait_for_workers
    p1 = build_workbook(tmp_path / "Plan One.xlsx")
    cfg = Config(excel_path=p1, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                 profile_file=tmp_path / "profile" / "profile.json",
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_ACTOR.email, "PMO", first="Pim", last="Pmo")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    owned = SyncThread(cfg)
    owned.start()                                        # recorder: no real thread
    w = MainWindow(ctx, start_sync=True, sync_thread=owned)
    try:
        assert ctx.restart_own_sync == w.restart_sync
        ctx.restart_own_sync()
        assert sync_env.started == [owned] and not owned.stop_event.is_set()
        assert w.sync_thread is owned and w._owns_sync is False
    finally:
        wait_for_workers()
        w.on_closed = None
        w.close()
        assert not owned.stop_event.is_set(), "closing the window must not stop the controller's sync"
        repo.close()


def test_t100_start_sync_false_never_starts(qapp, tmp_path, sync_env):  # noqa: F811
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow
    p1 = build_workbook(tmp_path / "Plan One.xlsx")
    cfg = Config(excel_path=p1, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                 profile_file=tmp_path / "profile" / "profile.json",
                 sync=SyncConfig(debounce_s=0, poll_s=1e9, batch_quiet_s=0))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=False)
    try:
        w.restart_sync()
        assert sync_env.started == [] and w.sync_thread is None
    finally:
        w.on_closed = None
        w.close()
        repo.close()
