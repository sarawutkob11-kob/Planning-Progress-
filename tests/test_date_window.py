"""Per-project date window (change request 09-Dec-2026, AC-W1..AC-W23). Fictional data only."""

from __future__ import annotations

import datetime as dt
import os
import string
import types
from pathlib import Path

import pytest

from conftest import D, PMO_ACTOR, TP_HEADER, build_workbook, uat_row
from uat_tracker.config import Config, apply_overrides, load_config
from uat_tracker.services import date_window as dw
from uat_tracker.services import projects
from uat_tracker.services.edits import EditError, OutsideWindowEditError, edit_item
from uat_tracker.services.importer import run_import
from uat_tracker.services.items import add_application, add_defect, add_task
from uat_tracker.services.resolve import OutsideWindowResolveError, ResolveError, resolve_review
from uat_tracker.storage.app_db import AppDb
from uat_tracker.ui import i18n

d = dt.date


# --------------------------------------------------------------------------- T60: formulas

@pytest.mark.parametrize("day, months, start, end", [
    (d(2026, 12, 9), 0, d(2026, 12, 1), d(2026, 12, 31)),
    (d(2026, 12, 9), 1, d(2027, 1, 1), d(2027, 1, 31)),
    (d(2027, 1, 15), -1, d(2026, 12, 1), d(2026, 12, 31)),
    (d(2027, 8, 31), -6, d(2027, 2, 1), d(2027, 2, 28)),
    (d(2027, 8, 31), 6, d(2028, 2, 1), d(2028, 2, 29)),       # leap year
    (d(2026, 12, 9), -24, d(2024, 12, 1), d(2024, 12, 31)),
])
def test_month_start_end(day, months, start, end):
    assert dw.month_start(day, months) == start
    assert dw.month_end(day, months) == end


def test_window_for_create_ac_w1_w2():
    assert dw.window_for_create(d(2026, 12, 9)) == (d(2026, 6, 1), d(2028, 6, 30))
    assert dw.window_for_create(d(2027, 8, 31)) == (d(2027, 2, 1), d(2029, 2, 28))
    assert dw.window_for_create(d(2026, 8, 29)) == (d(2026, 2, 1), d(2028, 2, 29))


def _ac_w3_dates() -> list[dt.date]:
    return [d(2027, 4, 5), d(2027, 5, 10), d(2027, 6, 1), d(2027, 7, 15), d(2027, 8, 20), d(2027, 9, 9),
            d(2027, 10, 1), d(2027, 11, 11), d(2027, 12, 24), d(2028, 1, 10), d(2028, 3, 20)]


def _ac_w4_dates() -> list[dt.date]:
    normal = [d(2026, 8, 3), d(2026, 8, 20)] + [d(2026, 9, 1) + dt.timedelta(days=10 * i) for i in range(17)]
    normal.append(d(2027, 3, 15))
    assert len(normal) == 20 and max(normal) == d(2027, 3, 15)
    return normal + [d(2028, 9, 29)]                           # typo year; 1/4/1900 is outside SANITY


def test_window_from_dates_ac_w3():
    assert dw.window_from_dates(_ac_w3_dates(), d(2026, 12, 9)) == (d(2027, 1, 1), d(2028, 6, 30))


def test_window_from_dates_ac_w4_typo_does_not_stretch():
    dates = _ac_w4_dates()
    assert len(dates) == 21
    assert dw.window_from_dates(dates, d(2026, 12, 9)) == (d(2026, 5, 1), d(2027, 6, 30))


def test_window_from_dates_order_does_not_matter():
    dates = _ac_w4_dates()
    assert dw.window_from_dates(list(reversed(dates)), d(2026, 12, 9)) == (d(2026, 5, 1), d(2027, 6, 30))


@pytest.mark.parametrize("n", [0, 1, 9])
def test_few_dates_use_create_formula_ac_w5(n):
    dates = [d(2030, 1, 1)] * n
    assert dw.window_from_dates(dates, d(2026, 12, 9)) == (d(2026, 6, 1), d(2028, 6, 30))


def test_ten_dates_use_data():
    dates = [d(2030, 1, 1)] * 10
    assert dw.window_from_dates(dates, d(2026, 12, 9)) == (d(2029, 10, 1), d(2030, 4, 30))


def test_nearest_rank_integer_n60():
    # float: 0.05 * 60 = 3.0000000000000004 -> ceil 4 (wrong). Integer rank = 3.
    base = d(2027, 1, 1)
    dates = [base + dt.timedelta(days=31 * i) for i in range(60)]
    s = sorted(dates)
    start, end = dw.window_from_dates(dates, d(2026, 12, 9))
    assert start == dw.month_start(s[2], -3)
    assert end == dw.month_end(s[56], 3)                     # rank(95, 60) = 57
    assert dw._rank(5, 60) == 3 and dw._rank(95, 60) == 57
    assert dw._rank(5, 21) == 2 and dw._rank(95, 21) == 20
    assert dw._rank(5, 10) == 1 and dw._rank(95, 10) == 10


