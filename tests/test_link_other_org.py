"""T39 / T40: SharePoint link of another organisation (cross-tenant) -> link_other_org (04-Dec-2026, AC-X1..X13).

No registry: synced_libraries is replaced in every test (fake SyncedLibrary, tmp_path as MountPoint). Dialogs and
the worker are monkeypatched; headless Qt (offscreen).
"""

from __future__ import annotations

import os
import re
import shutil
import string
from pathlib import Path

import pytest

from uat_tracker.config import Config
from uat_tracker.services import projects, sharepoint_link
from uat_tracker.services.projects import AttachmentDirError, ExcelLinkError
from uat_tracker.services.sharepoint_link import (
    SyncedLibrary, clean_link, link_tenant, resolve_file_link, resolve_link)

from conftest import WINDOW, build_workbook

XL = ("https://northwind-my.sharepoint.com/:x:/r/personal/v_northwind_com/Documents/UAT/"
      "Planning%20Progress%20Demo.xlsx?d=w1&csf=1&web=1")
FD = "https://northwind.sharepoint.com/sites/Team/Shared%20Documents/UAT"
A_URL = "https://fabrikam-my.sharepoint.com/personal/u_fabrikam_com/Documents"
B_URL = "https://contoso.sharepoint.com/sites/Proj/Shared Documents"
A2_URL = "https://fabrikam.sharepoint.com/sites/Ops/Shared Documents"
S_URL = "https://northwind.sharepoint.com/sites/Other/Shared Documents"
V_URL = "https://northwind-my.sharepoint.com/personal/v_northwind_com/Documents"
FILE_NAME = "Planning Progress Demo.xlsx"
PERSON = projects.Person("pmo@example.test", "Pim", "Pmo")
THAI = re.compile("[฀-๿]")


# ---------------------------------------------------------------- fixtures

@pytest.fixture(autouse=True)
def _no_registry(monkeypatch):
    def boom():
        raise AssertionError("registry must not be read in tests")
    monkeypatch.setattr(sharepoint_link, "synced_libraries", boom)


@pytest.fixture
def lib_a(tmp_path: Path) -> SyncedLibrary:
    m = tmp_path / "A"
    m.mkdir()
    return SyncedLibrary(A_URL, str(m))


@pytest.fixture
def lib_b(tmp_path: Path) -> SyncedLibrary:
    return SyncedLibrary(B_URL, str(tmp_path / "B"))


@pytest.fixture
def lib_a2(tmp_path: Path) -> SyncedLibrary:
    return SyncedLibrary(A2_URL, str(tmp_path / "A2"))


@pytest.fixture
def base(tmp_path) -> Config:
    root = tmp_path / "root"
    return Config(excel_path=tmp_path / "unused.xlsx", data_dir=root, window_start=WINDOW.start,
                  window_end=WINDOW.end, profile_file=root / "profile.json")


def _tree(root: Path) -> set[Path]:
    return set(root.rglob("*"))


# ---------------------------------------------------------------- AC-X1: tenant

@pytest.mark.parametrize("host", ["northwind-my.sharepoint.com", "Northwind.SharePoint.com", "northwind.sharepoint.com",
                                  "NORTHWIND-MY.SHAREPOINT.COM", "  northwind-My.sharepoint.com  "])
def test_ac_x1_tenant_northwind(host: str) -> None:
    assert link_tenant(host) == "northwind"


def test_ac_x1_tenant_fabrikam() -> None:
    assert link_tenant("fabrikam-my.sharepoint.com") == "fabrikam"
    assert link_tenant("fabrikam.sharepoint.com") == "fabrikam"


@pytest.mark.parametrize("host,want", [("", ""), ("contoso.sharepoint.us", "contoso"),
                                       ("intranet", "intranet"), ("my-team.sharepoint.com", "my-team"),
                                       ("team-my-my.sharepoint.com", "team-my")])
def test_ac_x1_tenant_other_hosts_first_label(host: str, want: str) -> None:
    """Q1: first label for any host; only one trailing '-my' is removed; '' for an empty host."""
    assert link_tenant(host) == want


# ---------------------------------------------------------------- AC-X2 / AC-X3: other organisation

def test_ac_x2_file_other_org(lib_a) -> None:
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(XL, [lib_a])
    e = ei.value
    assert e.code == "link_other_org"
    assert e.path == clean_link(XL) == XL
    assert e.org == "northwind" and e.orgs == "fabrikam"
    assert not isinstance(e, AttachmentDirError)
    assert "northwind" in str(e) and "fabrikam" in str(e) and XL in str(e)


def test_ac_x2_path_is_cleaned_pasted_link(lib_a) -> None:
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(f'  "{XL}"  ', [lib_a])
    assert ei.value.code == "link_other_org" and ei.value.path == XL


