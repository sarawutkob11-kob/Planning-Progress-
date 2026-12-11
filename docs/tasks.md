# Tasks — งานที่ยังค้าง

สถานะ: `[ ]` ยังไม่เริ่ม, `[~]` กำลังทำ, `[x]` เสร็จและ test ผ่าน, `[!]` ติดปัญหา

> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/tasks.md`
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026) — T39–T70: `git show 15a97aa:docs/tasks.md`

## ลบโปรเจกต์ (Delete project) (25-Nov-2026) — spec/design section "2026-11-25 — ลบโปรเจกต์"

> AC ในหัวข้อนี้หมายถึง AC ของ spec section "ลบโปรเจกต์" (ไม่ใช่ AC-1..23 ของ Weekly Report ด้านบน)

- [x] T20: migration 002 + AppDb (delete_project, next_project_id ไม่ใช้ id ซ้ำ)
  - ไฟล์: storage/migrations_app/002_project_delete.sql (ใหม่), storage/app_db.py, tests/test_delete_project.py (ใหม่)
  - ทำอะไร: trigger `project_no_delete` ใหม่ที่ abort เฉพาะ `OLD.archived = 0` (ไม่แก้ 001_app.sql); `AppDb.delete_project(id)`; `next_project_id()` นับ max จาก `project.id` รวม `project_event.project_id`; test: app.db เวอร์ชัน 1 ที่มีข้อมูล -> เปิดแล้ว user_version = 2 ข้อมูลครบ, DELETE ตรงๆ แถว archived=0 abort / archived=1 ลบได้, id ที่เหลือแค่ใน project_event ไม่ถูกใช้ซ้ำ
  - AC ที่ครอบคลุม: AC-16, AC-17, AC-19 (ส่วน AppDb)
  - ⚠️ 26-Nov: test AC-16 4 ข้อ fail (`assert 4 == 2`) เพราะ test ตรวจ `user_version == 2` ตายตัว แต่ตอนนี้มี migration 003/004 แล้ว version จริงเป็น 4
  - 11-Dec QA: `test_delete_project.py` + `test_projects.py` 42 passed (user_version = 5 รวม 005)
  - 11-Dec: dev done, waiting QA — test AC-16 ใช้ `LATEST` (เลข migration สูงสุดใน migrations_app) แทนเลข 2 ตายตัว; `test_delete_project.py` + `test_projects.py` ผ่าน 42 ข้อ (รวม 005)

- [x] T28: รัน test ทั้งหมด และรายงาน test เดิมที่แก้
  - ไฟล์: tests/test_projects.py (เฉพาะคอมเมนต์ `# never deleted` บรรทัด ~463 ถ้าจะแก้)
  - ทำอะไร: `pytest -q` ทั้งหมด; ยืนยันว่า `test_archive_hides_and_restores` ยังผ่าน (DELETE ทั้งตารางชนแถว archived=0 -> IntegrityError) ห้ามลบ test; รายงานหัวหน้าว่าแก้ test ใด
  - AC ที่ครอบคลุม: AC-33
  - 11-Dec QA: `pytest -q` ทั้งชุด 2066 passed / 5 failed — failure ไม่เกี่ยวกับงานนี้: 3 ข้อ scheduler (`test_hardening.py::test_install_creates_new_tasks_then_removes_old_named_ones`, `::test_old_tasks_kept_when_new_ones_could_not_be_created`, `test_scheduler_no_window.py::test_every_schtasks_call_hides_the_console` — ValueError คำสั่ง schtasks ยาวเกิน 261 ตัวอักษร เพราะ path ของ repo/.venv ใน OneDrive ยาว, source ไม่ได้แก้ = ปัญหาสภาพแวดล้อม) + 2 ข้อ `tests/test_sync_b2.py` (untracked, ac10/ac11 excel_path ใหม่ sync ไม่ตาม — known pre-existing)
  - `test_archive_hides_and_restores` ผ่าน; ไม่ได้แก้ test ใดของงานนี้

## นำเข้า / เปลี่ยนไฟล์ Excel จากลิงก์ SharePoint (26-Nov-2026) — spec/design section "2026-11-26 — นำเข้า / เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์ SharePoint"

> AC ในหัวข้อนี้หมายถึง AC ของ spec section 2026-11-26 (AC-1..38) test ทุกข้อใช้ `tmp_path` เป็น MountPoint, รายการ `SyncedLibrary` ปลอม (ส่งเข้า `resolve_file_link(..., libraries)` หรือ monkeypatch `uat_tracker.services.sharepoint_link.synced_libraries`) ห้ามอ่าน registry จริง ห้ามใช้ Excel / COM workbook สร้างด้วย `build_workbook` / `_wb` แบบ `tests/test_projects.py` ไฟล์ปลอม `L` / `F` ตามตัวอย่างใน spec