def test_constants():
    assert dw.MIN_DATES == 10
    assert (dw.CREATE_MONTHS_BEFORE, dw.CREATE_MONTHS_AFTER, dw.DATA_MARGIN_MONTHS) == (6, 18, 3)
    assert (dw.P_LOW, dw.P_HIGH) == (5, 95)
    assert (dw.SANITY.start, dw.SANITY.end) == (d(2000, 1, 1), d(2099, 12, 31))
    assert dw.SYSTEM_EDITOR == "system"


# --------------------------------------------------------------------------- T60: outside-window error

class _Err(dw.OutsideWindow):
    pass


def _cfg(tmp_path, start=d(2026, 8, 1), end=d(2027, 3, 31)) -> Config:
    return Config(excel_path=None, data_dir=tmp_path / "data", window_start=start, window_end=end,
                  profile_file=tmp_path / "profile" / "profile.json")


def test_window_message_text():
    msg = dw.window_message("start_date", "2027-05-10", d(2026, 8, 1), d(2027, 3, 31))
    assert "10-May-2027" in msg and "01-Aug-2026" in msg and "31-Mar-2027" in msg
    assert "window" in msg and "Settings > Project" in msg
    assert "config.toml" not in msg


def test_check_in_window(tmp_path):
    cfg = _cfg(tmp_path)
    for iso in (None, "", "2026-08-01", "2027-03-31", "2026-12-09"):
        dw.check_in_window(cfg, "start_date", iso, _Err)
    with pytest.raises(_Err) as ei:
        dw.check_in_window(cfg, "finish_date", "2027-05-10", _Err)
    exc = ei.value
    assert (exc.field, exc.value, exc.start, exc.end) == ("finish_date", "2027-05-10", d(2026, 8, 1), d(2027, 3, 31))
    assert "Settings" in str(exc) and "config.toml" not in str(exc)
    with pytest.raises(_Err):
        dw.check_in_window(cfg, "finish_date", "2026-07-31", _Err)


# --------------------------------------------------------------------------- T61: dates in a workbook

def _uat(starts_finishes) -> list[list]:
    rows = [uat_row("A", None, "Setup")]
    for i, (s, f) in enumerate(starts_finishes, start=1):
        rows.append(uat_row(None, i, f"Task {i}", "Tester One", "Not Start", s, f))
    return rows


def _tp(rows_dates) -> list[list]:
    """rows_dates: [(planned_start, planned_finish, actual_start, actual_finish)]"""
    return [[i, f"App-{i}", "Tester One", 1, 0, 0, 0, 0, ps, pf, as_, af, None, None, "Not Start"]
            for i, (ps, pf, as_, af) in enumerate(rows_dates, start=1)]


def _defects(rows_dates) -> list[list]:
    """rows_dates: [(defect_date, fix_target_date)]; plus pre-numbered empty rows (not counted)."""
    out = [[i, dd, "App-A", f"Issue {i}", "Open", 3, "Tester One", fx, None, "Tester One", None]
           for i, (dd, fx) in enumerate(rows_dates, start=1)]
    return out + [[len(out) + 1], [len(out) + 2]]


def _sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_dates_in_workbook_counts_clear_dates_only_ac_w7(tmp_path):
    clean = build_workbook(tmp_path / "clean.xlsx",
                           uat=_uat([("05/04/2027", D(2027, 5, 10)),
                                     ("10/10/2027 => 15/10/2027", "20/11/2027")]),
                           tp=_tp([(D(2027, 6, 1), D(2027, 7, 15), None, None)]),
                           defects=_defects([(D(2027, 8, 20), D(2028, 3, 20))]))
    noisy = build_workbook(tmp_path / "noisy.xlsx",
                           uat=_uat([("05/04/2027", D(2027, 5, 10)),
                                     ("10/10/2027 => 15/10/2027", "20/11/2027"),
                                     ("10/8/2027", "24/09/206")]),
                           tp=_tp([(D(2027, 6, 1), D(2027, 7, 15), "1/4/1900", "29-Feb-2027")]),
                           defects=_defects([(D(2027, 8, 20), D(2028, 3, 20))]))
    got = sorted(dw.dates_in_workbook(clean))
    assert got == [d(2027, 4, 5), d(2027, 5, 10), d(2027, 6, 1), d(2027, 7, 15), d(2027, 8, 20),
                   d(2027, 10, 10), d(2027, 10, 15), d(2027, 11, 20), d(2028, 3, 20)]   # history counted
    assert sorted(dw.dates_in_workbook(noisy)) == got
    today = d(2026, 12, 9)
    assert (dw.window_from_dates(dw.dates_in_workbook(noisy), today)
            == dw.window_from_dates(dw.dates_in_workbook(clean), today))


