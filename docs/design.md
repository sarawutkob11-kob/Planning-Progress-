# Design — uat_tracker

> รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม
> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/design.md` (คงไว้เฉพาะ section "Live contract — Database Connector handoff" ท้ายไฟล์)
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026) — Weekly Report mail, blank form, cross-tenant link, optional excel_path, short config, Status dropdown, date window: `git show 15a97aa:docs/design.md`
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026, รอบ 2) — ลบโปรเจกต์, นำเข้า Excel จาก SharePoint: `git show 977840f:docs/design.md`

---

# Live contract — Database Connector handoff (Round 22, เสร็จ 798bdcb; เหลือ E2E T85)

รายละเอียดเต็ม (discovery, design, i18n, test) ดูย้อนหลัง: `git show 798bdcb:docs/design.md`

- **Modules:** `services/connector_handoff.py` (pure: mapping, request, ACK, `hand_off()` inject transport/launcher/clock), `services/connector_pipe_win.py` (ctypes WinAPI ผ่าน object `api`), UI ใน `ui/screens/test_progress.py`, ข้อความ `tp.connector*` / `conn.<outcome>` ใน `ui/i18n.py`
- **config.toml (ไม่บังคับ):** `[connector] connector_path = "<...>.exe"` (ขยาย `%VAR%`/`~`, resolve ก่อนใช้) + `[[connector.mapping]]` มี `application`, `profile_name`, `group_name`, `script_name`; key = `collapse(application)` (ไม่สนช่องว่าง/ตัวพิมพ์), ค่า 3 ชื่อส่งแบบ exact ไม่ trim; mapping ชุดเดียวใช้ร่วมทุกโปรเจกต์; key อื่น (เช่น `password`) เพิกเฉย; `application` ซ้ำ/โครงสร้างผิด = `ValueError`; ชื่อขาด/ว่าง = ไม่มี mapping. ตัวอย่างอยู่ใน README เท่านั้น
- **ปุ่ม:** "Open in Database Connector" / "เปิดใน Database Connector" หลังดาวน์โหลดฟอร์มเปล่า ก่อนอัปโหลด; ทุก role; enable เมื่อมีแถวที่เลือกจริงในตาราง + mapping ครบ (ไม่งั้น disabled + tooltip); รันใน `run_in_worker` กดซ้ำไม่ได้ระหว่างรอ; ไม่แตะ repo / Excel / `refresh_all`; ไม่มี audit (app log 1 บรรทัด: request_id + outcome)
- **Pipe:** `\\.\pipe\OFSAA_DatabaseConnector_Handoff_v1_<user SID>_<session id>` (message mode); `CreateFileW` + SQOS identification; ตรวจ owner SID ของ server = user ปัจจุบัน (fail closed) ก่อนส่ง → `UNTRUSTED`; `AllowSetForegroundWindow(server pid)` best effort
- **Request (1 message, ≤ 64 KiB):** `{"version":1,"request_id":<uuid4 hex>,"profile_name","group_name","script_name"}` — 5 field เท่านั้น ส่งครั้งเดียว ไม่ retry อัตโนมัติ
- **ACK:** `{"request_id","status"}` status ∈ `ok`/`not_found`/`ambiguous`/`profile_mismatch`/`invalid`/`busy`; `request_id: null` + `invalid` → `INVALID`; id ไม่ตรง/parse ไม่ได้/เกิน 4096 bytes/ไม่มี ACK แล้ว pipe ปิด → `BAD_REPLY`; ไม่มีผล execution กลับมา
- **Timeouts:** connect 2 s, startup deadline 10 s (retry ทุก 0.5 s), ACK ฝั่ง client 5 s (ไม่มี ACK = `ACK_TIMEOUT` ผลไม่ทราบ ไม่ถือว่าสำเร็จ); Connector ตอบภายใน ≤ 3.5 s
- **Connect / launch:** `ERROR_PIPE_BUSY` (231) → `WaitNamedPipeW` + retry ภายใน timeout; busy แล้วหาย (231 → 2) = `CONNECT_FAILED` ไม่ launch; **เฉพาะ `ERROR_FILE_NOT_FOUND` (2) ครั้งแรก** → ตรวจ path (`None` = `NO_PATH`, ไม่มีไฟล์/ไม่ใช่ `.exe` = `PATH_NOT_FOUND`) → `Popen([exe], shell=False)` detached ครั้งเดียว ไม่มี argument → retry ถึง deadline (`START_TIMEOUT`); launcher error = `LAUNCH_FAILED`

---

# 2026-12-11 — Round 23: Database Connector — จับคู่ application กับ Group

> Spec: `docs/spec.md` section เดียวกัน (อนุมัติ 2026-12-11, AC-G1..AC-G32, D23-1..6). ต่อยอด "Live contract" ข้างบน: pipe, owner check, timeouts, launch rules, ACK **ไม่เปลี่ยน** เปลี่ยนเฉพาะที่เขียนไว้ที่นี่

## ภาพรวมแนวทาง
- **Planning Progress (A):** เพิ่ม mapping `collapse(application) -> (profile_name, group_name)` ใน `app.db` (migration 005) + path ของ exe ในตาราง `settings` เดิม (key `connector.path`, ไม่ต้องมี migration) ตัวอ่าน `script_groups.json` แบบ read-only เป็น service pure (ไม่มี Qt) แยกไฟล์; dialog เลือก group เป็นไฟล์ UI ใหม่; `connector_handoff.py` ขยาย `HandoffTarget.script_name` เป็น optional (None = group-only) โดย request แบบมี script ยัง encode เหมือนเดิมทุก byte; หน้า Test Progress เปลี่ยน logic ปุ่ม + เพิ่มบรรทัดข้อมูลและปุ่ม "Change group"
- **Database Connector (C):** `handoff_protocol.py` ทำให้ `script_name` optional และแทน `resolve_script_target` ด้วย `resolve_handoff_target` ที่หา group ใน profile ที่ขอ (ไม่ใช่ profile ปัจจุบัน) และบอก `switch_profile`; `database_connect_gui.py` สลับ profile ผ่าน `on_profile_selected` เดิม แล้วเลือก group (ไม่เลือก script ถ้า group-only)
- เหตุผล: ใช้ของเดิมให้มากที่สุด (`settings` table, `lookup_key`, `launcher_problem` / `resolve_launcher`, `hand_off`, ขั้นตอนสลับ profile ของ Connector); ไม่มี protocol version ใหม่ (D23-5) Connector รุ่น Round 22 จะตอบ `invalid` กับ request group-only (`missing_field`) ซึ่ง Planning Progress แปลเป็นข้อความ "Connector อาจเป็นรุ่นเก่า" (AC-G23)

## ไฟล์ที่สร้าง / แก้

### A. Planning Progress (repo นี้)
| ไฟล์ | หน้าที่ |
|---|---|
| `src/uat_tracker/storage/migrations_app/005_connector_group.sql` (ใหม่) | ตาราง `connector_group` |
| `src/uat_tracker/storage/app_db.py` | `connector_group()` / `set_connector_group()` + ค่าคงที่ `CONNECTOR_PATH_KEY` |
| `src/uat_tracker/services/connector_groups.py` (ใหม่) | อ่าน `script_groups.json` ข้าง exe (read-only), กติกา pre-select, filter |
| `src/uat_tracker/services/connector_handoff.py` | `script_name` optional, `choose_target()`, `connector_exe_path()`, `message_key(..., group_only)` |
| `src/uat_tracker/ui/connector_dialog.py` (ใหม่) | `GroupPickerDialog` |
| `src/uat_tracker/ui/screens/test_progress.py` | ปุ่ม / บรรทัดข้อมูล / Change group / flow |
| `src/uat_tracker/ui/i18n.py` | key ใหม่ TH/EN + ปรับข้อความ `tp.connector_no_map`, `conn.profile_mismatch` |
| `README.md` | หัวข้อ "Database Connector handoff" |
| tests (QA): `tests/test_connector_groups.py` (ใหม่), `tests/test_ui_connector_group.py` (ใหม่), ปรับ `tests/test_ui_connector.py`, `tests/test_ui_connector_qa.py`, `tests/test_connector_handoff.py` เฉพาะจุดที่ขัด AC-G19 / key ใหม่ | |

### C. Database Connector (`%USERPROFILE%\OneDrive - <Company>\Desktop\OFSAA\automate\database_connect_gui\`)
| ไฟล์ | หน้าที่ |
|---|---|
| `handoff_protocol.py` | `REQUIRED_FIELDS`, `script_name` optional, `ResolvedTarget`, `resolve_handoff_target()` (แทน `resolve_script_target` / `ResolvedScriptTarget`) |
| `database_connect_gui.py` | import ใหม่, `_apply_handoff_request` (สลับ profile + group-only), `select_target` / `refresh_scripts` ใน `show_script_groups_dialog`, ข้อความ log, `_report_handoff(note)` |
| `handoff_windows.py` | ไม่แก้ (ใช้ `parse_handoff_request` / `HandoffRequest` เดิม) |
| tests (QA): `tests/test_handoff_group.py` (ใหม่) + ปรับ `tests/test_handoff_protocol.py`, `tests/test_handoff_protocol_qa.py`, `tests/test_handoff_dispatch.py`, `tests/test_handoff_e2e.py`, `tests/test_handoff_qa.py` | |
| `dist/DatabaseConnector_<YYYY-MM-DD>/` (ใหม่, gitignored) | exe ใหม่ + `db_profiles.json` + `script_groups.json`; **ไม่แตะ** `dist/DatabaseConnector_2026-12-03/` |

> repo Connector ใช้ **unittest** (ไม่มี pytest บนเครื่องนั้น ตาม `.claude/CLAUDE.md` ของ repo นั้น): `python -m unittest discover -s tests -p "test_*.py"` ไม่มีไฟล์ `.spec` / build script (`*.spec` อยู่ใน `.gitignore`) จึงกำหนดคำสั่ง build ไว้ใน T97

## Interface สำคัญ — A

```python
# storage/migrations_app/005_connector_group.sql
CREATE TABLE IF NOT EXISTS connector_group (
    app_key      TEXT PRIMARY KEY,      -- lookup_key(application) = collapse(cell_text(application))
    profile_name TEXT NOT NULL,         -- exact จาก script_groups.json (ไม่ trim)
    group_name   TEXT NOT NULL
);

