"""Per-project date window (change request 09-Dec-2026).

Every project keeps its own window in app.db (project.window_start / window_end):
- Create: first day of (created - 6 months) .. last day of (created + 18 months);
- Import: from the dates in the file (P5 - 3 months .. P95 + 3 months, nearest-rank) when there are at
  least MIN_DATES clear dates, otherwise the Create formula;
- older projects without a window get the value they use today ([rules] in config.toml or the built-in
  default) once, when app.db is opened (backfill_windows).
A date typed in the app outside the window raises an OutsideWindow error; the UI translates it
(proj.window_out) and str(exc) is English for the CLI / log.
"""

from __future__ import annotations

import calendar
import logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from ..config import Config
from ..parsing.dates import DateWindow, fmt
from ..storage.app_db import AppDb

log = logging.getLogger(__name__)

SANITY = DateWindow(date(2000, 1, 1), date(2099, 12, 31))   # only to read dates for a new window
MIN_DATES = 10
CREATE_MONTHS_BEFORE = 6
CREATE_MONTHS_AFTER = 18
DATA_MARGIN_MONTHS = 3
P_LOW, P_HIGH = 5, 95                                        # percent, integers (no float rounding)
SYSTEM_EDITOR = "system"


# --------------------------------------------------------------------------- formulas

def _shift(d: date, months: int) -> tuple[int, int]:
    """(year, month) of d moved by `months` months."""
    year, month0 = divmod(d.year * 12 + (d.month - 1) + months, 12)
    return year, month0 + 1


def month_start(d: date, months: int = 0) -> date:
    """First day of the month `months` months after d's month."""
    year, month = _shift(d, months)
    return date(year, month, 1)


def month_end(d: date, months: int = 0) -> date:
    """Last day of the month `months` months after d's month."""
    year, month = _shift(d, months)
    return date(year, month, calendar.monthrange(year, month)[1])


def window_for_create(today: date) -> tuple[date, date]:
    """A new project from the template (no dates yet)."""
    return month_start(today, -CREATE_MONTHS_BEFORE), month_end(today, CREATE_MONTHS_AFTER)


def _rank(p: int, n: int) -> int:
    """Nearest rank ceil(p / 100 * n), in integers."""
    return max(1, (p * n + 99) // 100)


def window_from_dates(dates: Sequence[date], today: date) -> tuple[date, date]:
    """Window from the clear dates of a file; fewer than MIN_DATES -> the Create formula."""
    if len(dates) < MIN_DATES:
        return window_for_create(today)
    s = sorted(dates)
    n = len(s)
    p_low, p_high = s[_rank(P_LOW, n) - 1], s[_rank(P_HIGH, n) - 1]
    return month_start(p_low, -DATA_MARGIN_MONTHS), month_end(p_high, DATA_MARGIN_MONTHS)


def dates_in_workbook(path: Path, header_overrides: dict | None = None) -> list[date]:
    """Every clear date in the 3 sheets (current value + reschedule history of each date field), read with
    the normal rules but the wide SANITY range. Ambiguous / bad / out-of-range tokens are not counted.
    Read-only, on a copy. Errors are passed on (the caller decides)."""
    import tempfile

    from ..domain.models import DATE_FIELDS, HISTORY_SUFFIX
    from ..excel.reader import copy_shared, read_sheets
    from ..excel.sheets import SHEETS, with_overrides
    from .normalize import NORMALIZERS
    found: list[date] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp) / "window.xlsx"
        copy_shared(Path(path), copy)
        defs = [with_overrides(sd, header_overrides or {}) for sd in SHEETS.values()]
        data = read_sheets(copy, defs)
        for name, sheet in data.items():
            for item in NORMALIZERS[name](sheet.rows, SANITY):
                for k in DATE_FIELDS:
                    if k not in item.fields:
                        continue
                    if item.fields[k]:
                        found.append(date.fromisoformat(item.fields[k]))
                    found.extend(date.fromisoformat(v) for v in item.fields.get(k + HISTORY_SUFFIX) or ())
    return found


# --------------------------------------------------------------------------- older projects

_NO_WINDOW = ("SELECT id, window_start, window_end FROM project"
              " WHERE COALESCE(window_start, '') = '' OR COALESCE(window_end, '') = ''")


def backfill_windows(appdb: AppDb, base: Config, now: str) -> list[str]:
    """Older projects (archived too) without a window get the window they use today (base = this PC's
    config, else the built-in default) and a 'window' event by 'system'. Projects that have a window are
    never touched; nothing to do -> no write transaction. Returns the ids filled in."""
    if appdb.conn.execute(_NO_WINDOW).fetchone() is None:
        return []
    filled: list[str] = []
    with appdb.transaction():
        for row in appdb.conn.execute(_NO_WINDOW).fetchall():
            ws = row["window_start"] or base.window_start.isoformat()
            we = row["window_end"] or base.window_end.isoformat()
            appdb.update_project(row["id"], window_start=ws, window_end=we)
            appdb.log_event(ts=now, project_id=row["id"], editor=SYSTEM_EDITOR, action="window",
                            detail=f"{ws} .. {we} (migrated)")
            filled.append(row["id"])
    if filled:
        log.info("Date window set for older projects: %s", ", ".join(filled))
    return filled


# --------------------------------------------------------------------------- dates outside the window

def window_message(field: str, value: str, start: date, end: date) -> str:
    """English text for the CLI / log (the UI uses t('proj.window_out'))."""
    return (f"{field}: {fmt(value)} is outside this project's date window ({fmt(start)} - {fmt(end)}). "
            "An Admin, PMO or User BU/PM can change the window in Settings > Project.")


class OutsideWindow(Exception):
    """Mixin: a date outside the project's window. UI text: t('proj.window_out', ...)."""

    def __init__(self, field: str, value: str, start: date, end: date) -> None:
        super().__init__(window_message(field, value, start, end))
        self.field = field
        self.value = value
        self.start = start
        self.end = end


def check_in_window(cfg: Config, field: str, iso: str | None, exc_cls: type[OutsideWindow]) -> None:
    """Raise exc_cls when the ISO date `iso` is outside cfg's window; empty passes."""
    if not iso:
        return
    if not (cfg.window_start.isoformat() <= iso <= cfg.window_end.isoformat()):
        raise exc_cls(field, iso, cfg.window_start, cfg.window_end)