def test_dates_in_workbook_skips_group_headers_grand_total_and_rows_above_group(tmp_path):
    uat = [uat_row(None, 1, "Above any group", "Tester One", None, D(2030, 1, 1), D(2030, 1, 2)),
           uat_row("A", None, "Setup", start=D(2031, 1, 1)),
           uat_row(None, 1, "Task 1", "Tester One", None, D(2027, 4, 5), None)]
    tp = _tp([(D(2027, 6, 1), None, None, None)]) + [[None, "Grand Total", None, 1, 0, 0, 0, 0, D(2032, 1, 1)]]
    path = build_workbook(tmp_path / "w.xlsx", uat=uat, tp=tp, defects=[[1], [2]])
    assert sorted(dw.dates_in_workbook(path)) == [d(2027, 4, 5), d(2027, 6, 1)]


def test_dates_in_workbook_header_overrides(tmp_path):
    header = list(TP_HEADER)
    header[header.index("Planned Start")] = "Plan Begin"
    path = tmp_path / "o.xlsx"
    build_workbook(path, uat=_uat([]), tp=_tp([(D(2027, 6, 1), None, None, None)]), defects=[[1]],
                   tp_header=header)
    with pytest.raises(Exception):
        dw.dates_in_workbook(path)
    got = dw.dates_in_workbook(path, {"Test Progress": {"planned_start": ["Plan Begin"]}})
    assert got == [d(2027, 6, 1)]


def test_dates_in_workbook_does_not_touch_the_file(tmp_path):
    path = build_workbook(tmp_path / "w.xlsx", uat=_uat([(D(2027, 4, 5), "10/05/2027")]), tp=_tp([]),
                          defects=[[1]])
    before = (_sha(path), path.stat().st_mtime_ns)
    assert sorted(dw.dates_in_workbook(path)) == [d(2027, 4, 5), d(2027, 5, 10)]
    assert (_sha(path), path.stat().st_mtime_ns) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["w.xlsx"]


# --------------------------------------------------------------------------- T62: create / import / migrate


PERSON = projects.Person("pmo@example.com", "Tester", "One")
TODAY_TS = "2026-12-09T10:00:00+07:00"
CREATE_WINDOW = ("2026-06-01", "2028-06-30")


@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr("uat_tracker.services.projects.now_iso", lambda: TODAY_TS)
    return TODAY_TS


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


def _window(project: dict) -> tuple[str, str]:
    return project["window_start"], project["window_end"]


def _ac_w3_workbook(path):
    dates = _ac_w3_dates()                                     # 11 dates, 2027-04-05 .. 2028-03-20
    pairs = [(D(x.year, x.month, x.day), None) for x in dates[:5]]
    tp = [(D(x.year, x.month, x.day), None, None, None) for x in dates[5:9]]
    defects = [(D(x.year, x.month, x.day), None) for x in dates[9:]]
    path.parent.mkdir(parents=True, exist_ok=True)
    return build_workbook(path, uat=_uat(pairs), tp=_tp(tp), defects=_defects(defects))


def _first_read(base, project):
    cfg, repo = projects.open_project(base, project)
    try:
        run_import(cfg, repo, editor="t")
        items = {s: repo.load_items(s) for s in ("UAT Plan", "Test Progress", "Defect List")}
        return cfg, items, repo.open_reviews()
    finally:
        repo.close()


def test_create_ac_w1(base, appdb, today, tmp_path):
    (tmp_path / "f").mkdir()
    p = projects.create_project(base, appdb, PERSON, name="App-A", folder=tmp_path / "f")
    assert _window(appdb.get_project(p["id"])) == CREATE_WINDOW
    cfg = projects.project_config(base, p)
    assert (cfg.window_start, cfg.window_end) == (d(2026, 6, 1), d(2028, 6, 30))
    events = appdb.events(p["id"])
    assert [e["action"] for e in events] == ["created"]           # no extra event


def test_create_ac_w2(base, appdb, monkeypatch, tmp_path):
    monkeypatch.setattr("uat_tracker.services.projects.now_iso", lambda: "2027-08-31T23:30:00+07:00")
    (tmp_path / "f").mkdir()
    p = projects.create_project(base, appdb, PERSON, name="App-B", folder=tmp_path / "f")
    assert _window(p) == ("2027-02-01", "2029-02-28")


