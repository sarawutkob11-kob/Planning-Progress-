"""Status drop-down (data validation) rule for the 3 sheets - the one place that defines it (04-Dec-2026).

The list comes from parsing.status (TASK_STATUSES / DEFECT_STATUSES), read each time a rule is built.
Used by the template (new project / blank form), OpenpyxlSheet (tests), and the read-only check of the
import snapshot. Must not import excel.writer (writer imports this module).
"""

from __future__ import annotations

import posixpath
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange, MultiCellRange
from openpyxl.worksheet.datavalidation import DataValidation

from ..parsing import status as status_mod
from .sheets import DEFECT_LIST, TEST_PROGRESS, UAT_PLAN

XL_MAX_ROW = 1_048_576
FIRST_ROW = 2
ERROR_TITLE = "Invalid Status"
STATUS_KEY = "status"
FORMULA1_MAX = 255

_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_DV_TAG = f"{{{_MAIN_NS}}}dataValidation"
_PROTECTION_TAG = f"{{{_MAIN_NS}}}sheetProtection"
_ROW_TAG = f"{{{_MAIN_NS}}}row"


@dataclass(frozen=True)
class StatusRule:
    sheet: str
    items: tuple[str, ...]

    @property
    def list_text(self) -> str:
        """The list as stored in the file (comma separated, whatever the PC locale)."""
        return ",".join(self.items)

    @property
    def formula1(self) -> str:
        """openpyxl / XML form, with quotes."""
        return '"' + self.list_text + '"'

    @property
    def error_message(self) -> str:
        return "Choose a Status from the list: " + ", ".join(self.items)


def _statuses_for(sheet: str) -> tuple[str, ...]:
    if sheet in (UAT_PLAN, TEST_PROGRESS):
        return tuple(status_mod.TASK_STATUSES)
    if sheet == DEFECT_LIST:
        return tuple(status_mod.DEFECT_STATUSES)
    raise KeyError(sheet)


def status_rule(sheet: str) -> StatusRule:
    """Rule of one sheet. KeyError for a sheet without a Status list; ValueError when the list cannot be
    a drop-down (a value holds ',' or ';', or the list reaches Excel's 255-character limit)."""
    items = _statuses_for(sheet)
    bad = [s for s in items if "," in s or ";" in s]
    if bad:
        raise ValueError(f"Status values cannot hold ',' or ';' in a drop-down: {bad}")
    rule = StatusRule(sheet, items)
    if len(rule.list_text) >= FORMULA1_MAX:
        raise ValueError(f"Status list of {sheet} is too long for a drop-down ({len(rule.list_text)} characters)")
    return rule


def status_ref(col: int) -> str:
    """1-based column -> 'I2:I1048576'."""
    letter = get_column_letter(col)
    return f"{letter}{FIRST_ROW}:{letter}{XL_MAX_ROW}"


def new_openpyxl_dv(rule: StatusRule, col: int) -> DataValidation:
    # showDropDown is left unset: True means "hide the arrow" in OOXML.
    return DataValidation(type="list", formula1=rule.formula1, allow_blank=True, showErrorMessage=True,
                          errorStyle="stop", errorTitle=ERROR_TITLE, error=rule.error_message,
                          sqref=status_ref(col))


def dv_matches(dv: DataValidation, rule: StatusRule) -> bool:
    """Same rule (the error text is not compared)."""
    return (dv.type == "list" and dv.formula1 == rule.formula1 and dv.errorStyle in (None, "stop")
            and bool(dv.showErrorMessage) and bool(dv.allow_blank) and not dv.showDropDown)


def _ranges(sqref: str | MultiCellRange) -> list[CellRange]:
    if not isinstance(sqref, MultiCellRange):
        sqref = MultiCellRange(str(sqref or ""))
    return list(sqref.ranges)


def _touches_column(rng: CellRange, col: int) -> bool:
    """Whether the range holds cells of column col from row 2 down."""
    return rng.min_col <= col <= rng.max_col and rng.max_row >= FIRST_ROW


def _covers_column(rng: CellRange, col: int) -> bool:
    return rng.min_col <= col <= rng.max_col and rng.min_row <= FIRST_ROW and rng.max_row >= XL_MAX_ROW


