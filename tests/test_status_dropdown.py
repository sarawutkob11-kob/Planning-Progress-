"""Status drop-down in the Excel file, 3 sheets (change request 04-Dec-2026, T46-T49): AC-V1..V17.

Fake data only (App-A, Tester One, pmo@example.com). Real file writes go through the sync with an
OpenpyxlWorkbook opener (tests only) or a fake COM worksheet; no real Excel, no real file outside tmp_path.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
import os
import shutil
from pathlib import Path

import openpyxl
import pytest
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import MultiCellRange
from openpyxl.worksheet.datavalidation import DataValidation

from uat_tracker.config import AlertsConfig, Config
from uat_tracker.excel import status_validation as sv
from uat_tracker.excel import writer as W
from uat_tracker.excel.sheets import DEFECT_LIST, SHEETS, TEST_PROGRESS, UAT_PLAN, with_overrides
from uat_tracker.excel.writer import (ComSheet, OpenpyxlSheet, OpenpyxlWorkbook, WorkbookBusy, WorkbookLocked,
                                      WriterError, ensure_status_validation, write_status_validation,
                                      write_workbook)
from uat_tracker.mail.sender import FakeSender
from uat_tracker.parsing import status as status_mod
from uat_tracker.parsing.headers import HeaderError, header_label, map_headers
from uat_tracker.services import importer as importer_mod
from uat_tracker.services import projects
from uat_tracker.services import sync as sync_mod
from uat_tracker.services.edits import edit_item
from uat_tracker.services.importer import S_PAUSED, S_STATUS_DV, run_import
from uat_tracker.services.items import add_defect, add_task
from uat_tracker.services.project_template import create_workbook, export_blank_form
from uat_tracker.services.sync import S_BLOCKED, S_ERROR_ALERTED, S_STATUS_DV_RETRY, SyncService, file_lock
from uat_tracker.storage.sqlite_repo import SqliteRepository

from conftest import DEF_HEADER, TP_HEADER, UAT_HEADER, WINDOW, add_test_user, build_workbook
from uat_tracker.services.auth import Actor

NAMES = (UAT_PLAN, TEST_PROGRESS, DEFECT_LIST)
TASK_F1 = '"Not Start,In progress,Blocked,Complete"'
DEF_F1 = '"Open,Assigned,Fixed,Retest,Close,Rejected"'
F1 = {UAT_PLAN: TASK_F1, TEST_PROGRESS: TASK_F1, DEFECT_LIST: DEF_F1}
TL_F1 = '"On track,At risk of delay,Delayed"'
PMO_EMAIL = "pmo@example.com"
PMO = Actor(PMO_EMAIL, "PMO", "Pat Pmo")
XL_MAX = 1_048_576


# --------------------------------------------------------------------------- helpers

def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def status_col(ws, sheet: str, overrides: dict | None = None) -> int:
    """1-based Status column found the app's way (the fixture UAT Plan has 2 'Status' headers)."""
    sd = with_overrides(SHEETS[sheet], overrides or {})
    labels = [header_label(c.value) for c in ws[1]]
    return map_headers(labels, list(sd.fields), sheet, sd.blank_first_as).columns["status"] + 1


def touching(ws, col: int) -> list[DataValidation]:
    """DVs that hold any cell of column col from row 2 down."""
    out = []
    for dv in ws.data_validations.dataValidation:
        if any(r.min_col <= col <= r.max_col and r.max_row >= 2 for r in dv.sqref.ranges):
            out.append(dv)
    return out


def assert_status_dv(ws, sheet: str, overrides: dict | None = None) -> None:
    """AC-V2 on a loaded sheet."""
    col = status_col(ws, sheet, overrides)
    letter = get_column_letter(col)
    dvs = touching(ws, col)
    assert len(dvs) == 1, (sheet, [str(d.sqref) for d in dvs])
    dv = dvs[0]
    assert str(dv.sqref) == f"{letter}2:{letter}{XL_MAX}"
    assert dv.type == "list" and dv.formula1 == F1[sheet]
    assert dv.errorStyle == "stop"
    assert dv.showErrorMessage is True and dv.allow_blank is True
    assert not dv.showDropDown                      # True would hide the arrow
    assert dv.error and dv.errorTitle == "Invalid Status"
    assert dv.error == "Choose a Status from the list: " + ", ".join(F1[sheet].strip('"').split(","))
    for d in ws.data_validations.dataValidation:     # header row never has a DV
        assert all(r.min_row >= 2 for r in d.sqref.ranges), str(d.sqref)


def assert_file_ok(path, overrides: dict | None = None) -> None:
    wb = openpyxl.load_workbook(path)
    for name in NAMES:
        assert_status_dv(wb[name], name, overrides)


def no_status_dv(path) -> bool:
    wb = openpyxl.load_workbook(path)
    return all(not touching(wb[n], status_col(wb[n], n)) for n in NAMES)


def dv_attrs(dv) -> tuple:
    return (dv.type, dv.formula1, dv.formula2, dv.operator, dv.errorStyle, dv.showErrorMessage,
            dv.showInputMessage, dv.allow_blank, dv.error, dv.errorTitle, dv.prompt, dv.promptTitle,
            dv.showDropDown)


def ranges(sqref) -> set[str]:
    return {r.coord for r in MultiCellRange(str(sqref)).ranges}


def make_cfg(tmp_path: Path, wb: Path, **kw) -> Config:
    kw.setdefault("alerts", AlertsConfig(pmo_email=PMO_EMAIL))
    return Config(excel_path=wb, data_dir=tmp_path / "data", window_start=WINDOW.start, window_end=WINDOW.end,
                  profile_file=tmp_path / "profile" / "profile.json", **kw)


class Recorder:
    """Opener for SyncService: records each call and how many backups existed at that moment."""

    def __init__(self, repo, fail: Exception | None = None, book=OpenpyxlWorkbook):
        self.repo, self.fail, self.book = repo, fail, book
        self.calls: list[Path] = []
        self.backups_at_call: list[int] = []

    def __call__(self, path):
        self.calls.append(Path(path))
        self.backups_at_call.append(len(self.repo.backups()))
        if self.fail is not None:
            raise self.fail
        return self.book(path)


@pytest.fixture
def proj(tmp_path):
    """Project whose file has NO Status drop-down. -> (cfg, repo, path)."""
    wb = build_workbook(tmp_path / "Book A.xlsx", status_dv=False)
    cfg = make_cfg(tmp_path, wb)
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_EMAIL, "PMO", first="Pat", last="Pmo")
    yield cfg, repo, wb
    repo.close()


@pytest.fixture
def proj_ok(tmp_path):
    """Project whose file already has the right Status drop-down."""
    wb = build_workbook(tmp_path / "Book B.xlsx")
    cfg = make_cfg(tmp_path, wb)
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    add_test_user(repo, PMO_EMAIL, "PMO", first="Pat", last="Pmo")
    yield cfg, repo, wb
    repo.close()


def events(repo, kind="write") -> list[dict]:
    return [e for e in reversed(repo.sync_events(200)) if e["kind"] == kind]


def retry_state(repo) -> dict:
    raw = repo.get_setting(S_STATUS_DV_RETRY)
    return json.loads(raw) if raw else {}


def dv_state(repo) -> dict | None:
    raw = repo.get_setting(S_STATUS_DV)
    return json.loads(raw) if raw else None


# --------------------------------------------------------------------------- AC-V1 rule, one source

def test_v1_lists_come_from_status_constants():
    assert sv.status_rule(UAT_PLAN).list_text == "Not Start,In progress,Blocked,Complete"
    assert sv.status_rule(TEST_PROGRESS).list_text == "Not Start,In progress,Blocked,Complete"
    assert sv.status_rule(DEFECT_LIST).list_text == "Open,Assigned,Fixed,Retest,Close,Rejected"
    assert sv.status_rule(UAT_PLAN).formula1 == TASK_F1 and sv.status_rule(DEFECT_LIST).formula1 == DEF_F1
    assert sv.status_rule(DEFECT_LIST).items == status_mod.DEFECT_STATUSES
    assert sv.status_rule(UAT_PLAN).error_message == \
        "Choose a Status from the list: Not Start, In progress, Blocked, Complete"
    with pytest.raises(KeyError):
        sv.status_rule("Notes")


def test_v1_monkeypatched_constants_change_the_rule_and_the_dv(monkeypatch, tmp_path):
    monkeypatch.setattr(status_mod, "TASK_STATUSES", ("Todo", "Doing", "Done"))
    monkeypatch.setattr(status_mod, "DEFECT_STATUSES", ("New", "Gone"))
    assert sv.status_rule(UAT_PLAN).formula1 == '"Todo,Doing,Done"'
    assert sv.status_rule(TEST_PROGRESS).items == ("Todo", "Doing", "Done")
    assert sv.status_rule(DEFECT_LIST).formula1 == '"New,Gone"'
    p = build_workbook(tmp_path / "x.xlsx", status_dv=False)
    book = OpenpyxlWorkbook(p)
    ensure_status_validation(book, SHEETS)
    book.save()
    book.close()
    wb = openpyxl.load_workbook(p)
    assert [d.formula1 for d in touching(wb[UAT_PLAN], status_col(wb[UAT_PLAN], UAT_PLAN))] == ['"Todo,Doing,Done"']
    assert [d.formula1 for d in touching(wb[DEFECT_LIST], status_col(wb[DEFECT_LIST], DEFECT_LIST))] == ['"New,Gone"']


@pytest.mark.parametrize("bad", [("Ok", "A,B"), ("Ok", "A;B")])
def test_v1_value_with_separator_is_refused(monkeypatch, bad):
    monkeypatch.setattr(status_mod, "TASK_STATUSES", bad)
    with pytest.raises(ValueError):
        sv.status_rule(UAT_PLAN)