def test_ac_x3_folder_other_org(lib_a) -> None:
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link(FD, [lib_a])
    e = ei.value
    assert e.code == "link_other_org"
    assert e.path == FD
    assert e.org == "northwind" and e.orgs == "fabrikam"
    assert not isinstance(e, ExcelLinkError)
    assert "northwind" in str(e) and "fabrikam" in str(e)


def test_ac_x3_folder_other_org_with_angle_brackets(lib_a) -> None:
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link(f"<{FD}>", [lib_a])
    assert ei.value.code == "link_other_org" and ei.value.path == FD


# ---------------------------------------------------------------- AC-X4: several organisations, unique + sorted

@pytest.mark.parametrize("order", ["a-b-a2", "b-a2-a", "a2-b-a"])
@pytest.mark.parametrize("which", ["file", "folder"])
def test_ac_x4_orgs_unique_and_sorted(lib_a, lib_b, lib_a2, order, which) -> None:
    libs = {"a-b-a2": [lib_a, lib_b, lib_a2], "b-a2-a": [lib_b, lib_a2, lib_a],
            "a2-b-a": [lib_a2, lib_b, lib_a]}[order]
    if which == "file":
        with pytest.raises(ExcelLinkError) as ei:
            resolve_file_link(XL, libs)
    else:
        with pytest.raises(AttachmentDirError) as ei:
            resolve_link(FD, libs)
    assert ei.value.code == "link_other_org"
    assert ei.value.org == "northwind"
    assert ei.value.orgs == "contoso, fabrikam"


def test_ac_x4_orgs_case_folded(tmp_path, lib_b) -> None:
    upper = SyncedLibrary("https://Fabrikam-MY.SharePoint.com/personal/u/Documents", str(tmp_path / "U"))
    lower = SyncedLibrary(A2_URL, str(tmp_path / "L"))
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link(FD, [upper, lib_b, lower])
    assert ei.value.orgs == "contoso, fabrikam"


# ---------------------------------------------------------------- AC-X5 / AC-X6: unchanged link_not_synced

@pytest.mark.parametrize("libs_kind", ["same-tenant-site", "same-tenant-other-host", "same-tenant-plus-other",
                                       "empty"])
def test_ac_x5_x6_not_synced(tmp_path, lib_a, libs_kind) -> None:
    s = SyncedLibrary(S_URL, str(tmp_path / "S"))
    s_my = SyncedLibrary("https://northwind-my.sharepoint.com/personal/someone_else/Documents", str(tmp_path / "M"))
    libs = {"same-tenant-site": [s], "same-tenant-other-host": [s_my], "same-tenant-plus-other": [lib_a, s],
            "empty": []}[libs_kind]
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(XL, libs)
    assert ei.value.code == "link_not_synced"
    assert ei.value.org == "" and ei.value.orgs == ""
    with pytest.raises(AttachmentDirError) as ei2:
        resolve_link(FD, libs)
    assert ei2.value.code == "link_not_synced"
    assert ei2.value.org == "" and ei2.value.orgs == ""


def test_ac_x5_own_onedrive_only_link_to_own_site_is_not_synced(lib_a) -> None:
    """Design risk note: -my personal library + link to own tenant's site -> same tenant -> link_not_synced."""
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link("https://fabrikam.sharepoint.com/sites/Team/Shared%20Documents/UAT", [lib_a])
    assert ei.value.code == "link_not_synced"


@pytest.mark.parametrize("ns", ["", "not a url", "/sites/Team/Shared Documents", "file:///C:/x"])
def test_library_without_host_is_ignored(tmp_path, lib_a, ns) -> None:
    """A library with no host in UrlNamespace is not an organisation: alone -> link_not_synced."""
    broken = SyncedLibrary(ns, str(tmp_path / "X"))
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link(FD, [broken])
    assert ei.value.code == "link_not_synced"
    with pytest.raises(ExcelLinkError) as ei2:
        resolve_file_link(XL, [broken])
    assert ei2.value.code == "link_not_synced"
    with pytest.raises(AttachmentDirError) as ei3:     # together with A: orgs lists only fabrikam
        resolve_link(FD, [broken, lib_a])
    assert ei3.value.code == "link_other_org" and ei3.value.orgs == "fabrikam"


# ---------------------------------------------------------------- AC-X7: a match still resolves

def test_ac_x7_match_returns_local_path(tmp_path, lib_a) -> None:
    v = tmp_path / "V"
    (v / "UAT").mkdir(parents=True)
    (v / "UAT" / FILE_NAME).write_bytes(b"x")
    lib_v = SyncedLibrary(V_URL, str(v))
    for libs in ([lib_a, lib_v], [lib_v, lib_a]):
        assert resolve_file_link(XL, libs) == v / "UAT" / FILE_NAME
        folder = "https://northwind-my.sharepoint.com/personal/v_northwind_com/Documents/UAT"
        assert resolve_link(folder, libs) == v / "UAT"
        assert resolve_link(f"https://northwind-my.sharepoint.com/:f:/r/personal/v_northwind_com/Documents/UAT?e=1",
                            libs) == v / "UAT"