def column_ok(dvs: Iterable[DataValidation], col: int, rule: StatusRule) -> bool:
    """A DV with this rule covers (col, 2..1048576) in one range, and no other DV touches col from row 2 down."""
    found = False
    for dv in dvs:
        ranges = _ranges(dv.sqref)
        if not any(_touches_column(r, col) for r in ranges):
            continue
        if dv_matches(dv, rule) and any(_covers_column(r, col) for r in ranges) and not found:
            found = True
            continue
        return False
    return found


def remove_column(sqref: str | MultiCellRange, col: int) -> MultiCellRange:
    """sqref without the cells of column col from row 2 down. Ranges that do not touch col stay as they are."""
    out: list[CellRange] = []
    for r in _ranges(sqref):
        if not _touches_column(r, col):
            out.append(CellRange(r.coord))
            continue
        if r.min_col < col:
            out.append(CellRange(min_col=r.min_col, min_row=r.min_row, max_col=col - 1, max_row=r.max_row))
        if r.max_col > col:
            out.append(CellRange(min_col=col + 1, min_row=r.min_row, max_col=r.max_col, max_row=r.max_row))
        if r.min_row == 1:
            out.append(CellRange(min_col=col, min_row=1, max_col=col, max_row=1))
    return MultiCellRange(out)


def set_openpyxl_status_dv(ws, col: int, rule: StatusRule) -> None:
    """Make the Status DV of column col the only DV there (other DVs keep their other cells)."""
    dvs = ws.data_validations.dataValidation
    for dv in list(dvs):
        if not any(_touches_column(r, col) for r in _ranges(dv.sqref)):
            continue
        dv.sqref = remove_column(dv.sqref, col)
        if not dv.sqref.ranges:
            dvs.remove(dv)
    ws.add_data_validation(new_openpyxl_dv(rule, col))


# --------------------------------------------------------------------------- read-only check of a snapshot

@dataclass(frozen=True)
class StatusDvCheck:
    missing: tuple[str, ...]          # sheets whose Status drop-down is not right (protected ones included)
    protected: tuple[str, ...]        # sheets with <sheetProtection sheet="1|true">


def _sheet_paths(zf: zipfile.ZipFile) -> dict[str, str]:
    """Sheet name -> path of its XML in the zip."""
    rels = ElementTree.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    targets = {}
    for rel in rels.iter(f"{{{_PKG_REL_NS}}}Relationship"):
        target = rel.get("Target", "")
        target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
        targets[rel.get("Id")] = target
    book = ElementTree.fromstring(zf.read("xl/workbook.xml"))
    paths = {}
    for sh in book.iter(f"{{{_MAIN_NS}}}sheet"):
        rid = sh.get(f"{{{_REL_NS}}}id")
        if rid in targets:
            paths[sh.get("name")] = targets[rid]
    return paths


def _read_sheet(zf: zipfile.ZipFile, member: str) -> tuple[list[DataValidation], bool]:
    """DVs of the sheet (extLst / x14 ones not counted) and whether the sheet is protected."""
    dvs: list[DataValidation] = []
    protected = False
    with zf.open(member) as fh:
        for _, el in ElementTree.iterparse(fh, events=("end",)):
            if el.tag == _DV_TAG:
                dvs.append(DataValidation.from_tree(el))
                el.clear()
            elif el.tag == _PROTECTION_TAG:
                protected = el.get("sheet", "").lower() in ("1", "true")
            elif el.tag == _ROW_TAG:
                el.clear()
    return dvs, protected


def check_snapshot(snapshot: Path, status_cols: dict[str, int]) -> StatusDvCheck:
    """status_cols: sheet name -> 1-based Status column. Reads only the snapshot (zip XML), never the real file."""
    missing: list[str] = []
    protected: list[str] = []
    with zipfile.ZipFile(snapshot) as zf:
        paths = _sheet_paths(zf)
        for name, col in status_cols.items():
            member = paths.get(name)
            if member is None:
                missing.append(name)
                continue
            dvs, is_protected = _read_sheet(zf, member)
            if is_protected:
                protected.append(name)
            if not column_ok(dvs, col, status_rule(name)):
                missing.append(name)
    return StatusDvCheck(tuple(missing), tuple(n for n in protected if n in missing))


def status_dv_message(set_on: Sequence[str], skipped: Sequence[tuple[str, str]]) -> str:
    """'Status drop-down set on: UAT Plan, Defect List; Status drop-down not set on Test Progress: ...'."""
    parts = []
    if set_on:
        parts.append("Status drop-down set on: " + ", ".join(set_on))
    parts.extend(f"Status drop-down not set on {sheet}: {reason}" for sheet, reason in skipped)
    return "; ".join(parts)
