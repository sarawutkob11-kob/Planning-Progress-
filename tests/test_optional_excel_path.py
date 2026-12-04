"""Change request 2026-12-04: [source] excel_path in config.toml is optional (T42, T43; AC-C1..AC-C16).
Configs are written to tmp_path; paths and names are made up (Contoso / <Company>)."""

from __future__ import annotations

import dataclasses
import datetime as dt
import logging
import os
import re
import tomllib
from pathlib import Path

import pytest

from conftest import PMO_ACTOR, add_test_user, build_workbook
from uat_tracker import logs
from uat_tracker.config import Config, apply_overrides, load_config
from uat_tracker.services import projects
from uat_tracker.services.importer import S_PAUSED, run_import
from uat_tracker.services.projects import ProjectError
from uat_tracker.storage.sqlite_repo import SqliteRepository

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "config.example.toml"
READ_ME = ROOT / "packaging" / "อ่านก่อนใช้งาน.txt"
README = ROOT / "README.md"
DEMO_PATH = "%USERPROFILE%/OneDrive - Contoso/Planning Progress Demo.xlsx"


def _write(tmp_path: Path, text: str, name: str = "config.toml") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _storage(root: Path) -> str:
    return f'[storage]\ndata_dir = "{root.as_posix()}"\n'


@pytest.fixture
def _reset_logs():
    yield
    lg = logging.getLogger(logs.LOGGER)
    for h in list(lg.handlers):
        lg.removeHandler(h)
        h.close()
    logs._handler = None


# --------------------------------------------------------------------------- AC-C1, AC-C2

@pytest.mark.parametrize("text", [
    "[source]\n",                                       # section, no key
    "",                                                 # no [source] at all
    '[source]\nexcel_path = ""\n',                      # blank value
    '[source]\nexcel_path = "   "\n',                   # whitespace only
    "# excel_path = \"x.xlsx\"\n[source]\n# excel_path = \"y.xlsx\"\n",   # only comments
], ids=["section-no-key", "no-section", "blank", "spaces", "commented"])
def test_ac_c1_missing_excel_path_is_none(tmp_path, text):
    cfg = load_config(_write(tmp_path, text + _storage(tmp_path / "root")))
    assert cfg.excel_path is None
    assert cfg.excel_path != Path("") and cfg.excel_path != Path(".")


def test_ac_c1_no_file_sections_at_all(tmp_path):
    cfg = load_config(_write(tmp_path, ""))            # completely empty config still loads
    assert cfg.excel_path is None


def test_ac_c2_value_expanded_as_before(tmp_path):
    cfg = load_config(_write(tmp_path, f'[source]\nexcel_path = "{DEMO_PATH}"\n' + _storage(tmp_path / "r")))
    assert cfg.excel_path == Path(os.path.expandvars(DEMO_PATH))
    assert "%USERPROFILE%" not in str(cfg.excel_path)
    cfg2 = load_config(_write(tmp_path, '[source]\nexcel_path = "%USERPROFILE%/x/Demo.xlsx"\n', "c2.toml"))
    assert cfg2.excel_path == Path(os.path.expandvars("%USERPROFILE%/x/Demo.xlsx"))


def test_ac_c2_bom_and_other_settings_unchanged(tmp_path):
    p = tmp_path / "bom.toml"
    p.write_bytes(("﻿[rules]\ndate_window_start = 2026-09-01\n").encode("utf-8"))
    cfg = load_config(p)
    assert cfg.excel_path is None and cfg.window_start == dt.date(2026, 9, 1)


def test_config_keyword_and_positional_construction(tmp_path):
    a = Config(excel_path=tmp_path / "a.xlsx", data_dir=tmp_path / "d")
    b = Config(tmp_path / "a.xlsx", tmp_path / "d")
    c = Config(excel_path=None, data_dir=tmp_path / "d")
    assert a == b and a.excel_path == tmp_path / "a.xlsx" and c.excel_path is None
    with pytest.raises(TypeError):
        Config(data_dir=tmp_path / "d")                # still required (no default), per design


# --------------------------------------------------------------------------- AC-C3, AC-C4

def test_ac_c3_project_config_sets_excel_path(tmp_path):
    base = Config(excel_path=None, data_dir=tmp_path / "root")
    f = tmp_path / "od" / "Planning Progress Demo.xlsx"
    cfg2 = projects.project_config(base, {"id": "p001", "name": "Demo", "excel_path": str(f)})
    assert cfg2.excel_path == Path(f) and cfg2.project_id == "p001"