def test_ac_x7_resolve_excel_link_and_attachment_link(tmp_path, base, lib_a, monkeypatch) -> None:
    v = tmp_path / "V"
    (v / "UAT").mkdir(parents=True)
    target = build_workbook(v / "UAT" / FILE_NAME)
    libs = [lib_a, SyncedLibrary(V_URL, str(v))]
    url, path = projects.resolve_excel_link(XL, libs)
    assert path == target and "?" not in url
    monkeypatch.setattr(sharepoint_link, "synced_libraries", lambda: list(libs))
    folder = "https://northwind-my.sharepoint.com/personal/v_northwind_com/Documents/UAT"
    assert projects.resolve_attachment_link(base, folder) == v / "UAT"


# ---------------------------------------------------------------- AC-X8: earlier checks win

@pytest.mark.parametrize("link,code", [
    ("https://northwind-my.sharepoint.com/:x:/r/personal/v_northwind_com/Documents/UAT/Report.csv", "link_not_xlsx"),
    ("https://northwind.sharepoint.com/sites/Team/Shared%20Documents/UAT/Report.csv?web=1", "link_not_xlsx"),
    ("https://northwind.sharepoint.com/sites/Team/Shared%20Documents/UAT", "link_not_xlsx"),
    ("https://northwind-my.sharepoint.com/:x:/s/Team/EaBcDeF123", "link_sharing"),
    ("https://northwind-my.sharepoint.com/:x:/g/personal/v_northwind_com/EaBc?e=1", "link_sharing"),
    ("https://northwind.sharepoint.com/sites/Team/_layouts/15/Doc.aspx?sourcedoc=%7Bg%7D&file=a.xlsx", "link_sharing"),
    ("https://northwind.sharepoint.com/sites/Team/Shared%20Documents/../x.xlsx", "link_invalid"),
    ("northwind.sharepoint.com/sites/Team/x.xlsx", "link_invalid"),
    ("", "link_invalid"),
])
def test_ac_x8_order_unchanged_file(lib_a, link, code) -> None:
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(link, [lib_a])
    assert ei.value.code == code
    assert ei.value.org == "" and ei.value.orgs == ""


@pytest.mark.parametrize("link,code", [
    ("https://northwind.sharepoint.com/:f:/s/Team/EaBcDeF123", "link_sharing"),
    ("https://northwind.sharepoint.com/sites/Team/Shared%20Documents/../UAT", "link_invalid"),
    ("not a link", "link_invalid"),
])
def test_ac_x8_order_unchanged_folder(lib_a, link, code) -> None:
    with pytest.raises(AttachmentDirError) as ei:
        resolve_link(link, [lib_a])
    assert ei.value.code == code


# ---------------------------------------------------------------- registry read once

@pytest.mark.parametrize("which", ["file", "folder"])
def test_synced_libraries_called_once(monkeypatch, lib_a, which) -> None:
    calls: list[int] = []

    def fake():
        calls.append(1)
        return [lib_a]
    monkeypatch.setattr(sharepoint_link, "synced_libraries", fake)
    if which == "file":
        with pytest.raises(ExcelLinkError) as ei:
            resolve_file_link(XL)
    else:
        with pytest.raises(AttachmentDirError) as ei:
            resolve_link(FD)
    assert ei.value.code == "link_other_org" and ei.value.orgs == "fabrikam"
    assert calls == [1]


def test_explicit_empty_list_does_not_read_registry() -> None:
    with pytest.raises(AttachmentDirError) as ei:      # autouse boom would fail if the registry were read
        resolve_link(FD, [])
    assert ei.value.code == "link_not_synced"


# ---------------------------------------------------------------- exception shape (defaults)

def test_exceptions_default_org_empty() -> None:
    for cls in (AttachmentDirError, ExcelLinkError):
        e = cls("link_not_synced", Path("x"), "msg")
        assert e.org == "" and e.orgs == "" and e.path == "x" and e.code == "link_not_synced"
        e2 = cls("link_other_org", "u", "m", org="o", orgs="a, b")
        assert (e2.org, e2.orgs) == ("o", "a, b")
        with pytest.raises(TypeError):
            cls("c", "p", "m", "o")                      # org / orgs are keyword-only