# storage/app_db.py
CONNECTOR_PATH_KEY = "connector.path"   # settings.value = path ที่เลือกผ่าน Browse… (str)

class AppDb:
    def connector_group(self, app_key: str) -> tuple[str, str] | None: ...          # (profile_name, group_name)
    def set_connector_group(self, app_key: str, profile_name: str, group_name: str) -> None:
        """INSERT ... ON CONFLICT(app_key) DO UPDATE — 1 แถวต่อ app_key (AC-G15)"""
    # path: get_setting(CONNECTOR_PATH_KEY) / set_setting(CONNECTOR_PATH_KEY, str(path)) ของเดิม
```

```python
# services/connector_groups.py  (pure, ไม่ import Qt)
SCRIPT_GROUPS_FILE = "script_groups.json"

class GroupListStatus(str, Enum):
    OK = "ok"; NO_PATH = "no_path"; PATH_NOT_FOUND = "path_not_found"
    NO_FILE = "no_file"; UNREADABLE = "unreadable"; EMPTY = "empty"

@dataclass(frozen=True)
class ConnectorGroup:
    profile_name: str
    group_name: str
    script_count: int

@dataclass(frozen=True)
class GroupList:
    status: GroupListStatus
    groups: tuple[ConnectorGroup, ...] = ()