def test_ac_c4_apply_overrides_single_file_mode(tmp_path):
    base = Config(excel_path=None, data_dir=tmp_path / "d")
    base.data_dir.mkdir(parents=True)
    repo = SqliteRepository(base.db_path)
    try:
        assert apply_overrides(base, repo).excel_path is None              # no key -> stays None
        f = tmp_path / "od" / "Demo.xlsx"
        with repo.transaction():
            repo.set_setting("settings.excel_path", str(f))
        assert apply_overrides(base, repo).excel_path == Path(f)
    finally:
        repo.close()


# --------------------------------------------------------------------------- AC-C6, AC-C7, AC-C8

def _old_dir(tmp_path: Path, excel: str | None = None) -> Path:
    old = tmp_path / "UATTracker"
    old.mkdir()
    r = SqliteRepository(old / "tracker.db")
    try:
        if excel is not None:
            with r.transaction():
                r.set_setting("settings.excel_path", excel)
    finally:
        r.close()
    return old


def _no_new_project(base: Config) -> None:
    assert not (base.root_dir / "migration-backup").exists()
    assert not (base.root_dir / "projects").exists() or not any((base.root_dir / "projects").iterdir())
    if base.app_db_path.exists():
        appdb = projects.open_app_db(base)
        try:
            assert appdb.projects(include_archived=True) == []
        finally:
            appdb.close()


def test_ac_c6_migrate_without_excel_anywhere(tmp_path):
    from uat_tracker.services import migrate_multi
    old = _old_dir(tmp_path)
    base = Config(excel_path=None, data_dir=tmp_path / "PlanningProgress")
    with pytest.raises(ProjectError, match="excel_path"):
        migrate_multi.plan(base, old)
    with pytest.raises(ProjectError, match="excel_path"):
        migrate_multi.migrate(base, old, confirm=False)
    with pytest.raises(ProjectError, match="excel_path"):
        migrate_multi.migrate(base, old, confirm=True)
    _no_new_project(base)
    assert (old / "tracker.db").exists()


def test_ac_c6_blank_db_value_and_no_config(tmp_path):
    from uat_tracker.services import migrate_multi
    old = _old_dir(tmp_path, excel="")
    base = Config(excel_path=None, data_dir=tmp_path / "PlanningProgress")
    with pytest.raises(ProjectError, match="excel_path"):
        migrate_multi.migrate(base, old, confirm=True)
    _no_new_project(base)


def test_ac_c7_migrate_fallbacks(tmp_path):
    from uat_tracker.services import migrate_multi
    f = tmp_path / "od" / "Old F.xlsx"
    g = tmp_path / "od" / "Old G.xlsx"
    old = _old_dir(tmp_path)
    rep = migrate_multi.plan(Config(excel_path=f, data_dir=tmp_path / "PP"), old)
    assert rep.old_excel == f
    old2 = tmp_path / "second"
    old2.mkdir()
    (tmp_path / "UATTracker").rename(old2 / "UATTracker")
    old_g = _old_dir(tmp_path, excel=str(g))
    rep2 = migrate_multi.plan(Config(excel_path=None, data_dir=tmp_path / "PP"), old_g)
    assert rep2.old_excel == g
    rep3 = migrate_multi.plan(Config(excel_path=f, data_dir=tmp_path / "PP"), old_g)   # DB value wins
    assert rep3.old_excel == g


@pytest.mark.parametrize("extra", [[], ["--yes"]], ids=["dry", "yes"])
def test_ac_c8_cli_migrate_returns_error(tmp_path, capsys, _reset_logs, extra):
    from uat_tracker import cli
    old = _old_dir(tmp_path)
    root = tmp_path / "root"
    conf = _write(tmp_path, "[source]\n" + _storage(root))
    rc = cli.main(["--config", str(conf), "project", "migrate", "--old-dir", str(old)] + extra)
    out = capsys.readouterr()
    assert rc == 2
    text = out.out + out.err
    assert "NOT DONE" in text and "excel_path" in text and "Traceback" not in text
    _no_new_project(Config(excel_path=None, data_dir=root))


# --------------------------------------------------------------------------- AC-C9

def _import_runs(repo) -> int:
    return repo.conn.execute("SELECT COUNT(*) FROM import_run").fetchone()[0]