def test_no_literal_other_org_in_file_error_calls() -> None:
    """Design: link_other_org flows through exc.code only (keeps the T35 regex test meaningful)."""
    src = Path(sharepoint_link.__file__).read_text(encoding="utf-8")
    assert not re.search(r'(ExcelLinkError|_file_error)\(\s*"link_other_org"', src)


# ---------------------------------------------------------------- T41 / X-6: personal OneDrive is not a tenant

P_URL = "https://d.docs.live.net/abc123"
PXL = "https://d.docs.live.net/abc123/UAT/Planning%20Progress%20Demo.xlsx"
PFD = "https://d.docs.live.net/abc123/UAT"


@pytest.fixture
def lib_p(tmp_path: Path) -> SyncedLibrary:
    return SyncedLibrary(P_URL, str(tmp_path / "P"))


def _both(file_link: str, folder_link: str, libs: list[SyncedLibrary]):
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(file_link, libs)
    with pytest.raises(AttachmentDirError) as ei2:
        resolve_link(folder_link, libs)
    return ei.value, ei2.value


@pytest.mark.parametrize("host,want", [
    ("d.docs.live.net", True), ("D.Docs.Live.Net", True), ("  docs.live.net  ", True), ("DOCS.LIVE.NET", True),
    ("northwind.sharepoint.com", False), ("fabrikam-my.sharepoint.com", False), ("", False),
    ("docs.live.net.contoso.com", False)])
def test_t41_is_personal_host(host: str, want: bool) -> None:
    assert sharepoint_link.is_personal_host(host) is want


def test_ac_x14_only_personal_library_is_not_synced(lib_p) -> None:
    for e in _both(XL, FD, [lib_p]):
        assert e.code == "link_not_synced"
        assert e.org == "" and e.orgs == ""
    e_file, e_dir = _both(XL, FD, [lib_p])
    assert e_file.path == XL and e_dir.path == FD


def test_ac_x14_several_personal_libraries_upper_case(tmp_path, lib_p) -> None:
    p2 = SyncedLibrary("https://D.DOCS.LIVE.NET/XYZ999", str(tmp_path / "P2"))
    for e in _both(XL, FD, [lib_p, p2]):
        assert e.code == "link_not_synced"


def test_ac_x14_personal_plus_library_without_host_is_not_synced(tmp_path, lib_p) -> None:
    broken = SyncedLibrary("", str(tmp_path / "X"))
    for libs in ([lib_p, broken], [broken, lib_p]):
        for e in _both(XL, FD, libs):
            assert e.code == "link_not_synced" and e.orgs == ""


@pytest.mark.parametrize("order", ["a-p", "p-a"])
def test_ac_x15_personal_not_in_orgs(lib_a, lib_p, order) -> None:
    libs = [lib_a, lib_p] if order == "a-p" else [lib_p, lib_a]
    for e in _both(XL, FD, libs):
        assert e.code == "link_other_org"
        assert e.org == "northwind"
        assert e.orgs == "fabrikam"
        assert "d" not in e.orgs.split(", ") and "docs.live.net" not in e.orgs
        assert "docs.live.net" not in str(e).replace(e.path, "")


def test_ac_x15_personal_with_two_orgs(lib_a, lib_b, lib_p) -> None:
    for e in _both(XL, FD, [lib_p, lib_b, lib_a]):
        assert e.code == "link_other_org" and e.orgs == "contoso, fabrikam"


@pytest.mark.parametrize("prefix", ["https://d.docs.live.net", "https://D.Docs.Live.Net", "HTTPS://D.DOCS.LIVE.NET"])
def test_ac_x16_personal_link_not_synced(lib_a, prefix) -> None:
    pxl = PXL.replace("https://d.docs.live.net", prefix)
    pfd = PFD.replace("https://d.docs.live.net", prefix)
    e_file, e_dir = _both(pxl, pfd, [lib_a])
    for e in (e_file, e_dir):
        assert e.code == "link_not_synced"
        assert e.org == "" and e.orgs == ""
    assert e_file.path == pxl and e_dir.path == pfd


def test_ac_x16_personal_link_with_other_personal_and_org(tmp_path, lib_a, lib_b) -> None:
    """Another personal OneDrive + two organisations synced: a personal link that does not match stays not_synced."""
    other = SyncedLibrary("https://d.docs.live.net/zzz", str(tmp_path / "Z"))
    for e in _both(PXL, PFD, [lib_a, other, lib_b]):
        assert e.code == "link_not_synced" and e.orgs == ""


def test_ac_x16_personal_link_no_libraries() -> None:
    for e in _both(PXL, PFD, []):
        assert e.code == "link_not_synced"


def test_ac_x16_personal_link_sharing_and_xlsx_checks_still_first(lib_a) -> None:
    with pytest.raises(ExcelLinkError) as ei:
        resolve_file_link(PFD, [lib_a])
    assert ei.value.code == "link_not_xlsx"
    with pytest.raises(AttachmentDirError) as ei2:
        resolve_link("https://d.docs.live.net/abc123/../UAT", [lib_a])
    assert ei2.value.code == "link_invalid"


