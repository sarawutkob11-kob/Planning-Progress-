"""Change request 2026-12-04: short config.toml (T44, T45; K-1..K-5, AC-K1..AC-K12).

Reads the example files from the repo root (read-only). Every config that gets loaded is written to tmp_path;
the user's own config.toml is never touched.
"""

from __future__ import annotations

import dataclasses
import os
import re
import tomllib
from datetime import date, time
from pathlib import Path

import pytest

from uat_tracker.config import (
    DEFAULT_ATTACHMENT_TYPES,
    DEFAULT_BOT_URL,
    AlertsConfig,
    Config,
    SyncConfig,
    WeeklyAiConfig,
    load_config,
)

ROOT = Path(__file__).resolve().parents[1]
SHORT = ROOT / "config.example.toml"
FULL = ROOT / "config.full.example.toml"
READ_ME = ROOT / "packaging" / "อ่านก่อนใช้งาน.txt"
README = ROOT / "README.md"

# The long config.example.toml as it was before this change request (after T43). Embedded verbatim,
# NOT read from disk, so AC-K3 / AC-K9 check what existing users really have.
OLD_LONG = """# Copy this file to config.toml and adjust.

[source]
# Not needed: choose each project's Excel file in the app ("Import Excel" / "Relink file...").
# Only for the one-time move of old single-file data (project migrate), when the old data
# does not know its workbook: remove the # below and set the path.
# excel_path = "%USERPROFILE%/OneDrive - <Company>/<file>.xlsx"

[storage]
# Phase 1: local folder on the PMO PC (not inside OneDrive).
# Phase 2 can point this elsewhere or switch backend without touching business logic.
backend = "sqlite"
data_dir = "%LOCALAPPDATA%/PlanningProgress"

[rules]
# Each project has its own date window, set in the app (Settings > Project) when the project is created
# or imported. These two values are only used once, for older projects that have no window yet, and when
# the app runs without projects (single-file mode). Dates outside the window go to the PMO review queue.
date_window_start = 2026-08-01
date_window_end = 2027-03-31

[alerts]
# Traffic Light: %Fail above this is Red (0.05 = 5%, i.e. UAT pass >= 95%).
fail_threshold = 0.05
# DRY RUN (default): every email goes to pmo_email only, with [DRY RUN] in the subject and the real
# To/CC in a banner, plus an .html copy in <data_dir>/previews/. Set to false ONLY when the PMO says go live.
dry_run = true
pmo_email = ""
# Outlook account to send from (its SMTP address). Blank = Outlook's default account.
send_account = ""
# A scheduled run that starts after this time is skipped (no late sends).
run_deadline = "09:30"
# BOT Financial Institutions' Holidays API. Register for a key at https://portal.api.bot.or.th/
# Verify the URL there. The key can also come from the UAT_BOT_API_KEY environment variable.
bot_url = "https://gateway.api.bot.or.th/financial-institutions-holidays/?year={year}"
bot_api_key = ""
bot_key_header = "Authorization"
# Test-result uploads (stored under <data_dir>/attachments/<item-id>/).
attachment_max_mb = 25
attachment_types = ["pdf", "xlsx", "xls", "csv", "docx", "doc", "pptx", "png", "jpg", "zip", "msg"]

[sync]
# 2-way sync with the workbook (Part 3). Writes go through Excel itself, so images, formulas and
# formatting are kept. A backup copy is taken before every write (never deleted).
debounce_s = 5          # wait until the file has been quiet this long before reading it
poll_s = 60             # fallback check if no file-change event arrives
batch_quiet_s = 10      # app changes made within this many seconds are saved together
retry_minutes = [1, 2, 5, 10, 15, 30]   # file locked: retry at these offsets, then status = error
# backup_dir = "%LOCALAPPDATA%/PlanningProgress/backups"

# Optional: override accepted header names (first line of the header cell, case-insensitive).
# [headers."Test Progress"]
# report_by_email = ["Report By Email", "Reporter Email"]

[weekly_ai]
# Claude model for the weekly report summary. Settings > Claude model (if filled in) wins over this.
# An unknown or retired model name: the report is still made, without the AI part, and says why.
model = "claude-opus-5-5"
# Let the API switch to another model when this one is overloaded. Turned off automatically for one call
# if the model does not support it.
server_fallback = true

[weekly_ai.prices]
# USD per 1M tokens [input, output], only used to show the cost of each report. Unknown model: cost "-".
"claude-opus-5-5" = [4.0, 20.0]

[features]
# TEMPORARY "Clear project data" button (Settings > Danger zone). Off by default; set to true only for testing.
# With dry_run = false (live mode) the app shows a red warning in Settings while this is on.
enable_clear_project = false
"""

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PLACEHOLDER_EMAIL = re.compile(r"@(example\.(test|com|org)|contoso\.com)$", re.I)