@pytest.fixture
def ncfg(cfg):
    return dataclasses.replace(cfg, excel_path=None)


@pytest.mark.parametrize("force", [False, True])
def test_ac_c9_run_import_without_file(ncfg, repo, force):
    with pytest.raises(Exception) as ei:
        run_import(ncfg, repo, editor="t", force=force)
    assert not isinstance(ei.value, (TypeError, AttributeError))
    assert "Excel" in str(ei.value)
    assert _import_runs(repo) == 0 and repo.last_run() is None


def test_ac_c9_force_does_not_clear_paused(ncfg, repo):
    with repo.transaction():
        repo.set_setting(S_PAUSED, "1")
    with pytest.raises(ValueError, match="Excel"):
        run_import(ncfg, repo, editor="t", force=True)
    assert repo.get_setting(S_PAUSED) == "1"                  # not un-paused
    assert _import_runs(repo) == 0
    with pytest.raises(ValueError, match="Excel"):           # guard comes before the paused check
        run_import(ncfg, repo, editor="t", force=False)
    assert repo.get_setting(S_PAUSED) == "1"


def test_ac_c9_explicit_source_still_works(ncfg, repo, workbook):
    res = run_import(ncfg, repo, editor="t", source=workbook)
    assert res is not None and _import_runs(repo) == 1


def test_ac_c9_sync_service_without_file(ncfg, repo):
    from uat_tracker.services.sync import SyncService
    with pytest.raises(Exception) as ei:
        SyncService(ncfg, repo)
    assert not isinstance(ei.value, (TypeError, AttributeError))
    assert "Excel" in str(ei.value)
    assert _import_runs(repo) == 0
    assert not (ncfg.data_dir / "sync.lock").exists()


def test_ac_c9_sync_service_with_file_unchanged(cfg, repo):
    from uat_tracker.services.sync import SyncService
    s = SyncService(cfg, repo)
    assert s.path == Path(cfg.excel_path)


# --------------------------------------------------------------------------- AC-C10

def test_ac_c10_weekly_project_name(cfg, repo):
    from uat_tracker.services.weekly_data import build_data
    run_import(cfg, repo, editor="t")
    as_of = dt.date(2026, 11, 16)
    d = build_data(dataclasses.replace(cfg, excel_path=None, project_name=""), repo, as_of)
    assert d["project"] == ""
    d = build_data(dataclasses.replace(cfg, excel_path=None, project_name="Demo"), repo, as_of)
    assert d["project"] == "Demo"
    d = build_data(dataclasses.replace(cfg, project_name=""), repo, as_of)     # old behaviour: file stem
    assert d["project"] == Path(cfg.excel_path).stem


def test_ac_c10_weekly_empty_repo(ncfg, repo):
    from uat_tracker.services.weekly_data import build_data
    d = build_data(dataclasses.replace(ncfg, project_name=""), repo, dt.date(2026, 11, 16))
    assert d["project"] == ""


# --------------------------------------------------------------------------- AC-C11 (offscreen Qt)

@pytest.fixture
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from uat_tracker.ui.widgets import QSS
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(QSS)
    return app


@pytest.fixture
def nwin(qapp, ncfg, repo, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    shown = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: shown.append(("info", a))))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: shown.append(("warn", a))))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    ctx = Ctx(ncfg, repo)
    ctx.actor = PMO_ACTOR
    ctx.as_of = dt.date(2026, 11, 6)
    assert ctx.cfg.excel_path is None and ctx.cfg.project_id is None
    w = MainWindow(ctx, start_sync=False)
    w.shown = shown
    yield w
    wait_for_workers()
    w.close()


def _all_texts(widget) -> str:
    from PySide6.QtWidgets import QLabel, QLineEdit
    return " ".join([l.text() for l in widget.findChildren(QLabel)] +
                    [e.text() for e in widget.findChildren(QLineEdit)])


def test_ac_c11_no_none_text(nwin):
    assert nwin.file_lab.text() == ""
    scr = nwin.screens["settings"]
    nwin.navigate("settings")
    assert scr.excel is not None and scr.excel.text() == ""
    assert not re.search(r"\bNone\b", _all_texts(nwin))
    nwin.navigate("dashboard")                                  # other screens render too
    assert "None" != nwin.file_lab.text()