def test_v1_formula1_length_limit(monkeypatch):
    monkeypatch.setattr(status_mod, "TASK_STATUSES", ("x" * 254,))
    assert len(sv.status_rule(UAT_PLAN).list_text) == 254          # just under the limit: fine
    monkeypatch.setattr(status_mod, "TASK_STATUSES", ("x" * 255,))
    with pytest.raises(ValueError):
        sv.status_rule(UAT_PLAN)
    monkeypatch.setattr(status_mod, "TASK_STATUSES", ("x" * 200, "y" * 54))   # 255 with the comma
    with pytest.raises(ValueError):
        sv.status_rule(UAT_PLAN)


def test_status_ref_and_message():
    assert sv.status_ref(1) == "A2:A1048576"
    assert sv.status_ref(9) == "I2:I1048576"
    assert sv.status_ref(27) == "AA2:AA1048576"
    assert sv.status_dv_message([], []) == ""
    assert sv.status_dv_message([UAT_PLAN, DEFECT_LIST], []) == "Status drop-down set on: UAT Plan, Defect List"
    assert sv.status_dv_message([UAT_PLAN], [(TEST_PROGRESS, "sheet is protected")]) == \
        "Status drop-down set on: UAT Plan; Status drop-down not set on Test Progress: sheet is protected"
    assert sv.status_dv_message([], [(TEST_PROGRESS, "sheet is protected")]) == \
        "Status drop-down not set on Test Progress: sheet is protected"


def test_remove_column_keeps_the_other_cells():
    assert ranges(sv.remove_column("A2:C10", 2)) == {"A2:A10", "C2:C10"}
    assert ranges(sv.remove_column("A1:C10", 2)) == {"A1:A10", "C1:C10", "B1"}     # header cell kept
    assert ranges(sv.remove_column("B2:B50", 2)) == set()
    assert ranges(sv.remove_column("D2:D9 B5", 2)) == {"D2:D9"}
    assert ranges(sv.remove_column("B1", 2)) == {"B1"}                              # row 1 only: untouched


def test_column_ok_rules():
    rule = sv.status_rule(UAT_PLAN)
    good = sv.new_openpyxl_dv(rule, 3)
    assert sv.column_ok([good], 3, rule)
    assert not sv.column_ok([], 3, rule)
    assert not sv.column_ok([good, sv.new_openpyxl_dv(rule, 3)], 3, rule)           # 2 DVs on the column
    other = DataValidation(type="whole", sqref="C5:C6")
    assert not sv.column_ok([good, other], 3, rule)                                 # another DV on Status
    assert sv.column_ok([good, DataValidation(type="whole", sqref="D2:D9")], 3, rule)
    wide = sv.new_openpyxl_dv(rule, 3)
    wide.sqref = MultiCellRange("B2:D1048576")                                      # spans Status: whole range
    assert sv.column_ok([wide], 3, rule)


# --------------------------------------------------------------------------- AC-V7 snapshot check (read-only)

def _snapshot(tmp_path, variant: str) -> tuple[Path, dict[str, int]]:
    p = build_workbook(tmp_path / f"snap-{variant}.xlsx")               # all 3 sheets right
    wb = openpyxl.load_workbook(p)
    ws = wb[UAT_PLAN]
    col = status_col(ws, UAT_PLAN)
    L = get_column_letter(col)
    dvs = ws.data_validations.dataValidation
    dvs.clear()
    if variant == "wrong_list":
        ws.add_data_validation(DataValidation(type="list", formula1='"Not Start,Done"', allow_blank=True,
                                              showErrorMessage=True, errorStyle="stop", sqref=f"{L}2:{L}{XL_MAX}"))
    elif variant == "warning":
        ws.add_data_validation(DataValidation(type="list", formula1=TASK_F1, allow_blank=True,
                                              showErrorMessage=True, errorStyle="warning",
                                              sqref=f"{L}2:{L}{XL_MAX}"))
    elif variant == "short_range":
        ws.add_data_validation(DataValidation(type="list", formula1=TASK_F1, allow_blank=True,
                                              showErrorMessage=True, errorStyle="stop", sqref=f"{L}2:{L}100"))
    elif variant == "arrow_hidden":
        ws.add_data_validation(DataValidation(type="list", formula1=TASK_F1, allow_blank=True, showDropDown=True,
                                              showErrorMessage=True, errorStyle="stop",
                                              sqref=f"{L}2:{L}{XL_MAX}"))
    elif variant == "ok":
        sv.set_openpyxl_status_dv(ws, col, sv.status_rule(UAT_PLAN))
    wb.save(p)
    w2 = openpyxl.load_workbook(p)
    cols = {n: status_col(w2[n], n) for n in NAMES}
    return p, cols


@pytest.mark.parametrize("variant,missing", [("none", (UAT_PLAN,)), ("wrong_list", (UAT_PLAN,)),
                                             ("warning", (UAT_PLAN,)), ("short_range", (UAT_PLAN,)),
                                             ("arrow_hidden", (UAT_PLAN,)), ("ok", ())])
def test_v7_check_snapshot_variants(tmp_path, monkeypatch, variant, missing):
    snap, cols = _snapshot(tmp_path, variant)
    before = (sha(snap), snap.stat().st_mtime_ns)

    def no_open(*a, **k):
        raise AssertionError("the check must not open Excel / a workbook")
    monkeypatch.setattr(W, "ComWorkbook", no_open)
    monkeypatch.setattr(W, "OpenpyxlWorkbook", no_open)
    check = sv.check_snapshot(snap, cols)
    assert check.missing == missing and check.protected == ()
    assert (sha(snap), snap.stat().st_mtime_ns) == before