def test_import_from_data_ac_w3(base, appdb, today, tmp_path):
    path = _ac_w3_workbook(tmp_path / "x" / "Planning Progress App-A.xlsx")
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == ("2027-01-01", "2028-06-30")             # base [rules] window has no effect
    assert [e["action"] for e in appdb.events(p["id"])] == ["imported"]
    _cfg_, items, reviews = _first_read(base, p)
    assert not [r for r in reviews if r["problem"] == "out_of_window"]
    assert all(r["start_date"] for r in items["UAT Plan"].values())
    assert all(r["planned_start"] for r in items["Test Progress"].values())
    assert all(r["defect_date"] for r in items["Defect List"].values())


def test_import_typos_do_not_stretch_ac_w4(base, appdb, today, tmp_path):
    normal = _ac_w4_dates()[:20]
    pairs = [(D(a.year, a.month, a.day), D(b.year, b.month, b.day)) for a, b in zip(normal[::2], normal[1::2])]
    pairs.append(("29/09/2028", "1/4/1900"))
    path = tmp_path / "x" / "Planning Progress App-W4.xlsx"
    path.parent.mkdir()
    build_workbook(path, uat=_uat(pairs), tp=[], defects=[[1]])
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == ("2026-05-01", "2027-06-30")
    _cfg_, items, reviews = _first_read(base, p)
    assert sorted(r["raw_value"] for r in reviews) == ["1/4/1900", "29/09/2028"]
    assert {r["problem"] for r in reviews} <= {"out_of_window", "bad_date"}
    typo_rows = [r for r in items["UAT Plan"].values() if r["task_name"] == "Task 11"]
    assert typo_rows[0]["start_date"] is None and typo_rows[0]["finish_date"] is None


@pytest.mark.parametrize("n", [0, 5, 9])
def test_import_few_dates_ac_w5(base, appdb, today, tmp_path, n):
    pairs = [(D(2030, 1, 1 + i), None) for i in range(n)]
    path = tmp_path / "x" / f"Planning Progress App-{n}.xlsx"
    path.parent.mkdir()
    build_workbook(path, uat=_uat(pairs), tp=[], defects=[[1]])
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == CREATE_WINDOW


def test_import_link_ac_w6(base, appdb, today, tmp_path, monkeypatch):
    from uat_tracker.services import sharepoint_link
    from uat_tracker.services.sharepoint_link import SyncedLibrary
    mount = tmp_path / "OneDrive - Contoso" / "Team - Documents"
    _ac_w3_workbook(mount / "UAT" / "Planning Progress App-A.xlsx")
    host = "https://contoso.sharepoint.com"
    libs = [SyncedLibrary(f"{host}/sites/Team/Shared Documents", str(mount))]
    monkeypatch.setattr(sharepoint_link, "synced_libraries", lambda: list(libs))
    link = f"{host}/sites/Team/Shared%20Documents/UAT/Planning%20Progress%20App-A.xlsx"
    p = projects.import_project_link(base, appdb, PERSON, link=link)
    assert _window(p) == ("2027-01-01", "2028-06-30")


def test_import_when_reading_dates_fails_uses_create_formula(base, appdb, today, tmp_path, monkeypatch, caplog):
    path = _ac_w3_workbook(tmp_path / "x" / "Planning Progress App-A.xlsx")

    def boom(*_a, **_k):
        raise RuntimeError("cannot read")
    monkeypatch.setattr(projects, "dates_in_workbook", boom)
    p = projects.import_project(base, appdb, PERSON, path=path)
    assert _window(p) == CREATE_WINDOW
    assert "date window" in caplog.text


def test_migrate_single_file_keeps_window_ac_w8(tmp_path, monkeypatch):
    import uat_tracker.excel.writer as writer_mod
    from uat_tracker.services.migrate_multi import migrate
    from uat_tracker.storage.sqlite_repo import SqliteRepository
    monkeypatch.setattr(writer_mod, "excel_windows_for", lambda path: [])
    xl = tmp_path / "od" / "UAT Planning.xlsx"
    xl.parent.mkdir()
    build_workbook(xl)
    old_dir = tmp_path / "UATTracker"
    old_dir.mkdir()
    win = dict(window_start=d(2026, 8, 1), window_end=d(2027, 12, 31))
    old_cfg = Config(excel_path=xl, data_dir=old_dir, profile_file=old_dir / "profile.json", **win)
    repo = SqliteRepository(old_cfg.db_path)
    run_import(old_cfg, repo, editor="t")
    repo.close()
    base = Config(excel_path=xl, data_dir=tmp_path / "PlanningProgress",
                  profile_file=tmp_path / "PlanningProgress" / "profile.json", **win)
    rep = migrate(base, old_dir, confirm=True, today=d(2026, 11, 6))
    assert rep.done
    db = projects.open_app_db(base)
    try:
        assert _window(db.get_project(rep.project_id)) == ("2026-08-01", "2027-12-31")
        assert not [e for e in db.events(rep.project_id) if e["action"] == "window"]   # no backfill needed
    finally:
        db.close()


