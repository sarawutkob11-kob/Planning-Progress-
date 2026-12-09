"""QA extra checks for the per-project date window (AC-W1..AC-W23 edge cases). Fictional data only."""

from __future__ import annotations

import datetime as dt
import math
import random
import re
from fractions import Fraction
from pathlib import Path

import pytest

from conftest import D, PMO_ACTOR, build_workbook, uat_row
from uat_tracker.config import Config, apply_overrides, load_config
from uat_tracker.services import date_window as dw
from uat_tracker.services import projects
from uat_tracker.services.edits import edit_item
from uat_tracker.services.importer import run_import
from uat_tracker.services.items import add_task
from uat_tracker.services.resolve import resolve_review
from uat_tracker.storage.app_db import AppDb
from uat_tracker.ui import i18n

d = dt.date
ROOT = Path(__file__).resolve().parents[1]
PERSON = projects.Person("pmo@example.com", "Tester", "One")
TODAY_TS = "2026-12-09T10:00:00+07:00"
CREATE_WINDOW = ("2026-06-01", "2028-06-30")
EDITOR = "Tester One <pmo@example.com>"


# --------------------------------------------------------------------------- nearest rank (P5 / P95)

@pytest.mark.parametrize("p", [dw.P_LOW, dw.P_HIGH])
def test_rank_equals_exact_ceil_for_every_n(p):
    for n in range(dw.MIN_DATES, 2001):
        assert dw._rank(p, n) == math.ceil(Fraction(p, 100) * n), n


@pytest.mark.parametrize("n", [10, 19, 20, 21, 39, 40, 41, 60, 99, 100, 101, 257])
def test_window_from_dates_uses_nearest_rank_elements(n):
    s = [d(2020, 1, 1) + dt.timedelta(days=35 * i) for i in range(n)]    # distinct, sorted
    shuffled = s[:]
    random.Random(n).shuffle(shuffled)
    lo = s[math.ceil(Fraction(5, 100) * n) - 1]
    hi = s[math.ceil(Fraction(95, 100) * n) - 1]
    assert dw.window_from_dates(shuffled, d(2026, 12, 9)) == (dw.month_start(lo, -3), dw.month_end(hi, 3))


def test_p95_drops_one_typo_from_20_dates_but_not_from_19():
    """Nearest rank: n=20 -> rank 19 (the single top outlier is cut); n=19 -> rank 19 (it is the P95)."""
    normal = [d(2027, 1, 1) + dt.timedelta(days=7 * i) for i in range(19)]
    typo = d(2029, 9, 29)
    start, end = dw.window_from_dates(normal + [typo], d(2026, 12, 9))
    assert end == dw.month_end(max(normal), 3) and start == dw.month_start(min(normal), -3)
    _, end19 = dw.window_from_dates(normal[:18] + [typo], d(2026, 12, 9))
    assert end19 == dw.month_end(typo, 3)


def test_p5_drops_one_early_typo_from_21_dates():
    normal = [d(2027, 1, 1) + dt.timedelta(days=7 * i) for i in range(20)]
    start, _ = dw.window_from_dates([d(2001, 4, 1)] + normal, d(2026, 12, 9))
    assert start == dw.month_start(min(normal), -3)


def test_min_dates_boundary_9_vs_10_distinct():
    dates = [d(2030, m, 15) for m in range(1, 11)]
    assert dw.window_from_dates(dates[:9], d(2026, 12, 9)) == (d(2026, 6, 1), d(2028, 6, 30))
    assert dw.window_from_dates(dates, d(2026, 12, 9)) == (d(2029, 10, 1), d(2031, 1, 31))
    assert dw.window_from_dates(tuple(dates), d(2026, 12, 9)) == (d(2029, 10, 1), d(2031, 1, 31))


def test_rank_uses_integers_only():
    src = Path(dw.__file__).read_text(encoding="utf-8")
    body = src.split("def _rank", 1)[1].split("\ndef ", 1)[0]
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith(('"', "#")))
    assert "0.05" not in code and "0.95" not in code and "math.ceil" not in code
    assert "//" in code and not re.search(r"(?<!/)/(?!/)", code)          # floor division only