def test_ac_c11_save_blank_does_not_store_excel(nwin):
    scr = nwin.screens["settings"]
    nwin.navigate("settings")
    scr.excel.setText("")
    scr._save()
    repo = nwin.ctx.repo
    assert repo.get_setting("settings.excel_path") is None
    assert repo.get_setting("settings.email_time") is not None            # Save really ran
    assert not [s for s in nwin.shown if s[0] == "warn"]
    assert nwin.ctx.cfg.excel_path is None
    scr.excel.setText("   ")                                              # spaces only = blank
    scr._save()
    assert repo.get_setting("settings.excel_path") is None


def test_ac_c11_save_typed_path_is_stored(nwin, tmp_path):
    scr = nwin.screens["settings"]
    nwin.navigate("settings")
    f = tmp_path / "od" / "Planning Progress Demo.xlsx"
    scr.excel.setText(str(f))
    scr._save()
    assert nwin.ctx.repo.get_setting("settings.excel_path") == str(f)
    assert nwin.ctx.cfg.excel_path == f


def test_ac_c11_browse_does_not_crash(nwin, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    calls = []

    def fake(*a, **k):
        calls.append(a)
        return ("", "")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(fake))
    scr = nwin.screens["settings"]
    nwin.navigate("settings")
    scr._browse()
    assert calls and scr.excel.text() == ""
    assert "None" not in str(calls[0][2])                         # start folder is not the text "None"


def test_ac_c11_existing_path_shown_as_before(qapp, cfg, repo):
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=False)
    try:
        assert w.file_lab.text() == cfg.excel_path.name
        w.navigate("settings")
        assert w.screens["settings"].excel.text() == str(cfg.excel_path)
    finally:
        wait_for_workers()
        w.close()


# --------------------------------------------------------------------------- AC-C12

def test_ac_c12_new_pc_no_project(tmp_path, capsys, _reset_logs):
    from uat_tracker import cli
    root = tmp_path / "root"
    conf = _write(tmp_path, _storage(root))                    # no [source] at all
    assert load_config(conf).excel_path is None
    rc = cli.main(["--config", str(conf), "summary"])
    out = capsys.readouterr()
    assert rc == 2 and "No project yet" in out.err
    assert "ValueError" not in out.err and "excel_path" not in out.err
    rc = cli.main(["--config", str(conf), "project", "list"])
    out = capsys.readouterr()
    assert rc == 0 and "0 project(s)" in out.out
    assert str(root).startswith(str(tmp_path))


# --------------------------------------------------------------------------- AC-C5, AC-C13, AC-C14, AC-C15

def test_ac_c5_example_config(tmp_path):
    cfg = load_config(EXAMPLE)
    assert cfg.excel_path is None
    raw = tomllib.loads(EXAMPLE.read_text(encoding="utf-8-sig"))
    assert "source" in raw and "excel_path" not in raw["source"]          # Q1: [source] header kept
    assert "excel_path" not in raw
    text = EXAMPLE.read_text(encoding="utf-8")
    commented = [l for l in text.splitlines() if l.lstrip().startswith("#")]
    assert any("excel_path" in l for l in commented)
    joined = "\n".join(commented)
    assert "Relink" in joined and "migrat" in joined
    assert text.splitlines()[0].startswith("# Copy this file")
    # uncommenting the line still gives a working config (migrate case)
    un = re.sub(r"^#\s*(excel_path\s*=)", r"\1", text, flags=re.M)
    p = _write(tmp_path, un, "un.toml")
    assert load_config(p).excel_path is not None


def test_ac_c13_read_me(tmp_path):
    text = READ_ME.read_text(encoding="utf-8-sig")
    assert "[source] excel_path" not in text
    for line in text.splitlines():
        if "excel_path" in line:
            assert "ไม่ต้อง" in line, line
    assert "pmo_email" in text and "นำเข้าไฟล์ Excel" in text and "Relink" in text
    step2 = text.split("  2.")[1].split("  3.")[0]
    assert "pmo_email" in step2 and "excel_path" not in step2


def test_ac_c14_readme():
    text = README.read_text(encoding="utf-8")
    assert "workbook path" not in text.lower()
    line = next(l for l in text.splitlines() if "config.toml" in l and "edit" in l.lower())
    assert "Relink" in line or "Import Excel" in line


EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PLACEHOLDER_EMAIL = re.compile(r"@(example\.(test|com|org)|contoso\.com)$", re.I)