def read_groups(exe_path: Path | None) -> GroupList: ...
def name_matches(group: ConnectorGroup, text: str) -> bool:          # text.casefold() in group_name.casefold() (AC-G8)
def preselect_index(groups: Sequence[ConnectorGroup], application: str | None,
                    current: tuple[str, str] | None = None) -> int | None: ...
```
- `read_groups` (AC-G1..G6, ไม่ raise): `launcher_problem(exe_path)` ของ `connector_handoff` → `NO_PATH` / `PATH_NOT_FOUND`; ไฟล์ = `resolve_launcher(exe_path).parent / SCRIPT_GROUPS_FILE` (โฟลเดอร์เดียวกับที่ `launch_connector` ใช้ = `APP_DIR` ของ exe frozen); ไม่มีไฟล์ / ไม่ใช่ไฟล์ → `NO_FILE`; อ่านด้วย `path.read_bytes()` เท่านั้น (ไม่ open แบบเขียน, ไม่แตะ mtime — AC-G4); `OSError` / `UnicodeDecodeError` (decode `"utf-8"`) / `ValueError` / `RecursionError` / ราก JSON ไม่ใช่ dict หรือ list / dict ที่ `groups` ไม่ใช่ list → `UNREADABLE`; กติกา group เหมือน Connector `load_script_groups`: `groups = data.get("groups", [])` ถ้าเป็น dict, ไม่งั้น `data`; เก็บเฉพาะ item ที่เป็น dict และ `name` เป็น str ที่ `strip()` ไม่ว่าง **และ** `profile` เป็น str ที่ `strip()` ไม่ว่าง (ดูความเสี่ยง R5); `script_count = len(scripts)` ถ้า `scripts` เป็น list ไม่งั้น 0; ค่า `profile` / `name` เก็บ exact; ไม่เก็บ / ไม่ log field อื่น (AC-G3); เหลือ 0 → `EMPTY`; **ไม่ log อะไรเลย**
- `preselect_index` (AC-G9 / G10): ถ้า `current` ตรง `(profile_name, group_name)` ของรายการใด → index นั้น; ไม่งั้น `key = lookup_key(application)` ว่าง → None; รายการแรกที่ `collapse(group_name) == key`; ไม่มี → รายการแรกที่ `key in collapse(group_name)` หรือ `collapse(group_name) in key` (เฉพาะ `collapse(group_name)` ไม่ว่าง); ไม่มี → None

```python
# services/connector_handoff.py (เพิ่ม/แก้)
@dataclass(frozen=True)
class HandoffTarget:
    profile_name: str
    group_name: str
    script_name: str | None = None          # None = group-only (Round 23)

    @property
    def group_only(self) -> bool: return self.script_name is None