- [x] T38: รัน test ทั้งหมด และรายงาน test เดิมที่แก้
  - ไฟล์: (ไม่มี source — แก้เฉพาะถ้า test ไม่ผ่าน)
  - ทำอะไร: `pytest -q` ทั้งหมด (test ฝั่ง Qt ต้องรันบน Windows ที่มี PySide6); ยืนยันว่า test เดิมของ projects / settings / ui ผ่านโดยไม่แก้; ห้ามลบ test เดิม ถ้าต้องแก้ต้องรายงานหัวหน้าว่าแก้ test ใดเพราะอะไร; แยกรายงาน failure ที่มีอยู่ก่อนรอบนี้ (ดูหมายเหตุ T29 / T30) ออกจาก failure ใหม่
  - AC ที่ครอบคลุม: AC-38
  - 11-Dec QA: `pytest -q` ทั้งชุด 2066 passed / 5 failed — failure ไม่เกี่ยวกับงานนี้: 3 ข้อ scheduler (`test_hardening.py::test_install_creates_new_tasks_then_removes_old_named_ones`, `::test_old_tasks_kept_when_new_ones_could_not_be_created`, `test_scheduler_no_window.py::test_every_schtasks_call_hides_the_console` — ValueError คำสั่ง schtasks ยาวเกิน 261 ตัวอักษร เพราะ path ของ repo/.venv ใน OneDrive ยาว, source ไม่ได้แก้ = ปัญหาสภาพแวดล้อม) + 2 ข้อ `tests/test_sync_b2.py` (untracked, ac10/ac11 excel_path ใหม่ sync ไม่ตาม — known pre-existing)
  - test เดิมของ projects / settings / ui ผ่านโดยไม่แก้

## Database Connector handoff — งานที่ยังเปิด (Round 22, live contract ใน design "Live contract — Database Connector handoff")

> T71–T84 (discovery, draft ที่ถูกแทน และ implementation Round 22) เสร็จ / ปิดแล้ว ดูย้อนหลังได้จาก `git show 798bdcb:docs/tasks.md`

- [!] T85: End-to-end กับ Database Connector จริง (manual checklist โดยผู้ใช้)
  - ทำบนเครื่อง Windows ของผู้ใช้ด้วยข้อมูลทดสอบ (ไม่ใช้ production, ไม่แสดง credential) แล้วบันทึกผลที่นี่:
    1. Connector เปิดอยู่ → กดปุ่ม → Connector ขึ้นหน้า เลือก Script ตาม mapping, ไม่มีอะไรรันจนผู้ใช้กด `▶ Run Script`, Planning Progress แสดง `conn.ok`
    2. Connector ปิด + `connector_path` ถูก → เปิด .exe ครั้งเดียวแล้วได้ `ok`
    3. path ไม่ตั้ง / ผิด → ข้อความให้เปิดเอง ไม่มี process ใหม่
    4. Profile ไม่ตรง / Script ไม่มี / ชื่อซ้ำ / Connector busy → ข้อความตรงสถานะ
    5. หน้าต่าง Connector ขึ้นหน้าได้จริง (foreground) และ info box `conn.ok` ของ Planning Progress ไม่ดึง focus กลับ (review 🟢 ค้าง: ถ้ารบกวน พิจารณาแสดงแบบไม่ modal)
    6. app log มีแค่ request_id + status
    7. ข้อมูลโปรเจกต์ไม่เปลี่ยน
  - AC: AC-H11, AC-H14, AC-H19–AC-H25, AC-H27 (ข้อความ AC อยู่ใน `git show 798bdcb:docs/spec.md`)
  - Dependency/blocker: รอ Connector T3 (pipe listener) + T4 (ACK จาก main thread) ฝั่ง repo Connector
  - หมายเหตุ Round 23: ทำรวมกับ T98 ได้ (exe ใหม่มี handoff แล้ว) ข้อ 4 "Profile ไม่ตรง" เปลี่ยนความหมายตาม D23-6

## Round 23: Database Connector — จับคู่ application กับ Group (11-Dec-2026) — spec/design section "2026-12-11 — Round 23"