# --------------------------------------------------------------------------- dates in a workbook

def _uat(pairs) -> list[list]:
    rows = [uat_row("A", None, "Setup")]
    for i, (s, f) in enumerate(pairs, start=1):
        rows.append(uat_row(None, i, f"Task {i}", "Tester One", "Not Start", s, f))
    return rows


def test_bad_history_value_not_counted_current_kept(tmp_path):
    path = build_workbook(tmp_path / "w.xlsx", uat=_uat([("24/09/206 => 10/10/2027", None)]), tp=[],
                          defects=[[1]])
    assert dw.dates_in_workbook(path) == [d(2027, 10, 10)]


def test_sanity_range_edges(tmp_path):
    path = build_workbook(tmp_path / "w.xlsx",
                          uat=_uat([("01/01/2000", "31/12/2099"), ("31/12/1999", "01/01/2100")]),
                          tp=[], defects=[[1]])
    assert sorted(dw.dates_in_workbook(path)) == [d(2000, 1, 1), d(2099, 12, 31)]


def test_empty_defect_rows_and_empty_sheets_give_no_dates(tmp_path):
    path = build_workbook(tmp_path / "w.xlsx", uat=_uat([]), tp=[], defects=[[1], [2], [3]])
    assert dw.dates_in_workbook(path) == []


# --------------------------------------------------------------------------- create / import

@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr("uat_tracker.services.projects.now_iso", lambda: TODAY_TS)


@pytest.fixture
def base(tmp_path) -> Config:
    root = tmp_path / "root"
    return Config(excel_path=None, data_dir=root, window_start=d(2026, 8, 1), window_end=d(2027, 3, 31),
                  profile_file=root / "profile.json")


@pytest.fixture
def appdb(base):
    db = projects.open_app_db(base)
    yield db
    db.close()


def _window(p: dict) -> tuple[str, str]:
    return p["window_start"], p["window_end"]


def test_import_9_clear_plus_ambiguous_uses_create_formula(base, appdb, today, tmp_path):
    """AC-W5 + AC-W7: ambiguous / bad tokens do not lift the count to 10."""
    pairs = [(D(2030, m, 15), None) for m in range(1, 10)]                       # 9 clear dates
    pairs += [("10/8/2030", "24/09/206"), ("3/4/2030", "1/2/2030")]               # ambiguous / bad
    path = tmp_path / "x" / "Planning Progress App-Nine.xlsx"
    path.parent.mkdir()
    build_workbook(path, uat=_uat(pairs), tp=[], defects=[[1]])
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == CREATE_WINDOW


def test_import_10_clear_uses_data(base, appdb, today, tmp_path):
    pairs = [(D(2030, m, 15), None) for m in range(1, 11)]
    path = tmp_path / "x" / "Planning Progress App-Ten.xlsx"
    path.parent.mkdir()
    build_workbook(path, uat=_uat(pairs), tp=[], defects=[[1]])
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == ("2029-10-01", "2031-01-31")
    assert _window(appdb.get_project(p["id"])) == ("2029-10-01", "2031-01-31")


def test_create_ignores_config_rules_q2(tmp_path, today):
    cfg_file = tmp_path / "cfg" / "config.toml"
    cfg_file.parent.mkdir()
    cfg_file.write_text(f'[storage]\ndata_dir = "{(tmp_path / "root").as_posix()}"\n'
                        '[rules]\ndate_window_start = "2026-08-01"\ndate_window_end = "2027-12-31"\n',
                        encoding="utf-8")
    base = load_config(cfg_file)
    db = projects.open_app_db(base)
    try:
        (tmp_path / "f").mkdir()
        p = projects.create_project(base, db, PERSON, name="App-Q", folder=tmp_path / "f")
        assert _window(db.get_project(p["id"])) == CREATE_WINDOW
        cfg = projects.project_config(base, db.get_project(p["id"]))
        assert (cfg.window_start, cfg.window_end) == (d(2026, 6, 1), d(2028, 6, 30))
        assert not [e for e in db.events(limit=10_000) if e["action"] == "window"]
    finally:
        db.close()
    db = projects.open_app_db(base)                     # backfill does not touch a project with a window
    try:
        assert _window(db.get_project(p["id"])) == CREATE_WINDOW
        assert not [e for e in db.events(limit=10_000) if e["action"] == "window"]
    finally:
        db.close()