@pytest.fixture(autouse=True)
def _no_bot_env(monkeypatch):
    monkeypatch.delenv("UAT_BOT_API_KEY", raising=False)


def _load(tmp_path: Path, text: str, name: str = "config.toml") -> Config:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return load_config(p)


def _sub(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"{old!r} found {text.count(old)} times"
    return text.replace(old, new)


@pytest.fixture
def empty_cfg(tmp_path: Path) -> Config:
    return _load(tmp_path, "", "empty.toml")


# --------------------------------------------------------------------------- short file (AC-K1, AC-K2)

def test_ac_k1_short_file_shape():
    text = SHORT.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 15
    raw = tomllib.loads(text)
    assert set(raw) == {"alerts", "source"}
    assert set(raw["alerts"]) == {"pmo_email", "dry_run", "send_account"}
    assert raw["alerts"]["dry_run"] is True
    assert raw["alerts"]["pmo_email"] == ""
    assert raw["alerts"]["send_account"] == ""
    assert raw["source"] == {}                       # excel_path only as a comment


def test_ac_k1_short_file_ascii_no_bom():
    data = SHORT.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    data.decode("ascii")


def test_ac_k2_short_file_header_points_to_full():
    lines = SHORT.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# Copy this file")
    comments = "\n".join(ln for ln in lines if ln.lstrip().startswith("#"))
    assert "config.full.example.toml" in comments


# --------------------------------------------------------------------------- same values (AC-K3..AC-K5)

def test_old_long_embedded_matches_full_reference():
    """Guard for the embedded string: OLD_LONG = old line 1 + config.full.example.toml from line 3."""
    full_lines = FULL.read_text(encoding="utf-8").splitlines(keepends=True)
    assert OLD_LONG == "# Copy this file to config.toml and adjust.\n" + "".join(full_lines[2:])


def test_ac_k3_short_equals_old_long(tmp_path):
    short = load_config(SHORT)
    old = _load(tmp_path, OLD_LONG)
    assert short == old
    for f in dataclasses.fields(Config):                 # field by field, for a readable failure
        assert getattr(short, f.name) == getattr(old, f.name), f.name
    assert short.alerts.bot_api_key == "" == old.alerts.bot_api_key


def test_ac_k3_short_copied_to_tmp_equals_old_long(tmp_path):
    short = _load(tmp_path, SHORT.read_text(encoding="utf-8"), "short.toml")
    assert short == _load(tmp_path, OLD_LONG, "old.toml")


def test_ac_k4_empty_file_loads(tmp_path, empty_cfg):
    assert (tmp_path / "empty.toml").stat().st_size == 0
    assert empty_cfg == _load(tmp_path, OLD_LONG, "old.toml")
    assert empty_cfg == load_config(SHORT)


def test_ac_k4_only_pmo_email_differs(tmp_path, empty_cfg):
    cfg = _load(tmp_path, '[alerts]\npmo_email = "pmo@example.com"\n')
    assert cfg.alerts.pmo_email == "pmo@example.com"
    expected = dataclasses.replace(
        empty_cfg, alerts=dataclasses.replace(empty_cfg.alerts, pmo_email="pmo@example.com"))
    assert cfg == expected
    assert cfg != empty_cfg


def test_ac_k5_defaults(empty_cfg):
    c = empty_cfg
    assert c.excel_path is None
    assert c.backend == "sqlite"
    assert c.data_dir == Path(os.path.expandvars("%LOCALAPPDATA%/PlanningProgress"))
    assert c.window_start == date(2026, 8, 1)
    assert c.window_end == date(2027, 3, 31)
    assert c.header_overrides == {}
    a = c.alerts
    assert a.fail_threshold == 0.05
    assert a.dry_run is True
    assert a.pmo_email == ""
    assert a.send_account == ""
    assert a.run_deadline == time(9, 30)
    assert a.bot_url == DEFAULT_BOT_URL
    assert a.bot_api_key == ""
    assert a.bot_key_header == "Authorization"
    assert a.attachment_max_mb == 25
    assert tuple(a.attachment_types) == DEFAULT_ATTACHMENT_TYPES
    assert tuple(a.attachment_types) == ("pdf", "xlsx", "xls", "csv", "docx", "doc", "pptx", "png",
                                         "jpg", "zip", "msg")
    s = c.sync
    assert s.debounce_s == 5.0
    assert s.poll_s == 60.0
    assert s.batch_quiet_s == 10.0
    assert tuple(s.retry_minutes) == (1, 2, 5, 10, 15, 30)
    assert s.backup_dir is None
    w = c.weekly_ai
    assert w.model == "claude-opus-5-5"
    assert w.server_fallback is True
    assert w.prices == {"claude-opus-5-5": (4.0, 20.0)}
    assert c.enable_clear_project is False
    # also equal to the dataclass defaults (no literal drift between load_config and the dataclasses)
    assert a == AlertsConfig()
    assert s == SyncConfig()
    assert w == WeeklyAiConfig()


# --------------------------------------------------------------------------- reference file (AC-K6, AC-K7)

def test_ac_k6_full_reference_equals_defaults(tmp_path, empty_cfg):
    full = load_config(FULL)
    assert full.excel_path is None
    assert full == empty_cfg
    assert full == _load(tmp_path, OLD_LONG, "old.toml")


def test_ac_k6_full_reference_header_is_not_copy_whole_file():
    lines = FULL.read_text(encoding="utf-8").splitlines()
    assert not lines[0].startswith("# Copy this file")
    assert lines[0].startswith("#") and lines[1].startswith("#")
    assert "config.toml" in "\n".join(lines[:2])


def test_ac_k7_full_reference_sections_and_keys():
    text = FULL.read_text(encoding="utf-8")
    raw = tomllib.loads(text)
    for sec in ("storage", "rules", "alerts", "sync", "weekly_ai", "features"):
        assert sec in raw, sec
    alert_keys = {f.name for f in dataclasses.fields(AlertsConfig)}
    assert alert_keys == {"fail_threshold", "dry_run", "pmo_email", "send_account", "run_deadline",
                          "bot_url", "bot_api_key", "bot_key_header", "attachment_max_mb",
                          "attachment_types"}
    assert alert_keys <= set(raw["alerts"])
    assert {"debounce_s", "poll_s", "batch_quiet_s", "retry_minutes"} <= set(raw["sync"])
    comments = [ln for ln in text.splitlines() if ln.lstrip().startswith("#")]
    for word in ("excel_path", "backup_dir", "[headers."):
        assert any(word in ln for ln in comments), word
    # and none of them is active
    assert "excel_path" not in raw.get("source", {})
    assert "backup_dir" not in raw["sync"]
    assert "headers" not in raw


def test_ac_k7_full_reference_ascii_no_bom():
    data = FULL.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    data.decode("ascii")


# --------------------------------------------------------------------------- one value changed (AC-K8)

def test_ac_k8_short_plus_one_sync_line(tmp_path):
    base = load_config(SHORT)
    cfg = _load(tmp_path, SHORT.read_text(encoding="utf-8") + "\n[sync]\npoll_s = 30\n")
    assert cfg.sync.poll_s == 30.0
    assert cfg == dataclasses.replace(base, sync=dataclasses.replace(base.sync, poll_s=30.0))
    assert cfg == dataclasses.replace(_load(tmp_path, OLD_LONG, "old.toml"),
                                      sync=dataclasses.replace(base.sync, poll_s=30.0))


def test_ac_k8_poll_line_exists_in_full_reference():
    assert re.search(r"^poll_s = 60\b", FULL.read_text(encoding="utf-8"), re.M)


# --------------------------------------------------------------------------- backward compatible (AC-K9)

def test_ac_k9_old_long_with_changed_values(tmp_path):
    text = OLD_LONG
    text = _sub(text, "fail_threshold = 0.05", "fail_threshold = 0.1")
    text = _sub(text, "dry_run = true", "dry_run = false")
    text = _sub(text, 'pmo_email = ""', 'pmo_email = "pmo@example.com"')
    text = _sub(text, "date_window_start = 2026-08-01", "date_window_start = 2026-09-01")
    text = _sub(text, "poll_s = 60             #", "poll_s = 30             #")
    text = _sub(text, "enable_clear_project = false", "enable_clear_project = true")
    cfg = _load(tmp_path, text)
    assert cfg.alerts.fail_threshold == 0.1
    assert cfg.alerts.dry_run is False
    assert cfg.alerts.pmo_email == "pmo@example.com"
    assert cfg.window_start == date(2026, 9, 1)
    assert cfg.sync.poll_s == 30.0
    assert cfg.enable_clear_project is True
    base = _load(tmp_path, OLD_LONG, "old.toml")
    expected = dataclasses.replace(
        base,
        window_start=date(2026, 9, 1),
        enable_clear_project=True,
        alerts=dataclasses.replace(base.alerts, fail_threshold=0.1, dry_run=False,
                                   pmo_email="pmo@example.com"),
        sync=dataclasses.replace(base.sync, poll_s=30.0),
    )
    assert cfg == expected                                # nothing else moved


def test_ac_k9_old_long_bot_key_from_env_still_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("UAT_BOT_API_KEY", "dummy-key")
    assert _load(tmp_path, OLD_LONG).alerts.bot_api_key == "dummy-key"


# --------------------------------------------------------------------------- edge / error cases

def test_short_file_with_bom_loads(tmp_path):
    p = tmp_path / "config.toml"
    p.write_bytes(b"\xef\xbb\xbf" + SHORT.read_bytes())
    assert load_config(p) == load_config(SHORT)


def test_short_file_uncommented_excel_path_loads(tmp_path):
    text = re.sub(r"^#\s*(excel_path\s*=)", r"\1", SHORT.read_text(encoding="utf-8"), flags=re.M)
    cfg = _load(tmp_path, text)
    assert cfg.excel_path is not None
    assert cfg.excel_path.name == "<file>.xlsx"


def test_whitespace_only_file_loads(tmp_path, empty_cfg):
    assert _load(tmp_path, "\n\n   \n# only a comment\n") == empty_cfg


def test_malformed_toml_raises(tmp_path):
    with pytest.raises(tomllib.TOMLDecodeError):
        _load(tmp_path, SHORT.read_text(encoding="utf-8") + "\npmo_email = \n")


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.toml")


# --------------------------------------------------------------------------- docs (AC-K10, AC-K11)

def test_ac_k10_read_me():
    text = READ_ME.read_text(encoding="utf-8-sig")
    for word in ("pmo_email", "send_account", "dry_run", "นำเข้าไฟล์ Excel", "Relink", "ค่าเริ่มต้น"):
        assert word in text, word
    assert "excel_path" not in text


def test_ac_k11_readme():
    text = README.read_text(encoding="utf-8")
    assert "config.full.example.toml" in text
    assert "data folder and date window" not in text
    rows = [ln for ln in text.splitlines() if ln.startswith("|") and "[features]" in ln]
    assert rows, "no table row for [features]"
    assert all("config.full.example.toml" in ln for ln in rows)


def test_ac_k11_readme_setup_line():
    line = next(ln for ln in README.read_text(encoding="utf-8").splitlines()
                if "config.toml" in ln and "edit" in ln)
    for word in ("pmo_email", "dry_run", "send_account", "config.full.example.toml"):
        assert word in line, word


# --------------------------------------------------------------------------- no real data (AC-K12)

@pytest.mark.parametrize("path", [SHORT, FULL, READ_ME], ids=["short", "full", "read-me"])
def test_ac_k12_no_real_data(path):
    text = path.read_text(encoding="utf-8-sig")
    for m in EMAIL.findall(text):
        assert PLACEHOLDER_EMAIL.search(m), m
    for org in re.findall(r"OneDrive - ([^/\\\"\n]+)", text):
        assert org.strip() in {"<Company>", "Contoso"}, org
