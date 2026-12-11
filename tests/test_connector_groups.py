"""Round 23 T95 (non-UI part): script_groups.json reader, pre-select / filter, app.db mapping + path,
group-only request, choose_target / connector_exe_path, message keys, i18n, README.

Fakes only: no real Database Connector, no pipe, no registry, no Excel. Fictional names only.
AC-G1..G6, G8 (logic), G9/G10 (logic), G14..G18 (storage), G21..G24 (pure), G31.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import string
from importlib import resources
from pathlib import Path

import pytest

from uat_tracker.config import ConnectorConfig, ConnectorMapping
from uat_tracker.services import connector_groups as cg
from uat_tracker.services import connector_handoff as ch
from uat_tracker.services.connector_groups import (ConnectorGroup, GroupList, GroupListStatus, name_matches,
                                                   preselect_index, read_groups)
from uat_tracker.services.connector_handoff import (ACK_STATUSES, HandoffTarget, Outcome, choose_target,
                                                    connector_exe_path, encode_request, hand_off, lookup_key,
                                                    message_key)
from uat_tracker.storage.app_db import CONNECTOR_PATH_KEY, AppDb
from uat_tracker.ui import i18n

ROOT = Path(__file__).resolve().parents[1]
SECRET_SQL = "SELECT secret_col FROM hidden_table"


def G(name, profile="UAT-Profile", n=0):
    return ConnectorGroup(profile, name, n)


def make_exe(folder: Path, groups=None, raw: bytes | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / "DatabaseConnector.exe"
    exe.write_bytes(b"")
    if raw is not None:
        (folder / "script_groups.json").write_bytes(raw)
    elif groups is not None:
        (folder / "script_groups.json").write_text(json.dumps(groups, ensure_ascii=False), encoding="utf-8")
    return exe


DICT_FILE = {"version": 1, "groups": [
    {"name": "UAT Checks", "profile": "UAT-Profile",
     "scripts": [{"name": "Check App-A", "query": SECRET_SQL, "extra": "x"}, {"name": "S2", "query": "q2"}]},
    {"profile": "UAT-Profile", "scripts": [{"name": "nameless"}]},                       # no name -> skipped
    {"name": "   ", "profile": "UAT-Profile", "scripts": []},                            # blank name -> skipped
    {"name": 5, "profile": "UAT-Profile", "scripts": []},                                # not text -> skipped
    "not a dict",
    {"name": "App-B Group", "profile": " Other Profile ", "scripts": "not a list"},       # 0 scripts
    {"name": "No Scripts", "profile": "UAT-Profile"},                                     # 0 scripts
    {"name": "UAT Checks", "profile": "Second-Profile", "scripts": [{"name": "a"}]},     # same name, other profile
    {"name": " Spaced  Name ", "profile": "UAT-Profile", "scripts": [{}, {}, {}]},
    {"name": "กลุ่มทดสอบ", "profile": "โปรไฟล์", "scripts": [{"name": "x"}]},
]}
EXPECTED = (
    ConnectorGroup("UAT-Profile", "UAT Checks", 2),
    ConnectorGroup(" Other Profile ", "App-B Group", 0),
    ConnectorGroup("UAT-Profile", "No Scripts", 0),
    ConnectorGroup("Second-Profile", "UAT Checks", 1),
    ConnectorGroup("UAT-Profile", " Spaced  Name ", 3),
    ConnectorGroup("โปรไฟล์", "กลุ่มทดสอบ", 1),
)


# --------------------------------------------------------------------------- AC-G1 / AC-G2 / AC-G3
def test_dict_format_all_named_groups_in_file_order(tmp_path):
    res = read_groups(make_exe(tmp_path / "c", DICT_FILE))
    assert res.status is GroupListStatus.OK
    assert res.groups == EXPECTED                       # exact values, file order, counts


def test_old_list_format_same_result(tmp_path):
    a = read_groups(make_exe(tmp_path / "a", DICT_FILE))
    b = read_groups(make_exe(tmp_path / "b", DICT_FILE["groups"]))
    assert b == a and b.status is GroupListStatus.OK


def test_same_name_other_profile_are_two_entries(tmp_path):
    res = read_groups(make_exe(tmp_path / "c", DICT_FILE))
    assert [(g.profile_name, g.group_name) for g in res.groups if g.group_name == "UAT Checks"] == \
        [("UAT-Profile", "UAT Checks"), ("Second-Profile", "UAT Checks")]


@pytest.mark.parametrize("profile", [None, "", "  ", 7])
def test_group_without_usable_profile_skipped(tmp_path, profile):
    """design R5: a group whose profile is not text / blank is skipped like a nameless one."""
    item = {"name": "Lonely", "scripts": []}
    if profile is not None:
        item["profile"] = profile
    res = read_groups(make_exe(tmp_path / "c", [item, {"name": "Kept", "profile": "P", "scripts": []}]))
    assert [g.group_name for g in res.groups] == ["Kept"]


def test_result_has_no_query_or_script_fields(tmp_path):
    res = read_groups(make_exe(tmp_path / "c", DICT_FILE))
    import dataclasses
    assert {f.name for f in dataclasses.fields(ConnectorGroup)} == {"profile_name", "group_name", "script_count"}
    dump = repr(res)
    for bad in (SECRET_SQL, "Check App-A", "q2", "extra", "nameless", "query"):
        assert bad not in dump
    assert all(isinstance(g.script_count, int) for g in res.groups)


@pytest.mark.parametrize("payload", [DICT_FILE, b"{broken", b"\xff\xfe\x00bad", b"[]"])
def test_nothing_from_file_is_logged(tmp_path, caplog, payload):
    caplog.set_level(logging.DEBUG)
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    read_groups(make_exe(tmp_path / "c", raw=raw))
    assert caplog.records == []
    assert SECRET_SQL not in caplog.text and "UAT Checks" not in caplog.text


# --------------------------------------------------------------------------- AC-G4 file not changed
@pytest.mark.parametrize("raw", [json.dumps(DICT_FILE).encode(), b"{not json", b"\x80\x81", b"42",
                                 b'{"groups": []}'])
def test_file_unchanged_success_or_failure(tmp_path, raw):
    exe = make_exe(tmp_path / "c", raw=raw)
    f = exe.parent / "script_groups.json"
    old = 1_600_000_000_000_000_000
    os.utime(f, ns=(old, old))
    before = (f.read_bytes(), f.stat().st_mtime_ns)
    read_groups(exe)
    read_groups(exe)
    assert (f.read_bytes(), f.stat().st_mtime_ns) == before
    assert sorted(p.name for p in exe.parent.iterdir()) == ["DatabaseConnector.exe", "script_groups.json"]


def test_reads_with_read_bytes_only(tmp_path, monkeypatch):
    exe = make_exe(tmp_path / "c", DICT_FILE)
    opened = []
    real_open = Path.open

    def spy_open(self, mode="r", *a, **kw):
        opened.append(mode)
        return real_open(self, mode, *a, **kw)
    monkeypatch.setattr(Path, "open", spy_open)
    read_groups(exe)
    assert all(set(m) <= {"r", "b"} for m in opened)


# --------------------------------------------------------------------------- AC-G5 statuses, never raises
def test_status_no_path():
    assert read_groups(None) == GroupList(GroupListStatus.NO_PATH)


def test_status_path_not_found(tmp_path):
    assert read_groups(tmp_path / "missing" / "DatabaseConnector.exe").status is GroupListStatus.PATH_NOT_FOUND
    folder = tmp_path / "dir.exe"
    folder.mkdir()
    assert read_groups(folder).status is GroupListStatus.PATH_NOT_FOUND
    bat = tmp_path / "start.bat"
    bat.write_text("x")
    (tmp_path / "script_groups.json").write_text(json.dumps(DICT_FILE))
    assert read_groups(bat).status is GroupListStatus.PATH_NOT_FOUND


def test_status_no_file(tmp_path):
    exe = make_exe(tmp_path / "c")
    assert read_groups(exe) == GroupList(GroupListStatus.NO_FILE)
    (exe.parent / "script_groups.json").mkdir()                     # a folder with that name
    assert read_groups(exe).status is GroupListStatus.NO_FILE


def test_file_in_other_folder_not_used(tmp_path):
    """script_groups.json must be next to the exe, not in the cwd / parent."""
    exe = make_exe(tmp_path / "c" / "bin")
    (tmp_path / "c" / "script_groups.json").write_text(json.dumps(DICT_FILE))
    assert read_groups(exe).status is GroupListStatus.NO_FILE


@pytest.mark.parametrize("raw", [b"{broken", b"", b"\xff\xfe\xfa", "กลุ่ม".encode("cp874"), b"42", b'"text"',
                                 b"null", b"true", b'{"groups": {"name": "x"}}', b'{"groups": "x"}',
                                 b"[" * 100000 + b"]" * 100000])
def test_status_unreadable(tmp_path, raw):
    assert read_groups(make_exe(tmp_path / "c", raw=raw)).status is GroupListStatus.UNREADABLE


def test_status_unreadable_when_open_fails(tmp_path, monkeypatch):
    exe = make_exe(tmp_path / "c", DICT_FILE)

    def denied(self):
        raise PermissionError("locked")
    monkeypatch.setattr(Path, "read_bytes", denied)
    assert read_groups(exe).status is GroupListStatus.UNREADABLE


@pytest.mark.parametrize("data", [[], {"version": 1, "groups": []}, {}, {"version": 1},
                                  [{"profile": "P"}, {"name": ""}, "x", 3]])
def test_status_empty(tmp_path, data):
    assert read_groups(make_exe(tmp_path / "c", data)) == GroupList(GroupListStatus.EMPTY)


def test_statuses_are_distinct_values():
    assert {s.value for s in GroupListStatus} == {"ok", "no_path", "path_not_found", "no_file", "unreadable",
                                                  "empty"}


# --------------------------------------------------------------------------- AC-G8 filter
@pytest.mark.parametrize("text,expected", [("check", True), ("CHECKS", True), ("uat c", True), ("", True),
                                           ("App", False), ("checks!", False), ("uatchecks", False)])
def test_name_matches_case_insensitive_contains(text, expected):
    assert name_matches(G("UAT Checks"), text) is expected


def test_name_matches_profile_not_searched():
    assert not name_matches(G("Alpha", profile="Bravo"), "bravo")


def test_name_matches_thai():
    assert name_matches(G("กลุ่มทดสอบ"), "ทดสอบ")


# --------------------------------------------------------------------------- AC-G9 / AC-G10 pre-select
LIST = [G("Daily Jobs"), G("App-A Extra"), G("app  a"), G("APP-A"), G("App-A", profile="P2")]


def test_preselect_first_exact_collapse_in_file_order():
    assert preselect_index(LIST, " app-a ") == 3                     # APP-A before App-A (P2)


def test_preselect_collapse_ignores_spaces_and_case():
    assert preselect_index([G("x"), G("App  Delta")], "app delta") == 1


def test_preselect_containment_both_ways():
    groups = [G("Daily"), G("Checks for App-C team"), G("App-C")]
    assert preselect_index(groups[:2], "App-C") == 1                  # group contains application
    assert preselect_index([G("Daily"), G("CRM")], "CRM Phase 2") == 1   # application contains group
    assert preselect_index(groups, "App-C") == 2                      # exact wins over earlier containment


def test_preselect_none_without_match_or_application():
    assert preselect_index(LIST, "Zulu") is None
    assert preselect_index(LIST, "") is None
    assert preselect_index(LIST, None) is None
    assert preselect_index(LIST, "  \n ") is None
    assert preselect_index([], "App-A") is None


def test_preselect_current_mapping_wins_when_listed():
    assert preselect_index(LIST, "App-A", current=("UAT-Profile", "Daily Jobs")) == 0
    assert preselect_index(LIST, "App-A", current=("P2", "App-A")) == 4


def test_preselect_current_not_listed_falls_back_to_g9():
    assert preselect_index(LIST, "App-A", current=("Gone", "Daily Jobs")) == 3       # profile differs
    assert preselect_index(LIST, "App-A", current=("UAT-Profile", "Removed")) == 3
    assert preselect_index(LIST, "Zulu", current=("UAT-Profile", "Removed")) is None


def test_preselect_current_compared_exactly():
    assert preselect_index(LIST, "Zulu", current=("UAT-Profile", "daily jobs")) is None


# --------------------------------------------------------------------------- AC-G14 migration 005
def _sql(name: str) -> str:
    return resources.files("uat_tracker.storage").joinpath("migrations_app").joinpath(name).read_text("utf-8")


def _make_v4(path: Path) -> None:
    conn = sqlite3.connect(str(path), isolation_level=None)
    for n, f in enumerate(("001_app.sql", "002_project_delete.sql", "003_attachment_dir.sql",
                           "004_attachment_url.sql"), start=1):
        conn.executescript("BEGIN;\n" + _sql(f) + f"\nPRAGMA user_version = {n};\nCOMMIT;")
    conn.execute("INSERT INTO project (id, name, excel_path, created_at, created_by) VALUES "
                 "('p001', 'Alpha', 'C:/x/a.xlsx', '2026-11-01', 'Admin')")
    conn.execute("INSERT INTO settings (key, value) VALUES ('ui.lang', 'th')")
    conn.execute("INSERT INTO project_event (ts, project_id, editor, action, detail) "
                 "VALUES ('2026-11-01', 'p001', 'Admin', 'created', '')")
    conn.close()


def _version(db: AppDb) -> int:
    return db.conn.execute("PRAGMA user_version").fetchone()[0]


def test_migration_005_on_v4_db_keeps_data(tmp_path):
    p = tmp_path / "app.db"
    _make_v4(p)
    db = AppDb(p)
    try:
        assert _version(db) == 5
        cols = [r[1] for r in db.conn.execute("PRAGMA table_info(connector_group)")]
        assert cols == ["app_key", "profile_name", "group_name"]
        assert db.get_project("p001")["name"] == "Alpha"
        assert db.get_setting("ui.lang") == "th"
        assert db.conn.execute("SELECT COUNT(*) FROM project_event").fetchone()[0] == 1
        assert db.connector_group("app-a") is None
        db.set_connector_group("app-a", "P", "G")
    finally:
        db.close()
    db = AppDb(p)                                                   # reopen: no error, data kept
    try:
        assert _version(db) == 5 and db.connector_group("app-a") == ("P", "G")
    finally:
        db.close()


def test_migration_005_file_is_create_if_not_exists():
    sql = _sql("005_connector_group.sql")
    assert "CREATE TABLE IF NOT EXISTS connector_group" in sql
    assert "DROP" not in sql.upper() and "ALTER" not in sql.upper()


def test_migration_005_reapplied_does_not_error(tmp_path):
    p = tmp_path / "app.db"
    AppDb(p).close()
    conn = sqlite3.connect(str(p), isolation_level=None)
    conn.execute("PRAGMA user_version = 4")                          # 005 runs again over the table
    conn.close()
    db = AppDb(p)
    try:
        assert _version(db) == 5
    finally:
        db.close()


# --------------------------------------------------------------------------- AC-G15 / G16 / G17 storage
@pytest.fixture
def appdb(tmp_path):
    db = AppDb(tmp_path / "app.db")
    yield db
    db.close()


def _rows(db: AppDb) -> list[tuple]:
    return [tuple(r) for r in db.conn.execute("SELECT app_key, profile_name, group_name FROM connector_group")]


def test_upsert_one_row_per_collapsed_application(appdb):
    appdb.set_connector_group(lookup_key("App-A"), "UAT-Profile", "UAT Checks")
    appdb.set_connector_group(lookup_key(" app-a "), "Second-Profile", "Other Group")
    assert _rows(appdb) == [(lookup_key("App-A"), "Second-Profile", "Other Group")]
    assert appdb.connector_group(lookup_key("APP-A")) == ("Second-Profile", "Other Group")


def test_values_stored_exactly_not_trimmed(appdb):
    appdb.set_connector_group("app-a", " UAT-Profile ", "  Spaced  Name ")
    assert appdb.connector_group("app-a") == (" UAT-Profile ", "  Spaced  Name ")
    appdb.set_connector_group("thai", "โปรไฟล์", "กลุ่มทดสอบ")
    assert appdb.connector_group("thai") == ("โปรไฟล์", "กลุ่มทดสอบ")


def test_other_applications_untouched(appdb):
    appdb.set_connector_group("app-a", "P", "GA")
    appdb.set_connector_group("app-b", "P", "GB")
    appdb.set_connector_group("app-a", "P", "GA2")
    assert appdb.connector_group("app-b") == ("P", "GB")
    assert len(_rows(appdb)) == 2


def test_mapping_shared_by_every_project_on_this_pc(tmp_path):
    """One app.db per PC: a choice made in one project is found from another (other spacing / case)."""
    p = tmp_path / "app.db"
    a = AppDb(p)
    a.set_connector_group(lookup_key("App  Delta\nPhase 1"), "UAT-Profile", "Delta Group")
    b = AppDb(p)                                                    # another project window, same PC
    try:
        assert b.connector_group(lookup_key(" app delta phase 1 ")) == ("UAT-Profile", "Delta Group")
    finally:
        a.close()
        b.close()


def test_mapping_and_path_survive_config_change(tmp_path):
    p = tmp_path / "app.db"
    db = AppDb(p)
    db.set_connector_group(lookup_key("App-A"), "UAT-Profile", "UAT Checks")
    db.set_setting(CONNECTOR_PATH_KEY, str(tmp_path / "c" / "DatabaseConnector.exe"))
    db.close()
    db = AppDb(p)
    try:
        stored = db.connector_group(lookup_key("App-A"))
        assert stored == ("UAT-Profile", "UAT Checks")
        assert db.get_setting(CONNECTOR_PATH_KEY) == str(tmp_path / "c" / "DatabaseConnector.exe")
        for conn in (ConnectorConfig(), ConnectorConfig(mappings=(
                ConnectorMapping("App-A", "Cfg-Profile", "Cfg Group", "Cfg Script"),))):
            target, source = choose_target(stored, conn, "App-A")
            assert (target, source) == (HandoffTarget("UAT-Profile", "UAT Checks"), "app_db")
    finally:
        db.close()


def test_connector_path_key_value():
    assert CONNECTOR_PATH_KEY == "connector.path"


def test_storage_writes_only_app_db(tmp_path):
    """AC-G18 (storage part): saving mapping / path touches app.db only."""
    other = tmp_path / "proj"
    other.mkdir()
    for name in ("tracker.db", "Planning.xlsx", "config.toml"):
        (other / name).write_bytes(b"original " + name.encode())
    before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in other.iterdir()}
    db = AppDb(tmp_path / "app.db")
    db.set_connector_group("app-a", "P", "G")
    db.set_setting(CONNECTOR_PATH_KEY, "C:/x/DatabaseConnector.exe")
    db.close()
    assert {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in other.iterdir()} == before


# --------------------------------------------------------------------------- AC-G6 connector_exe_path
def test_exe_path_app_db_wins(tmp_path):
    conn = ConnectorConfig(connector_path=tmp_path / "cfg" / "DatabaseConnector.exe")
    chosen = str(tmp_path / "chosen" / "DatabaseConnector.exe")
    assert connector_exe_path(chosen, conn) == Path(chosen)


@pytest.mark.parametrize("stored", [None, "", "   "])
def test_exe_path_falls_back_to_config(tmp_path, stored):
    cfg_path = tmp_path / "cfg" / "DatabaseConnector.exe"
    assert connector_exe_path(stored, ConnectorConfig(connector_path=cfg_path)) == cfg_path
    assert connector_exe_path(stored, ConnectorConfig()) is None


def test_exe_path_same_value_reads_groups_and_launches(tmp_path):
    """The path that lists groups is the one hand_off gets: read_groups uses the folder of that exe."""
    chosen = make_exe(tmp_path / "chosen", [{"name": "Chosen Group", "profile": "P", "scripts": []}])
    cfgexe = make_exe(tmp_path / "cfg", [{"name": "Config Group", "profile": "P", "scripts": []}])
    path = connector_exe_path(str(chosen), ConnectorConfig(connector_path=cfgexe))
    assert [g.group_name for g in read_groups(path).groups] == ["Chosen Group"]
    path = connector_exe_path(None, ConnectorConfig(connector_path=cfgexe))
    assert [g.group_name for g in read_groups(path).groups] == ["Config Group"]


# --------------------------------------------------------------------------- AC-G21 / G22 choose_target + request
CFG = ConnectorConfig(mappings=(
    ConnectorMapping("App-B", " UAT-Profile", "UAT Checks", "Check App-B "),
    ConnectorMapping("App-D", "UAT-Profile", "UAT Checks", "  "),          # incomplete
))


def test_choose_target_app_db_first():
    t, s = choose_target(("P1", "G1"), CFG, "App-B")
    assert s == "app_db" and t == HandoffTarget("P1", "G1") and t.group_only and t.script_name is None


def test_choose_target_config_fallback_round22():
    t, s = choose_target(None, CFG, " app-b ")
    assert s == "config" and t == HandoffTarget(" UAT-Profile", "UAT Checks", "Check App-B ")
    assert not t.group_only


@pytest.mark.parametrize("app", ["App-D", "App-C", "", None])
def test_choose_target_none(app):
    assert choose_target(None, CFG, app) == (None, "")


def test_group_only_request_exactly_four_fields():
    data = encode_request(HandoffTarget(" UAT-Profile ", "UAT Checks"), "rid0001")
    assert data == b'{"version":1,"request_id":"rid0001","profile_name":" UAT-Profile ","group_name":"UAT Checks"}'
    msg = json.loads(data)
    assert list(msg) == ["version", "request_id", "profile_name", "group_name"] and "script_name" not in msg


def test_script_request_same_bytes_as_round22():
    data = encode_request(HandoffTarget("UAT-Profile", "UAT Checks", "Check App-A"), "rid0001")
    assert data == (b'{"version":1,"request_id":"rid0001","profile_name":"UAT-Profile",'
                    b'"group_name":"UAT Checks","script_name":"Check App-A"}')
    thai = encode_request(HandoffTarget("โปรไฟล์", "กลุ่ม", "สคริปต์"), "r")
    assert thai == json.dumps({"version": 1, "request_id": "r", "profile_name": "โปรไฟล์", "group_name": "กลุ่ม",
                               "script_name": "สคริปต์"}, ensure_ascii=True, separators=(",", ":")).encode()


def test_group_only_request_too_large_refused():
    with pytest.raises(ValueError):
        encode_request(HandoffTarget("P", "G" * (64 * 1024)), "r")


def test_handoff_target_default_is_group_only():
    assert HandoffTarget("P", "G").group_only
    assert not HandoffTarget("P", "G", "S").group_only


class _Conn:
    def __init__(self, reply):
        self.reply, self.written = reply, []

    def server_is_current_user(self):
        return True

    def allow_foreground(self):
        pass

    def write(self, data):
        self.written.append(data)

    def read(self, max_bytes, timeout_s):
        return self.reply

    def close(self):
        pass


class _Transport:
    def __init__(self, conn):
        self.conn = conn

    def connect(self, timeout_s):
        return self.conn


@pytest.mark.parametrize("status", ACK_STATUSES)
def test_hand_off_group_only_sends_four_fields_logs_one_line(status, caplog):
    caplog.set_level(logging.DEBUG, logger=ch.__name__)
    conn = _Conn(json.dumps({"request_id": "rid0001", "status": status}).encode())
    res = hand_off(HandoffTarget("UAT-Profile", "UAT Checks"), None, transport=_Transport(conn),
                   request_id_fn=lambda: "rid0001")
    assert res.outcome is Outcome(status)
    assert len(conn.written) == 1
    msg = json.loads(conn.written[0])
    assert set(msg) == {"version", "request_id", "profile_name", "group_name"}
    lower = conn.written[0].lower()
    for bad in (b"query", b"sql", b"password", b"run", b"script"):
        assert bad not in lower
    info = [r for r in caplog.records if r.levelno == logging.INFO]
    assert len(info) == 1 and "rid0001" in caplog.text and status in caplog.text
    assert "UAT-Profile" not in caplog.text and "UAT Checks" not in caplog.text


# --------------------------------------------------------------------------- AC-G23 message keys
@pytest.mark.parametrize("o", list(Outcome))
def test_message_key_group_only(o):
    if o.value in ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid"):
        assert message_key(o, True) == f"conn.group.{o.value}"
    else:
        assert message_key(o, True) == f"conn.{o.value}"
    assert message_key(o) == message_key(o, False) == f"conn.{o.value}"
    assert message_key(o, True) in i18n.TEXT


def _fields(s: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


GROUP_MSG_KEYS = [f"conn.group.{s}" for s in ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid")]
NEW_KEYS = ["tp.conn_change", "tp.conn_line_group", "tp.conn_line_config", "tp.conn_line_none",
            "tp.connector_tip_group", "conn.pick_title", "conn.pick_label", "conn.pick_secondary",
            "conn.pick_browse", "conn.pick_browse_title", "conn.pick_missing", "conn.pick_unreadable",
            "conn.pick_empty"] + GROUP_MSG_KEYS


@pytest.mark.parametrize("key", NEW_KEYS + ["tp.connector_no_map", "conn.profile_mismatch"])
def test_new_keys_both_languages(key):
    en, th = i18n.TEXT[key]
    assert en.strip() and th.strip()
    assert _fields(en) == _fields(th)
    for text in (en, th):
        assert not re.search(r"[A-Za-z]:[\\/]|\\\\|%[A-Z]+%", text)
        assert "password" not in text.lower() and "query" not in text.lower()


@pytest.mark.parametrize("key", GROUP_MSG_KEYS)
def test_group_messages_talk_about_group_and_profile_not_script(key):
    for text in i18n.TEXT[key]:
        assert _fields(text) <= {"profile", "group"}
        assert "{script}" not in text
    if key != "conn.group.invalid":
        assert {"profile", "group"} <= _fields(i18n.TEXT[key][0])


def test_group_ok_says_connect_run_group_run_script_nothing_ran():
    en, th = i18n.TEXT["conn.group.ok"]
    for text in (en, th):
        assert "Connect" in text and "Run Group" in text and "Run Script" in text
    assert "nothing has been run" in en.lower() and " ran." not in en.lower()
    assert "รันแล้ว" not in th


def test_group_not_found_points_to_change_group():
    en, th = i18n.TEXT["conn.group.not_found"]
    assert "Change group" in en
    assert i18n.TEXT["tp.conn_change"][1] in th or "Change group" in th


def test_group_profile_mismatch_says_profile_missing_in_connector():
    en, th = i18n.TEXT["conn.group.profile_mismatch"]
    assert "not in Database Connector" in en and "ไม่มี" in th


def test_group_invalid_says_maybe_older_version():
    en, th = i18n.TEXT["conn.group.invalid"]
    assert "older version" in en and "รุ่นเก่า" in th


def test_group_messages_all_distinct_and_from_round22():
    for lang in (0, 1):
        msgs = [i18n.TEXT[message_key(Outcome(s), True)][lang] for s in ACK_STATUSES]
        assert len(set(msgs)) == len(msgs)
        for s in ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid"):
            assert i18n.TEXT[f"conn.group.{s}"][lang] != i18n.TEXT[f"conn.{s}"][lang]


def test_info_line_text_exact_ac_g25():
    assert i18n.TEXT["tp.conn_line_group"] == ("{app} opens group {group} (profile {profile})",
                                               "{app} เปิด group {group} (profile {profile})")
    en, th = i18n.TEXT["tp.conn_line_config"]
    assert "config.toml" in en and "config.toml" in th and "{script}" in en


def test_secondary_text_ac_g7():
    for text in i18n.TEXT["conn.pick_secondary"]:
        assert text.format(n=3, profile="P") == "3 scripts · profile P"


def test_pick_messages_distinct():
    for lang in (0, 1):
        msgs = {i18n.TEXT[k][lang] for k in ("conn.pick_missing", "conn.pick_unreadable", "conn.pick_empty")}
        assert len(msgs) == 3
    assert "Browse" in i18n.TEXT["conn.pick_missing"][0]


def test_profile_mismatch_new_meaning_d23_6():
    en, _ = i18n.TEXT["conn.profile_mismatch"]
    assert "not in Database Connector" in en and "{profile}" in en
    assert "another profile" not in en.lower()


def test_no_map_tooltip_new_text():
    en, th = i18n.TEXT["tp.connector_no_map"]
    assert "{app}" in en and "group" in en.lower() and "config.toml" not in en


# --------------------------------------------------------------------------- AC-G31 README
def _readme_section() -> str:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    start = text.index("# Database Connector handoff")
    nxt = text.find("\n# ", start + 5)
    return text[start:nxt if nxt != -1 else None]


def test_readme_explains_group_choice():
    sec = _readme_section()
    for must in ("Browse", "DatabaseConnector.exe", "script_groups.json", "same folder as the exe", "app.db",
                 "this PC", "Change group", "[[connector.mapping]]", "Run Group", "Round 23"):
        assert must in sec, must
    assert "not shared with other PCs" in sec
    assert "app choice wins" in sec or "wins" in sec


def test_module_has_no_qt_import():
    src = Path(cg.__file__).read_text(encoding="utf-8")
    assert "PySide6" not in src and "import logging" not in src