@pytest.mark.parametrize("path", [EXAMPLE, READ_ME], ids=["example", "read-me"])
def test_ac_c15_no_real_data(path):
    text = path.read_text(encoding="utf-8-sig")
    for m in EMAIL.findall(text):
        assert PLACEHOLDER_EMAIL.search(m), m
    for org in re.findall(r"OneDrive - ([^/\\\"\n]+)", text):
        assert org.strip() in {"<Company>", "Contoso"}, org


# --------------------------------------------------------------------------- bug round 1: MainWindow with excel_path None

class _DummySync:
    """Stands in for a running SyncThread (never touches Excel)."""

    def __init__(self):
        self.stopped = False

    def stop(self):
        self.stopped = True


def test_bug1_sync_chip_off_without_excel(nwin):
    from uat_tracker.ui.i18n import t
    assert nwin.sync_thread is None
    nwin._status()
    assert nwin.sync_chip.text() == t("sync.off")
    assert "None" not in nwin.sync_chip.text() and "None" not in nwin.sync_chip.toolTip()
    nwin.sync_thread = _DummySync()                      # even with a sync thread set: still "sync off", no crash
    try:
        nwin._status()
        assert nwin.sync_chip.text() == t("sync.off")
        assert "None" not in nwin.sync_chip.toolTip()
        for key in ("dashboard", "uat", "tp", "defects", "history", "conflicts", "weekly", "settings"):
            nwin.navigate(key)                            # every screen calls _status()
            assert nwin.sync_chip.text() == t("sync.off")
        nwin._tick()
    finally:
        nwin.sync_thread = None


def test_bug1_start_sync_without_excel_makes_no_thread(qapp, ncfg, repo):
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.i18n import t
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    ctx = Ctx(ncfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=True)                 # the default when the app starts
    try:
        assert w.sync_thread is None and w.sync_chip.text() == t("sync.off")
    finally:
        wait_for_workers()
        w.close()


def test_bug1_sync_thread_run_returns_without_excel(qapp, ncfg, repo, monkeypatch):
    from uat_tracker.ui import main_window as mw
    called = []
    monkeypatch.setattr(mw, "SyncService", lambda *a, **k: called.append(a))
    th = mw.SyncThread(ncfg)
    th.run()                                             # same thread: returns at once, no exception
    assert called == []
    th.start()
    assert th.wait(10000)
    th.stop()
    assert called == []


def test_bug1_sync_chip_with_excel_unchanged(qapp, cfg, repo):
    from uat_tracker.services.sync import SyncService
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.i18n import t
    from uat_tracker.ui.main_window import MainWindow
    from uat_tracker.ui.worker import wait_for_workers
    run_import(cfg, repo, editor="t")
    ctx = Ctx(cfg, repo)
    ctx.actor = PMO_ACTOR
    w = MainWindow(ctx, start_sync=False)
    try:
        assert w.sync_chip.text() == t("sync.off")                       # no thread -> off, as before
        w.sync_thread = _DummySync()
        assert SyncService(cfg, repo).status()["state"] == "synced"
        w._status()
        assert w.sync_chip.text() == "✓ " + t("sync.synced")             # real status read, as before
        with repo.transaction():
            repo.set_setting(S_PAUSED, "1")
        w._status()
        assert w.sync_chip.text() == t("sync.off")
        assert "#7A4E00" in w.sync_chip.styleSheet()                     # paused colours, as before
        w.sync_thread = None
    finally:
        wait_for_workers()
        w.close()


def test_bug1_weekly_report_without_excel_has_no_note(qapp, ncfg, repo, workbook, monkeypatch):
    from uat_tracker.services import sync as sync_mod
    from uat_tracker.ui import weekly as wk
    run_import(ncfg, repo, editor="t", source=workbook)                  # data read earlier
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pulls = []
    monkeypatch.setattr(sync_mod.SyncService, "pull", lambda self, *a, **k: pulls.append(1))
    w = wk.GenerateWorker(ncfg, PMO_ACTOR, dt.date(2026, 11, 16))
    got = []
    w.done.connect(got.append)
    w.failed.connect(lambda m: got.append(m))
    w.run()
    assert got and isinstance(got[0], int), got
    assert getattr(w, "note", "") == ""                                  # no "Excel could not be re-read"
    assert pulls == []
    assert repo.get_weekly(got[0])["status"] == "preview"