# --------------------------------------------------------------------------- T63: older projects + precedence


def _seed_old_projects(root) -> None:
    """A (no window), B (archived, no window), C (window set in Settings) - like app.db before this change."""
    db = AppDb(root / "app.db")
    try:
        with db.transaction():
            for pid, name, extra in (("p001", "App-A", {}), ("p002", "App-B", {"archived": 1}),
                                     ("p003", "App-C", {"window_start": "2026-09-01", "window_end": "2027-06-30"})):
                db.insert_project({"id": pid, "name": name, "excel_path": str(root / f"{name}.xlsx"),
                                   "created_at": "2026-11-10T09:00:00+07:00", "created_by": "Tester One", **extra})
    finally:
        db.close()


def _window_events(db) -> list[dict]:
    return [e for e in db.events(limit=10_000) if e["action"] == "window"]


def _write_toml(path, rules: str = ""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'[storage]\ndata_dir = "{(path.parent / "root").as_posix()}"\n{rules}', encoding="utf-8")
    return path


def test_backfill_ac_w9_w11(tmp_path):
    base = load_config(_write_toml(tmp_path / "cfg" / "config.toml"))
    assert (base.window_start, base.window_end) == (d(2026, 8, 1), d(2027, 3, 31))
    _seed_old_projects(base.root_dir)
    db = projects.open_app_db(base)
    try:
        assert _window(db.get_project("p001")) == ("2026-08-01", "2027-03-31")
        assert _window(db.get_project("p002")) == ("2026-08-01", "2027-03-31")
        assert _window(db.get_project("p003")) == ("2026-09-01", "2027-06-30")
        ev = _window_events(db)
        assert sorted(e["project_id"] for e in ev) == ["p001", "p002"]
        assert all(e["editor"] == "system" and e["detail"] == "2026-08-01 .. 2027-03-31 (migrated)" for e in ev)
        before = db.events(limit=10_000)
    finally:
        db.close()
    db = projects.open_app_db(base)                                 # AC-W11: second time, nothing new
    try:
        assert db.events(limit=10_000) == before
        assert _window(db.get_project("p001")) == ("2026-08-01", "2027-03-31")
    finally:
        db.close()


def test_backfill_uses_config_rules_ac_w10(tmp_path):
    rules = '[rules]\ndate_window_start = "2026-08-01"\ndate_window_end = "2027-12-31"\n'
    base = load_config(_write_toml(tmp_path / "cfg" / "config.toml", rules))
    _seed_old_projects(base.root_dir)
    db = projects.open_app_db(base)
    try:
        assert _window(db.get_project("p001")) == ("2026-08-01", "2027-12-31")
        assert _window(db.get_project("p003")) == ("2026-09-01", "2027-06-30")
    finally:
        db.close()


def test_backfill_fills_only_the_empty_column(tmp_path, base):
    db = AppDb(base.root_dir / "app.db")
    with db.transaction():
        db.insert_project({"id": "p001", "name": "App-A", "excel_path": "x.xlsx", "created_at": "t",
                           "created_by": "t", "window_start": "2026-09-01", "window_end": ""})
    db.close()
    db = projects.open_app_db(base)
    try:
        assert _window(db.get_project("p001")) == ("2026-09-01", "2027-03-31")
    finally:
        db.close()


def test_backfill_nothing_to_do_opens_no_transaction(base, monkeypatch):
    db = projects.open_app_db(base)
    try:
        def no_tx():
            raise AssertionError("no write transaction expected")
        monkeypatch.setattr(db, "transaction", no_tx)
        assert dw.backfill_windows(db, base, TODAY_TS) == []
    finally:
        db.close()


def test_backfill_failure_does_not_block_opening(tmp_path, base, monkeypatch, caplog):
    _seed_old_projects(base.root_dir)

    def boom(*_a, **_k):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(projects, "backfill_windows", boom)
    db = projects.open_app_db(base)
    try:
        assert db.get_project("p001")["window_start"] is None
        cfg = projects.project_config(base, db.get_project("p001"))       # falls back to base, as before
        assert (cfg.window_start, cfg.window_end) == (base.window_start, base.window_end)
    finally:
        db.close()
    assert "date window of older projects" in caplog.text