@pytest.mark.parametrize("order", ["a-p", "p-a"])
def test_ac_x17_personal_match_unchanged(tmp_path, lib_a, lib_p, order) -> None:
    folder = tmp_path / "P" / "UAT"
    folder.mkdir(parents=True)
    (folder / FILE_NAME).write_bytes(b"x")
    libs = [lib_a, lib_p] if order == "a-p" else [lib_p, lib_a]
    assert resolve_file_link(PXL, libs) == folder / FILE_NAME
    assert resolve_link(PFD, libs) == folder
    assert resolve_link(PFD.replace("d.docs.live.net", "D.Docs.Live.Net"), libs) == folder
    assert resolve_file_link(f'  "{PXL}"  ', libs) == folder / FILE_NAME


def test_ac_x17_personal_match_only_personal(tmp_path, lib_p) -> None:
    folder = tmp_path / "P" / "UAT"
    folder.mkdir(parents=True)
    (folder / FILE_NAME).write_bytes(b"x")
    assert resolve_file_link(PXL, [lib_p]) == folder / FILE_NAME
    assert resolve_link(PFD, [lib_p]) == folder


@pytest.mark.parametrize("which", ["file", "folder"])
def test_t41_synced_libraries_called_once(monkeypatch, lib_a, lib_p, which) -> None:
    calls: list[int] = []

    def fake():
        calls.append(1)
        return [lib_p, lib_a]
    monkeypatch.setattr(sharepoint_link, "synced_libraries", fake)
    if which == "file":
        with pytest.raises(ExcelLinkError) as ei:
            resolve_file_link(XL)
    else:
        with pytest.raises(AttachmentDirError) as ei:
            resolve_link(FD)
    assert ei.value.code == "link_other_org" and ei.value.orgs == "fabrikam"
    assert calls == [1]


# ---------------------------------------------------------------- AC-X9: services save nothing

@pytest.fixture
def appdb(base):
    db = projects.open_app_db(base)
    yield db
    db.close()


@pytest.fixture
def synced_a(monkeypatch, lib_a):
    monkeypatch.setattr(sharepoint_link, "synced_libraries", lambda: [lib_a])
    return lib_a


@pytest.fixture
def alpha(base, appdb, tmp_path) -> dict:
    path = tmp_path / "alpha_src" / "Planning Progress Alpha.xlsx"
    path.parent.mkdir(parents=True)
    p = projects.import_project(base, appdb, PERSON, path=build_workbook(path))
    return appdb.get_project(p["id"])


def _state(appdb) -> tuple[int, int]:
    return len(appdb.projects(include_archived=True)), len(appdb.events(limit=10_000))


def _fields(appdb, pid: str) -> tuple:
    p = appdb.get_project(pid)
    return p["excel_path"], p.get("attachment_dir"), p.get("attachment_url")


def test_ac_x9_import_project_link_saves_nothing(base, appdb, synced_a, tmp_path) -> None:
    before = _tree(tmp_path / "A")
    with pytest.raises(ExcelLinkError) as ei:
        projects.import_project_link(base, appdb, PERSON, link=XL)
    assert ei.value.code == "link_other_org"
    assert (ei.value.org, ei.value.orgs) == ("northwind", "fabrikam")
    assert ei.value.path == XL
    assert _state(appdb) == (0, 0)
    assert _tree(tmp_path / "A") == before                # nothing created in the synced folder


def test_ac_x9_import_with_existing_project_saves_nothing(base, appdb, alpha, synced_a) -> None:
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    with pytest.raises(ExcelLinkError) as ei:
        projects.import_project_link(base, appdb, PERSON, link=XL)
    assert ei.value.code == "link_other_org"
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x9_relink_link_changes_nothing(base, appdb, alpha, synced_a) -> None:
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    with pytest.raises(ExcelLinkError) as ei:
        projects.relink_link(base, appdb, PERSON, alpha["id"], XL)
    assert ei.value.code == "link_other_org"
    assert (ei.value.org, ei.value.orgs) == ("northwind", "fabrikam")
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x9_set_attachment_link_changes_nothing(base, appdb, alpha, synced_a) -> None:
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    with pytest.raises(AttachmentDirError) as ei:
        projects.set_attachment_link(base, appdb, PERSON, alpha["id"], FD)
    assert ei.value.code == "link_other_org"
    assert (ei.value.org, ei.value.orgs) == ("northwind", "fabrikam")
    assert ei.value.path == FD
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x9_set_attachment_link_keeps_previous_link(base, appdb, alpha, tmp_path, monkeypatch) -> None:
    """A project that already has a SharePoint folder keeps it when the new link is another org's."""
    mount = tmp_path / "A"
    (mount / "UAT").mkdir(parents=True)
    lib = SyncedLibrary(A_URL, str(mount))
    monkeypatch.setattr(sharepoint_link, "synced_libraries", lambda: [lib])
    own = f"{A_URL.replace(' ', '%20')}/UAT"
    assert projects.set_attachment_link(base, appdb, PERSON, alpha["id"], own)
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    assert before[1][1] == str(mount / "UAT") and before[1][2] == own
    with pytest.raises(AttachmentDirError) as ei:
        projects.set_attachment_link(base, appdb, PERSON, alpha["id"], FD)
    assert ei.value.code == "link_other_org"
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x9_resolve_attachment_link(base, synced_a) -> None:
    with pytest.raises(AttachmentDirError) as ei:
        projects.resolve_attachment_link(base, FD)
    assert ei.value.code == "link_other_org" and ei.value.orgs == "fabrikam"