def encode_request(target: HandoffTarget, request_id: str) -> bytes:
    """group-only: {"version","request_id","profile_name","group_name"} (4 field, ไม่มี key script_name);
    มี script: 5 field ลำดับและ byte เหมือน Round 22 ทุกตัว (AC-G22)"""

def connector_exe_path(stored: str | None, conn: ConnectorConfig) -> Path | None:
    """app.db (stored ไม่ว่างหลัง strip -> Path(stored)) ชนะ config.toml connector_path (AC-G6).
    ค่าเดียวนี้ใช้ทั้ง read_groups และ hand_off"""

def choose_target(stored: tuple[str, str] | None, conn: ConnectorConfig,
                  application: str | None) -> tuple[HandoffTarget | None, str]:
    """('app_db') HandoffTarget(p, g) group-only ถ้ามี stored; ไม่งั้น ('config') target_for(conn, application)
    แบบ Round 22; ไม่มีทั้งคู่ -> (None, '') (D23-4, AC-G22)"""

GROUP_MESSAGE_OUTCOMES = (Outcome.OK, Outcome.NOT_FOUND, Outcome.AMBIGUOUS,
                          Outcome.PROFILE_MISMATCH, Outcome.INVALID)
def message_key(outcome: Outcome, group_only: bool = False) -> str:
    """group_only และ outcome อยู่ใน GROUP_MESSAGE_OUTCOMES -> 'conn.group.<outcome>'; ไม่งั้น 'conn.<outcome>' เดิม"""
```
- `hand_off`, `_run`, transport, launcher, timeouts, log 1 บรรทัด — **ไม่แก้** (AC-G24)
- `target_for`, `find_mapping`, `lookup_key` — ไม่แก้

```python
# ui/connector_dialog.py
class GroupPickerDialog(QDialog):
    def __init__(self, appdb: AppDb, conn: ConnectorConfig, application: str,
                 current: tuple[str, str] | None = None, parent: QWidget | None = None): ...
    combo: QComboBox          # editable, insertPolicy NoInsert; model = QStandardItemModel ผ่าน QSortFilterProxyModel
    message: QLabel           # ข้อความสถานะ (AC-G11 / G12) ซ่อนเมื่อ OK
    browse_btn: QPushButton   # "Browse…" ใช้ได้ทุกสถานะ
    ok_btn: QPushButton
    def reload(self) -> None              # read_groups(connector_exe_path(appdb.get_setting(CONNECTOR_PATH_KEY), conn))
    def set_filter(self, text: str) -> None   # ผูกกับ lineEdit.textEdited; ใช้ name_matches
    def visible_groups(self) -> list[ConnectorGroup]
    def selected(self) -> ConnectorGroup | None