def test_settings_wins_over_config_ac_w12(tmp_path):
    rules = '[rules]\ndate_window_start = "2026-08-01"\ndate_window_end = "2027-12-31"\n'
    base = load_config(_write_toml(tmp_path / "cfg" / "config.toml", rules))
    _seed_old_projects(base.root_dir)
    db = projects.open_app_db(base)
    try:
        cfg = projects.project_config(base, db.get_project("p003"))
        assert (cfg.window_start, cfg.window_end) == (d(2026, 9, 1), d(2027, 6, 30))
    finally:
        db.close()


def test_load_config_unchanged_ac_w13(tmp_path):
    empty = tmp_path / "empty.toml"
    empty.write_text("", encoding="utf-8")
    cfg = load_config(empty)
    assert (cfg.window_start, cfg.window_end) == (d(2026, 8, 1), d(2027, 3, 31))
    bad = tmp_path / "bad.toml"
    bad.write_text('[rules]\ndate_window_start = "2027-08-01"\ndate_window_end = "2027-03-31"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(bad)


def test_cli_pick_project_backfills(tmp_path, base):
    from uat_tracker import cli
    _seed_old_projects(base.root_dir)
    p = cli._pick_project(base, "p001")
    assert _window(p) == ("2026-08-01", "2027-03-31")


# --------------------------------------------------------------------------- T64: errors outside the window


OUT = "2027-05-10"


def _state(repo) -> tuple:
    items = {s: repo.load_items(s) for s in ("UAT Plan", "Test Progress", "Defect List")}
    audit = repo.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    pending = {s: repo.pending(s) for s in items}
    return items, audit, pending, repo.open_reviews()


def _check_window_error(exc, field: str) -> None:
    assert isinstance(exc, dw.OutsideWindow)
    assert (exc.field, exc.value, exc.start, exc.end) == (field, OUT, d(2026, 8, 1), d(2027, 3, 31))
    assert "Settings" in str(exc) and "window" in str(exc)
    assert "config.toml" not in str(exc)


@pytest.fixture
def imported(cfg, repo):
    run_import(cfg, repo, editor="t")
    return cfg, repo


def test_edit_item_outside_window_ac_w14(imported):
    cfg, repo = imported
    before = _state(repo)
    with pytest.raises(EditError) as ei:
        edit_item(cfg, repo, "Test Progress", "TP-6", {"planned_finish": OUT}, reason="moved", actor=PMO_ACTOR)
    assert isinstance(ei.value, OutsideWindowEditError)
    _check_window_error(ei.value, "planned_finish")
    assert _state(repo) == before


@pytest.mark.parametrize("add, kwargs, field", [
    (add_task, dict(group="A", task_name="Task X", responsible="Tester One", start_date=OUT), "start_date"),
    (add_application, dict(application="App-A", report_by="Tester One", planned_start="2026-09-01",
                           planned_finish=OUT), "planned_finish"),
    (add_defect, dict(system="App-A", detail="Issue", assigned_to="Tester One", fix_target_date=OUT),
     "fix_target_date"),
])
def test_add_item_outside_window_ac_w15(imported, add, kwargs, field):
    cfg, repo = imported
    before = _state(repo)
    with pytest.raises(EditError) as ei:
        add(cfg, repo, actor=PMO_ACTOR, **kwargs)
    _check_window_error(ei.value, field)
    assert _state(repo) == before


def test_resolve_review_outside_window_ac_w15(imported):
    cfg, repo = imported
    r = next(r for r in repo.open_reviews() if r["problem"] == "out_of_window" and r["token"] == "29/09/2027")
    before = _state(repo)
    with pytest.raises(ResolveError) as ei:
        resolve_review(cfg, repo, r["id"], OUT, actor=PMO_ACTOR)
    assert isinstance(ei.value, OutsideWindowResolveError)
    _check_window_error(ei.value, r["field"].removesuffix("_history"))
    assert _state(repo) == before


def test_resolve_conflict_new_value_keeps_window_data(imported, monkeypatch):
    from uat_tracker.services import resolve as resolve_mod
    cfg, repo = imported

    def edit(*_a, **_k):
        raise OutsideWindowEditError("planned_finish", OUT, cfg.window_start, cfg.window_end)
    monkeypatch.setattr(resolve_mod, "edit_item", edit)
    monkeypatch.setattr(repo, "get_conflict", lambda _id: {"status": "open", "sheet": "Test Progress",
                                                           "item_id": "TP-6", "field": "planned_finish"})
    with pytest.raises(OutsideWindowResolveError) as ei:
        resolve_mod.resolve_conflict(cfg, repo, 1, "new", actor=PMO_ACTOR, reason="r", new_value=OUT)
    _check_window_error(ei.value, "planned_finish")


def test_other_edit_errors_are_unchanged(imported):
    cfg, repo = imported
    with pytest.raises(EditError) as ei:
        edit_item(cfg, repo, "Test Progress", "TP-6", {"planned_finish": "not a date"}, actor=PMO_ACTOR)
    assert not isinstance(ei.value, dw.OutsideWindow)


def test_no_config_toml_hint_in_services_ac_w23():
    import uat_tracker.services as services_pkg
    folder = Path(services_pkg.__file__).parent
    for f in folder.glob("*.py"):
        assert "change the window in config.toml" not in f.read_text(encoding="utf-8"), f.name


# --------------------------------------------------------------------------- T65: translated text


@pytest.fixture
def lang():
    old = i18n.get_lang()
    yield i18n.set_lang
    i18n.set_lang(old)


def _window_exc() -> OutsideWindowEditError:
    return OutsideWindowEditError("planned_finish", OUT, d(2026, 8, 1), d(2027, 3, 31))


def test_error_text_translated_ac_w16(lang):
    from uat_tracker.ui.dialogs import error_text
    lang("th")
    th = error_text(_window_exc())
    assert "Settings" in th and "01-Aug-2026" in th and "31-Mar-2027" in th and "10-May-2027" in th
    assert "config.toml" not in th
    assert th.startswith(i18n.t("upd.p_finish"))
    lang("en")
    en = error_text(_window_exc())
    assert "Settings > Project" in en and "01-Aug-2026" in en and "config.toml" not in en
    assert en.startswith(i18n.t("upd.p_finish") + ": 10-May-2027")


def test_error_text_other_errors_unchanged(lang):
    from uat_tracker.ui.dialogs import error_text
    lang("th")
    exc = EditError("Status 'x' is not a standard value")
    assert error_text(exc) == str(exc)
    assert error_text(ValueError("boom")) == "boom"


def _fields(text: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def test_i18n_keys_ac_w17():
    for key in ("proj.window_out", "proj.window_note", "proj.window_rereading"):
        en, th = i18n.TEXT[key]
        assert en.strip() and th.strip(), key
        assert _fields(en) == _fields(th), key
        assert "config.toml" not in en + th
    assert _fields(i18n.TEXT["proj.window_out"][0]) == {"field", "date", "start", "end"}


# --------------------------------------------------------------------------- T66: read again after a window change


EDITOR = "Tester One <pmo@example.com>"


def _w18_workbook(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    return build_workbook(path, uat=_uat([(D(2026, 9, 1), "10/05/2027"), (D(2026, 10, 1), D(2027, 3, 15))]),
                          tp=[], defects=[[1]])


@pytest.fixture
def w18(base, appdb, today, tmp_path):
    """A project with window 2026-08-01..2027-03-31, read once: Task 1 finish 10/05/2027 is out of window."""
    path = _w18_workbook(tmp_path / "x" / "Planning Progress App-A.xlsx")
    p = projects.import_project(base, appdb, PERSON, path=path)
    projects.set_window(base, appdb, PERSON, p["id"], d(2026, 8, 1), d(2027, 3, 31))
    cfg, repo = projects.open_project(base, appdb.get_project(p["id"]))
    run_import(cfg, repo, editor="t")
    yield p["id"], path, repo
    repo.close()


def _task(repo, name):
    return next(r for r in repo.load_items("UAT Plan").values() if r["task_name"] == name)


def _new_cfg(base, appdb, repo, pid):
    return apply_overrides(projects.project_config(base, appdb.get_project(pid)), repo)


def test_widen_window_brings_dates_back_ac_w18(base, appdb, w18):
    pid, path, repo = w18
    assert _task(repo, "Task 1")["finish_date"] is None
    review = next(r for r in repo.open_reviews() if r["raw_value"] == "10/05/2027")
    assert review["problem"] == "out_of_window"
    before = _sha(path)
    projects.set_window(base, appdb, PERSON, pid, d(2026, 8, 1), d(2027, 12, 31))
    res = projects.reread_after_window(_new_cfg(base, appdb, repo, pid), repo, EDITOR)
    assert res is not None
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert review["id"] not in {r["id"] for r in repo.open_reviews()}
    assert _sha(path) == before


def test_shrink_window_sends_dates_to_review_ac_w19(base, appdb, w18):
    pid, _path, repo = w18
    assert _task(repo, "Task 2")["finish_date"] == "2027-03-15"
    projects.set_window(base, appdb, PERSON, pid, d(2026, 8, 1), d(2027, 2, 28))
    projects.reread_after_window(_new_cfg(base, appdb, repo, pid), repo, EDITOR)
    assert _task(repo, "Task 2")["finish_date"] is None
    assert [r for r in repo.open_reviews() if r["problem"] == "out_of_window" and r["field"] == "finish_date"
            and r["item_id"] == _task(repo, "Task 2")["id"]]


def test_reread_nothing_when_paused_or_missing(base, appdb, w18, tmp_path):
    import dataclasses
    from uat_tracker.services.importer import S_PAUSED
    pid, path, repo = w18
    cfg = _new_cfg(base, appdb, repo, pid)
    assert projects.reread_after_window(dataclasses.replace(cfg, excel_path=None), repo, EDITOR) is None
    gone = dataclasses.replace(cfg, excel_path=tmp_path / "gone.xlsx")
    assert projects.reread_after_window(gone, repo, EDITOR) is None
    with repo.transaction():
        repo.set_setting(S_PAUSED, "1")
    assert projects.reread_after_window(cfg, repo, EDITOR) is None


# UI (offscreen Qt)

@pytest.fixture
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def screen(qapp, base, appdb, w18, monkeypatch):
    from uat_tracker.services.auth import Actor
    from uat_tracker.ui.context import Ctx
    from uat_tracker.ui.screens import settings as set_mod
    from uat_tracker.ui.worker import wait_for_workers
    pid, path, repo = w18
    shown, restarts = [], []
    monkeypatch.setattr(set_mod, "info", lambda _p, msg: shown.append(("info", msg)))
    monkeypatch.setattr(set_mod, "error", lambda _p, msg: shown.append(("error", msg)))
    monkeypatch.setattr(set_mod, "confirm", lambda *_a, **_k: True)
    ctx = Ctx(projects.project_config(base, appdb.get_project(pid)), repo)
    ctx.actor = Actor(PERSON.email, "Admin", "Tester One")
    ctx.refresh_all = lambda: shown.append(("refresh", ""))
    ctx.app = types.SimpleNamespace(base=base, appdb=appdb, person=PERSON, win=None,
                                    restart_sync=lambda: restarts.append(ctx.cfg))
    scr = set_mod.SettingsScreen(ctx)
    scr.refresh()
    scr.shown, scr.restarts = shown, restarts
    yield scr
    wait_for_workers()


def test_settings_save_new_window_rereads_ac_w18(screen):
    from uat_tracker.ui.worker import wait_for_workers
    repo = screen.ctx.repo
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert len(screen.restarts) == 1 and screen.restarts[0].window_end == d(2027, 12, 31)
    assert _task(repo, "Task 1")["finish_date"] == "2027-05-10"
    assert not [r for r in repo.open_reviews() if r["raw_value"] == "10/05/2027"]
    assert ("info", i18n.t("set.saved")) in screen.shown and ("refresh", "") in screen.shown
    assert screen.ctx.cfg.window_end == d(2027, 12, 31)


def test_settings_save_same_window_reads_nothing_ac_w20(screen, monkeypatch):
    from uat_tracker.services import importer
    from uat_tracker.services.sync import SyncService
    from uat_tracker.ui.worker import wait_for_workers
    calls = []
    monkeypatch.setattr(projects, "reread_after_window", lambda *a, **k: calls.append("reread"))
    monkeypatch.setattr(importer, "run_import", lambda *a, **k: calls.append("import"))
    monkeypatch.setattr(SyncService, "pull", lambda *a, **k: calls.append("pull"))
    screen._save()
    wait_for_workers()
    assert calls == [] and screen.restarts == []
    assert ("info", i18n.t("set.saved")) in screen.shown


def test_settings_save_reread_busy_says_read_later_window_kept(screen, monkeypatch):
    from uat_tracker.services.sync import SyncBusy
    from uat_tracker.ui.worker import wait_for_workers

    def busy(*_a, **_k):
        raise SyncBusy("busy")
    monkeypatch.setattr(projects, "reread_after_window", busy)
    screen.win_to.setValue("2027-12-31")
    screen._save()
    wait_for_workers()
    assert ("info", i18n.t("proj.window_reread_later")) in screen.shown and ("refresh", "") in screen.shown  # T69
    assert screen.ctx.app.appdb.get_project(screen.ctx.cfg.project_id)["window_end"] == "2027-12-31"


# --------------------------------------------------------------------------- T67: documents

ROOT = Path(__file__).resolve().parents[1]


def test_full_example_rules_comment_ac_w21():
    raw = (ROOT / "config.full.example.toml").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("ascii")
    section = text.split("[rules]", 1)[1].split("\n[", 1)[0]
    comments = " ".join(line for line in section.splitlines() if line.startswith("#"))
    assert "Settings" in comments
    assert "date_window_start = 2026-08-01" in section and "date_window_end = 2027-03-31" in section


def test_readme_date_window_row_ac_w22():
    rows = [line for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("| Date window |")]
    assert len(rows) == 1
    assert "date_window_start" not in rows[0] and "Settings" in rows[0]