def test_v7_no_dv_at_all_and_protected_and_absent_sheet(tmp_path):
    p = build_workbook(tmp_path / "s.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    cols = {n: status_col(wb[n], n) for n in NAMES}
    assert sv.check_snapshot(p, cols).missing == NAMES
    wb[TEST_PROGRESS].protection.sheet = True
    wb.save(p)
    check = sv.check_snapshot(p, cols)
    assert check.missing == NAMES and check.protected == (TEST_PROGRESS,)
    # protected but right -> not missing, not reported
    p2 = build_workbook(tmp_path / "s2.xlsx")
    wb2 = openpyxl.load_workbook(p2)
    wb2[TEST_PROGRESS].protection.sheet = True
    wb2.save(p2)
    assert sv.check_snapshot(p2, cols) == sv.StatusDvCheck((), ())
    # a sheet the file does not have -> missing
    assert sv.check_snapshot(p2, {UAT_PLAN: cols[UAT_PLAN], "Ghost": 2}).missing == ("Ghost",)


def test_v7_other_dv_overlapping_status_is_missing(tmp_path):
    p = build_workbook(tmp_path / "o.xlsx")
    wb = openpyxl.load_workbook(p)
    ws = wb[DEFECT_LIST]
    col = status_col(ws, DEFECT_LIST)
    L = get_column_letter(col)
    ws.add_data_validation(DataValidation(type="whole", sqref=f"{L}5:{L}9"))
    wb.save(p)
    cols = {n: status_col(wb[n], n) for n in NAMES}
    assert sv.check_snapshot(p, cols).missing == (DEFECT_LIST,)


def test_v7_import_records_the_check_without_touching_the_file(proj, monkeypatch):
    cfg, repo, wb = proj
    before = (sha(wb), wb.stat().st_mtime_ns)
    monkeypatch.setattr(W.ComWorkbook, "__init__", lambda *a, **k: (_ for _ in ()).throw(AssertionError("COM")))
    res = run_import(cfg, repo, editor="t")
    assert dv_state(repo) == {"sha": res.sha256 if hasattr(res, "sha256") else sha(wb),
                              "missing": list(NAMES), "protected": []}
    assert dv_state(repo)["sha"] == sha(wb)
    assert (sha(wb), wb.stat().st_mtime_ns) == before


def test_v7_check_error_never_fails_the_import(proj, monkeypatch):
    cfg, repo, wb = proj

    def boom(*a, **k):
        raise RuntimeError("broken zip")
    monkeypatch.setattr(importer_mod, "check_snapshot", boom)
    res = run_import(cfg, repo, editor="t")
    assert res.sheets[UAT_PLAN].rows > 0
    assert repo.get_setting(S_STATUS_DV) is None                 # left as it was (not set)


def test_import_with_other_source_does_not_record(proj_ok, tmp_path):
    """cli 'import --source <other>': the project file decides, not the other file."""
    cfg, repo, wb = proj_ok
    run_import(cfg, repo, editor="t")
    assert repo.get_setting(S_STATUS_DV) is None
    (tmp_path / "other").mkdir()
    other = build_workbook(tmp_path / "other" / "Other.xlsx", status_dv=False)
    run_import(cfg, repo, editor="t", source=str(other), force=True)        # cli passes a str
    assert repo.get_setting(S_STATUS_DV) is None
    # and the other way round: a recorded "missing" is not cleared by importing another, right file
    with repo.transaction():
        repo.set_setting(S_STATUS_DV, json.dumps({"sha": "x", "missing": [UAT_PLAN], "protected": []}))
    ok_other = build_workbook(tmp_path / "other" / "Ok.xlsx")
    run_import(cfg, repo, editor="t", source=ok_other, force=True)
    assert dv_state(repo)["missing"] == [UAT_PLAN]


def test_cli_import_other_source_does_not_record(proj_ok, tmp_path, capsys):
    from types import SimpleNamespace

    from uat_tracker import cli
    cfg, repo, wb = proj_ok
    run_import(cfg, repo, editor="t")
    other = build_workbook(tmp_path / "Other.xlsx", status_dv=False)
    assert cli.cmd_import(cfg, repo, SimpleNamespace(source=str(other))) == 0
    assert repo.get_setting(S_STATUS_DV) is None
    # the project's own file through the cli: recorded
    w = openpyxl.load_workbook(wb)
    w[UAT_PLAN].data_validations.dataValidation.clear()
    w.save(wb)
    assert cli.cmd_import(cfg, repo, SimpleNamespace(source=None)) == 0
    assert dv_state(repo)["missing"] == [UAT_PLAN]


# --------------------------------------------------------------------------- AC-V16 template / blank form

def _tp_traffic_light(ws):
    heads = [c.value for c in ws[1]]
    L = get_column_letter(heads.index("Traffic Light") + 1)
    return [d for d in ws.data_validations.dataValidation if d.formula1 == TL_F1], L


def test_v16_create_workbook_has_status_dv_and_traffic_light(tmp_path):
    p = create_workbook(tmp_path / "new" / "Planning Progress App-A.xlsx")
    assert_file_ok(p)
    wb = openpyxl.load_workbook(p)
    tl, L = _tp_traffic_light(wb[TEST_PROGRESS])
    assert len(tl) == 1 and str(tl[0].sqref) == f"{L}2:{L}{XL_MAX}" and tl[0].type == "list"
    cols = {n: status_col(wb[n], n) for n in NAMES}
    assert sv.check_snapshot(p, cols) == sv.StatusDvCheck((), ())


def test_v16_blank_form_has_status_dv_and_traffic_light(tmp_path):
    (tmp_path / "form").mkdir()                                    # the save dialog picks an existing folder
    p = export_blank_form(tmp_path / "form" / "Planning Progress Form.xlsx", None)
    assert_file_ok(p)
    wb = openpyxl.load_workbook(p)
    tl, L = _tp_traffic_light(wb[TEST_PROGRESS])
    assert len(tl) == 1 and str(tl[0].sqref) == f"{L}2:{L}{XL_MAX}"


def test_v16_new_project_file_is_not_repaired(tmp_path):
    """Template file already right: the first pull does not open it."""
    p = create_workbook(tmp_path / "Planning Progress App-A.xlsx")
    cfg = make_cfg(tmp_path, p)
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    try:
        rec = Recorder(repo)
        SyncService(cfg, repo, opener=rec).pull()
        assert rec.calls == [] and repo.backups() == [] and repo.get_setting(S_STATUS_DV) is None
    finally:
        repo.close()


# --------------------------------------------------------------------------- AC-V2 / V3 ensure (openpyxl)

def _ensure_file(p: Path, defs=SHEETS):
    book = OpenpyxlWorkbook(p)
    rep = ensure_status_validation(book, defs)
    book.save()
    book.close()
    return rep


def test_v2_ensure_sets_whole_column_on_three_sheets(tmp_path):
    p = build_workbook(tmp_path / "a.xlsx", status_dv=False)
    rep = _ensure_file(p)
    assert rep.set_on == list(SHEETS) and rep.skipped == []
    assert_file_ok(p)


def _custom_book(path: Path, headers: dict[str, list]) -> Path:
    wb = openpyxl.Workbook()
    wb.active.title = "NLeadAccount"
    for name, header in headers.items():
        ws = wb.create_sheet(name)
        ws.append(header)
        ws.append(["x"] * len(header))
    wb.save(path)
    return path


def test_v3_columns_in_another_order(tmp_path):
    tp = [h for h in TP_HEADER[:16] if h != "Status"]
    tp = ["Status"] + tp                                        # Status first (A)
    de = [h for h in DEF_HEADER if h != "Status"] + ["Status"]  # Status last (K)
    p = _custom_book(tmp_path / "swap.xlsx", {UAT_PLAN: UAT_HEADER, TEST_PROGRESS: tp, DEFECT_LIST: de})
    _ensure_file(p)
    wb = openpyxl.load_workbook(p)
    assert [str(d.sqref) for d in wb[TEST_PROGRESS].data_validations.dataValidation] == [f"A2:A{XL_MAX}"]
    assert [str(d.sqref) for d in wb[DEFECT_LIST].data_validations.dataValidation] == [f"K2:K{XL_MAX}"]
    assert_file_ok(p)


def test_v3_header_override(tmp_path):
    ov = {DEFECT_LIST: {"status": ["Defect State"]}}
    de = ["Defect State" if h == "Status" else h for h in DEF_HEADER]
    de = de[:4] + ["Owner note"] + de[4:]                       # Defect State moves to F
    p = _custom_book(tmp_path / "ov.xlsx", {UAT_PLAN: UAT_HEADER, TEST_PROGRESS: TP_HEADER, DEFECT_LIST: de})
    defs = {n: with_overrides(sd, ov) for n, sd in SHEETS.items()}
    _ensure_file(p, defs)
    wb = openpyxl.load_workbook(p)
    assert [str(d.sqref) for d in wb[DEFECT_LIST].data_validations.dataValidation] == [f"F2:F{XL_MAX}"]
    assert_status_dv(wb[DEFECT_LIST], DEFECT_LIST, ov)
    # the import check uses the same override (via read_sheets) -> right
    cfg = make_cfg(tmp_path, p, header_overrides=ov)
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    try:
        cols = {n: status_col(wb[n], n, ov) for n in NAMES}
        assert sv.check_snapshot(p, cols) == sv.StatusDvCheck((), ())
    finally:
        repo.close()


def test_v3_header_override_in_import_check(tmp_path):
    """Defect List Status renamed + [headers] override: the import check finds it (no false 'missing')."""
    ov = {DEFECT_LIST: {"status": ["Defect State"]}}
    p = build_workbook(tmp_path / "ovr.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    ws = wb[DEFECT_LIST]
    c = [x.value for x in ws[1]].index("Status") + 1
    ws.cell(1, c).value = "Defect State"
    wb.save(p)
    defs = {n: with_overrides(sd, ov) for n, sd in SHEETS.items()}
    _ensure_file(p, defs)
    cfg = make_cfg(tmp_path, p, header_overrides=ov)
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    try:
        run_import(cfg, repo, editor="t")
        assert repo.get_setting(S_STATUS_DV) is None
    finally:
        repo.close()


# --------------------------------------------------------------------------- AC-V4 other DVs kept

def test_v4_other_validations_kept(tmp_path):
    p = build_workbook(tmp_path / "v4.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    tp, uat, de = wb[TEST_PROGRESS], wb[UAT_PLAN], wb[DEFECT_LIST]
    tl_col = get_column_letter([c.value for c in tp[1]].index("Traffic Light") + 1)
    tl = DataValidation(type="list", formula1=TL_F1, allow_blank=True, sqref=f"{tl_col}2:{tl_col}{XL_MAX}")
    tp.add_data_validation(tl)
    no_col = get_column_letter([c.value for c in uat[1]].index("Task No") + 1)
    whole = DataValidation(type="whole", operator="between", formula1="1", formula2="999", errorStyle="warning",
                           showErrorMessage=True, error="1-999", errorTitle="Number", prompt="Task number",
                           promptTitle="Task", showInputMessage=True, sqref=f"{no_col}2:{no_col}500")
    uat.add_data_validation(whole)
    s = status_col(de, DEFECT_LIST)
    S, SR = get_column_letter(s), get_column_letter(s + 1)
    rem = get_column_letter([c.value for c in de[1]].index("Remark") + 1)
    multi = DataValidation(type="list", formula1='"Open,Close,Later"', allow_blank=False, showErrorMessage=True,
                           error="pick", errorTitle="Pick", sqref=f"{S}2:{SR}300 {rem}2:{rem}300")
    de.add_data_validation(multi)
    wb.save(p)
    before = {n: [(str(d.sqref), dv_attrs(d)) for d in openpyxl.load_workbook(p)[n].data_validations.dataValidation]
              for n in NAMES}

    _ensure_file(p)
    after = openpyxl.load_workbook(p)
    assert_file_ok(p)
    # Traffic Light + whole-number: every attribute the same
    tp_other = [(str(d.sqref), dv_attrs(d)) for d in after[TEST_PROGRESS].data_validations.dataValidation
                if d.formula1 != TASK_F1]
    assert tp_other == before[TEST_PROGRESS]
    uat_other = [(str(d.sqref), dv_attrs(d)) for d in after[UAT_PLAN].data_validations.dataValidation
                 if d.formula1 != TASK_F1]
    assert uat_other == before[UAT_PLAN]
    # the 2-column DV: still on Severity + Remark, no longer on Status, other attributes the same
    left = [d for d in after[DEFECT_LIST].data_validations.dataValidation if d.formula1 == '"Open,Close,Later"']
    assert len(left) == 1
    assert ranges(left[0].sqref) == {f"{SR}2:{SR}300", f"{rem}2:{rem}300"}
    assert dv_attrs(left[0]) == before[DEFECT_LIST][0][1]
    assert len(touching(after[DEFECT_LIST], s)) == 1


def test_v4_dv_only_on_status_column_is_replaced_not_stacked(tmp_path):
    """An old, wrong DV only on the Status column is removed (one DV left)."""
    p = build_workbook(tmp_path / "v4b.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    ws = wb[UAT_PLAN]
    L = get_column_letter(status_col(ws, UAT_PLAN))
    ws.add_data_validation(DataValidation(type="list", formula1='"Done,Not done"', sqref=f"{L}2:{L}80"))
    wb.save(p)
    _ensure_file(p)
    w = openpyxl.load_workbook(p)
    assert len(w[UAT_PLAN].data_validations.dataValidation) == 1
    assert_file_ok(p)


# --------------------------------------------------------------------------- AC-V5 values / formulas / formats kept

def _all_cells(path) -> dict:
    wb = openpyxl.load_workbook(path)
    return {ws.title: {(c.row, c.column): c.value for row in ws.iter_rows() for c in row if c.value is not None}
            for ws in wb.worksheets}


def _formats(path) -> dict:
    wb = openpyxl.load_workbook(path)
    out = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.has_style:
                    out[(ws.title, c.coordinate)] = (c.number_format, c.fill.fgColor.rgb, c.font.b)
    return out


def _cond_formats(path) -> dict:
    wb = openpyxl.load_workbook(path)
    return {ws.title: sorted((str(cf.sqref), r.type, r.operator, tuple(r.formula or ()))
                             for cf in ws.conditional_formatting for r in cf.rules)
            for ws in wb.worksheets}


def test_v5_values_formulas_formats_and_other_sheets_unchanged(tmp_path):
    p = build_workbook(tmp_path / "v5.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    ws = wb[UAT_PLAN]
    col = status_col(ws, UAT_PLAN)
    for r, v in zip(range(2, 7), ["Done", "open ", None, "=A2", "Complete"]):
        ws.cell(r, col).value = v
    id_col = ws.max_column + 1
    ws.cell(1, id_col).value = "App ID"
    for r in range(2, ws.max_row + 1):
        ws.cell(r, id_col).value = f"A-{r}"
    ws.cell(3, col + 1).number_format = "dd-mmm-yyyy"
    ws.cell(4, col).fill = PatternFill("solid", fgColor="FFFFFF00")
    ws.conditional_formatting.add("A2:P200", CellIsRule(operator="equal", formula=['"Blocked"'],
                                                         fill=PatternFill("solid", fgColor="FFFF0000")))
    notes = wb.create_sheet("Notes")
    notes["A1"] = "Owner"
    notes["B2"] = "Tester One"
    notes["C3"] = "=B2"
    wb.save(p)
    cells, fmts, cfs = _all_cells(p), _formats(p), _cond_formats(p)

    _ensure_file(p)
    assert _all_cells(p) == cells
    assert _formats(p) == fmts
    assert _cond_formats(p) == cfs
    after = openpyxl.load_workbook(p)
    assert after[UAT_PLAN].cell(5, col).value == "=A2"
    assert after[UAT_PLAN].cell(2, col).value == "Done" and after[UAT_PLAN].cell(3, col).value == "open "
    assert after.sheetnames == ["NLeadAccount", UAT_PLAN, DEFECT_LIST, TEST_PROGRESS, "Notes"]
    assert after["Notes"].data_validations.dataValidation == []
    assert after["NLeadAccount"]["A1"].value == "do not touch"


def test_v5_values_out_of_list_kept_and_still_reviewed(proj):
    """V-6: the importer still reports an unknown Status after the repair (value untouched)."""
    cfg, repo, wb = proj
    w = openpyxl.load_workbook(wb)
    ws = w[UAT_PLAN]
    col = status_col(ws, UAT_PLAN)
    vals_before = [ws.cell(r, col).value for r in range(2, ws.max_row + 1)]
    assert "comlete" in vals_before                                    # fixture typo stays a typo
    SyncService(cfg, repo, opener=Recorder(repo)).pull()
    ws2 = openpyxl.load_workbook(wb)[UAT_PLAN]
    assert [ws2.cell(r, col).value for r in range(2, ws2.max_row + 1)] == vals_before


# --------------------------------------------------------------------------- AC-V6 idempotent

class CountingBook(OpenpyxlWorkbook):
    saves = 0

    def save(self):
        type(self).saves += 1
        super().save()


def test_v6_write_workbook_without_writes_does_not_save_when_right(tmp_path):
    p = build_workbook(tmp_path / "v6.xlsx", status_dv=False)
    CountingBook.saves = 0
    rep = write_workbook(CountingBook, p, SHEETS, [], {})
    assert rep.status_dv_set == list(SHEETS) and CountingBook.saves == 1
    assert_file_ok(p)
    h = sha(p)
    CountingBook.saves = 0
    rep2 = write_workbook(CountingBook, p, SHEETS, [], {})
    assert CountingBook.saves == 0 and rep2.status_dv_set == [] and rep2.status_dv_skipped == []
    assert sha(p) == h


def test_v6_write_workbook_on_right_file_from_the_start(tmp_path):
    p = build_workbook(tmp_path / "v6b.xlsx")
    h = sha(p)
    CountingBook.saves = 0
    rep = write_workbook(CountingBook, p, SHEETS, [], {})
    assert rep.status_dv_set == [] and rep.status_dv_skipped == []     # the save here is the App ID column
    assert rep.id_column_added == list(SHEETS) and CountingBook.saves == 1
    assert_file_ok(p)                                                 # inserting App ID kept the DV right
    h = sha(p)
    CountingBook.saves = 0
    write_workbook(CountingBook, p, SHEETS, [], {})
    assert CountingBook.saves == 0 and sha(p) == h


def test_v6_ensure_twice_one_dv_per_sheet(tmp_path):
    p = build_workbook(tmp_path / "v6c.xlsx", status_dv=False)
    book = OpenpyxlWorkbook(p)
    assert ensure_status_validation(book, SHEETS).set_on == list(SHEETS)
    assert ensure_status_validation(book, SHEETS).set_on == []
    for n in NAMES:                                                   # also the helper itself, twice
        ws = book.wb[n]
        sv.set_openpyxl_status_dv(ws, status_col(ws, n), sv.status_rule(n))
    book.save()
    book.close()
    assert_file_ok(p)


def test_write_workbook_status_dv_false_leaves_file(tmp_path):
    p = build_workbook(tmp_path / "nodv.xlsx", status_dv=False)
    CountingBook.saves = 0
    rep = write_workbook(CountingBook, p, SHEETS, [], {}, status_dv=False)
    assert rep.status_dv_set == [] and no_status_dv(p)


def test_write_status_validation_validation_only(tmp_path):
    p = build_workbook(tmp_path / "vo.xlsx", status_dv=False)
    CountingBook.saves = 0
    rep = write_status_validation(CountingBook, p, SHEETS)
    assert rep.set_on == list(SHEETS) and CountingBook.saves == 1
    assert_file_ok(p)
    wb = openpyxl.load_workbook(p)
    assert "App ID" not in [c.value for c in wb[UAT_PLAN][1]]          # no App ID column added
    CountingBook.saves = 0
    assert write_status_validation(CountingBook, p, SHEETS).set_on == [] and CountingBook.saves == 0


def test_openpyxl_protected_sheet_skipped(tmp_path):
    p = build_workbook(tmp_path / "prot.xlsx", status_dv=False)
    wb = openpyxl.load_workbook(p)
    wb[TEST_PROGRESS].protection.sheet = True
    wb.save(p)
    rep = write_status_validation(OpenpyxlWorkbook, p, SHEETS)
    assert rep.set_on == [UAT_PLAN, DEFECT_LIST]
    assert rep.skipped == [(TEST_PROGRESS, "sheet is protected")]
    w = openpyxl.load_workbook(p)
    assert not touching(w[TEST_PROGRESS], status_col(w[TEST_PROGRESS], TEST_PROGRESS))


def test_write_status_validation_maps_errors_and_closes(tmp_path):
    p = build_workbook(tmp_path / "err.xlsx", status_dv=False)
    closed = []

    class Broken:
        def __init__(self, path):
            pass

        def sheet(self, name):
            raise RuntimeError("Excel said no")

        def save(self):
            raise AssertionError("no save")

        def close(self):
            closed.append(1)
    with pytest.raises(WorkbookBusy):
        write_status_validation(Broken, p, SHEETS)
    assert closed == [1]

    class Missing(OpenpyxlWorkbook):
        def sheet(self, name):
            raise WorkbookLocked("locked")
    with pytest.raises(WorkbookLocked):
        write_status_validation(Missing, p, SHEETS)


# --------------------------------------------------------------------------- AC-V13 / V14 fake COM

QA_BUSY = -2147418111                    # RPC_E_CALL_REJECTED
XL_ERR = -2146827284                     # 0x800A03EC


class ComErr(Exception):
    """Same shape as pywintypes.com_error."""

    def __init__(self, hresult):
        super().__init__(hresult, "COM error", None, None)


class _Cell:
    def __init__(self, r, c):
        self.Row, self.Column = r, c


class _Validation:
    FIELDS = ("Type", "AlertStyle", "Operator", "Formula1", "IgnoreBlank", "InCellDropdown", "ShowError",
              "ErrorTitle", "ErrorMessage")

    def __init__(self, ws, col):
        object.__setattr__(self, "_ws", ws)
        object.__setattr__(self, "_col", col)

    def __getattr__(self, name):
        if name in _Validation.FIELDS:
            self._ws.tick("read")
            st = self._ws.dv.get(self._col)
            if st is None:
                raise ComErr(XL_ERR)                 # Excel: no validation in the range
            return st[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        self._ws.tick("set")
        st = self._ws.dv.get(self._col)
        if st is None:
            raise ComErr(XL_ERR)
        st[name] = value
        self._ws.log.append(("set", self._col, name, value))

    def Delete(self):
        self._ws.tick("delete")
        self._ws.log.append(("Delete", self._col))
        self._ws.dv.pop(self._col, None)

    def Add(self, *args, **kw):
        self._ws.tick("add")
        d = dict(zip(("Type", "AlertStyle", "Operator", "Formula1", "Formula2"), args))
        d.update(kw)
        self._ws.log.append(("Add", self._col, d))
        self._ws.dv[self._col] = {"Type": d["Type"], "AlertStyle": d.get("AlertStyle", 1),
                                  "Operator": d.get("Operator"), "Formula1": d.get("Formula1"),
                                  "IgnoreBlank": True, "InCellDropdown": True, "ShowError": True,
                                  "ErrorTitle": "", "ErrorMessage": ""}


class _Range:
    def __init__(self, ws, a, b):
        self._ws, self._a, self._b = ws, a, b

    @property
    def Value(self):
        self._ws.tick("value")
        assert self._a.Row == self._b.Row == 1
        return (tuple(self._ws.header[c - 1] if c <= len(self._ws.header) else None
                      for c in range(self._a.Column, self._b.Column + 1)),)

    @property
    def Validation(self):
        self._ws.val_ranges.append((self._a.Row, self._a.Column, self._b.Row, self._b.Column))
        return _Validation(self._ws, self._a.Column)


class _App:
    def __init__(self, ws):
        self._ws = ws

    def International(self, what):
        self._ws.intl_calls.append(what)
        self._ws.tick("intl")
        if isinstance(self._ws.sep, Exception):
            raise self._ws.sep
        return self._ws.sep


class ComWs:
    """Worksheet through COM: header row, per-column validation state, busy = {"what": n}."""

    def __init__(self, header, sep=",", busy=None, protect=False, fail=None, dv=None):
        self.header, self.sep, self.busy = list(header), sep, dict(busy or {})
        self.protect, self.fail = protect, dict(fail or {})
        self.dv: dict[int, dict] = dict(dv or {})
        self.log: list = []
        self.val_ranges: list[tuple] = []
        self.intl_calls: list = []
        self.calls: dict[str, int] = {}
        self.Application = _App(self)

    def tick(self, what):
        self.calls[what] = self.calls.get(what, 0) + 1
        if self.busy.get(what, 0) > 0:
            self.busy[what] -= 1
            raise ComErr(QA_BUSY)
        if what in self.fail:
            raise self.fail[what]

    @property
    def ProtectContents(self):
        self.tick("protect")
        return self.protect

    def Cells(self, r, c):
        return _Cell(r, c)

    def Range(self, a, b):
        return _Range(self, a, b)


class ComBook:
    def __init__(self, sheets: dict):
        self.sheets, self.saved, self.closed = sheets, 0, 0

    def sheet(self, name):
        return ComSheet(self.sheets[name])

    def save(self):
        self.saved += 1

    def close(self):
        self.closed += 1


HEADERS = {UAT_PLAN: UAT_HEADER, TEST_PROGRESS: TP_HEADER, DEFECT_LIST: DEF_HEADER}


def _col_of(name, header):
    sd = SHEETS[name]
    return map_headers([header_label(h) for h in header], list(sd.fields), name, sd.blank_first_as).columns["status"] + 1


@pytest.fixture
def no_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(W, "_sleep", slept.append)
    return slept


def _com_book(**kw):
    return ComBook({n: ComWs(HEADERS[n], **kw) for n in NAMES})


def test_v13_com_sets_list_on_status_range_only(no_sleep):
    book = _com_book()
    rep = ensure_status_validation(book, SHEETS)
    assert rep.set_on == list(SHEETS) and rep.skipped == []
    for n in NAMES:
        ws = book.sheets[n]
        col = _col_of(n, HEADERS[n])
        assert set(ws.val_ranges) == {(2, col, XL_MAX, col)}          # nothing else, no other column
        adds = [e for e in ws.log if e[0] == "Add"]
        dels = [e for e in ws.log if e[0] == "Delete"]
        assert len(adds) == 1 and len(dels) == 1
        assert ws.log.index(dels[0]) < ws.log.index(adds[0])          # Delete then Add
        items = list(sv.status_rule(n).items)
        assert adds[0][2] == {"Type": 3, "AlertStyle": 1, "Operator": 1, "Formula1": ",".join(items)}
        assert not adds[0][2]["Formula1"].startswith('"')
        st = ws.dv[col]
        assert st["IgnoreBlank"] is True and st["InCellDropdown"] is True and st["ShowError"] is True
        assert st["ErrorTitle"] == "Invalid Status"
        assert st["ErrorMessage"] == sv.status_rule(n).error_message and st["ErrorMessage"]
        assert set(ws.dv) == {col}
        assert ws.intl_calls and set(ws.intl_calls) == {5}


def test_v13_semicolon_separator():
    book = _com_book(sep=";")
    ensure_status_validation(book, SHEETS)
    uat = book.sheets[UAT_PLAN]
    add = [e for e in uat.log if e[0] == "Add"][0][2]
    assert add["Formula1"] == "Not Start;In progress;Blocked;Complete"
    de = [e for e in book.sheets[DEFECT_LIST].log if e[0] == "Add"][0][2]
    assert de["Formula1"] == "Open;Assigned;Fixed;Retest;Close;Rejected"
    # the ok-check reads it back as right (local form) -> a second ensure changes nothing
    for ws in book.sheets.values():
        ws.log.clear()
    assert ensure_status_validation(book, SHEETS).set_on == []
    assert all(not ws.log for ws in book.sheets.values())


@pytest.mark.parametrize("sep", [ComErr(XL_ERR), RuntimeError("no International"), "", None])
def test_v13_separator_unknown_falls_back_to_comma(sep):
    book = _com_book(sep=sep)
    ensure_status_validation(book, SHEETS)
    add = [e for e in book.sheets[UAT_PLAN].log if e[0] == "Add"][0][2]
    assert add["Formula1"] == "Not Start,In progress,Blocked,Complete"


def test_v13_separator_busy_is_retried(no_sleep):
    book = _com_book(sep=";", busy={"intl": 1})
    ensure_status_validation(book, SHEETS)
    add = [e for e in book.sheets[UAT_PLAN].log if e[0] == "Add"][0][2]
    assert add["Formula1"] == "Not Start;In progress;Blocked;Complete"
    assert no_sleep


XL_LIST_SEPARATOR_INDEX = 4


class _TupleApp:
    """Real Excel through win32com dynamic dispatch: International is a property giving a 46-value tuple
    (1-based xlListSeparator = 5 -> index 4) and the tuple is not callable."""

    def __init__(self, ws):
        self._ws = ws

    @property
    def International(self):
        self._ws.tick("intl")
        if isinstance(self._ws.sep, Exception):
            raise self._ws.sep
        values = ["x"] * 46
        values[XL_LIST_SEPARATOR_INDEX] = self._ws.sep
        return tuple(values)


def _tuple_book(**kw):
    book = _com_book(**kw)
    for ws in book.sheets.values():
        ws.Application = _TupleApp(ws)
    return book


@pytest.mark.parametrize("sep", [";", ","])
def test_v13_tuple_international_separator_used(sep):
    book = _tuple_book(sep=sep)
    rep = ensure_status_validation(book, SHEETS)
    assert rep.set_on == list(SHEETS)
    add = [e for e in book.sheets[UAT_PLAN].log if e[0] == "Add"][0][2]
    assert add["Formula1"] == sep.join(["Not Start", "In progress", "Blocked", "Complete"])
    de = [e for e in book.sheets[DEFECT_LIST].log if e[0] == "Add"][0][2]
    assert de["Formula1"] == sep.join(["Open", "Assigned", "Fixed", "Retest", "Close", "Rejected"])
    # read back as right in the same form -> a second ensure changes nothing
    for ws in book.sheets.values():
        ws.log.clear()
    assert ensure_status_validation(book, SHEETS).set_on == []
    assert all(not ws.log for ws in book.sheets.values())


@pytest.mark.parametrize("sep", ["", None, ComErr(XL_ERR)])
def test_v13_tuple_international_unknown_falls_back_to_comma(sep):
    book = _tuple_book(sep=sep)
    ensure_status_validation(book, SHEETS)
    add = [e for e in book.sheets[UAT_PLAN].log if e[0] == "Add"][0][2]
    assert add["Formula1"] == "Not Start,In progress,Blocked,Complete"


def test_v13_tuple_international_busy_is_retried(no_sleep):
    book = _tuple_book(sep=";", busy={"intl": 1})
    ensure_status_validation(book, SHEETS)
    add = [e for e in book.sheets[UAT_PLAN].log if e[0] == "Add"][0][2]
    assert add["Formula1"] == "Not Start;In progress;Blocked;Complete"
    assert no_sleep


def test_v13_already_right_no_change_and_wrong_list_fixed():
    col = _col_of(UAT_PLAN, UAT_HEADER)
    right = {"Type": 3, "AlertStyle": 1, "Operator": 1, "Formula1": "Not Start,In progress,Blocked,Complete",
             "IgnoreBlank": True, "InCellDropdown": True, "ShowError": True, "ErrorTitle": "x", "ErrorMessage": "y"}
    assert ComSheet(ComWs(UAT_HEADER, dv={col: dict(right)})).status_validation_ok(col, sv.status_rule(UAT_PLAN))
    for change in ({"Formula1": "Not Start,Done"}, {"AlertStyle": 2}, {"Type": 1}, {"ShowError": False},
                   {"IgnoreBlank": False}, {"InCellDropdown": False}):
        ws = ComWs(UAT_HEADER, dv={col: {**right, **change}})
        assert not ComSheet(ws).status_validation_ok(col, sv.status_rule(UAT_PLAN)), change
    assert not ComSheet(ComWs(UAT_HEADER)).status_validation_ok(col, sv.status_rule(UAT_PLAN))  # Excel raises


def test_v14_busy_twice_then_ok(no_sleep):
    book = _com_book(busy={"add": 2})
    rep = ensure_status_validation(book, SHEETS)
    assert rep.set_on == list(SHEETS)
    uat = book.sheets[UAT_PLAN]
    col = _col_of(UAT_PLAN, UAT_HEADER)
    assert uat.calls["add"] == 3 and len(no_sleep) == 2 * len(NAMES)      # 2 busy answers per sheet
    assert len([e for e in uat.log if e[0] == "Add"]) == 1               # busy Add stored nothing
    assert uat.dv[col]["Formula1"] == "Not Start,In progress,Blocked,Complete"
    assert uat.dv[col]["ErrorTitle"] == "Invalid Status"


def test_v14_busy_on_the_ok_check_is_retried(no_sleep):
    book = _com_book(busy={"read": 1})
    assert ensure_status_validation(book, SHEETS).set_on == list(SHEETS)
    assert no_sleep


def test_v14_busy_for_ever_raises_workbook_busy(no_sleep):
    book = _com_book(busy={"add": 10_000})
    with pytest.raises(WorkbookBusy):
        ensure_status_validation(book, SHEETS)
    with pytest.raises(WorkbookBusy):
        write_status_validation(lambda p: _com_book(busy={"add": 10_000}), Path("x.xlsx"), SHEETS)


def test_com_protected_sheet_skipped_others_set():
    sheets = {n: ComWs(HEADERS[n], protect=(n == TEST_PROGRESS)) for n in NAMES}
    book = ComBook(sheets)
    rep = write_status_validation(lambda p: book, Path("x.xlsx"), SHEETS)
    assert rep.set_on == [UAT_PLAN, DEFECT_LIST] and rep.skipped == [(TEST_PROGRESS, "sheet is protected")]
    assert not [e for e in sheets[TEST_PROGRESS].log if e[0] in ("Add", "Delete")]
    assert book.saved == 1 and book.closed == 1


def test_com_excel_refuses_one_sheet_others_go_on():
    sheets = {n: ComWs(HEADERS[n], fail={"add": ComErr(XL_ERR)} if n == UAT_PLAN else None) for n in NAMES}
    book = ComBook(sheets)
    rep = ensure_status_validation(book, SHEETS)
    assert rep.set_on == [TEST_PROGRESS, DEFECT_LIST]
    assert len(rep.skipped) == 1 and rep.skipped[0][0] == UAT_PLAN and rep.skipped[0][1].startswith("Excel refused")


def test_com_nothing_to_do_no_save():
    book = _com_book()
    ensure_status_validation(book, SHEETS)
    again = ComBook(book.sheets)
    rep = write_status_validation(lambda p: again, Path("x.xlsx"), SHEETS)
    assert rep.set_on == [] and again.saved == 0 and again.closed == 1


# Values read through COM from a DV that real Excel created (Excel 365, list separator ',', 08-Dec-2026):
# Formula1 comes back without '=' and without quotes, booleans as True, Type/AlertStyle/Operator as ints.
REAL_EXCEL_DV = {UAT_PLAN: "Not Start,In progress,Blocked,Complete",
                 TEST_PROGRESS: "Not Start,In progress,Blocked,Complete",
                 DEFECT_LIST: "Open,Assigned,Fixed,Retest,Close,Rejected"}


def _with_app_id(header: list) -> list:
    """Header with the hidden App ID column at the end of the table (before a blank header / legend)."""
    end = next((i for i, h in enumerate(header) if i > 0 and h is None), len(header))
    return header[:end] + [W.APP_ID_HEADER] + header[end:]


class _CellSheet(ComSheet):
    """ComSheet with cell values kept in a dict (the fake ComWs only knows the header row and validation);
    header + Status validation still go through the real COM code."""

    def get(self, row, col):
        return self.ws.cells.get((row, col))

    def has_formula(self, row, col):
        return False

    def set_text(self, row, col, text):
        self.ws.cells[(row, col)] = text


class _CellBook(ComBook):
    def sheet(self, name):
        return _CellSheet(self.sheets[name])


def _real_excel_sheets() -> dict:
    sheets = {}
    for n in NAMES:
        header = _with_app_id(HEADERS[n])
        col = _col_of(n, header)
        st = {"Type": 3, "AlertStyle": 1, "Operator": 1, "Formula1": REAL_EXCEL_DV[n], "IgnoreBlank": True,
              "InCellDropdown": True, "ShowError": True, "ErrorTitle": "Invalid Status",
              "ErrorMessage": sv.status_rule(n).error_message}
        sheets[n] = ComWs(header, sep=",", dv={col: st})
        sheets[n].Application = _TupleApp(sheets[n])          # win32com dynamic dispatch form
        sheets[n].cells = {}
        assert ComSheet(sheets[n]).status_validation_ok(col, sv.status_rule(n)), n
    return sheets


def test_review_flush_on_real_excel_values_no_reset_and_no_dv_note():
    """Review 3rd yellow (writer.py flush path): DV as real Excel reports it -> ok on all 3 sheets, no
    Delete/Add, no save for the DV, and the flush log note is empty.
    T56: the flush goes through write_workbook: one cell written -> saved exactly once (for the cell), closed."""
    sheets = _real_excel_sheets()
    book = _CellBook(sheets)
    rep = ensure_status_validation(book, SHEETS)
    assert rep.set_on == [] and rep.skipped == []
    assert book.saved == 0                                            # nothing to save for the DV alone
    for n in NAMES:
        assert not [e for e in sheets[n].log if e[0] in ("Add", "Delete", "set")], n

    # the real flush: write_workbook with one remark write on Test Progress
    tp = sheets[TEST_PROGRESS]
    id_col = tp.header.index(W.APP_ID_HEADER) + 1
    remark_col = tp.header.index("Remark") + 1
    tp.cells[(2, id_col)] = "TP-1"
    write = W.CellWrite(TEST_PROGRESS, "TP-1", "remark", 2, json.dumps({"kind": "text", "value": "note"}))
    flush_book = _CellBook(sheets)
    report = write_workbook(lambda p: flush_book, Path("x.xlsx"), SHEETS, [write], {})
    assert report.written == [(TEST_PROGRESS, "TP-1", "remark")] and report.failed == []
    assert report.status_dv_set == [] and report.status_dv_skipped == []
    assert report.id_column_added == []
    assert tp.cells[(2, remark_col)] == "note"
    assert flush_book.saved == 1 and flush_book.closed == 1          # saved once, for the cell write
    for n in NAMES:
        assert not [e for e in sheets[n].log if e[0] in ("Add", "Delete", "set")], n
    assert sync_mod._dv_note(report) == ""
    assert "Status drop-down" not in sv.status_dv_message(report.status_dv_set, report.status_dv_skipped)


# --------------------------------------------------------------------------- AC-V8 repair on pull

def test_v8_pull_repairs_with_backup_first_and_log(proj):
    cfg, repo, wb = proj
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec, sender=FakeSender())
    res = svc.pull()
    assert res is not None and res.sheets[UAT_PLAN].rows > 0           # return value as before
    assert rec.calls == [wb]
    assert rec.backups_at_call == [1]                                    # backup made BEFORE the opener
    bks = repo.backups()
    assert len(bks) == 1 and bks[0]["reason"] == "before setting the Status drop-down"
    assert Path(bks[0]["path"]).parent == cfg.backup_dir and no_status_dv(bks[0]["path"])
    assert_file_ok(wb)
    ok = [e for e in events(repo) if e["result"] == "ok"]
    assert len(ok) == 1
    assert ok[0]["message"] == "Status drop-down set on: " + ", ".join(SHEETS)
    assert repo.get_setting(S_STATUS_DV) is None                          # read back: right now
    # no loop: later pulls (plain and forced) do not open the file again
    h = sha(wb)
    assert svc.pull() is None
    svc.pull(force=True)
    svc.pull()
    assert rec.calls == [wb] and len(repo.backups()) == 1 and sha(wb) == h
    assert svc.status()["state"] == "synced"


def test_v8_right_file_never_opened(proj_ok):
    cfg, repo, wb = proj_ok
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    h = sha(wb)
    svc.pull()
    svc.pull(force=True)
    assert rec.calls == [] and repo.backups() == [] and sha(wb) == h
    assert not [e for e in events(repo) if "drop-down" in e["message"]]


def test_v8_manual_import_then_pull_repairs(proj):
    """Import from Excel records 'missing'; the next pull (file unchanged) repairs it."""
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    assert dv_state(repo)["missing"] == list(NAMES)
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    assert svc.pull() is None                                            # file not changed: no import
    assert rec.calls == [wb] and rec.backups_at_call == [1]
    assert_file_ok(wb)


def test_v8_user_removes_dv_later_it_comes_back(proj):
    cfg, repo, wb = proj
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    w = openpyxl.load_workbook(wb)
    w[DEFECT_LIST].data_validations.dataValidation.clear()
    w.save(wb)
    svc.pull()
    assert len(rec.calls) == 2 and len(repo.backups()) == 2
    assert [e["message"] for e in events(repo) if e["result"] == "ok"][-1] == \
        "Status drop-down set on: Defect List"
    assert_file_ok(wb)


@pytest.mark.parametrize("dry", [True, False])
def test_v17_dry_run_makes_no_difference(tmp_path, dry):
    wb = build_workbook(tmp_path / "Book D.xlsx", status_dv=False)
    cfg = make_cfg(tmp_path, wb, alerts=AlertsConfig(pmo_email=PMO_EMAIL, dry_run=dry))
    cfg.data_dir.mkdir(parents=True)
    repo = SqliteRepository(cfg.db_path)
    try:
        rec = Recorder(repo)
        SyncService(cfg, repo, opener=rec, sender=FakeSender()).pull()
        assert len(rec.calls) == 1 and len(repo.backups()) == 1
        assert_file_ok(wb)
        assert [e["message"] for e in events(repo) if e["result"] == "ok"] == \
            ["Status drop-down set on: " + ", ".join(SHEETS)]
    finally:
        repo.close()


# --------------------------------------------------------------------------- AC-V9 / V10 relink, several projects

PERSON = projects.Person(PMO_EMAIL, "Pat", "Pmo")


@pytest.fixture
def base(tmp_path) -> Config:
    root = tmp_path / "root"
    return Config(excel_path=tmp_path / "unused.xlsx", data_dir=root, window_start=WINDOW.start,
                  window_end=WINDOW.end, profile_file=root / "profile.json")


@pytest.fixture
def appdb(base):
    db = projects.open_app_db(base)
    yield db
    db.close()


def _strip_status_dv(path: Path) -> None:
    wb = openpyxl.load_workbook(path)
    for n in NAMES:
        wb[n].data_validations.dataValidation.clear()
    wb.save(path)


def test_v9_relink_new_file_gets_dv_old_file_untouched(base, appdb, tmp_path):
    src = tmp_path / "a" / "Planning Progress App-A.xlsx"
    src.parent.mkdir()
    build_workbook(src, status_dv=False)
    a = projects.import_project(base, appdb, PERSON, path=src)
    cfg, repo = projects.open_project(base, a)
    try:
        rec = Recorder(repo)
        svc = SyncService(cfg, repo, opener=rec)
        svc.pull()
        assert svc.init_ids().result == "written"                      # App IDs (relink checks them)
        assert_file_ok(src)
    finally:
        repo.close()
    moved = tmp_path / "moved" / "App-A renamed.xlsx"
    moved.parent.mkdir()
    shutil.copy2(src, moved)
    _strip_status_dv(moved)
    old = (sha(src), src.stat().st_mtime_ns)
    projects.relink(base, appdb, PERSON, a["id"], moved)
    cfg2, repo2 = projects.open_project(base, appdb.get_project(a["id"]))
    try:
        assert Path(cfg2.excel_path) == moved
        rec2 = Recorder(repo2)
        SyncService(cfg2, repo2, opener=rec2).pull()
        assert rec2.calls == [moved]
        assert_file_ok(moved)
        assert (sha(src), src.stat().st_mtime_ns) == old
        assert all(Path(b["path"]).name.startswith(moved.stem) for b in repo2.backups()[:1])
    finally:
        repo2.close()


def test_v10_two_projects_each_repaired_backup_in_own_dir(base, appdb, tmp_path):
    paths = []
    for d, name in (("a", "Planning Progress App-A.xlsx"), ("b", "Planning Progress App-B.xlsx")):
        p = tmp_path / d / name
        p.parent.mkdir()
        build_workbook(p, status_dv=False)
        paths.append(p)
    ps = [projects.import_project(base, appdb, PERSON, path=p) for p in paths]
    dirs = []
    for p, path in zip(ps, paths):
        cfg, repo = projects.open_project(base, p)
        try:
            rec = Recorder(repo)
            SyncService(cfg, repo, opener=rec).pull()
            assert rec.calls == [path]
            bks = repo.backups()
            assert len(bks) == 1 and Path(bks[0]["path"]).parent == cfg.backup_dir
            assert Path(bks[0]["path"]).name.startswith(path.stem)
            dirs.append(cfg.backup_dir)
        finally:
            repo.close()
    assert dirs[0] != dirs[1]
    for path in paths:
        assert_file_ok(path)


# --------------------------------------------------------------------------- AC-V11 / V12 write-back

def _first(repo, sheet, **match):
    for i, r in repo.load_items(sheet).items():
        if r.get("active") and all(r.get(k) == v for k, v in match.items()):
            return i, r
    raise KeyError(match)


def test_v11_flush_sets_dv_with_values_and_new_rows(proj):
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    uid, _ = _first(repo, UAT_PLAN, status="Not Start")
    edit_item(cfg, repo, UAT_PLAN, uid, {"status": "Blocked"}, actor=PMO, reason="waiting")
    groups = sorted({r.get("group_code") for r in repo.load_items(UAT_PLAN).values() if r.get("group_code")})
    tid = add_task(cfg, repo, group=groups[-1], task_name="Check App-A report", responsible="Tester One",
                   status="In progress", actor=PMO)
    did = add_defect(cfg, repo, system="App-A", detail="Total is wrong", assigned_to="Tester One",
                     fix_target_date="2026-11-20", actor=PMO)
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec, sender=FakeSender())
    fr = svc.flush(force=True)
    assert fr.result == "written", fr
    assert rec.calls == [wb] and len(repo.backups()) == 1             # one write, no separate repair
    assert repo.get_item(UAT_PLAN, uid)["status"] == "Blocked"
    assert repo.get_item(UAT_PLAN, tid)["excel_row"] and repo.get_item(DEFECT_LIST, did)["excel_row"]
    w = openpyxl.load_workbook(wb)
    for sheet, iid, val in ((UAT_PLAN, uid, "Blocked"), (UAT_PLAN, tid, "In progress"), (DEFECT_LIST, did, "Open")):
        ws = w[sheet]
        row = repo.get_item(sheet, iid)["excel_row"]
        assert ws.cell(row, status_col(ws, sheet)).value == val
    assert_file_ok(wb)
    msg = [e["message"] for e in events(repo) if e["result"] == "ok"][-1]
    assert msg.endswith("; Status drop-down set on: " + ", ".join(SHEETS)), msg
    assert repo.get_setting(S_STATUS_DV) is None
    assert repo.all_pending() == []
    # no repair afterwards
    svc.pull()
    svc.pull(force=True)
    assert len(rec.calls) == 1 and len(repo.backups()) == 1


def test_v11_flush_on_right_file_message_unchanged(proj_ok):
    cfg, repo, wb = proj_ok
    run_import(cfg, repo, editor="t")
    uid, _ = _first(repo, UAT_PLAN, status="Not Start")
    edit_item(cfg, repo, UAT_PLAN, uid, {"status": "Blocked"}, actor=PMO, reason="waiting")
    svc = SyncService(cfg, repo, opener=OpenpyxlWorkbook, sender=FakeSender())
    assert svc.flush(force=True).result == "written"
    msg = [e["message"] for e in events(repo) if e["result"] == "ok"][-1]
    assert "drop-down" not in msg and msg.startswith("1 cell(s) written, ")
    assert_file_ok(wb)


def test_v12_init_ids_ids_and_dv_in_one_save(proj):
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    CountingBook.saves = 0
    rec = Recorder(repo, book=CountingBook)
    svc = SyncService(cfg, repo, opener=rec)
    fr = svc.init_ids()
    assert fr.result == "written"
    assert len(rec.calls) == 1 and rec.backups_at_call == [1] and CountingBook.saves == 1
    assert "Status drop-down set on: " + ", ".join(SHEETS) in fr.message
    assert_file_ok(wb)
    w = openpyxl.load_workbook(wb)
    assert "App ID" in [c.value for c in w[UAT_PLAN][1]]
    assert repo.get_setting(S_STATUS_DV) is None
    svc.pull()
    assert len(rec.calls) == 1


# --------------------------------------------------------------------------- AC-V14 (sync) locked / busy / retry

@pytest.mark.parametrize("exc", [WorkbookLocked("file is locked"), WorkbookBusy("Excel is busy")])
def test_v14_locked_or_busy_retried_on_schedule(proj, exc):
    cfg, repo, wb = proj
    now = [dt.datetime(2026, 12, 4, 9, 0).astimezone()]
    sender = FakeSender()
    rec = Recorder(repo, fail=exc)
    svc = SyncService(cfg, repo, opener=rec, sender=sender, clock=lambda: now[0])
    h = sha(wb)
    svc.pull()                                                        # no exception out of pull()
    assert len(rec.calls) == 1 and sha(wb) == h
    st = retry_state(repo)
    assert st["attempts"] == 1 and st["last_error"] == str(exc)
    assert events(repo)[-1]["result"] == "retry"
    svc.pull()                                                        # not due yet
    now[0] += dt.timedelta(seconds=30)
    svc.pull()
    assert len(rec.calls) == 1
    now[0] += dt.timedelta(seconds=30)                                # retry_minutes[0] = 1
    svc.pull()
    assert len(rec.calls) == 2 and retry_state(repo)["attempts"] == 2
    offsets = cfg.sync.retry_minutes
    for _ in offsets[1:]:
        now[0] += dt.timedelta(minutes=60)
        svc.pull()
    assert len(rec.calls) == len(offsets) + 1
    st = retry_state(repo)
    assert st["next_attempt_at"] is None                              # gave up
    assert events(repo)[-1]["result"] == "error"
    assert svc.status()["state"] == "error" and svc.status()["last_error"] == str(exc)
    alerts = [m for m in sender.sent if "Status drop-down" in m.subject]
    assert len(alerts) == 1
    now[0] += dt.timedelta(hours=5)
    svc.pull()
    svc.pull()
    assert len(rec.calls) == len(offsets) + 1 and len(sender.sent) == len(alerts) and sha(wb) == h
    # the file changes -> tried again at once; this time it works
    rec.fail = None
    w = openpyxl.load_workbook(wb)
    w[UAT_PLAN]["A30"] = "x"
    w.save(wb)
    svc.pull()
    assert len(rec.calls) == len(offsets) + 2
    assert_file_ok(wb)
    assert repo.get_setting(S_ERROR_ALERTED) is None
    assert "attempts" not in retry_state(repo) or not retry_state(repo).get("attempts")
    assert svc.status()["state"] == "synced"


def test_v14_fresh_file_tried_at_once_while_waiting(proj):
    cfg, repo, wb = proj
    now = [dt.datetime(2026, 12, 4, 9, 0).astimezone()]
    rec = Recorder(repo, fail=WorkbookLocked("locked"))
    svc = SyncService(cfg, repo, opener=rec, clock=lambda: now[0])
    svc.pull()
    assert len(rec.calls) == 1
    w = openpyxl.load_workbook(wb)
    w[DEFECT_LIST]["B20"] = "note"
    w.save(wb)
    svc.pull()                                                        # changed file: no waiting
    assert len(rec.calls) == 2


def test_v14_flush_also_sets_dv_after_a_locked_repair(proj):
    """Write-back on a file whose repair is waiting: flush sets the drop-down in its own write."""
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    now = [dt.datetime(2026, 12, 4, 9, 0).astimezone()]
    rec = Recorder(repo, fail=WorkbookLocked("locked"))
    svc = SyncService(cfg, repo, opener=rec, clock=lambda: now[0], sender=FakeSender())
    svc.pull()
    assert len(rec.calls) == 1
    uid, _ = _first(repo, UAT_PLAN, status="Not Start")
    edit_item(cfg, repo, UAT_PLAN, uid, {"status": "Blocked"}, actor=PMO, reason="waiting")
    rec.fail = None
    assert svc.flush(force=True).result == "written"
    assert len(rec.calls) == 2
    assert_file_ok(wb)
    assert repo.get_setting(S_STATUS_DV) is None
    svc.pull()
    assert len(rec.calls) == 2


def test_sync_busy_lock_skips_quietly_then_repairs(proj):
    cfg, repo, wb = proj
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    with file_lock(svc.lock_path):
        svc.pull()                                                    # another sync holds the lock
    assert rec.calls == [] and repo.backups() == []
    svc.pull()
    assert rec.calls == [wb]
    assert_file_ok(wb)


@pytest.mark.parametrize("exc", [WriterError("Excel file not found"), HeaderError("Status header missing"),
                                 RuntimeError("odd")])
def test_other_errors_logged_failed_no_loop(proj, exc):
    cfg, repo, wb = proj
    rec = Recorder(repo, fail=exc)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    assert len(rec.calls) == 1
    failed = [e for e in events(repo) if e["result"] == "failed"]
    assert len(failed) == 1 and "Status drop-down not set" in failed[0]["message"]
    svc.pull()
    svc.pull()
    assert len(rec.calls) == 1 and len(repo.backups()) == 1


class _NoOpSheet(OpenpyxlSheet):
    def set_status_validation(self, col, rule):              # "Excel accepted it" but nothing is stored
        pass


class _NoOpBook(OpenpyxlWorkbook):
    def sheet(self, name):
        return _NoOpSheet(self.wb[name])


def test_read_back_not_right_logged_failed_no_loop(proj):
    cfg, repo, wb = proj
    rec = Recorder(repo, book=_NoOpBook)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    assert len(rec.calls) == 1
    msgs = [e["message"] for e in events(repo) if e["result"] == "failed"]
    assert len(msgs) == 1 and "not right when the file is read back" in msgs[0]
    assert all(n in msgs[0] for n in NAMES)
    for _ in range(3):
        svc.pull()
    assert len(rec.calls) == 1 and len(repo.backups()) == 1


# --------------------------------------------------------------------------- Q4 protected sheet

def test_protected_sheet_warning_once_others_repaired(proj):
    cfg, repo, wb = proj
    w = openpyxl.load_workbook(wb)
    w[TEST_PROGRESS].protection.sheet = True
    w.save(wb)
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    assert len(rec.calls) == 1
    w2 = openpyxl.load_workbook(wb)
    assert_status_dv(w2[UAT_PLAN], UAT_PLAN)
    assert_status_dv(w2[DEFECT_LIST], DEFECT_LIST)
    assert not touching(w2[TEST_PROGRESS], status_col(w2[TEST_PROGRESS], TEST_PROGRESS))
    warn = [e for e in events(repo) if e["result"] == "warning"]
    assert warn and all("Test Progress" in e["message"] and "protected" in e["message"] for e in warn)
    n_warn = len(warn)
    for _ in range(3):
        svc.pull()
    warn_after = [e for e in events(repo) if e["result"] == "warning"]
    # one warning per file version; the version the app wrote itself is not warned again
    assert n_warn == 1 and len(warn_after) == n_warn
    for _ in range(3):
        svc.pull()
    assert len([e for e in events(repo) if e["result"] == "warning"]) == len(warn_after)
    assert len(rec.calls) == 1 and len(repo.backups()) == 1            # no retry for the protected sheet
    assert not retry_state(repo).get("attempts")
    assert svc.status()["state"] == "synced"


def _warnings(repo) -> list[dict]:
    return [e for e in events(repo) if e["result"] == "warning"]


def _protect_tp(path: Path, on: bool = True, touch: str | None = None) -> None:
    """User edit: (un)protect Test Progress; touch writes a cell so the file version (sha) changes."""
    w = openpyxl.load_workbook(path)
    w[TEST_PROGRESS].protection.sheet = on
    if touch is not None:
        w[UAT_PLAN].cell(row=1, column=60, value=touch)
    w.save(path)


def test_review_user_saves_new_version_still_protected_warns_once_more(proj):
    """(a) After the repair the user saves the file again (new sha), sheet still protected:
    exactly one new warning for that version, none for the app's own write."""
    cfg, repo, wb = proj
    _protect_tp(wb)
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    assert len(rec.calls) == 1 and len(_warnings(repo)) == 1
    app_sha = sha(wb)
    assert retry_state(repo).get("warned_sha") == app_sha        # the app's write is not warned again
    for _ in range(2):
        svc.pull()
    assert len(_warnings(repo)) == 1
    _protect_tp(wb, on=True, touch="user note")                  # user saves: new version, still protected
    assert sha(wb) != app_sha
    for _ in range(3):
        svc.pull()
    warn = _warnings(repo)
    assert len(warn) == 2
    assert warn[-1]["message"] == "Status drop-down not set on Test Progress: sheet is protected"
    assert retry_state(repo).get("warned_sha") == sha(wb)
    assert len(rec.calls) == 1 and len(repo.backups()) == 1     # nothing else to fix: file not opened
    assert not retry_state(repo).get("attempts")


class _UnprotectOnSaveBook(OpenpyxlWorkbook):
    """The user takes the protection off Test Progress while the app is setting the drop-down."""

    def save(self):
        self.wb[TEST_PROGRESS].protection.sheet = False
        super().save()


def test_review_user_unprotects_during_repair_then_protects_again_warns(proj):
    """(b) Read-back finds no protected sheet -> warned_sha is not moved to the new sha;
    the user protecting the sheet again in a later version is warned."""
    cfg, repo, wb = proj
    _protect_tp(wb)
    first_sha = sha(wb)
    rec = Recorder(repo, book=_UnprotectOnSaveBook)
    svc = SyncService(cfg, repo, opener=rec)
    svc.pull()
    assert len(rec.calls) == 1 and len(_warnings(repo)) == 1
    after_write = sha(wb)
    assert after_write != first_sha
    assert dv_state(repo) is not None and not dv_state(repo).get("protected")
    st = retry_state(repo)
    assert st.get("warned_sha") == first_sha                     # not moved to the app's version
    assert st.get("done_sha") == after_write
    for _ in range(2):
        svc.pull()
    assert len(_warnings(repo)) == 1
    _protect_tp(wb, on=True)                                     # user protects again: new version
    assert sha(wb) not in (first_sha, after_write)
    for _ in range(3):
        svc.pull()
    warn = _warnings(repo)
    assert len(warn) == 2
    assert warn[-1]["message"] == "Status drop-down not set on Test Progress: sheet is protected"


def test_only_protected_sheet_missing_never_opens_file(proj_ok):
    cfg, repo, wb = proj_ok
    w = openpyxl.load_workbook(wb)
    w[TEST_PROGRESS].data_validations.dataValidation.clear()
    w[TEST_PROGRESS].protection.sheet = True
    w.save(wb)
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    for _ in range(3):
        svc.pull()
    assert rec.calls == [] and repo.backups() == []
    warn = [e for e in events(repo) if e["result"] == "warning"]
    assert len(warn) == 1
    assert warn[0]["message"] == "Status drop-down not set on Test Progress: sheet is protected"


# --------------------------------------------------------------------------- AC-V15 paused / blocked / conflict copy

def test_v15_paused_pull_does_nothing(proj):
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    assert svc.pull() is None and svc.pull(force=True) is None
    assert rec.calls == [] and repo.backups() == []


def test_v15_blocked_pull_and_flush_do_not_write(proj):
    cfg, repo, wb = proj
    with repo.transaction():
        repo.set_setting(S_BLOCKED, "conflict copy")
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    h = sha(wb)
    svc.pull()
    assert dv_state(repo)["missing"] == list(NAMES)                    # checked, but not written
    uid, _ = _first(repo, UAT_PLAN, status="Not Start")
    edit_item(cfg, repo, UAT_PLAN, uid, {"status": "Blocked"}, actor=PMO, reason="waiting")
    assert svc.flush(force=True).result == "blocked"
    assert svc.init_ids().result == "blocked"
    svc.pull()
    assert rec.calls == [] and repo.backups() == [] and sha(wb) == h


def test_v15_paused_flush_does_not_write(proj):
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    uid, _ = _first(repo, UAT_PLAN, status="Not Start")
    edit_item(cfg, repo, UAT_PLAN, uid, {"status": "Blocked"}, actor=PMO, reason="waiting")
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    rec = Recorder(repo)
    assert SyncService(cfg, repo, opener=rec).flush(force=True).result == "blocked"
    assert rec.calls == []


def test_v15_init_ids_paused_writes_no_dv(proj):
    cfg, repo, wb = proj
    run_import(cfg, repo, editor="t")
    with repo.transaction():
        repo.set_setting(S_PAUSED, "cleared")
    rec = Recorder(repo)
    SyncService(cfg, repo, opener=rec).init_ids()                    # App IDs: behaviour as before
    assert no_status_dv(wb)


def test_v15_conflict_copy_pull_does_not_write(proj, monkeypatch):
    cfg, repo, wb = proj
    monkeypatch.setenv("COMPUTERNAME", "PCX")
    shutil.copy2(wb, wb.with_name(f"{wb.stem}-PCX{wb.suffix}"))
    rec = Recorder(repo)
    svc = SyncService(cfg, repo, opener=rec)
    h = sha(wb)
    svc.pull()
    svc.pull()
    assert rec.calls == [] and repo.backups() == [] and sha(wb) == h
    assert repo.get_setting(S_BLOCKED) is None                         # the repair does not block by itself