def test_ac_x9_resolve_excel_link(synced_a) -> None:
    with pytest.raises(ExcelLinkError) as ei:
        projects.resolve_excel_link(XL)
    assert ei.value.code == "link_other_org" and ei.value.path == XL


# ---------------------------------------------------------------- AC-X11 / AC-X12 / AC-X13: i18n

from uat_tracker.ui import i18n  # noqa: E402
from uat_tracker.ui.i18n import TEXT, t  # noqa: E402

NEW = ["proj.xl_link_other_org", "proj.att_link_other_org"]

# Values before 04-Dec-2026 (HEAD) - AC-X13
XL_NOT_SYNCED_BEFORE = (
    "OneDrive on this PC does not sync the library of this link:\n{p}\n\nTo fix: "
    "open the SharePoint library in the browser, click Sync or \"Add shortcut to My "
    "files\", wait until OneDrive has finished, then try again. With a shortcut, use "
    "\"Import Excel\" / \"Relink file…\" and pick the file inside your OneDrive.",
    "OneDrive บนเครื่องนี้ยังไม่ได้ sync library ของลิงก์นี้:\n{p}\n\nวิธีแก้: "
    "เปิด library ใน SharePoint ด้วยเบราว์เซอร์ กด Sync หรือ \"Add shortcut to My "
    "files\" รอ OneDrive sync เสร็จ แล้วลองใหม่ ถ้าใช้ shortcut ให้กด "
    "\"นำเข้าไฟล์ Excel\" / \"เลือกไฟล์ใหม่ (Relink)…\" แล้วเลือกไฟล์ใน OneDrive ของคุณ")
ATT_NOT_SYNCED_BEFORE = (
    'OneDrive on this PC does not sync the library of this link:\n{p}\n\nTo fix: open the SharePoint library in '
    'the browser, click Sync or "Add shortcut to My files", wait until OneDrive has finished, then try again. '
    'With a shortcut, use "Choose folder…" and pick the folder inside your OneDrive.',
    'OneDrive บนเครื่องนี้ยังไม่ได้ sync library ของลิงก์นี้:\n{p}\n\nวิธีแก้: เปิด library ใน SharePoint ด้วยเบราว์เซอร์ '
    'กด Sync หรือ "Add shortcut to My files" รอ OneDrive sync เสร็จ แล้วลองใหม่ ถ้าใช้ shortcut ให้กด "เลือกโฟลเดอร์…" '
    'แล้วเลือกโฟลเดอร์นั้นใน OneDrive ของคุณ')


@pytest.fixture
def lang():
    old = i18n.get_lang()
    yield i18n.set_lang
    i18n.set_lang(old)