# --------------------------------------------------------------------------- backfill

def test_backfill_start_missing_only_and_event_ts(base):
    db = AppDb(base.root_dir / "app.db")
    with db.transaction():
        db.insert_project({"id": "p001", "name": "App-A", "excel_path": "a.xlsx", "created_at": "t",
                           "created_by": "t", "window_start": None, "window_end": "2027-06-30"})
        db.insert_project({"id": "p002", "name": "App-B", "excel_path": "b.xlsx", "created_at": "t",
                           "created_by": "t", "window_start": "", "window_end": ""})
    db.close()
    db = AppDb(base.root_dir / "app.db")
    try:
        assert dw.backfill_windows(db, base, TODAY_TS) == ["p001", "p002"]
        assert _window(db.get_project("p001")) == ("2026-08-01", "2027-06-30")
        assert _window(db.get_project("p002")) == ("2026-08-01", "2027-03-31")
        ev = {e["project_id"]: e for e in db.events(limit=10_000) if e["action"] == "window"}
        assert ev["p001"]["detail"] == "2026-08-01 .. 2027-06-30 (migrated)"
        assert ev["p002"]["detail"] == "2026-08-01 .. 2027-03-31 (migrated)"
        assert all(e["ts"] == TODAY_TS and e["editor"] == "system" for e in ev.values())
        assert dw.backfill_windows(db, base, TODAY_TS) == []                  # idempotent
        assert len([e for e in db.events(limit=10_000) if e["action"] == "window"]) == 2
    finally:
        db.close()


def test_every_app_db_opener_goes_through_open_app_db():
    """Every app.db opener in src goes through projects.open_app_db (AppDb only in projects / sqlite_repo)."""
    src = ROOT / "src" / "uat_tracker"
    users = sorted(str(p.relative_to(src)).replace("\\", "/") for p in src.rglob("*.py")
                   if re.search(r"\bAppDb\(", p.read_text(encoding="utf-8")))
    assert users == ["services/projects.py", "storage/sqlite_repo.py"]


# --------------------------------------------------------------------------- in-window values still work

@pytest.fixture
def imported(cfg, repo):
    run_import(cfg, repo, editor="t")
    return cfg, repo


def test_edit_on_window_edges_is_accepted(imported):
    cfg, repo = imported
    changed = edit_item(cfg, repo, "Test Progress", "TP-6", {"planned_finish": "2027-03-31"}, reason="moved",
                        actor=PMO_ACTOR)
    assert changed
    assert repo.load_items("Test Progress")["TP-6"]["planned_finish"] == "2027-03-31"
    edit_item(cfg, repo, "Test Progress", "TP-6", {"planned_start": "2026-08-01"}, reason="moved",
              actor=PMO_ACTOR)
    assert repo.load_items("Test Progress")["TP-6"]["planned_start"] == "2026-08-01"


def test_add_task_inside_window_is_accepted(imported):
    cfg, repo = imported
    new_id = add_task(cfg, repo, group="A", task_name="Task Q", responsible="Tester One",
                      start_date="2027-03-31", actor=PMO_ACTOR)
    assert new_id


def test_resolve_review_inside_window_is_accepted(imported):
    cfg, repo = imported
    r = next(r for r in repo.open_reviews() if r["problem"] == "out_of_window" and r["token"] == "29/09/2027")
    assert resolve_review(cfg, repo, r["id"], "2027-03-01", actor=PMO_ACTOR)
    assert r["id"] not in {x["id"] for x in repo.open_reviews()}


# --------------------------------------------------------------------------- texts