> AC ในหัวข้อนี้ = AC-G1..AC-G32 ของ spec Round 23. ลำดับงาน (ตาม preference ผู้ใช้): **developer ทำ T86–T94 ให้ครบก่อน** → QA รอบเดียว T95–T96 → T97 build + รัน test ทั้งชุดทั้งสอง repo → T98 ผู้ใช้ตรวจ E2E
> `<CONN>` = `%USERPROFILE%\OneDrive - <Company>\Desktop\OFSAA\automate\database_connect_gui\` (repo อื่น, ผู้ใช้อนุมัติให้แก้ — Q-G7; ห้าม commit / ลบไฟล์ใน repo นั้นโดยไม่ได้รับอนุมัติ; test ของ repo นั้นใช้ unittest: `python -m unittest discover -s tests -p "test_*.py"`)
> ระหว่าง developer phase: developer รัน test เดิมที่เกี่ยวข้องเพื่อตรวจว่าไม่พังเอง แต่ไม่ต้องเขียน test ใหม่ (QA ทำใน T95/T96); test เดิมที่ขัดกับ spec ใหม่ให้จดไว้ใน task ให้ QA ปรับ

### (A) Planning Progress — developer

- [x] T86: app.db — migration 005 + AppDb mapping / path
  - ไฟล์: src/uat_tracker/storage/migrations_app/005_connector_group.sql (ใหม่), src/uat_tracker/storage/app_db.py
  - ทำอะไร: ตาราง `connector_group(app_key PK, profile_name, group_name)` (`CREATE TABLE IF NOT EXISTS`, ไม่แก้ 001–004); `CONNECTOR_PATH_KEY = "connector.path"`; `AppDb.connector_group(app_key)` -> `(profile, group) | None`; `AppDb.set_connector_group(app_key, profile, group)` แบบ upsert (`ON CONFLICT(app_key) DO UPDATE`); path ใช้ `get_setting` / `set_setting` เดิม; ไม่ trim ค่า profile/group
  - AC ที่ครอบคลุม: AC-G14, AC-G15, AC-G16, AC-G17, AC-G18 (ส่วน storage)
  - dev done, waiting QA (11-Dec-2026)

- [x] T87: services/connector_groups.py — อ่าน `script_groups.json` + pre-select + filter
  - ไฟล์: src/uat_tracker/services/connector_groups.py (ใหม่)
  - ทำอะไร: `GroupListStatus`, `ConnectorGroup`, `GroupList`, `read_groups(exe_path)`, `name_matches(group, text)`, `preselect_index(groups, application, current)` ตาม design (ใช้ `launcher_problem` / `resolve_launcher` / `lookup_key` จาก `connector_handoff`, `collapse` จาก `parsing.text`); อ่านด้วย `read_bytes()` อย่างเดียว; ไม่ raise; ไม่ log; ไม่เก็บ `query` / field อื่น; ไม่ import Qt
  - AC ที่ครอบคลุม: AC-G1, AC-G2, AC-G3, AC-G4, AC-G5, AC-G8 (logic), AC-G9, AC-G10 (logic)
  - dev done, waiting QA (11-Dec-2026)

- [x] T88: connector_handoff.py — group-only request + เลือก target / path
  - ไฟล์: src/uat_tracker/services/connector_handoff.py
  - ทำอะไร: `HandoffTarget.script_name: str | None = None` + property `group_only`; `encode_request` ไม่ใส่ key `script_name` เมื่อ None (request มี script ต้องเหมือนเดิมทุก byte); `connector_exe_path(stored, conn)`; `choose_target(stored, conn, application)` -> `(target, "app_db" | "config" | "")`; `GROUP_MESSAGE_OUTCOMES` + `message_key(outcome, group_only=False)`; `hand_off` / pipe / launch / timeouts / log ไม่แก้
  - AC ที่ครอบคลุม: AC-G6, AC-G21, AC-G22, AC-G24
  - dev done, waiting QA (11-Dec-2026) — `connector_exe_path` ใช้ `Path(stored)` ตาม design (ไม่ strip ค่า path เอง แค่ตรวจว่าไม่ว่างหลัง strip)

- [x] T89: i18n — key ใหม่ TH/EN
  - ไฟล์: src/uat_tracker/ui/i18n.py
  - ทำอะไร: เพิ่ม `tp.conn_change`, `tp.conn_line_group`, `tp.conn_line_config`, `tp.conn_line_none`, `tp.connector_tip_group`, `conn.group.{ok,not_found,ambiguous,profile_mismatch,invalid}`, `conn.pick_{title,label,secondary,browse,browse_title,missing,unreadable,empty}`; แก้ข้อความ `tp.connector_no_map` (ให้เลือก group) และ `conn.profile_mismatch` (ความหมายใหม่ D23-6) ตามตาราง i18n ใน design; ทุก key มีทั้ง EN/TH; ไม่มี path / payload ในข้อความ; `tp.conn_line_group` ตรงตัวอักษรตาม AC-G25
  - AC ที่ครอบคลุม: AC-G23 (ข้อความ), AC-G25 (ข้อความ), AC-G31 (key ครบ)
  - dev done, waiting QA (11-Dec-2026) — ปุ่ม TH ของ `tp.conn_change` = "เปลี่ยน group" (design ระบุแค่ EN)

- [x] T90: GroupPickerDialog
  - ไฟล์: src/uat_tracker/ui/connector_dialog.py (ใหม่)
  - ทำอะไร: `GroupPickerDialog(appdb, conn, application, current=None, parent=None)` ตาม design: combo editable เดียว + filter (`set_filter`, `visible_groups`), ข้อความรอง "<n> scripts · profile <p>", pre-select ด้วย `preselect_index`, `selected()`, OK enabled ⇔ มี selection จริง, ข้อความสถานะ missing / unreadable / empty, Browse… (`QFileDialog.getOpenFileName` เรียกผ่านโมดูลนี้ ให้ test monkeypatch ได้) บันทึก `CONNECTOR_PATH_KEY` ทันทีแล้ว `reload()`; dialog ไม่เขียน mapping
  - AC ที่ครอบคลุม: AC-G7, AC-G8, AC-G9, AC-G10, AC-G11, AC-G12, AC-G13
  - dev done, waiting QA (11-Dec-2026) — เพิ่ม helper `first_line(application)` ในโมดูลนี้ (ใช้ร่วมกับ Test Progress); filter ทำผ่าน `QSortFilterProxyModel` subclass ที่เรียก `name_matches`; ข้อความรองวาดเป็นบรรทัดที่สองด้วย delegate (`SECONDARY_ROLE`) + label `detail` ใต้ combo

- [x] T91: Test Progress — ปุ่ม, บรรทัดข้อมูล, Change group, flow ส่ง request
  - ไฟล์: src/uat_tracker/ui/screens/test_progress.py
  - ทำอะไร: ตาม design หัวข้อ "Test Progress screen": `_appdb()`, `_connector_state()`, `_update_conn_btn()` ใหม่ (enabled เมื่อมี application ทุก role), แถว `conn_info` + `conn_change_btn` ใต้ `top`, `_open_connector` / `_change_group` / `_pick_and_send` / `_send`, path จาก `connector_exe_path` (ค่าเดียวกับที่ dialog ใช้), ข้อความผ่าน `message_key(outcome, target.group_only)`; Cancel = ไม่เขียน ไม่ส่ง; ไม่แตะ repo / Excel / `refresh_all` / `config.toml`
  - test เดิมที่คาดว่าจะขัด (ให้ QA ปรับใน T95): `tests/test_ui_connector.py::test_no_or_incomplete_mapping_disabled`, `tests/test_ui_connector_qa.py::test_no_map_tooltip_names_first_line` และ test ที่ assert disabled เพราะไม่มี mapping
  - AC ที่ครอบคลุม: AC-G6, AC-G16, AC-G17, AC-G18, AC-G19, AC-G20, AC-G21, AC-G22, AC-G23, AC-G25, AC-G26
  - dev done, waiting QA (11-Dec-2026) — แถว `conn_info` + `conn_change_btn` อยู่ที่ `self.lay` index 1; `_connector_target()` เดิมถูกแทนด้วย `_connector_state()`

- [x] T92: README — หัวข้อ "Database Connector handoff"
  - ไฟล์: README.md
  - ทำอะไร: อธิบายการกดปุ่มครั้งแรก -> เลือก group ใน dialog (Browse… เลือก `DatabaseConnector.exe` ถ้าหาไม่เจอ), mapping + path เก็บใน `app.db` ของเครื่องนี้ (per PC, ใช้ทุกโปรเจกต์, ไม่หายเมื่อแตก zip ใหม่), `script_groups.json` ต้องอยู่โฟลเดอร์เดียวกับ exe, "Change group", Connector สลับ profile ให้แต่ไม่ connect / ไม่รัน, `[[connector.mapping]]` ใน config.toml ยังใช้ได้เป็นทางเลือกเดิม (app.db ชนะ); ต้องใช้ Connector รุ่นที่ build ใน Round 23
  - AC ที่ครอบคลุม: AC-G31 (README)
  - dev done, waiting QA (11-Dec-2026)

### (C) Database Connector repo (`<CONN>`) — developer

- [x] T93: handoff_protocol.py — `script_name` optional + resolve ใน profile ที่ขอ — QA ผ่าน (T96, 11-Dec-2026)
  - ไฟล์: `<CONN>`/handoff_protocol.py
  - ทำอะไร: `REQUIRED_FIELDS` (4 field) ใช้ตรวจ `missing_field`; `ALLOWED_FIELDS` / `FORBIDDEN_FIELDS` เดิม; `HandoffRequest.script_name: Optional[str] = None`; ถ้ามี key `script_name` ต้องผ่าน `_is_valid_name` (null / ว่าง / ไม่ใช่ str -> `invalid`); แทน `resolve_script_target` / `ResolvedScriptTarget` ด้วย `resolve_handoff_target(groups, profile_name, group_name, script_name, known_profiles, current_profile)` -> `ResolvedTarget(profile_name, group_name, script_index | None, switch_profile)` ลำดับตรวจตาม design (profile ไม่อยู่ใน `known_profiles` -> `profile_mismatch`; profile ปัจจุบันต่างกัน **ไม่** error); ไม่แก้ `groups`; อัปเดต docstring โมดูล
  - test เดิมที่จะขัด (ให้ QA ปรับใน T96): `tests/test_handoff_protocol.py` (`test_missing_fields_rejected` ส่วน script_name, `test_profile_mismatch_checked_before_search`, การเรียก `resolve_script_target`), `tests/test_handoff_protocol_qa.py` (profile_mismatch เพราะ current ต่าง, `test_current_profile_empty_is_mismatch`, การเรียก resolve)
  - AC ที่ครอบคลุม: AC-G27, AC-G28

- [x] T94: database_connect_gui.py — สลับ profile + เลือก group อย่างเดียว — QA ผ่าน (T96, 11-Dec-2026)
  - ไฟล์: `<CONN>`/database_connect_gui.py (แก้เฉพาะ import บรรทัด ~32, `show_script_groups_dialog` inner `refresh_scripts` / `select_target`, และ section handoff ~14983–15125)
  - ทำอะไร: import `resolve_handoff_target`; `_apply_handoff_request` ตามลำดับ 1–7 ใน design (`known_profiles` จาก `self.saved_profiles`, `_handoff_may_apply()` ก่อนสลับ profile); `_handoff_switch_profile(name)` = `profile_combo.set(name)` + `on_profile_selected()`; `refresh_scripts(select_index=None, select_none=False)`; `select_target(group_name, script_index: Optional[int])` (None = ไม่เลือก script, focus รายการ group); `_handoff_note` + `_report_handoff(request_id, status, note=None)`; ข้อความ log group-only / สลับ profile / `PROFILE_MISMATCH` / `NOT_FOUND` ตาม design; ไม่ connect / ไม่ run
  - test เดิมที่จะขัด (ให้ QA ปรับใน T96): `tests/test_handoff_dispatch.py::test_profile_mismatch_does_not_switch_or_select` + `make_gui` (ต้องมี `saved_profiles`), `tests/test_handoff_e2e.py::test_profile_mismatch_keeps_profile_and_selection`, `tests/test_handoff_qa.py` (~บรรทัด 154)
  - AC ที่ครอบคลุม: AC-G29, AC-G29a, AC-G29b

### QA รอบเดียว (หลัง T86–T94 เสร็จ)

- [x] T95: QA Planning Progress — test ใหม่ + ปรับ test เดิมที่ขัด spec
  - ไฟล์: tests/test_connector_groups.py (ใหม่), tests/test_ui_connector_group.py (ใหม่), ปรับเฉพาะจุดใน tests/test_ui_connector.py, tests/test_ui_connector_qa.py, tests/test_connector_handoff.py (`CONN_KEYS` + key ใหม่)
  - ทำอะไร: `read_groups` ทุกสถานะ + รูปแบบ dict / list เก่า + ไม่มี `query` ในผล + ไฟล์ไม่เปลี่ยน (เนื้อหา + mtime) + ไม่มีข้อความจากไฟล์ใน log (caplog); pre-select / filter; migration 005 บน app.db เวอร์ชัน 4 ที่มีข้อมูล + เปิดซ้ำ; upsert key collapse; ใช้ข้ามโปรเจกต์ (AppDb เดียวกัน); mapping อยู่ครบเมื่อ config เปลี่ยน; ไม่เขียน tracker.db / Excel / config.toml; `encode_request` group-only 4 field และ request แบบมี script เท่าเดิมทุก byte; `connector_exe_path` / `choose_target` ลำดับความสำคัญ; UI: ใช้ `ctx.app = SimpleNamespace(appdb=AppDb(tmp_path / "app.db"))`, fake `GroupPickerDialog` / `QFileDialog` / `hand_off` / `run_in_worker` (pytest-qt / offscreen ตามแนว test_ui_connector.py), ทุก role, บรรทัดข้อมูล 3 แบบ, Change group OK/Cancel, ข้อความ group-only ทุก ACK, ข้อความไม่มี path/payload; ใช้ชื่อสมมติเท่านั้น; ปรับ test Round 22 เฉพาะที่ขัด AC-G19 / ข้อความที่เปลี่ยน และรายงานหัวหน้าว่าแก้ test ใดเพราะอะไร (ห้ามลบ test)
  - AC ที่ครอบคลุม: AC-G1–AC-G26, AC-G31, AC-G32
  - 11-Dec QA: ผ่าน — ใหม่ `tests/test_connector_groups.py` (139) + `tests/test_ui_connector_group.py` (80); ปรับ `tests/test_connector_handoff.py` เฉพาะ `CONN_KEYS` (+ key Round 23); test Round 22 เดิม (ไม่มี appdb) ผ่านโดยไม่แก้; ชุดเต็ม 2066 passed / 5 failed ไม่เกี่ยวกับ Round 23 (ดู T28)

- [x] T96: QA Database Connector — test ใหม่ + ปรับ test เดิมที่ขัด spec (unittest) — ผ่าน 11-Dec-2026: unittest ทั้งชุด 1879 tests OK (ใหม่ 45 ใน tests/test_handoff_group.py)
  - ไฟล์: `<CONN>`/tests/test_handoff_group.py (ใหม่), ปรับเฉพาะจุดใน `<CONN>`/tests/test_handoff_protocol.py, test_handoff_protocol_qa.py, test_handoff_dispatch.py, test_handoff_e2e.py, test_handoff_qa.py
  - ทำอะไร: parse group-only ผ่าน / `script_name` null-ว่าง-ไม่ใช่ str = invalid / field แปลก-ต้องห้าม-ขาด = invalid เหมือนเดิม; resolve: profile ไม่มีใน known -> profile_mismatch, not_found / ambiguous ทั้ง group และ script, `switch_profile` ถูก, profile ปัจจุบันต่างไม่ error, `groups` ไม่ถูกแก้; apply group-only: Script Groups เปิด, group ถูกเลือก, `scripts_box` ไม่มี selection, EXECUTION_METHODS ไม่ถูกเรียก, ACK ok, log มี request_id + status + ข้อความ group-only; สลับ profile: `load_profile_data` ถูกเรียกด้วย profile ที่ขอ, status "Not Connected", ไม่ connect/run, log บอก profile; profile เท่ากัน -> ไม่เรียก `load_profile_data`; busy -> busy และไม่สลับ; resolve ไม่ได้ -> ไม่สลับ; แบบมี script + สลับ profile -> เลือก script; รันชุด `python -m unittest discover -s tests -p "test_*.py"` ทั้งหมดใน `<CONN>` ต้องผ่าน; รายงานหัวหน้าว่าแก้ test เดิมใดเพราะอะไร (ห้ามลบ test)
  - AC ที่ครอบคลุม: AC-G27, AC-G28, AC-G29, AC-G29a, AC-G29b

### Build + test ทั้งชุด (หลัง T95–T96 ผ่าน)

- [x] T97: Build DatabaseConnector.exe ใหม่ + รัน test ทั้งสอง repo
  - ไฟล์: `<CONN>`/dist/DatabaseConnector_<YYYY-MM-DD วันที่ build>/ (ใหม่: DatabaseConnector.exe, db_profiles.json, script_groups.json) — ไม่มี source เปลี่ยน
  - ทำอะไร:
    1. รัน test ทั้งชุดก่อน build: ใน repo นี้ `pytest -q`; ใน `<CONN>` `python -m unittest discover -s tests -p "test_*.py"` — ไม่ผ่านห้าม build ให้รายงานหัวหน้า (แยก failure ที่มีอยู่ก่อนรอบนี้ เช่น T20/T28/T38 ออกจาก failure ใหม่)
    2. บันทึกสภาพ `dist/DatabaseConnector_2026-12-03/` ก่อน build (ชื่อไฟล์ + ขนาด + LastWriteTime / hash)
    3. ถ้าโฟลเดอร์ `dist/DatabaseConnector_<date>/` มีอยู่แล้ว ให้หยุดรายงานหัวหน้า (ไม่เขียนทับ)
    4. ตรวจ `python -m PyInstaller --version` ใน `<CONN>`; ไม่มี -> หยุด `[!]` รายงานหัวหน้า (ไม่ติดตั้งเอง)
    5. build (cwd = `<CONN>`, ไฟล์ build/spec ชั่วคราวไว้นอก repo เช่น scratchpad): `python -m PyInstaller --noconfirm --onefile --windowed --name DatabaseConnector --distpath "dist\DatabaseConnector_<date>" --workpath "<temp>\pyi-build" --specpath "<temp>\pyi-spec" database_connect_gui.py` + `--hidden-import` สำหรับ driver ที่ติดตั้งอยู่และ SQLAlchemy โหลดแบบ dynamic (อย่างน้อยตรวจ `pymysql`; `oracledb` / `pyodbc` / `openpyxl` ถูก import ในโค้ดแล้ว) — option ของ build เดิมไม่มีบันทึก (ความเสี่ยง R4) ให้จดคำสั่งที่ใช้จริงไว้ใน task นี้
    6. copy `<CONN>`/db_profiles.json และ `<CONN>`/script_groups.json ไปข้าง exe ใหม่ (ไม่ copy ไฟล์อื่น)
    7. ตรวจว่า `dist/DatabaseConnector_2026-12-03/` เหมือนข้อ 2 ทุกไฟล์; ไม่ commit อะไรใน `<CONN>` (dist / json อยู่ใน .gitignore)
    8. รายงาน: path exe ใหม่, คำสั่ง build, ผล test ทั้งสอง repo
  - AC ที่ครอบคลุม: AC-G30 (ส่วน build), AC-G32, AC-G24 (test Round 22 ยังผ่าน)
  - ผล 11-Dec-2026: Connector unittest 1885 OK (ก่อน build); Planning Progress ใช้ผล QA (2085 passed, 3 failures เฉพาะ env: scheduler + path .venv ยาว)
    - exe: `<CONN>`/dist/DatabaseConnector_2026-12-11/DatabaseConnector.exe (55,632,312 bytes) + db_profiles.json + script_groups.json (copy อย่างเดียว)
    - option ของ build เดิม (ตรวจจาก exe 2026-12-03): onefile, windowed (PE subsystem GUI), Python 3.14, มี pymysql/oracledb/pyodbc/openpyxl/numpy/pandas
    - คำสั่งที่ใช้จริง (cwd = `<CONN>`, PyInstaller 6.22.3, `C:\Python314\python.exe`): `python -m PyInstaller --noconfirm --onefile --windowed --name DatabaseConnector --distpath "dist/DatabaseConnector_2026-12-11" --workpath <scratchpad>/pyi/build --specpath <scratchpad>/pyi/spec --hidden-import handoff_protocol --hidden-import handoff_windows --hidden-import pymysql --hidden-import pg8000 --hidden-import oracledb --hidden-import pyodbc --hidden-import openpyxl --hidden-import sqlalchemy.dialects.mysql.pymysql --hidden-import sqlalchemy.dialects.postgresql.pg8000 --hidden-import sqlalchemy.dialects.oracle.oracledb --hidden-import sqlalchemy.dialects.mssql.pyodbc database_connect_gui.py`
    - ตรวจ: archive ใน exe มี handoff_protocol, handoff_windows, driver ทั้ง 4 + SQLAlchemy dialect; subsystem GUI; launch แล้วหน้าต่าง "Database Connector" ขึ้น (responding) แล้วปิดด้วย CloseMainWindow ปิดเองได้ตามปกติ ไม่มี process ค้าง
    - `dist/DatabaseConnector_2026-12-03/` ไม่เปลี่ยน (ชื่อไฟล์ + ขนาด + mtime + sha256 ตรงกันทั้งก่อนและหลัง); ไม่มี build/ หรือ .spec ใน `<CONN>`; ไม่ commit
    - หมายเหตุ: launch แล้ว app เขียน `db_profiles.json` ข้าง exe ใหม่ทับ (เฉพาะ `db_password` เปลี่ยน เพราะ DPAPI เข้ารหัสใหม่ทุกครั้งที่ save; ขนาดและ key เหมือนเดิม) และสร้าง `logs/run_2026-12-11.log`; pg8000 ไม่มีใน exe เดิม แต่ครั้งนี้ใส่เข้าไปด้วยเพราะ source ใช้ `postgresql+pg8000`

- [ ] T98: E2E กับ exe ใหม่ (ผู้ใช้ตรวจเอง — manual checklist)
  - ปิด Connector ตัวเก่าทุกตัวก่อน (single-instance); ใช้ข้อมูลทดสอบ ไม่แสดง credential แล้วบันทึกผลที่นี่:
    1. Planning Progress: กดปุ่มที่ application ที่ยังไม่มี mapping -> dialog แจ้งหา group ไม่เจอ -> Browse… เลือก exe ใหม่ -> รายการ group ขึ้น + pre-select ถูก -> OK
    2. Connector เปิดขึ้น (launch ครั้งเดียว), สลับ profile ให้ถ้าต่าง (Not Connected), Script Groups เปิดที่ group นั้น, ไม่มี script ถูกเลือก, ไม่ connect / ไม่รัน; Planning Progress แสดง `conn.group.ok`
    3. กดปุ่มอีกครั้ง -> ไม่ถาม ส่งทันที; บรรทัดข้อมูลแสดง group/profile; Change group -> เลือก group อื่น -> Connector เปลี่ยนตาม
    4. Connect เองแล้วกด ▶ Run Group / เลือก script แล้ว ▶ Run Script ได้ตามปกติ; กดปุ่มใน Planning Progress ระหว่าง Connector กำลังรัน -> `busy` และ profile ไม่ถูกสลับ
    5. application ที่มีแค่ `[[connector.mapping]]` -> เลือก script แบบ Round 22 (สลับ profile ให้ถ้าต่าง)
    6. exe ใหม่เปิด / connect ได้ทุก db_type ที่ใช้งานจริง (ตรวจ R4)
    7. `dist/DatabaseConnector_2026-12-03/` ยังอยู่เหมือนเดิม
  - AC ที่ครอบคลุม: AC-G30 (E2E), รวม checklist T85 ที่ยังค้าง
  - ตรวจเพิ่ม (review 🟡2, ผู้ใช้เลือกให้คงพฤติกรรมเดิม 11-Dec): เมื่อปุ่มทำให้ Connector สลับ profile, SQL ที่พิมพ์ค้างใน editor หลักถูกแทนด้วย SQL ของ profile ใหม่ (เหมือนสลับด้วยมือ) — ตรงตาม README

## Follow-ups 11-Dec

- [x] T99: ข้อความ `conn.no_path` / `conn.path_not_found` บอกทางเลือก Browse… (Round 23)
  - ไฟล์: `src/uat_tracker/ui/i18n.py`
  - ทำอะไร: EN/TH บอกให้เปิด Database Connector เอง หรือกด "Change group" แล้วเลือก .exe ด้วย Browse… (หรือ connector_path ใน config.toml); ไม่มี placeholder
  - QA passed 11-Dec-2026: tests/test_followups_t99_t100.py

- [x] T100: Sync B2 — เปลี่ยน Excel path ใน Settings (single-file) แล้ว sync ยังใช้ไฟล์เดิม (AC-10, AC-11, AC-12)
  - ไฟล์: `src/uat_tracker/ui/screens/settings.py` (`_save`), `src/uat_tracker/ui/main_window.py` (`restart_sync`, `_start_own_sync`), `src/uat_tracker/ui/context.py` (`Ctx.restart_sync`), `src/uat_tracker/ui/i18n.py` (`set.restart`)
  - สาเหตุ: SyncThread ของ MainWindow ถือ cfg ตอนเปิดแอป; `_save` แค่ `reload_cfg` ไม่ restart sync (restart มีเฉพาะเส้นทาง window ของโปรเจกต์ผ่าน AppController)
  - แก้: path เปลี่ยน -> `ctx.restart_sync()` (MainWindow หยุด thread เดิม เริ่ม SyncThread ใหม่ด้วย cfg ใหม่; ไม่ทำอะไรเมื่อ AppController เป็นเจ้าของ sync); path ไม่เปลี่ยน -> ไม่ restart
  - test: `tests/test_sync_b2.py`
  - QA passed 11-Dec-2026: tests/test_sync_b2.py + tests/test_followups_t99_t100.py (B5 AC-27/35 not in place: restart_sync drops the old thread after stop() wait like AppController — see QA note)

- [x] T101: Connector — สลับ profile ไม่สำเร็จระหว่าง handoff (bug จาก QA)
  - ไฟล์: `<CONN>`/database_connect_gui.py (`load_profile_data`, `_handoff_switch_profile`, `_apply_handoff_request`, `_drain_handoff`, `_HANDOFF_SWITCH_FAILED`), `<CONN>`/tests/test_handoff_group.py
  - ทำอะไร: คืน `profile_combo` เป็น profile เดิม, ไม่มี messagebox ระหว่าง handoff (log ชนิด error ใน log ของ Connector), ACK `busy` + ข้อความ "สลับเป็น Profile ... ไม่สำเร็จ" (ไม่ใช่ `not_found`) — ดู design.md Round 23 หมายเหตุ T101
  - QA passed 11-Dec-2026: Connector 1885 tests OK incl. `<CONN>`/tests/test_handoff_group_qa.py; note: mid-way load failure leaves fields partly from the new profile and Not Connected