def test_bug1_weekly_report_with_excel_still_pulls(qapp, cfg, repo, monkeypatch):
    from uat_tracker.services import sync as sync_mod
    from uat_tracker.ui import weekly as wk
    run_import(cfg, repo, editor="t")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pulls = []
    monkeypatch.setattr(sync_mod.SyncService, "pull", lambda self, *a, **k: pulls.append(1))
    w = wk.GenerateWorker(cfg, PMO_ACTOR, dt.date(2026, 11, 16))
    got = []
    w.done.connect(got.append)
    w.failed.connect(lambda m: got.append(m))
    w.run()
    assert got and isinstance(got[0], int) and pulls == [1]


@pytest.mark.parametrize("pending", [[], [{"id": 1, "status": "pending"}]], ids=["none-pending", "pending"])
def test_bug1_switch_project_without_excel(qapp, ncfg, repo, monkeypatch, pending):
    from uat_tracker.services import sync as sync_mod
    from uat_tracker.storage.sqlite_repo import SqliteRepository as Repo
    from uat_tracker.ui import app as app_mod
    from uat_tracker.ui.context import Ctx
    flushed = []
    monkeypatch.setattr(sync_mod.SyncService, "flush", lambda self, *a, **k: flushed.append(1))
    own = Repo(ncfg.db_path)                             # _close_current closes it
    monkeypatch.setattr(own, "all_pending", lambda: pending)
    ctl = app_mod.AppController(None, None, Path("config.toml"), start_sync=False)
    ctl.ctx = Ctx(ncfg, own)
    dummy = _DummySync()
    ctl.sync_thread = dummy
    ctl._close_current()                                 # no TypeError / ValueError
    assert dummy.stopped and ctl.sync_thread is None and ctl.ctx is None
    assert flushed == []


def test_bug1_switch_project_with_excel_still_flushes(qapp, cfg, repo, monkeypatch):
    from uat_tracker.services import sync as sync_mod
    from uat_tracker.storage.sqlite_repo import SqliteRepository as Repo
    from uat_tracker.ui import app as app_mod
    from uat_tracker.ui.context import Ctx
    flushed = []
    monkeypatch.setattr(sync_mod.SyncService, "flush", lambda self, *a, **k: flushed.append(k))
    own = Repo(cfg.db_path)
    monkeypatch.setattr(own, "all_pending", lambda: [{"id": 1, "status": "pending"}])
    ctl = app_mod.AppController(None, None, Path("config.toml"), start_sync=False)
    ctl.ctx = Ctx(cfg, own)
    ctl.sync_thread = _DummySync()
    ctl._close_current()
    assert flushed == [{"force": True}]


def _warned(nwin) -> list[str]:
    return [" ".join(str(x) for x in s[1]) for s in nwin.shown if s[0] == "warn"]


def test_bug1_uat_import_button_without_excel_shows_error(nwin):
    from uat_tracker.ui.worker import wait_for_workers
    nwin.navigate("uat")
    nwin.screens["uat"]._import()
    wait_for_workers()
    msgs = _warned(nwin)
    assert msgs and "Excel" in msgs[-1] and "NoneType" not in msgs[-1]


def test_bug1_settings_restore_without_excel_shows_error(nwin, monkeypatch):
    from uat_tracker.ui.screens import settings as set_mod
    from uat_tracker.ui.worker import wait_for_workers
    monkeypatch.setattr(set_mod, "confirm", lambda *a, **k: True)
    nwin.navigate("settings")
    scr = nwin.screens["settings"]
    scr.backups = [{"id": 1}]
    monkeypatch.setattr(scr.btable, "currentRow", lambda: 0)
    scr._restore()
    wait_for_workers()
    msgs = _warned(nwin)
    assert msgs and "Excel" in msgs[-1] and "NoneType" not in msgs[-1]


def test_bug1_conflict_resolve_without_excel_shows_error(nwin, monkeypatch):
    from uat_tracker.ui.screens import conflicts as conf_mod
    from uat_tracker.ui.worker import wait_for_workers
    monkeypatch.setattr(conf_mod, "resolve_conflict", lambda *a, **k: None)   # decision saved; then re-check Excel
    nwin.navigate("conflicts")
    nwin.screens["conflicts"]._resolve({"id": 1, "field": "status", "sheet": "uat"}, "excel", "reason")
    wait_for_workers()
    msgs = _warned(nwin)
    assert msgs and "Excel" in msgs[-1] and "NoneType" not in msgs[-1]