@pytest.fixture
def lang():
    old = i18n.get_lang()
    yield i18n.set_lang
    i18n.set_lang(old)


def test_window_texts_en_th(lang):
    from uat_tracker.services.edits import OutsideWindowEditError
    from uat_tracker.ui.dialogs import error_text
    exc = OutsideWindowEditError("start_date", "2027-05-10", d(2026, 8, 1), d(2027, 3, 31))
    lang("th")
    th = error_text(exc)
    assert "ตั้งค่า (Settings) > โปรเจกต์" in th and "Admin, PMO หรือ User BU/PM" in th
    assert "10-May-2027" in th and "(01-Aug-2026 - 31-Mar-2027)" in th
    assert "อัตโนมัติ" in i18n.t("proj.window_note") and i18n.t("proj.window_rereading").strip()
    lang("en")
    en = error_text(exc)
    assert en.endswith("is outside this project's date window (01-Aug-2026 - 31-Mar-2027). An Admin, PMO or "
                       "User BU/PM can change the window in Settings > Project.")
    assert "automatically" in i18n.t("proj.window_note")
    assert "config.toml" not in en + th


def test_resolve_error_window_text_translated(lang):
    from uat_tracker.services.resolve import OutsideWindowResolveError, ResolveError
    from uat_tracker.ui.dialogs import error_text
    exc = OutsideWindowResolveError("finish_date", "2027-05-10", d(2026, 8, 1), d(2027, 3, 31))
    assert isinstance(exc, ResolveError) and isinstance(exc, dw.OutsideWindow)
    lang("th")
    assert "ตั้งค่า (Settings) > โปรเจกต์" in error_text(exc)


def test_no_raw_str_exc_left_where_window_errors_can_show():
    """Every UI except-block around edit / add / resolve / restore uses error_text(exc)."""
    ui = ROOT / "src" / "uat_tracker" / "ui"
    for rel in ("dialogs.py", "screens/conflicts.py", "screens/defects.py", "screens/history.py"):
        text = (ui / rel).read_text(encoding="utf-8")
        for m in re.finditer(r"except \(([^)]*(?:EditError|ResolveError)[^)]*)\) as exc:\n(.*)\n", text):
            assert "error_text(exc)" in m.group(2), (rel, m.group(0))


# --------------------------------------------------------------------------- re-read after a window change

def test_reread_audit_is_import_by_the_settings_editor(base, appdb, today, tmp_path):
    path = tmp_path / "x" / "Planning Progress App-A.xlsx"
    path.parent.mkdir()
    build_workbook(path, uat=_uat([(D(2026, 9, 1), "10/05/2027")]), tp=[], defects=[[1]])
    p = projects.import_project(base, appdb, PERSON, path=path)
    projects.set_window(base, appdb, PERSON, p["id"], d(2026, 8, 1), d(2027, 3, 31))
    cfg, repo = projects.open_project(base, appdb.get_project(p["id"]))
    try:
        run_import(cfg, repo, editor="t")
        task = next(r for r in repo.load_items("UAT Plan").values() if r["task_name"] == "Task 1")
        assert task["finish_date"] is None
        projects.set_window(base, appdb, PERSON, p["id"], d(2026, 8, 1), d(2027, 12, 31))
        cfg2 = apply_overrides(projects.project_config(base, appdb.get_project(p["id"])), repo)
        assert projects.reread_after_window(cfg2, repo, EDITOR) is not None
        row = repo.conn.execute("SELECT editor, channel, new_value FROM audit_log WHERE item_id = ? AND "
                                "field = 'finish_date' ORDER BY id DESC LIMIT 1", (task["id"],)).fetchone()
        assert row["editor"] == EDITOR and row["channel"] == "import" and "10-May-2027" in row["new_value"]
        n_audit = repo.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        projects.reread_after_window(cfg2, repo, EDITOR)          # same window again: nothing changes
        assert repo.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == n_audit
        assert not [r for r in repo.open_reviews() if r["problem"] == "out_of_window"]
    finally:
        repo.close()