def _placeholders(s: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


@pytest.mark.parametrize("key", NEW)
def test_ac_x11_keys_en_th_placeholders(key: str) -> None:
    assert key in TEXT
    en, th = TEXT[key]
    assert en.strip() and th.strip()
    assert _placeholders(en) == _placeholders(th) == {"p", "org", "orgs"}
    assert THAI.search(th) and not THAI.search(en)


@pytest.mark.parametrize("code", ["en", "th"])
@pytest.mark.parametrize("key", NEW)
def test_ac_x11_render(lang, key: str, code: str) -> None:
    lang(code)
    s = t(key, p="LINK-X", org="ORG-X", orgs="ORGS-A, ORGS-B")
    assert "LINK-X" in s and "ORG-X" in s and "ORGS-A, ORGS-B" in s
    assert "{" not in s and "}" not in s
    assert bool(THAI.search(s)) == (code == "th")


@pytest.mark.parametrize("key", NEW)
def test_ac_x12_add_an_account_both_languages(key: str) -> None:
    for s in TEXT[key]:
        assert "Add an account" in s


def test_ac_x12_xl_names_import_and_relink_buttons() -> None:
    en, th = TEXT["proj.xl_link_other_org"]
    assert TEXT["proj.import"][0] in en and TEXT["proj.relink"][0] in en
    assert TEXT["proj.import"][1] in th and TEXT["proj.relink"][1] in th
    assert "นำเข้าไฟล์ Excel" in th and "Relink" in th and "Relink" in en


def test_ac_x12_att_names_choose_folder_button() -> None:
    en, th = TEXT["proj.att_link_other_org"]
    assert TEXT["proj.att_choose"][0] in en
    assert TEXT["proj.att_choose"][1] in th and "เลือกโฟลเดอร์…" in th


@pytest.mark.parametrize("key", NEW)
def test_x5_text_says_cross_org_sync_impossible(key: str) -> None:
    en, th = TEXT[key]
    assert "another organisation" in en and "across organisations" in en
    assert "อีกองค์กร" in th and "ข้ามองค์กร" in th
    for s in (en, th):
        assert "Add shortcut" in s and "Sync" in s


def test_ac_x13_old_not_synced_texts_unchanged() -> None:
    assert TEXT["proj.xl_link_not_synced"] == XL_NOT_SYNCED_BEFORE
    assert TEXT["proj.att_link_not_synced"] == ATT_NOT_SYNCED_BEFORE


@pytest.mark.parametrize("key", ["proj.xl_link_not_synced", "proj.att_link_not_synced", "proj.xl_link_invalid",
                                 "proj.att_link_not_found"])
def test_ac_x13_extra_kwargs_do_not_change_old_texts(key: str) -> None:
    assert t(key, p="P", org="O", orgs="S") == t(key, p="P")


# ---------------------------------------------------------------- AC-X10: UI

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from uat_tracker.ui import projects as ui_projects  # noqa: E402
from uat_tracker.ui import worker as worker_mod  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    from uat_tracker.ui.widgets import QSS
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    return app


class Calls:
    def __init__(self, link: str) -> None:
        self.link = (link, True)
        self.get_text: list[tuple] = []
        self.confirm: list[str] = []
        self.info: list[str] = []
        self.error: list[str] = []
        self.opened: list[str] = []


def _run_now(parent, text, fn, on_done=None, on_error=None, *, name="job"):
    try:
        res = fn()
    except Exception as exc:                          # noqa: BLE001 - mirrors the worker
        if on_error is None:
            raise
        on_error(exc)
        return None
    if on_done:
        on_done(res)
    return None


def _patch_dialogs(monkeypatch, c: Calls, *modules) -> None:
    def get_text(parent, title, prompt, *a, **k):
        c.get_text.append((title, prompt))
        return c.link

    def confirm(parent, text):
        c.confirm.append(text)
        return True
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(get_text))
    for mod in modules:
        monkeypatch.setattr(mod, "confirm", confirm)
        monkeypatch.setattr(mod, "info", lambda parent, text: c.info.append(text))
        monkeypatch.setattr(mod, "error", lambda parent, text: c.error.append(text))
    monkeypatch.setattr(worker_mod, "run_in_worker", _run_now)


def _assert_other_org_text(text: str, key: str, link: str) -> None:
    assert text == t(key, p=link, org="northwind", orgs="fabrikam")
    assert link in text and "northwind" in text and "fabrikam" in text


@pytest.mark.parametrize("code", ["en", "th"])
def test_ac_x10_import_link_flow(qapp, lang, base, appdb, synced_a, monkeypatch, code) -> None:
    lang(code)
    c = Calls(f'  "{XL}"  ')
    _patch_dialogs(monkeypatch, c, ui_projects)
    done: list = []
    assert ui_projects.import_link_flow(None, base, appdb, PERSON, on_done=done.append) is None
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.xl_link_other_org", XL)
    assert bool(THAI.search(c.error[0])) == (code == "th")
    assert c.confirm == [] and c.info == [] and done == []
    assert _state(appdb) == (0, 0)


def test_ac_x10_import_link_error_after_confirm(qapp, lang, base, appdb, monkeypatch, tmp_path) -> None:
    """Service raising link_other_org after the confirm (e.g. libraries changed) still shows the new text."""
    lang("en")
    (tmp_path / "x").mkdir()
    target = build_workbook(tmp_path / "x" / FILE_NAME)
    monkeypatch.setattr(projects, "resolve_excel_link", lambda link, libraries=None: (XL.split("?")[0], target))

    def other(*_a, **_k):
        raise ExcelLinkError("link_other_org", XL, "m", org="northwind", orgs="fabrikam")
    monkeypatch.setattr(projects, "import_project_link", other)
    c = Calls(XL)
    _patch_dialogs(monkeypatch, c, ui_projects)
    assert ui_projects.import_link_flow(None, base, appdb, PERSON) is None
    assert len(c.confirm) == 1 and c.info == []
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.xl_link_other_org", XL)