```
- แต่ละ item: ข้อความหลัก = `group_name`, ข้อความรอง `t("conn.pick_secondary", n=script_count, profile=profile_name)` วาดเป็นบรรทัดที่สองด้วย `QStyledItemDelegate` เล็ก ๆ (หรือ role ข้อมูล + delegate) และแสดงซ้ำใน label ใต้ combo สำหรับรายการที่เลือก; group ชื่อซ้ำต่าง profile = คนละ item (AC-G7)
- `selected()` คืนค่าเฉพาะเมื่อ index ปัจจุบันชี้ item จริง **และ** ข้อความใน lineEdit เท่ากับ `group_name` ของ item นั้น (พิมพ์ค้างไว้ไม่นับ); `ok_btn` enabled ⇔ `selected() is not None` (AC-G9 OK disabled เมื่อไม่ pre-select)
- `reload`: สถานะ `no_path` / `path_not_found` / `no_file` → `t("conn.pick_missing")`; `unreadable` → `t("conn.pick_unreadable")`; `empty` → `t("conn.pick_empty")`; combo ว่าง, OK disabled (ข้อความไม่มี path / เนื้อหาไฟล์ — AC-G12); `ok` → เติมรายการ + `preselect_index(groups, application, current)`
- Browse…: `QFileDialog.getOpenFileName(self, t("conn.pick_browse_title"), "", "DatabaseConnector (*.exe)")`; เลือกแล้ว → `appdb.set_setting(CONNECTOR_PATH_KEY, path)` ทันที แล้ว `reload()` (AC-G11); ยกเลิก → ไม่ทำอะไร
- OK = `accept()`, Cancel / ปิด = `reject()`; **dialog ไม่เขียน mapping** (screen เขียนหลัง accept) → Cancel ไม่เขียน `app.db` ยกเว้น path ที่ Browse ไว้ (AC-G13)

### Test Progress screen (`ui/screens/test_progress.py`)
- import `GroupPickerDialog` เป็นชื่อในโมดูล (ให้ test monkeypatch `tp_mod.GroupPickerDialog` ได้) + `choose_target`, `connector_exe_path`, `lookup_key`, `CONNECTOR_PATH_KEY`
- widget ใหม่: แถวใต้ `top` (เพิ่ม `QHBoxLayout` ที่ `self.lay` index 1): `self.conn_info = label("", "muted")` + `self.conn_change_btn = button("")` ("Change group") + stretch; `conn_btn` อยู่ที่เดิมใน `top`
- `_appdb() -> AppDb | None` = `getattr(getattr(self.ctx, "app", None), "appdb", None)` (โปรแกรมจริงมีเสมอ; ไม่มี = headless/test เก่า → ทำงานแบบ Round 22: ปุ่ม enabled เฉพาะเมื่อมี mapping ใน config, Change group disabled)
- `_connector_state() -> tuple[str | None, HandoffTarget | None, str]` = (application ของแถวที่เลือก หรือ None, target, source) ใช้ `_selected_row_id()` เดิม + `choose_target(appdb.connector_group(lookup_key(app)) if appdb else None, cfg.connector, app)`
- `_update_conn_btn()` (AC-G19, G25): application ว่าง/ไม่มีแถว → ปุ่ม disabled + tooltip `tp.select` เดิม, บรรทัดว่าง, Change group disabled; มี application → ปุ่ม enabled (ไม่สน mapping) เว้นแต่ `_conn_running` หรือ (ไม่มี appdb และไม่มี target); tooltip/บรรทัดตาม source: `app_db` → `tp.conn_line_group` / `tp.connector_tip_group`; `config` → `tp.conn_line_config` / `tp.connector_tip` เดิม; ไม่มี → `tp.conn_line_none` / `tp.connector_no_map` (ข้อความใหม่); Change group enabled ⇔ มี application + มี appdb + ไม่ running; ใช้ชื่อบรรทัดแรกของ application เหมือน `tp.connector_no_map` เดิม
- `_open_connector()` (AC-G20..G22): running → return; target มี → `_send(target)` ไม่เปิด dialog; ไม่มี → `_pick_and_send(application, current=None)`
- `_change_group()` (AC-G26, G10): `_pick_and_send(application, current=(target.profile_name, target.group_name) if target else None)`
- `_pick_and_send(application, current)`: `dlg = GroupPickerDialog(appdb, cfg.connector, application, current, self)`; `exec()` ไม่ accept หรือ `selected()` None → return (ไม่เขียน ไม่ส่ง); OK → `appdb.set_connector_group(lookup_key(application), g.profile_name, g.group_name)` → `_update_conn_btn()` → `_send(HandoffTarget(g.profile_name, g.group_name))`
- `_send(target)`: เนื้อหาเดิมของ `_open_connector` (running flag, `_conn_target`, `run_in_worker(..., name="connector")`) แต่ `path = connector_exe_path(appdb.get_setting(CONNECTOR_PATH_KEY) if appdb else None, cfg.connector)`
- `_connector_message(outcome)`: `t(message_key(outcome, tg.group_only), profile=..., group=..., script=tg.script_name or "")`
- ไม่แตะ repo / Excel / `refresh_all` / `config.toml` (AC-G18); ไม่ audit

### i18n (TH/EN ครบทุก key — AC-G31)
| key | EN (สรุป) | หมายเหตุ |
|---|---|---|
| `tp.conn_change` | "Change group" | ปุ่ม |
| `tp.conn_line_group` | "{app} opens group {group} (profile {profile})" | TH: "{app} เปิด group {group} (profile {profile})" (AC-G25 ตามตัว) |
| `tp.conn_line_config` | "{app} opens group {group}, script {script} (profile {profile}) — from config.toml" | |
| `tp.conn_line_none` | "{app}: no Database Connector group chosen yet — press Open in Database Connector to choose one" | |
| `tp.connector_tip_group` | "Open group "{group}" (profile "{profile}") in Database Connector. It does not run anything." | |
| `tp.connector_no_map` | **แก้ข้อความ:** "Choose a Database Connector group for "{app}"." | key เดิม (test เดิมใช้ key นี้) |
| `conn.group.ok` | Connector เลือก profile {profile} + group {group} แล้ว กด Connect (ถ้ายังไม่ได้เชื่อมต่อ) แล้วกด ▶ Run Group หรือเลือก script แล้วกด ▶ Run Script — ยังไม่มีการรัน | |
| `conn.group.not_found` | ไม่พบ group {group} ใน profile {profile} — กด "Change group" เพื่อเลือกใหม่ | |
| `conn.group.ambiguous` | มี group ชื่อ {group} ใน profile {profile} มากกว่าหนึ่ง — ตั้งชื่อไม่ให้ซ้ำแล้ว Change group | |
| `conn.group.profile_mismatch` | profile {profile} ของ group {group} ไม่มีใน Database Connector | |
| `conn.group.invalid` | Database Connector ปฏิเสธคำขอ — อาจเป็นรุ่นเก่าที่ยังไม่รองรับการเปิดตาม group | |
| `conn.profile_mismatch` | **แก้ข้อความ** ตาม D23-6: profile {profile} ไม่มีใน Database Connector (Connector รุ่นใหม่สลับ profile เอง) | |
| `conn.pick_title` / `conn.pick_label` | "Choose Database Connector group" / "Group for {app}" | |
| `conn.pick_secondary` | "{n} scripts · profile {profile}" | |
| `conn.pick_browse` / `conn.pick_browse_title` | "Browse…" / "Choose DatabaseConnector.exe" | |
| `conn.pick_missing` | หารายการ group ของ Database Connector ไม่เจอ — กด Browse… เลือก DatabaseConnector.exe | no_path / path_not_found / no_file |
| `conn.pick_unreadable` | อ่านรายการ group ของ Database Connector ไม่ได้ | |
| `conn.pick_empty` | ยังไม่มี group ใน Database Connector — สร้าง group ใน Connector ก่อน | |

ข้อความทั้งหมดห้ามมี path / payload / เนื้อหาไฟล์; ปุ่ม OK / Cancel ใช้ key เดิม `ok` / `cancel`

## Interface สำคัญ — C (Database Connector)

```python
# handoff_protocol.py
REQUIRED_FIELDS = frozenset((VERSION_FIELD, "request_id", "profile_name", "group_name"))
ALLOWED_FIELDS  = frozenset((VERSION_FIELD, "request_id") + NAME_FIELDS)     # เดิม (5 field)