def test_ac_x10_link_error_text(lang) -> None:
    lang("en")
    exc = ExcelLinkError("link_other_org", XL, "m", org="northwind", orgs="contoso, fabrikam")
    s = ui_projects.link_error_text(exc)
    assert s == t("proj.xl_link_other_org", p=XL, org="northwind", orgs="contoso, fabrikam")
    assert "contoso, fabrikam" in s
    old = ExcelLinkError("link_not_synced", XL, "m")
    assert ui_projects.link_error_text(old) == t("proj.xl_link_not_synced", p=XL)


@pytest.fixture
def screen(qapp, base, appdb, alpha, monkeypatch):
    """Settings screen of Alpha opened by its Admin (PERSON)."""
    from uat_tracker.services.profile import write_profile
    from uat_tracker.ui import app as app_mod
    write_profile(base.profile_path, PERSON.email, first_name="Pim", last_name="Pmo", last_project=alpha["id"])
    ctl = app_mod.AppController(base, appdb, Path("config.toml"), start_sync=False)
    assert ctl.start()
    w = ctl.win
    w.navigate("settings")
    scr = w.screens["settings"]
    opened: list[str] = []
    monkeypatch.setattr(ctl, "open_project", lambda pid: opened.append(pid))
    scr._opened = opened
    yield scr
    w.on_closed = None
    ctl._close_current()


@pytest.mark.parametrize("code", ["en", "th"])
def test_ac_x10_relink_link_from_settings(screen, lang, appdb, alpha, synced_a, monkeypatch, code) -> None:
    lang(code)
    screen.refresh()
    c = Calls(XL)
    _patch_dialogs(monkeypatch, c, ui_projects)
    service: list = []
    real = projects.relink_link
    monkeypatch.setattr(projects, "relink_link", lambda *a, **k: service.append(a) or real(*a, **k))
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    screen.relink_link_btn.click()
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.xl_link_other_org", XL)
    assert bool(THAI.search(c.error[0])) == (code == "th")
    assert c.confirm == [] and c.info == [] and service == [] and screen._opened == []
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x10_relink_worker_failure_shows_other_org(screen, lang, appdb, alpha, monkeypatch, tmp_path) -> None:
    lang("en")
    target = tmp_path / "copy" / FILE_NAME
    target.parent.mkdir()
    shutil.copy2(alpha["excel_path"], target)
    monkeypatch.setattr(projects, "resolve_excel_link", lambda link, libraries=None: (XL.split("?")[0], target))

    def other(*_a, **_k):
        raise ExcelLinkError("link_other_org", XL, "m", org="northwind", orgs="fabrikam")
    monkeypatch.setattr(projects, "relink_link", other)
    c = Calls(XL)
    _patch_dialogs(monkeypatch, c, ui_projects)
    screen.relink_link_btn.click()
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.xl_link_other_org", XL)
    assert c.info == [] and screen._opened == []


def _paste_button(screen):
    btns = [b for b in screen.findChildren(QtWidgets.QPushButton) if b.text() == t("proj.att_link")]
    assert len(btns) == 1
    return btns[0]


@pytest.mark.parametrize("code", ["en", "th"])
def test_ac_x10_paste_folder_link_in_settings(screen, lang, appdb, alpha, synced_a, monkeypatch, code) -> None:
    from uat_tracker.ui.screens import settings as settings_mod
    lang(code)
    screen.refresh()
    c = Calls(f"  {FD}  ")
    _patch_dialogs(monkeypatch, c, settings_mod)
    before = (_state(appdb), _fields(appdb, alpha["id"]))
    _paste_button(screen).click()
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.att_link_other_org", FD)
    assert bool(THAI.search(c.error[0])) == (code == "th")
    assert c.confirm == [] and c.info == []
    assert (_state(appdb), _fields(appdb, alpha["id"])) == before


def test_ac_x10_save_attachment_error_path_passes_org(screen, lang, appdb, alpha, monkeypatch) -> None:
    """Settings :287 (_save_attachment_dir) shows the new text too if the service raises link_other_org."""
    from uat_tracker.ui.screens import settings as settings_mod
    lang("en")
    c = Calls(FD)
    _patch_dialogs(monkeypatch, c, settings_mod)

    def other(*_a, **_k):
        raise AttachmentDirError("link_other_org", FD, "m", org="northwind", orgs="fabrikam")
    monkeypatch.setattr(projects, "set_attachment_link", other)
    screen._save_attachment_dir(None, link=FD)
    assert len(c.error) == 1
    _assert_other_org_text(c.error[0], "proj.att_link_other_org", FD)
    assert c.info == []