@dataclass(frozen=True)
class HandoffRequest:
    request_id: str
    profile_name: str
    group_name: str
    script_name: Optional[str] = None       # None = group-only

@dataclass(frozen=True)
class ResolvedTarget:
    profile_name: str
    group_name: str
    script_index: Optional[int]             # None = group-only
    switch_profile: bool                    # profile_name != current_profile

def resolve_handoff_target(groups: Sequence[Any], profile_name: str, group_name: str,
                           script_name: Optional[str], known_profiles: Collection[str],
                           current_profile: str) -> ResolvedTarget: ...
```
- `_check_fields`: field แปลก / ต้องห้าม เหมือนเดิม; `missing_field` = `REQUIRED_FIELDS - data`
- `parse_handoff_request`: ตรวจ `profile_name` / `group_name` เหมือนเดิม; ถ้ามี key `script_name` → ต้องผ่าน `_is_valid_name` (null / "" / ช่องว่างล้วน / ไม่ใช่ str → `bad_name` = `invalid`) (AC-G27)
- `resolve_handoff_target` ลำดับ (AC-G28): ชื่อไม่ valid (script ตรวจเฉพาะเมื่อไม่ None) หรือ `current_profile` ไม่ใช่ str → `HandoffInvalid("bad_name")`; `profile_name not in known_profiles` → `HandoffProfileMismatch("profile_unknown")`; `groups` ไม่ใช่ list/tuple → `HandoffNotFound`; group = `_single(_matching_groups(...), "group")`; script (ถ้ามี) = `_single(_matching_script_indexes(...), "script")`; คืน `ResolvedTarget(..., switch_profile=profile_name != current_profile)`; ไม่แก้ `groups`
- ลบ `resolve_script_target` / `ResolvedScriptTarget` (ไม่มีผู้เรียกอื่นนอกจาก GUI + tests)

```python
# database_connect_gui.py (เฉพาะส่วน handoff)
def _apply_handoff_request(self, request: HandoffRequest) -> HandoffStatus:
    # 1 _handoff_ui_blocked() -> BUSY (เดิม)
    # 2 resolve_handoff_target(groups, request.profile_name, request.group_name, request.script_name,
    #       known_profiles=tuple(getattr(self, "saved_profiles", {}) or ()), current_profile=self.profile_combo.get())
    #   HandoffError -> raise window, return exc.status (ไม่สลับ profile — AC-G29a)
    # 3 _handoff_may_apply() เป็นเท็จ -> BUSY (ก่อนการเปลี่ยน UI ครั้งแรก รวมถึงการสลับ profile)
    # 4 _raise_main_window()
    # 5 target.switch_profile -> self._handoff_switch_profile(name); ไม่สำเร็จ -> NOT_FOUND
    # 6 show_script_groups_dialog(); select(target.group_name, target.script_index) ไม่ได้ -> NOT_FOUND
    # 7 ตั้ง self._handoff_note (ข้อความ group-only และ/หรือ "สลับเป็น Profile ..."), return OK

def _handoff_switch_profile(self, profile_name: str) -> bool:
    """profile_combo.set(name) แล้ว on_profile_selected() — ขั้นตอนเดียวกับผู้ใช้เลือกเอง
    (load_profile_data: ปิด connection เดิม, Not Connected, ล้าง Excel/parameter). ไม่ connect ไม่ run.
    คืน True เมื่อ profile_combo.get() == name และ _active_profile == name"""

def _report_handoff(self, request_id: Optional[str], status: HandoffStatus,
                    note: Optional[str] = None) -> None:     # note แทนข้อความ default ของ status
```
- `_drain_handoff`: ตั้ง `self._handoff_note = None` ก่อน apply แล้วส่ง `note` ให้ `_report_handoff`
- ข้อความ log (TH, คงรูปแบบ `🔗 Planning Progress handoff [<id>] <status>: <msg>`):
  - group-only ok: "เลือก Group ไว้ให้แล้ว — กด Connect ถ้ายังไม่ได้เชื่อมต่อ แล้วกด ▶ Run Group หรือเลือก Script แล้วกด ▶ Run Script เอง" (ตาม spec C2 ตามตัว)
  - สลับ profile: ต่อท้าย " · สลับเป็น Profile '<profile>' แล้ว (Not Connected) — กด Connect เอง" (ใช้กับทั้งสองแบบ)
  - `PROFILE_MISMATCH`: "Profile ของ Group ไม่มีใน Connector — ไม่ได้เปลี่ยนการเลือก"; `NOT_FOUND`: "ไม่พบ Group/Script ที่ขอใน Profile ที่ขอ — ไม่ได้เปลี่ยนการเลือก"
  - **T101 (11-Dec) สลับ profile ไม่สำเร็จ** (แทนข้อ 5 เดิม "-> NOT_FOUND"): คืน `profile_combo` เป็น `_active_profile` เดิม, ไม่มี messagebox ระหว่าง handoff (`load_profile_data` log `⚠ Failed to load profile: <ExceptionType>` ใน log ของ Connector แทน — ผู้ใช้เลือกเองยังได้ error box เดิม), ACK = `busy` (status เดิม ไม่แก้ protocol — Planning Progress แสดง `conn.busy` "ลองใหม่ภายหลัง"), log Connector: "สลับเป็น Profile '<profile>' ไม่สำเร็จ — คง Profile เดิมไว้ ไม่ได้เปลี่ยนการเลือก"
    - **T105 (14-Dec)**: `load_profile_data` คืน `bool` + ตั้ง `_profile_load_ok` (True เมื่อสำเร็จครบทุกขั้น) และ `_handoff_switch_profile` ใช้ flag นี้ตัดสิน (`on_profile_selected` ยังคืน None); ไม่สำเร็จ -> `_handoff_restore_profile`: ถ้า connection เดิมยังเปิดอยู่ (ยังไม่ถูกแตะ) คืนแค่ combo, ไม่งั้นโหลดค่าที่บันทึกของ Profile เดิมกลับเข้าช่อง (Not Connected, ไม่มี box) + log "↩ คืนค่า Profile เดิม '<profile>' แล้ว (Not Connected) — กด Connect ใหม่เอง"
- `show_script_groups_dialog` (inner functions):
  - `refresh_scripts(select_index=None, select_none: bool = False)`: `select_none=True` → เติมรายการ script แต่ไม่ `selection_set`, preview ว่าง, `update_buttons()` (Run Script disabled เพราะไม่มี script ที่เลือก)
  - `select_target(group_name: str, script_index: Optional[int]) -> bool`: `refresh_groups(select_name=group_name)`; ตรวจ group เหมือนเดิม; `script_index is None` → `refresh_scripts(select_none=True)`, `groups_box.focus_set()`, True; ไม่งั้นเหมือนเดิม
- ไม่เรียก connect / run ใด ๆ (EXECUTION_METHODS spy ใน test เดิมยังใช้ได้)

## Data model / schema
- `app.db` → `PRAGMA user_version = 5` (ตาราง `connector_group` ใหม่; 001–004 ไม่แก้); `settings` key ใหม่ `connector.path` (ไม่ต้อง migrate); `tests/test_delete_project.py` ใช้ `LATEST` แบบ dynamic อยู่แล้ว ไม่ต้องแก้
- project `tracker.db`, Excel, `config.toml` — ไม่เปลี่ยน
- Connector: ไม่มี schema เปลี่ยน; `script_groups.json` / `db_profiles.json` ไม่ถูกแก้โดย handoff

## ความเสี่ยงและผลกระทบ
- **R1 สลับ profile ปิด connection + ล้าง session** ของ Connector (ตั้งใจตาม D23-6) — ผู้ใช้ที่เชื่อมต่อ profile อื่นค้างไว้จะต้อง Connect ใหม่; `engine.dispose()` ใน `_reset_profile_connection_state` ทำบน main thread ถ้าช้า (network) อาจเกิน ACK window → Planning Progress แสดง `ack_timeout` ทั้งที่ Connector สลับแล้ว (ผลไม่ทราบ ไม่ถือว่าสำเร็จ — พฤติกรรมเดิมของ Round 22)
- **R2 exe เก่า:** exe 2026-12-03 ไม่มี pipe เลย — ถ้ายังเปิดตัวเก่าอยู่ Planning Progress จะ launch exe ที่ชี้ไว้ แต่ single-instance mutex ของ Connector ทำให้ตัวใหม่ออกทันที → `start_timeout`; ผู้ใช้ต้องปิดตัวเก่าก่อน E2E. Connector รุ่น Round 22 (ถ้ามี) ตอบ `invalid` กับ group-only → ข้อความ "อาจเป็นรุ่นเก่า"
- **R3 `script_groups.json` คนละชุด:** exe ใหม่อ่าน `script_groups.json` ที่ copy ไว้ใน `dist/DatabaseConnector_<date>/` ไม่ใช่ของโฟลเดอร์ source → group ที่สร้างตอนรันจาก source (python) จะไม่เห็นใน exe และกลับกัน (ตาม spec C3: copy ครั้งเดียว)
- **R4 build ไม่มี spec file:** ไม่รู้ option ที่ใช้ build exe 2026-12-03 (onefile? windowed? hidden imports ของ driver DB เช่น `pymysql` ที่ SQLAlchemy โหลดแบบ dynamic) — T97 กำหนดคำสั่ง build; ต้องตรวจใน E2E (T98) ว่าเปิดได้และ connect ได้ทุก db_type ที่ใช้ ถ้าไม่มี PyInstaller บนเครื่องให้หยุดแจ้งหัวหน้า (ไม่ติดตั้งเอง)
- **R5 การตีความ AC-G1:** group ที่ `profile` ไม่ใช่ข้อความ / ว่าง ถูกข้ามด้วย (Connector แสดง group ตาม profile อยู่แล้ว และ request ที่ profile ว่างจะถูกตอบ `invalid`) — แจ้งหัวหน้าไว้เผื่อผู้ใช้ไม่ต้องการ
- **R6 ข้อความ Round 22 ที่เปลี่ยน:** `conn.profile_mismatch` (ความหมายใหม่ตาม D23-6) และ `tp.connector_no_map` (ปุ่มไม่ disabled แล้ว) — test เดิมที่ตรวจข้อความ/disabled ต้องปรับเฉพาะจุด (AC-G32)
- **R7 OneDrive:** โฟลเดอร์ Connector อยู่ใน OneDrive; ถ้า `script_groups.json` เป็น online-only การอ่านใน dialog อาจช้า (อ่านบน UI thread ไฟล์เล็ก — ยอมรับได้) / ล้ม → `unreadable`
- **R8 `db_profiles.json` มี credential** — copy ไปโฟลเดอร์ dist ใหม่ตามที่ผู้ใช้อนุมัติ (C3); ทั้ง `dist/` และไฟล์นี้อยู่ใน `.gitignore` ของ repo Connector ห้าม commit
- **ผลกระทบ:** request แบบมี script (fallback config) ส่งเหมือนเดิมทุก byte; test Round 22 ของ pipe / launch / timeout / owner check ไม่ต้องแก้; ปุ่มเปลี่ยนจาก disabled เป็น enabled เมื่อไม่มี mapping (ตั้งใจ, AC-G19)
