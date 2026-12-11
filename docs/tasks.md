# Tasks — งานที่ยังค้าง

สถานะ: `[ ]` ยังไม่เริ่ม, `[~]` กำลังทำ, `[x]` เสร็จและ test ผ่าน, `[!]` ติดปัญหา

## ลบโปรเจกต์ (Delete project) (25-Nov-2026) — spec/design section "2026-11-25 — ลบโปรเจกต์"

> AC ในหัวข้อนี้หมายถึง AC ของ spec section "ลบโปรเจกต์" (ไม่ใช่ AC-1..23 ของ Weekly Report ด้านบน)

- [~] T20: migration 002 + AppDb (delete_project, next_project_id ไม่ใช้ id ซ้ำ)
  - ไฟล์: storage/migrations_app/002_project_delete.sql (ใหม่), storage/app_db.py, tests/test_delete_project.py (ใหม่)
  - ทำอะไร: trigger `project_no_delete` ใหม่ที่ abort เฉพาะ `OLD.archived = 0` (ไม่แก้ 001_app.sql); `AppDb.delete_project(id)`; `next_project_id()` นับ max จาก `project.id` รวม `project_event.project_id`; test: app.db เวอร์ชัน 1 ที่มีข้อมูล -> เปิดแล้ว user_version = 2 ข้อมูลครบ, DELETE ตรงๆ แถว archived=0 abort / archived=1 ลบได้, id ที่เหลือแค่ใน project_event ไม่ถูกใช้ซ้ำ
  - AC ที่ครอบคลุม: AC-16, AC-17, AC-19 (ส่วน AppDb)
  - ⚠️ 26-Nov: test AC-16 4 ข้อ fail (`assert 4 == 2`) เพราะ test ตรวจ `user_version == 2` ตายตัว แต่ตอนนี้มี migration 003/004 แล้ว version จริงเป็น 4

- [ ] T28: รัน test ทั้งหมด และรายงาน test เดิมที่แก้
  - ไฟล์: tests/test_projects.py (เฉพาะคอมเมนต์ `# never deleted` บรรทัด ~463 ถ้าจะแก้)
  - ทำอะไร: `pytest -q` ทั้งหมด; ยืนยันว่า `test_archive_hides_and_restores` ยังผ่าน (DELETE ทั้งตารางชนแถว archived=0 -> IntegrityError) ห้ามลบ test; รายงานหัวหน้าว่าแก้ test ใด
  - AC ที่ครอบคลุม: AC-33

## นำเข้า / เปลี่ยนไฟล์ Excel จากลิงก์ SharePoint (26-Nov-2026) — spec/design section "2026-11-26 — นำเข้า / เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์ SharePoint"

> AC ในหัวข้อนี้หมายถึง AC ของ spec section 2026-11-26 (AC-1..38) test ทุกข้อใช้ `tmp_path` เป็น MountPoint, รายการ `SyncedLibrary` ปลอม (ส่งเข้า `resolve_file_link(..., libraries)` หรือ monkeypatch `uat_tracker.services.sharepoint_link.synced_libraries`) ห้ามอ่าน registry จริง ห้ามใช้ Excel / COM workbook สร้างด้วย `build_workbook` / `_wb` แบบ `tests/test_projects.py` ไฟล์ปลอม `L` / `F` ตามตัวอย่างใน spec

- [ ] T38: รัน test ทั้งหมด และรายงาน test เดิมที่แก้
  - ไฟล์: (ไม่มี source — แก้เฉพาะถ้า test ไม่ผ่าน)
  - ทำอะไร: `pytest -q` ทั้งหมด (test ฝั่ง Qt ต้องรันบน Windows ที่มี PySide6); ยืนยันว่า test เดิมของ projects / settings / ui ผ่านโดยไม่แก้; ห้ามลบ test เดิม ถ้าต้องแก้ต้องรายงานหัวหน้าว่าแก้ test ใดเพราะอะไร; แยกรายงาน failure ที่มีอยู่ก่อนรอบนี้ (ดูหมายเหตุ T29 / T30) ออกจาก failure ใหม่
  - AC ที่ครอบคลุม: AC-38

## ลิงก์ SharePoint ของอีกองค์กร -> `link_other_org` (04-Dec-2026) — spec/design section "2026-12-04 — ลิงก์ SharePoint ของอีกองค์กร (cross-tenant)"

> AC ในหัวข้อนี้คือ AC-X1..X13 ของ spec section 2026-12-04 test ใช้ `SyncedLibrary` ปลอม (`A`, `XL`, `FD` ตาม spec) และ `tmp_path` เป็น MountPoint ห้ามอ่าน registry จริง
> ⚠️ ก่อนเริ่ม T39: test เดิม 4 จุดจะ fail ตามพฤติกรรมใหม่ (ดู "ความเสี่ยง" ใน design section นี้) ห้ามแก้ test เดิมจนกว่าหัวหน้าจะแจ้งผลอนุมัติ

- [x] T39: resolver + exception ส่ง `link_other_org` พร้อม org / orgs
  - ไฟล์: src/uat_tracker/services/projects.py (`AttachmentDirError`, `ExcelLinkError` + docstring), src/uat_tracker/services/sharepoint_link.py (`link_tenant`, `resolve_link`, `_file_error`, `resolve_file_link`, docstring module)
  - ทำอะไร: เพิ่ม keyword-only `org: str = ""`, `orgs: str = ""` ใน constructor ทั้งสอง exception; `link_tenant(host)` (label แรก casefold ตัด `-my`); `resolve_link` เก็บ `libs` เป็น list ครั้งเดียว แล้วเมื่อไม่มี library match: ถ้ามี tenant ของ library อย่างน้อย 1 ตัว และ tenant ของลิงก์ไม่อยู่ในนั้น -> `AttachmentDirError("link_other_org", text, ..., org=..., orgs=", ".join(sorted unique))` ไม่เช่นนั้น `link_not_synced` เดิม; `_file_error(code, text, org="", orgs="")` + ข้อความ `link_other_org`; except หลัง `resolve_link` ใน `resolve_file_link` ส่ง `exc.org`, `exc.orgs` ต่อ (ห้ามเขียน literal `_file_error("link_other_org"` / `ExcelLinkError("link_other_org"`) ตาม design
  - AC ที่ครอบคลุม: AC-X1, AC-X2, AC-X3, AC-X4, AC-X5, AC-X6, AC-X7, AC-X8, AC-X9

- [x] T40: ข้อความ i18n + UI ส่ง org / orgs และรัน test ทั้งหมด
  - ไฟล์: src/uat_tracker/ui/i18n.py (`proj.att_link_other_org`, `proj.xl_link_other_org`), src/uat_tracker/ui/projects.py (`link_error_text`), src/uat_tracker/ui/screens/settings.py (`:258`, `:287`)
  - ทำอะไร: เพิ่ม 2 key EN + TH ตามร่างใน design (placeholder `{p}`, `{org}`, `{orgs}` ครบทั้งสองภาษา, มี `Add an account`, ชื่อปุ่มตามค่าจริงของ `proj.import` / `proj.relink` / `proj.att_choose`) ไม่แตะ `*_link_not_synced`; `link_error_text` และ 2 จุดใน Settings ส่ง `org=exc.org, orgs=exc.orgs` เพิ่มใน `t(...)`; รัน `pytest -q` ทั้งหมด รายงานหัวหน้าแยก failure ของ test เดิม 4 จุดที่ระบุใน design (คาดไว้แล้ว) ออกจาก failure อื่น
  - AC ที่ครอบคลุม: AC-X10, AC-X11, AC-X12, AC-X13
  - 04-Dec (developer): `pytest -q` 1082 passed / 7 failed; ทั้ง 7 fail บน HEAD เดิมด้วย (ไม่เกี่ยวกับรอบนี้): test_bugfixes t6 dashboard QVBoxLayout, test_delete_project ac16 x4 (user_version 4 != 2, ดู T20), test_ui test_progress_upload_tc_result_column, test_ui qa_sees_read_only_rows_and_no_settings; test เดิม 4 จุดแก้ตามที่หัวหน้าอนุมัติ (tenant เดียวกัน host `t-my` / snapshot ยกเว้น `proj.att_link_other_org`)
  - 04-Dec (QA): tests/test_link_other_org.py 84 test ผ่านทั้งหมด (AC-X1..X13); `pytest -q` ทั้งชุด 1166 passed / 7 failed ซึ่งเป็น 7 failure เดิมที่ไม่เกี่ยวกับงานนี้ ไม่มี failure ใหม่

- [x] T41: OneDrive ส่วนตัว (`docs.live.net`) ไม่นับเป็น tenant (X-6 จาก code review 🟡1)
  - ไฟล์: src/uat_tracker/services/sharepoint_link.py (`is_personal_host`, `_other_org_error`, docstring module)
  - ทำอะไร: host ที่ลงท้าย `docs.live.net` (case-insensitive) ไม่นับใน tenant ของ library (`orgs`) และถ้าลิงก์เป็น host แบบนี้คง `link_not_synced`; การ match path และการเรียก `synced_libraries()` ครั้งเดียวไม่เปลี่ยน; ไม่มี literal `link_other_org` ใน `ExcelLinkError(...)` / `_file_error(...)`
  - AC ที่ครอบคลุม: AC-X14, AC-X15, AC-X16, AC-X17

## `[source] excel_path` ใน config.toml ไม่บังคับ (04-Dec-2026) — spec/design section "2026-12-04 — ... [source] excel_path ใน config.toml ไม่บังคับ"

> AC ในหัวข้อนี้คือ AC-C1..C16 ของ spec section นี้ test เขียน config ลง `tmp_path` (`utf-8`) path สมมติเท่านั้น (เช่น `%USERPROFILE%/OneDrive - Contoso/Planning Progress Demo.xlsx`) ห้ามแก้ test เดิม ถ้า fail เพราะงานนี้ให้รายงานหัวหน้าก่อน (design ตรวจแล้วไม่คาดว่าจะมี)

- [x] T42: `Config.excel_path` เป็น optional + guard ทุกจุดที่ใช้ค่าเมื่อเป็น `None`
  - ไฟล์: src/uat_tracker/config.py (`Config`, `load_config`), src/uat_tracker/services/migrate_multi.py (`plan`), src/uat_tracker/services/importer.py (`run_import`), src/uat_tracker/services/sync.py (`SyncService.__init__`), src/uat_tracker/services/weekly_data.py (`:132`), src/uat_tracker/ui/main_window.py (`:229`), src/uat_tracker/ui/screens/settings.py (`:68`, `:378`, `:398`)
  - ทำอะไร: `excel_path: Path | None` **ตำแหน่งเดิม ไม่ใส่ default** (keyword / positional เดิมใช้ได้); `load_config` ไม่ raise เมื่อไม่มี key / section / ค่าว่าง -> `None`, มีค่า -> `_expand` เดิม; `plan()` raise `ProjectError` (ข้อความมี `excel_path`) เมื่อ DB เก่าและ config ไม่มีค่าทั้งคู่; `run_import` raise `ValueError` (ข้อความมี `Excel`) เป็นบรรทัดแรก ก่อนเช็ก `S_PAUSED` / `start_run` เมื่อ `source` และ `cfg.excel_path` เป็น `None`; `SyncService.__init__` raise `ValueError` เช่นกัน; weekly_data / main_window / settings ใช้ `""` แทน `None` และ Save ช่องว่างไม่บันทึก ตามข้อความใน design; ไม่แตะ `apply_overrides` / `projects.project_config` / `test_progress.py` / `cli_project.py` (พฤติกรรมเดิมครอบ AC-C3, AC-C4, AC-C8 อยู่แล้ว — ยืนยันด้วย test)
  - AC ที่ครอบคลุม: AC-C1, AC-C2, AC-C3, AC-C4, AC-C6, AC-C7, AC-C8, AC-C9, AC-C10, AC-C11, AC-C12

- [x] T43: config.example.toml + เอกสาร และรัน test ทั้งหมด
  - ไฟล์: config.example.toml (`[source]`), packaging/อ่านก่อนใช้งาน.txt (บรรทัด 6, ขั้นตอนที่ 2), README.md (`:21`)
  - ทำอะไร: คงหัว `[source]` บรรทัด `excel_path` เป็นคอมเมนต์ + คำอธิบาย EN ตามร่างใน design (มี `Relink`, `migrat`, placeholder `<Company>`); read-me ขั้นตอนที่ 2 เหลือ `[alerts] pmo_email` + บอกว่าไฟล์ Excel ของโปรเจกต์เลือกในแอป ("นำเข้าไฟล์ Excel" / Relink) ไม่มี `excel_path` ในขั้นตอนที่ต้องแก้; README `:21` เลิกระบุ "workbook path" และบอกว่า `[source] excel_path` ใช้เฉพาะ `project migrate` (ระวัง `test_readme_no_old_words`); ไม่มีชื่อองค์กร / คน / อีเมลจริง; รัน `pytest -q` ทั้งหมด แยกรายงาน failure เดิม 7 ตัว (ดูหมายเหตุ T40) ออกจาก failure ใหม่
  - AC ที่ครอบคลุม: AC-C5, AC-C13, AC-C14, AC-C15, AC-C16

## config.toml สั้นลง เหลือแค่ค่าที่ต้องแก้ (04-Dec-2026) — spec/design section "2026-12-04 — ... config.toml สั้นลง"

> AC ในหัวข้อนี้คือ AC-K1..K13 ของ spec section นี้ **ไม่แก้ source code** (`config.py`, `build.ps1` ไม่แตะ) ห้ามแก้ test เดิม ถ้า fail เพราะงานนี้ให้รายงานหัวหน้าก่อน ชื่อ / อีเมล / path สมมติเท่านั้น (`<Company>`, `Contoso`, `pmo@example.com`)

- [x] T44: `config.full.example.toml` (ใหม่) + `config.example.toml` แบบสั้น
  - ไฟล์: config.full.example.toml (ใหม่, root), config.example.toml, tests/test_short_config.py (ใหม่ — qa-tester)
  - ทำอะไร: (1) **ก่อน** เขียนทับ copy `config.example.toml` จาก working tree ปัจจุบัน (67 บรรทัด หลัง T43 — ห้ามใช้ `git show HEAD:` เพราะ T43 ยังไม่ commit) เป็น `config.full.example.toml` แล้วเปลี่ยนเฉพาะบรรทัด 1 เป็นหัวไฟล์อ้างอิง 2 บรรทัดตามร่างใน design (ห้ามขึ้นต้น `# Copy this file`) ที่เหลือคงทุกตัวอักษร; (2) เขียน `config.example.toml` ใหม่ตามร่างใน design (11 บรรทัด, `[alerts]` 3 key + `[source]` คอมเมนต์ `excel_path` ที่มี `Relink` / `migrat`) ASCII ไม่มี BOM; (3) test ใหม่: ไฟล์สั้น (จำนวนบรรทัด, top-level key `{"alerts", "source"}`, key ใน alerts), ไฟล์สั้น / ไฟล์ว่าง / ไฟล์ full / ไฟล์ยาวเดิมที่ฝังเป็น string ได้ `Config` เท่ากัน (`delenv("UAT_BOT_API_KEY")`), ค่า default ตาม AC-K5, section / key ของไฟล์ full, ไฟล์สั้น + `[sync] poll_s = 30`, ไฟล์ยาวเดิมที่แก้ค่ายังมีผล
  - AC ที่ครอบคลุม: AC-K1, AC-K2, AC-K3, AC-K4, AC-K5, AC-K6, AC-K7, AC-K8, AC-K9, AC-K12 (ส่วน config ทั้งสองไฟล์)

- [x] T45: เอกสาร read-me + README และรัน test ทั้งหมด
  - ไฟล์: packaging/อ่านก่อนใช้งาน.txt (บรรทัด 6, ขั้นตอนที่ 2), README.md (`:21`, `:329`), tests/test_short_config.py (เพิ่ม test เอกสาร — qa-tester)
  - ทำอะไร: read-me ตามร่างใน design (`pmo_email`, `send_account` ถ้า Outlook หลายบัญชี, ค่าอื่นใช้ `ค่าเริ่มต้น`, ค่าขั้นสูงติดต่อผู้ดูแลระบบ; คง `นำเข้าไฟล์ Excel` / Relink / ข้อควรรู้ `dry_run`; ห้ามมี `  2.` / `  3.` ที่อื่น และไม่มี `excel_path`) คง encoding เดิม; README `:21` ตามร่าง (ยังมี `edit` + `config.toml` + `Relink` บรรทัดเดียวกัน, ไม่มี `data folder and date window`) และ `:329` คอลัมน์แรกเป็น `config.full.example.toml`; test: AC-K10, AC-K11, AC-K12 (read-me); รัน `pytest -q` ทั้งหมด ยืนยัน `test_optional_excel_path.py` (AC-C5, C13, C14, C15), `test_projects.py::test_clear_project_is_off_by_default`, `test_t15_template_docs.py::test_readme_no_old_words` ผ่านโดยไม่แก้; แยกรายงาน failure เดิม 7 ตัว (ดูหมายเหตุ T40) ออกจาก failure ใหม่
  - AC ที่ครอบคลุม: AC-K10, AC-K11, AC-K12 (ส่วน read-me), AC-K13

## dropdown Status ในไฟล์ Excel (3 ชีต) (04-Dec-2026) — spec/design section "2026-12-04 — dropdown Status ในไฟล์ Excel (3 ชีต)"

> AC ในหัวข้อนี้คือ AC-V1..V18 ของ spec section นี้ ข้อมูลสมมติเท่านั้น (`App-A`, `Tester One`, `pmo@example.com`) ห้ามเขียนไฟล์จริงด้วย openpyxl (ใช้เฉพาะ template / test)
> ⚠️ test เดิมที่อนุมัติให้แก้: `tests/test_projects.py:120`, `tests/test_t15_template_docs.py:68` เท่านั้น การแก้ `tests/conftest.py` (ใส่ Status DV ใน fixture โดย default) **ต้องรอหัวหน้าแจ้งผลอนุมัติ** (design ความเสี่ยงข้อ 1) — ก่อนอนุมัติ test sync เดิมจำนวนมากคาดว่าจะ fail หลัง T48 ห้ามแก้ test เดิมอื่น

- [x] T46: กฎ Status DV แหล่งเดียว + ตรวจ snapshot + template / blank form
  - ไฟล์: src/uat_tracker/excel/status_validation.py (ใหม่), src/uat_tracker/services/project_template.py (`_build_workbook`)
  - ทำอะไร: สร้าง module ตาม interface ใน design (`StatusRule`, `status_rule` อ่าน `parsing.status` ตอนเรียก + ตรวจ `,` / `;` / ความยาว < 255, `status_ref`, `new_openpyxl_dv` (list, stop, showErrorMessage, allow_blank, title `Invalid Status`, message `Choose a Status from the list: ...`, ไม่ตั้ง showDropDown), `dv_matches`, `column_ok`, `remove_column`, `set_openpyxl_status_dv`, `StatusDvCheck`, `check_snapshot` (zipfile + iterparse, `DataValidation.from_tree`, `sheetProtection`, ไม่ใช้ opener), `status_dv_message`); module นี้ห้าม import `excel/writer.py`; `_build_workbook` หาคอลัมน์ Status ด้วย `map_headers` + `SHEETS` แล้ว `set_openpyxl_status_dv` ทั้ง 3 ชีต โดย Traffic Light DV เดิมไม่เปลี่ยน; qa-tester (รอบ QA): แก้ 2 test ที่อนุมัติให้ตรวจว่า Traffic Light DV ยังอยู่แทนการตรวจว่ามีตัวเดียว
  - AC ที่ครอบคลุม: AC-V1, AC-V7, AC-V16

- [x] T47: writer — ensure Status DV ใน `ComSheet` / `OpenpyxlSheet` / `write_workbook` + `write_status_validation`
  - ไฟล์: src/uat_tracker/excel/writer.py
  - ทำอะไร: `SheetLike` + `is_protected` / `status_validation_ok` / `set_status_validation`; `ComSheet` ทำบน range `Cells(2,c):Cells(1048576,c)` เท่านั้น ผ่าน `_busy_retry`: ok-check คืน False เมื่อ Excel raise error ที่ไม่ใช่ busy, set = `Validation.Delete()` แล้ว `Validation.Add(3, 1, 1, sep.join(items))` (positional) + `IgnoreBlank` / `InCellDropdown` / `ShowError` / `ErrorTitle` / `ErrorMessage`; `sep` จาก `ws.Application.International(5)` (`XL_LIST_SEPARATOR`) fallback `","` ตามหัวข้อ "Formula1 ผ่าน COM" ใน design; `OpenpyxlSheet` ใช้ตัวช่วยจาก T46; `WriteReport.status_dv_set` / `status_dv_skipped`; `StatusDvReport` + `ensure_status_validation` (ข้ามชีตที่ครบ, protect -> skipped, error ที่ไม่ใช่ `WriterError` -> skipped ต่อชีต); `write_workbook(..., *, status_dv=True)` เรียก ensure **หลัง** `apply_writes` และ save เมื่อมี `status_dv_set` ด้วย (ไม่แก้ `apply_writes`); `write_status_validation(opener, path, sheet_defs)` validation-only ไม่ตรวจ row / ไม่เขียน App ID, except mapping + `close()` เหมือน `write_workbook`
  - AC ที่ครอบคลุม: AC-V2, AC-V3, AC-V4, AC-V5, AC-V6, AC-V13, AC-V14 (ส่วน `com_call` retry)

- [x] T48: importer บันทึกผลตรวจ + `SyncService` ซ่อมอัตโนมัติ / ensure ใน write-back
  - ไฟล์: src/uat_tracker/services/importer.py (`S_STATUS_DV`, `run_import`), src/uat_tracker/services/sync.py (`S_STATUS_DV_RETRY`, `_in_write`, `pull`, `_repair_status_dv`, `_flush`, `init_ids`, `status`); tests/conftest.py (qa-tester **หลังหัวหน้าอนุมัติเท่านั้น**: `build_workbook(..., status_dv: bool = True)` ใช้ `set_openpyxl_status_dv`)
  - ทำอะไร: `run_import` เรียก `check_snapshot` ด้วยคอลัมน์ Status จาก `read_sheets` (error -> log warning ไม่ทำให้ import fail) และ set / clear `S_STATUS_DV` ใน transaction เดียวกับ import เฉพาะเมื่อ source คือ `cfg.excel_path`; `pull()` คืนค่าเหมือนเดิมทุกกรณีและเรียก `_repair_status_dv(fresh)` เมื่อไม่ paused และ `not _in_write` (รวมกรณีไฟล์ไม่เปลี่ยน); `_repair_status_dv` ตามลำดับ 1-6 ใน design (protected -> warning ครั้งเดียวต่อ sha ไม่ retry; blocked / paused / conflict copy -> ไม่เขียน; `done_sha` กันวน; retry ตาม `retry_minutes` + alert ครั้งเดียวผ่าน `S_ERROR_ALERTED`; `SyncBusy` -> ข้าม; backup ก่อน opener; log `Status drop-down set on: ...`; read-back + ตรวจซ้ำ; ห้าม raise ออกจาก `pull()`); `_flush` / `init_ids` ตั้ง `_in_write` ระหว่างถือ lock, ต่อ `status_dv_message` ในข้อความ log เฉพาะเมื่อมี DV ถูกตั้ง / ข้าม, `init_ids` ส่ง `status_dv=not paused`; `status()` นับงานซ่อมที่ยอมแพ้เป็น `error`; ไม่มีกรณีพิเศษสำหรับ `dry_run` / demo
  - AC ที่ครอบคลุม: AC-V8, AC-V9, AC-V10, AC-V11, AC-V12, AC-V14 (ส่วน sync), AC-V15, AC-V17

- [x] T49: รัน test ทั้งหมด + ตรวจกับ Excel จริง (list separator)
  - ไฟล์: (ไม่มี source — แก้เฉพาะถ้า test ไม่ผ่าน), tests/test_status_dropdown.py (ใหม่ — qa-tester)
  - ทำอะไร: qa-tester เขียน test AC-V1..V17 ตาม "แนวทาง test" ใน design; รัน `pytest -q` ทั้งหมด ยืนยันว่า test เดิมของ writer / sync / importer ผ่านโดยไม่แก้ (ยกเว้น 2 จุดที่อนุมัติ + conftest ถ้าอนุมัติ) โดยเฉพาะ `tests/test_bugfixes.py` (fake COM write_workbook t10 / t11, `mutating_opener`), `tests/test_sync.py`, `tests/test_hardening.py`, `tests/test_excel_link.py` (สร้าง workbook เองด้วย `openpyxl.Workbook()`), `tests/test_projects.py`, `tests/test_ui_relink_link.py`, `tests/test_ui.py`, `tests/test_import.py` (idempotent) — fail ใหม่ให้รายงานหัวหน้าก่อนแก้; แยก failure เดิม 7 ตัว (ดูหมายเหตุ T40) ออกจาก failure ใหม่; **manual บน Windows + Excel จริง (ผู้ใช้ / หัวหน้าทำ ไม่ใช่ pytest):** ไฟล์ demo ที่ไม่มี DV, ตั้ง List separator ของ Region เป็น `;` แล้วสั่ง pull (เช่น `run-demo.cmd` / `sync pull`) -> dropdown ต้องมี 4 / 6 ค่าแยกกัน, sync log มี `Status drop-down set on: ...`, pull ถัดไปไม่ซ่อมซ้ำ (ไม่มี backup ใหม่); ทำซ้ำด้วย `,`; ถ้า `;` ได้รายการเดียวยาว ๆ ให้หยุดและรายงาน (design หัวข้อ Formula1)
  - AC ที่ครอบคลุม: AC-V18 (และยืนยัน AC-V13 กับ Excel จริง)

## แก้จาก Code Review 2026-12-03 (🟡 exe launcher)

- [x] T50: exe launcher — log traceback + ไม่แสดง MessageBox ใน scheduled run
  - ไฟล์: packaging/planning_progress.py (`main`, `is_scheduled`, `log_uncaught`), tests/test_launch_exe.py
  - ทำอะไร: `except Exception` ใน `main()` เรียก `logging.getLogger("uat_tracker").critical("Uncaught error", exc_info=True)` ก่อนเสมอ (ห่อ try ไม่ให้ raise ได้แม้ logging ยังไม่ setup); ถ้า argv มี `--scheduled` ไม่แสดง MessageBox แค่ log แล้วคืน 1 (Task Scheduler รอบถัดไปไม่ถูกข้าม); โหมด UI แสดง MessageBox เหมือนเดิม; `SystemExit` / `KeyboardInterrupt` ยัง re-raise

## แก้จาก Code Review 2026-12-08 (2) (🟡 ข้อ 1-2)

- [x] T51: exe launcher — fallback log เมื่อ error เกิดก่อน `logs.setup`
  - ไฟล์: packaging/planning_progress.py (`_has_real_handler`, `ensure_fallback_log`, `log_uncaught(kind)`, `main`), tests/test_launch_exe.py
  - ทำอะไร: ก่อน `critical("Uncaught error")` ถ้า logger `uat_tracker` ยังไม่มี handler จริง (ไม่นับ `NullHandler`, เดินตาม `propagate`) ให้เรียก `logs.setup(<DEFAULT_DATA_DIR ที่ expand แล้ว>, "jobs" ถ้า --scheduled ไม่งั้น "app")`; ห่อ try ทั้งหมด ถ้า setup ล้มก็ทำต่อ (ไม่ raise); พฤติกรรมเดิมคงไว้ (UI -> MessageBox, --scheduled -> ไม่มี box คืน 1, `SystemExit` / `KeyboardInterrupt` re-raise); แทน test `test_t50_no_log_setup_and_no_console_never_raises` ด้วย test T51 ที่อ่านไฟล์ log fallback จริง + กรณี setup ล้ม

- [x] T52: test `create_shortcut` ทั้งโหมด frozen / ไม่ frozen (🟡 ข้อ 3 ของ review 2026-12-03)
  - ไฟล์: tests/test_launch_exe.py (test อย่างเดียว ไม่แก้ source)
  - ทำอะไร: fake `win32com.client.Dispatch` บันทึก TargetPath / Arguments / WorkingDirectory / Description / Save; ไม่ frozen -> TargetPath = pythonw (หรือ python ถ้าไม่มี pythonw), Arguments = `-m uat_tracker --config "<abs>" ui`; frozen (exe path มีช่องว่าง) -> TargetPath = exe, Arguments = `--config "<abs>" ui`; config แบบ relative ถูก resolve เป็น absolute; ลบ `UAT Tracker.lnk` เดิม

## งานเก็บตก 2026-12-09 (test เดิมที่ fail 7 ตัว + 🟢 จาก review)

- [x] T53: test ที่ล้าสมัย 7 ตัว (baseline failure) ให้ตรงกับพฤติกรรมที่อนุมัติแล้ว
  - ไฟล์: tests/test_bugfixes.py, tests/test_delete_project.py, tests/test_ui.py (test อย่างเดียว ไม่แก้ source)
  - ทำอะไร: T6 dashboard `QVBoxLayout` ถูกใช้จริงอีกครั้งใน f131255 (รายการแอปที่ยังไม่ครบ) -> เอาออกจากรายการ UNUSED (test "ทุก import ถูกใช้" ยังคุมอยู่); AC-16 x4 ตรวจ `user_version == เลข migration ล่าสุด` แทน 2 ตายตัว (spec AC-41 อนุญาต); test_ui: คอลัมน์ Upload TC/Result ย้ายไป index 10 (เพิ่มคอลัมน์ Status ที่ 8, f131255) และอัปโหลดใช้ `getOpenFileNames` (spec "การเปลี่ยนแปลงตามคำขอผู้ใช้ 2026-11-25")

- [x] T54: `schtasks` ไม่เด้ง console จาก GUI (🟢)
  - ไฟล์: src/uat_tracker/services/scheduler.py, tests/test_scheduler_no_window.py (ใหม่)
  - ทำอะไร: ทุก `subprocess.run(["schtasks", ...])` ส่ง `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`

- [x] T55: build.ps1 — read-me ต้องมี .txt เดียวใน packaging/, pin PyInstaller, comment/indent (🟢)
  - ไฟล์: build.ps1, requirements-build.txt (ใหม่), README.md, tests/test_build_script.py (ใหม่ ตรวจข้อความในสคริปต์เท่านั้น ไม่รัน build)
  - ทำอะไร: fail ชัดเจนถ้า `packaging/*.txt` ไม่ใช่ 1 ไฟล์พอดี; `requirements-build.txt` pin PyInstaller ตามที่ติดตั้งใน venv (build.ps1 แค่ตรวจ/เตือนเวอร์ชัน ไม่ติดตั้ง); comment `-NoBuild` + indent else block

- [x] T56: test flush ของ dropdown Status ตรวจว่า save จริงผ่าน `write_workbook` (🟢)
  - ไฟล์: tests/test_status_dropdown.py
  - ทำอะไร: `test_review_flush_on_real_excel_values_no_reset_and_no_dv_note` เขียน remark 1 เซลล์ผ่าน `write_workbook` จริง (fake COM sheet ที่เก็บค่าเซลล์ใน dict, header + DV ผ่าน `ComSheet` จริง) ตรวจว่า save 1 ครั้ง (เพราะเซลล์ ไม่ใช่ DV), close, ไม่มี Delete/Add, `status_dv_set` ว่าง
  - 09-Dec (developer): `pytest -q` 1406 passed / 0 failed

## ช่วงวันที่ของโปรเจกต์ (date window) ต่อโปรเจกต์ (09-Dec-2026) — spec/design section "2026-12-09 — ... ช่วงวันที่ของโปรเจกต์ (date window) ..."

> AC ในหัวข้อนี้คือ AC-W1..W24 ของ spec section นี้ ผู้ใช้อนุมัติ Q1-Q3 ตามข้อแนะนำ test ใหม่ทั้งหมดอยู่ใน `tests/test_date_window.py` (qa-tester) ใช้ `tmp_path`, monkeypatch `uat_tracker.services.projects.now_iso` เป็นค่าคงที่ ข้อมูลสมมติเท่านั้น (`App-A`, `Tester One`, `pmo@example.com`, `<Company>`, `Contoso`) ห้ามใช้ชื่อบริษัท / คนจริง ห้ามแก้ test เดิม ยกเว้น `OLD_LONG` ใน `tests/test_short_config.py` **หลังหัวหน้าแจ้งผลอนุมัติ** (design ความเสี่ยงข้อ 1) — test เดิมอื่นที่ fail ให้รายงานหัวหน้าก่อน (design ความเสี่ยงข้อ 2-3)
> เลข T57-T59 เว้นไว้ให้งานเก็บตกที่ทำพร้อมกัน

- [x] T60: `services/date_window.py` — สูตรค่าเริ่มต้น (Create / จากวันที่) + exception นอก window
  - ไฟล์: src/uat_tracker/services/date_window.py (ใหม่), tests/test_date_window.py (ใหม่)
  - ทำอะไร: ค่าคงที่ (`SANITY`, `MIN_DATES = 10`, `CREATE_MONTHS_BEFORE/AFTER = 6/18`, `DATA_MARGIN_MONTHS = 3`, `P_LOW/P_HIGH = 5/95`, `SYSTEM_EDITOR`), `month_start`, `month_end`, `window_for_create`, `window_from_dates` (nearest-rank ด้วย integer `(p * n + 99) // 100` ห้ามใช้ float; < 10 ค่า -> สูตร Create), `OutsideWindow` mixin (`field`, `value`, `start`, `end`), `window_message` (EN, รูปแบบวันที่ `fmt` DD-Mon-YYYY, มี `window` + `Settings > Project`, ไม่มี `config.toml`), `check_in_window`; ยังไม่แตะไฟล์อื่น; test ระดับฟังก์ชัน: 2026-12-09 -> 2026-06-01..2028-06-30, 2027-08-31 -> 2027-02-01..2029-02-28, ข้ามปี / ก.พ. ปีอธิกสุรทิน, ชุดวันที่แบบ AC-W3 -> 2027-01-01..2028-06-30, ชุดแบบ AC-W4 (21 ค่า) -> 2026-05-01..2027-06-30, 9 ค่า / 0 ค่า -> สูตร Create, n ที่ float ceil ผิด (เช่น 60) ได้ rank ถูก
  - AC ที่ครอบคลุม: AC-W1, AC-W2, AC-W4, AC-W5 (ส่วนสูตร)

- [x] T61: `dates_in_workbook` — อ่านวันที่ทั้ง 3 ชีตบน copy ด้วยกติกาเดิม + sanity range
  - ไฟล์: src/uat_tracker/services/date_window.py, tests/test_date_window.py
  - ทำอะไร: `dates_in_workbook(path, header_overrides)` ตาม design: `TemporaryDirectory` + `copy_shared` -> `read_sheets` (defs `with_overrides`) -> `NORMALIZERS[name](rows, SANITY)` -> เก็บค่าจาก `fields[k]` + `fields[k + "_history"]` ของทุก `k in DATE_FIELDS` (import ภายในฟังก์ชันแบบ lazy); ไม่แตะไฟล์จริง (sha / mtime เท่าเดิม); test: workbook จาก `build_workbook` ที่มี ambiguous `10/8/2027`, bad `24/09/206`, `1/4/1900` ปน -> ไม่ถูกนับ (window จาก `window_from_dates` เท่ากับกรณีไม่มีค่าเหล่านั้น), ประวัติ `a => b` นับทั้งสองค่า, วันที่จริงของ Excel (`datetime`) นับ, header override ใช้ได้, ไฟล์ต้นฉบับไม่เปลี่ยน
  - AC ที่ครอบคลุม: AC-W7 (และส่วนอ่านไฟล์ของ AC-W3, AC-W4)

- [x] T62: ตั้ง window ตอนสร้าง / นำเข้า / migrate โปรเจกต์
  - ไฟล์: src/uat_tracker/services/projects.py (`_new_project(..., dates=())`, `create_project`, `_import_file`, `_workbook_dates` ใหม่), src/uat_tracker/services/migrate_multi.py (`insert_project` ~บรรทัด 190), tests/test_date_window.py
  - ทำอะไร: `_new_project` คำนวณ `window_from_dates(dates, date.fromisoformat(ts[:10]))` จาก `ts = now_iso()` ตัวเดียวกับ `created_at` แล้วใส่ `window_start` / `window_end` ใน dict ของ `insert_project` (transaction เดิม ไม่เพิ่ม event, detail ของ event "created" / "imported" ไม่เปลี่ยน); create ส่ง `dates=()`; `_import_file` (ครอบทั้ง `import_project` และ `import_project_link`) เรียก `_workbook_dates` หลังผ่าน validate / ชื่อซ้ำ / name — error ใด ๆ -> `log.warning` + `[]` (ไม่ทำให้ import fail); `migrate_multi` ใส่ `base.window_start/end` (ISO); test: AC-W1, W2 (ผ่าน `create_project` + `project_config`), AC-W3 (config `[rules]` 2026-08-01..2027-03-31 ไม่มีผล + import ครั้งแรกด้วย `run_import(open_project cfg)` ไม่มี review `out_of_window` และ field ไม่ `NULL`), AC-W4 (หลัง import ครั้งแรก `29/09/2028` / `1/4/1900` เข้า review, 20 ค่าปกติไม่เข้า), AC-W5 (< 10 ค่า และ 0 ค่า), AC-W6 (fake library แบบ `tests/test_excel_link.py`), AC-W8 (migrate single-file ด้วย base window 2026-08-01..2027-12-31), `_workbook_dates` ล้ม (monkeypatch raise) -> import สำเร็จ + สูตร Create
  - AC ที่ครอบคลุม: AC-W1, AC-W2, AC-W3, AC-W4, AC-W5, AC-W6, AC-W8

- [x] T63: backfill window ของโปรเจกต์เดิมใน `open_app_db` + precedence
  - ไฟล์: src/uat_tracker/services/date_window.py (`backfill_windows`), src/uat_tracker/services/projects.py (`open_app_db`), tests/test_date_window.py
  - ทำอะไร: `backfill_windows(appdb, base, now)` ตาม design (SELECT ก่อน ไม่มีแถวว่าง -> ไม่เปิด write transaction; ใน `transaction()` อ่านซ้ำ, เติมเฉพาะคอลัมน์ที่ว่างด้วย `base`, event action `"window"` editor `"system"` detail `"<start> .. <end> (migrated)"`, รวม archived); `open_app_db` เรียกหลังสร้าง `AppDb` ห่อ `try/except Exception` -> `log.warning` แล้วคืน appdb ตามปกติ; test: AC-W9 (A / B archived / C ตั้งแล้ว, config ไม่มี `[rules]`), AC-W10 (`load_config` ของ toml ที่มี `[rules]` 2026-08-01..2027-12-31), AC-W11 (เปิดครั้งที่สอง ไม่มี event ใหม่ ค่าเท่าเดิม), AC-W12 (`project_config` ได้ค่าใน app.db แม้ config `[rules]` ต่างกัน), AC-W13 (`load_config` ไฟล์ว่าง = 2026-08-01..2027-03-31 และ start > end ยัง `ValueError`), backfill raise (monkeypatch) -> `open_app_db` ไม่ raise; ยืนยันว่าเส้นทาง CLI (`cli._pick_project`) ผ่าน `open_app_db`
  - AC ที่ครอบคลุม: AC-W9, AC-W10, AC-W11, AC-W12, AC-W13

- [x] T64: error นอก window ใน edits / items / resolve (ไม่มี `config.toml`)
  - ไฟล์: src/uat_tracker/services/edits.py, src/uat_tracker/services/items.py, src/uat_tracker/services/resolve.py, tests/test_date_window.py
  - ทำอะไร: `OutsideWindowEditError(OutsideWindow, EditError)` ใน edits.py, `OutsideWindowResolveError(OutsideWindow, ResolveError)` ใน resolve.py; แทนการตรวจ 3 จุด (`edits.py:95-98`, `items._in_window`, `resolve.py:67-69`) ด้วย `check_in_window`; จุด re-wrap `except EditError -> ResolveError` ใน `resolve_conflict` คงข้อมูล window (`OutsideWindowResolveError`) ถ้าเป็น `OutsideWindow`; ลำดับการตรวจอื่นเหมือนเดิม; test: AC-W14 (`edit_item` 2027-05-10 กับ window 2026-08-01..2027-03-31 -> raise `EditError` ที่เป็น `OutsideWindow`, attr ครบ, `Settings` อยู่ใน `str(exc)`, ไม่มี `config.toml`, ค่าใน DB / pending / audit ไม่เปลี่ยน), AC-W15 (`add_task` / `add_application` / `add_defect` และ `resolve_review` แบบเดียวกัน), AC-W23 (สแกน `src/uat_tracker/services/*.py` ไม่มี `change the window in config.toml`), `tests/test_sync.py::test_dates_outside_window_refused` ยังผ่าน
  - AC ที่ครอบคลุม: AC-W14, AC-W15, AC-W23

- [x] T65: i18n 3 key + UI แสดงข้อความแปลของ error นอก window
  - ไฟล์: src/uat_tracker/ui/i18n.py, src/uat_tracker/ui/dialogs.py (`error_text` ใหม่ + 4 จุด except), src/uat_tracker/ui/screens/conflicts.py (2 จุด), src/uat_tracker/ui/screens/defects.py (1 จุด), src/uat_tracker/ui/screens/history.py (1 จุด), src/uat_tracker/ui/screens/settings.py (`proj.window_note` เปิด `wrap_text`), tests/test_date_window.py
  - ทำอะไร: เพิ่ม `proj.window_out`, `proj.window_rereading` และแก้ `proj.window_note` ตามตารางใน design (EN / TH ครบ placeholder ตรงกัน); `error_text(exc)`: `OutsideWindow` -> `t("proj.window_out", field=field_label(exc.field), date=fmt(exc.value), start=fmt(exc.start), end=fmt(exc.end))` (lazy import `field_label` จาก `screens/conflicts.py`) อื่น ๆ -> `str(exc)`; เปลี่ยน `error(self, str(exc))` เป็น `error(self, error_text(exc))` เฉพาะจุดที่ระบุใน design (ข้อความ error อื่นเหมือนเดิมทุกตัวอักษร); test: AC-W16 (TH มี `Settings`, `01-Aug-2026`, `31-Mar-2027`; EN มี `Settings > Project`; ทั้งสองไม่มี `config.toml`), AC-W17 (3 key ไม่ว่าง + placeholder เท่ากัน), error ที่ไม่ใช่ window ได้ `str(exc)` เดิม, test i18n เดิมผ่าน
  - AC ที่ครอบคลุม: AC-W16, AC-W17

- [x] T66: Settings — เปลี่ยน window แล้วอ่าน Excel ใหม่ทันที
  - ไฟล์: src/uat_tracker/services/projects.py (`reread_after_window` ใหม่), src/uat_tracker/ui/screens/settings.py (`_save`, `_reread_after_window` ใหม่), tests/test_date_window.py
  - ทำอะไร: `reread_after_window(cfg, repo, editor)` -> `None` เมื่อไม่มีไฟล์ / ไฟล์หาย / `S_PAUSED`, ไม่งั้น `run_import(cfg, repo, editor=editor)` (channel import, ไม่แก้ importer — design ยืนยันแล้วว่า re-import sha เดิมปิด review `out_of_window` เป็น `superseded` และคืนค่าวันที่); `_save`: จำ `window_changed`; ถ้าเปลี่ยน -> หลัง `reload_cfg` เรียก `_reread_after_window()` = `app.restart_sync()` แล้ว `run_in_worker(t("proj.window_rereading"), job, done, failed)` โดย job ถือ `project_repo(cfg)` + `sync_locked(cfg)`; `done` -> `info(set.saved)` + `refresh_all`; `failed` -> `error(friendly(exc))` + `refresh_all`; ไม่เปลี่ยน window -> โค้ดเดิมทุกบรรทัด (ไม่มี restart / import); test: AC-W18 service (import ด้วย 2026-08-01..2027-03-31 -> `10/05/2027` เป็น `NULL` + review open -> `set_window` 2026-08-01..2027-12-31 -> `reread_after_window` -> field = 2027-05-10, review ไม่อยู่ใน `open_reviews()`, sha ไฟล์เท่าเดิม) + AC-W18 UI (`_save` ด้วย fake app, spy `restart_sync`, `wait_for_workers()`), AC-W19 (หดเป็น ..2027-02-28 -> 2027-03-15 เป็น `NULL` + review `out_of_window` ใหม่), AC-W20 (บันทึกโดย window เท่าเดิม -> `reread_after_window` / `run_import` / `SyncService.pull` / `restart_sync` ไม่ถูกเรียก), paused / ไฟล์หาย -> คืน `None` ไม่ raise
  - AC ที่ครอบคลุม: AC-W18, AC-W19, AC-W20

- [x] T67: เอกสาร — `config.full.example.toml` และ README (รออนุมัติแก้ `OLD_LONG`)
  - ไฟล์: config.full.example.toml (คอมเมนต์ใต้ `[rules]` บรรทัด 17), README.md (บรรทัด 55), tests/test_date_window.py, tests/test_short_config.py (`OLD_LONG` บรรทัดคอมเมนต์ `[rules]` เท่านั้น — **qa-tester หลังหัวหน้าแจ้งผลอนุมัติ**)
  - ทำอะไร: แทนคอมเมนต์ตามร่างใน design (ASCII, ไม่มี BOM, มี `Settings`, ค่า `date_window_start/end` active คงเดิม) และแถว README "Date window" ตามร่าง (ไม่มี `date_window_start`, มี `Settings`); ไม่แตะ `config.example.toml` / `config.demo.toml` / `packaging/`; test: AC-W21 (คอมเมนต์ใน section `[rules]` มี `Settings`, `test_ac_k6_*` / `test_ac_k7_*` ผ่าน), AC-W22 (แถว Date window ของ README); ถ้ายังไม่ได้อนุมัติ ให้รายงานว่า `test_old_long_embedded_matches_full_reference` fail เพราะงานนี้ (คาดไว้)
  - AC ที่ครอบคลุม: AC-W21, AC-W22

- [x] T68: รัน test ทั้งหมด + ตรวจไม่ถดถอย
  - ไฟล์: (ไม่มี source — แก้เฉพาะถ้า test ไม่ผ่าน)
  - ทำอะไร: `pytest -q` ทั้งหมด; ยืนยันว่า test เดิมผ่านโดยไม่แก้ โดยเฉพาะ `tests/test_short_config.py` (AC-K1..K13 ยกเว้น `OLD_LONG` ที่อนุมัติ), `tests/test_sync.py`, `tests/test_import.py`, `tests/test_projects.py`, `tests/test_excel_link.py`, `tests/test_link_other_org.py`, `tests/test_ui_relink_link.py`, `tests/test_status_dropdown.py`, `tests/test_t15_template_docs.py`, `tests/test_optional_excel_path.py`, `tests/test_delete_project.py`, `tests/test_ui.py` (design ความเสี่ยงข้อ 2: โปรเจกต์ที่ create / import ใน test ได้ window ใหม่); หา test ของ B2 (AC-8..AC-12 section "Sync bug fixes") และรายงานว่าพบ / ผ่านหรือไม่ (design ความเสี่ยงข้อ 3); fail ใหม่ให้รายงานหัวหน้าก่อนแก้ test เดิม
  - AC ที่ครอบคลุม: AC-W24
  - 09-Dec (developer): T60-T68 done; `tests/test_date_window.py` 59 passed; full `pytest -q` 1465 passed / 0 failed (existing tests untouched except the approved `OLD_LONG` [rules] comment in tests/test_short_config.py); B2 (AC-8..AC-12 of "Sync bug fixes") tests not found by name in tests/ (design risk 3)

## แก้จาก Code Review 2026-12-09 (🟡 ข้อ 1-2) — ผู้ใช้อนุมัติแก้ทั้งสองข้อ

- [x] T69: reread หลังเปลี่ยน window ชน `SyncBusy` แล้วสั่งอ่านใหม่ไม่ได้ (🟡 ข้อ 1)
  - ไฟล์: src/uat_tracker/services/importer.py (`S_REREAD`, `request_reread`, `reread_editor`, ล้าง flag ใน `run_import`), src/uat_tracker/services/sync.py (`pull`, `_import(reread_by)`), src/uat_tracker/ui/screens/settings.py (`_reread_after_window`), src/uat_tracker/services/projects.py (docstring `reread_after_window`), src/uat_tracker/ui/i18n.py (`proj.window_reread_later`), tests/test_reread_pending.py (ใหม่), tests/test_date_window.py (assertion ของ test busy เดิม 1 บรรทัด + ชื่อ test)
  - ทำอะไร: เมื่อ window เปลี่ยน Settings เก็บ setting `sync.reread_window` = JSON `{editor, start, end}` ใน DB ของโปรเจกต์ **ก่อน** `restart_sync()`; `SyncService.pull` ถ้ามีคำขอที่ตรงกับ window ของ cfg และไฟล์มีอยู่ -> อ่านไฟล์แม้ sha เดิม ด้วย `run_import(cfg, repo, editor=<ผู้ที่บันทึก Settings>)` (channel import เหมือน reread เดิม); `run_import` ที่สำเร็จด้วย window เดียวกับคำขอ (reread ทันที / sync / Import from Excel) ล้าง flag ใน transaction เดียวกับข้อมูล; sync ที่ยังใช้ window เก่าไม่รับคำขอและไม่ล้าง; paused / ไฟล์หาย -> flag ค้างจนอ่านได้ (Import from Excel / relink); ยังทำ reread ทันทีเหมือนเดิม; `SyncBusy` -> info `proj.window_reread_later` ("จะอ่านใหม่อัตโนมัติในการซิงก์รอบถัดไป") หรือ `set.saved` ถ้า sync อ่านไปแล้ว; ไม่สลับลำดับ restart/reread (เหตุผล: ถ้า reread ก่อน restart, SyncThread เก่าที่ยังใช้ window เก่าอาจอ่านไฟล์ทับหลัง reread ทำให้วันที่กลับเป็น NULL อีก)
- [x] T70: ข้อความ TH ของ `proj.window_out` ชี้ไปเมนูภาษาไทย (🟡 ข้อ 2)
  - ไฟล์: src/uat_tracker/ui/i18n.py, tests/test_date_window_qa.py (assertion ข้อความ TH เดิม 2 จุด), tests/test_reread_pending.py
  - ทำอะไร: TH "... แก้ช่วงวันที่ได้ที่ ตั้งค่า (Settings) > โปรเจกต์" (AC-W16 ยังมี `Settings`); ตรวจ key TH ใหม่อื่น (`proj.window_note`, `proj.window_rereading`) ไม่มีการอ้างเมนู Settings

## Database Connector จากหน้า Test Progress (09-Dec-2026) — design draft อ้างอิง spec discovery/clarification 2026-12-09

> **ถูกแทน (superseded) 2026-12-09 โดย Round 22 → T78–T85 ด้านล่าง** คงรายการเดิมไว้เป็นประวัติ ห้ามเริ่มงานจาก T71–T77: T74 (import ผล export) และส่วน export / import / preview / audit ใน T75–T77 อยู่นอกขอบเขตตาม spec Round 22; ส่วนที่ยังใช้ (toolbar action, mapping, launch, security, test, เอกสาร, E2E) ย้ายไปอยู่ใน T78–T85 แล้ว

> งานในรายการนี้ยังไม่ใช่ implementation approval. T71 ต้องทำก่อนทุกงานอื่นและพิสูจน์ capability ของ Connector จากเจ้าของระบบ/เอกสาร/การทดลองที่ปลอดภัย. ถ้า preselect ไม่รองรับ ให้ขอ decision ใหม่สำหรับการเปิด Connector ปกติให้ผู้ใช้เลือกเอง; ถ้า supported launch หรือ export ทำไม่ได้ ให้หยุดและรายงาน blocker. ห้ามแต่ง API/CLI/deep link/protocol/output schema, ห้าม UI automation, ห้าม direct-write `tracker.db`, และห้ามเก็บ DB credentials ใน Planning Progress.

- [!] T71: (SUPERSEDED — ปิดโดย decision D1–D8 / Round 22) Discovery gate — ยืนยัน Connector executable/version, invocation, preselection และ export/output
  - ไฟล์: docs/spec.md (เพิ่มบันทึกผล/คำถามหลังได้รับหลักฐาน), docs/design.md (ปรับเฉพาะเมื่อมีผล discovery และยังคง version history)
  - ทำอะไร: ขอเจ้าของ Connector/IT ระบุ executable และ version พร้อมเอกสารทางการ; พิสูจน์ supported launch จาก Planning Progress, preselect Group/Script, การคงให้ผู้ใช้ตรวจและกด Run เอง, selected-app context ที่จำเป็น, และ export/output/หลักฐานผล โดยใช้ข้อมูลทดสอบที่อนุมัติ; บันทึกผู้ยืนยัน/วันที่/หลักฐาน/ข้อจำกัด. ถ้า preselect ไม่ได้แต่เปิดปกติและ export รองรับ ให้เสนอ fallback A เพื่อขอ decision ใหม่; ถ้า launch/output ไม่มีทางที่รองรับ ให้หยุด ไม่เริ่ม T72-T77 และส่ง blocker กลับหัวหน้า/ผู้ใช้. ห้ามใช้ automation จำลอง UI.
  - AC ที่ครอบคลุม: AC-I13, AC-I14, AC-I15, AC-I16, AC-I17, AC-I18, AC-I19, AC-I20, AC-I21, AC-I22, AC-I23, AC-I24, AC-I25 (เฉพาะส่วน discovery/capability; การผ่าน task ไม่ใช่อนุมัติ implementation)

- [!] T72: (SUPERSEDED — แทนโดย T78; mapping/config ตอบแล้วใน Q-H1/Q-H7, security = D5) ยืนยัน configuration, mapping และ security policy
  - ไฟล์: ยังไม่กำหนด; อาจมี config/service docs/tests หลังได้ decision
  - ทำอะไร: หลัง T71 และการยืนยัน scope จากผู้ใช้/เจ้าของ Connector ระบุชื่อ Group/Script จริง (ห้ามใช้ `SQL Script` เป็นชื่อจริง), selected application key, ผู้รับผิดชอบ mapping, output fields, source-of-truth, duplicate/conflict และตำแหน่ง/รูปแบบ export; ให้ owner/IT ยืนยัน identity, permissions, credential handling, audit fields/retention และ security policy; เสนอที่เก็บ config ที่ไม่เก็บ credential แล้วรออนุมัติก่อนสร้าง schema/config/API ภายใน
  - AC ที่ครอบคลุม: AC-I14, AC-I17, AC-I21, AC-I23, AC-I24
  - Dependency/blocker: T71 ผ่าน, decision สำหรับ fallback (ถ้าจำเป็น), ผู้ใช้/เจ้าของระบบ/IT ยืนยัน mapping/output/security และอนุมัติ implementation แยก

- [!] T73: (SUPERSEDED — แทนโดย T80, T82, T83) Toolbar launch interaction สำหรับ application row ที่เลือก
  - ไฟล์: `src/uat_tracker/ui/screens/test_progress.py`, `src/uat_tracker/ui/i18n.py`, module launcher ที่ T71/T72 ยืนยัน (ยังไม่กำหนด)
  - ทำอะไร: เพิ่ม toolbar action ในหน้า Test Progress; ทำงานเฉพาะ application row ที่เลือกหนึ่งรายการ, disabled เมื่อไม่มี selection, ส่งเฉพาะ context ที่ supported, แล้วเปิด Connector ตาม invocation ที่พิสูจน์แล้ว. ผู้ใช้ตรวจ Group/Script และกด Run เอง; action ห้ามสั่ง Run. ถ้าใช้ fallback A ต้องมี decision ใหม่ก่อนเปลี่ยนจาก B.
  - AC ที่ครอบคลุม: AC-I13, AC-I15, AC-I20, AC-I22
  - Dependency/blocker: T71 ผ่านและ T72 mapping/config ได้รับอนุมัติ; supported launch และ security policy ได้รับอนุมัติ

- [!] T74: (SUPERSEDED — นอกขอบเขต Round 22, ไม่ทำ) Import ผล export — validation, preview และ confirmation ก่อนเปลี่ยนข้อมูล
  - ไฟล์: service/import ที่เลือกหลังยืนยัน contract, UI preview/confirmation, `src/uat_tracker/ui/i18n.py`, tests ใหม่
  - ทำอะไร: รับเฉพาะ export ตาม format/path ที่ T71/T72 ยืนยัน; validate schema, identity, required fields, duplicate/conflict และค่าที่อยู่นอกกติกา; แสดง preview/errors; Cancel/ปิด dialog ไม่เปลี่ยนข้อมูล; หลังผู้ใช้ confirm เท่านั้นจึงเรียก business/service layer ที่ตรวจ role, validation, audit และ write-back. เลือกใช้ `services.edits.edit_item` หรือออกแบบ batch service หลังตรวจ mapping; ห้ามเขียน repository/`tracker.db` โดยตรง.
  - AC ที่ครอบคลุม: AC-I16, AC-I23, AC-I24
  - Dependency/blocker: T71 export/output proof และ T72 field mapping, import semantics, security policy ได้รับอนุมัติ

- [!] T75: (SUPERSEDED — audit ไม่ทำ (Q-H4), export/import นอกขอบเขต; error lifecycle + security ย้ายไป T80/T83) Audit, error/cancel lifecycle และ security enforcement
  - ไฟล์: module/service launcher/import, UI status/messages, `src/uat_tracker/ui/i18n.py`, tests ใหม่ (ระบุไฟล์หลัง contract ได้ข้อสรุป)
  - ทำอะไร: ใช้ policy ที่ owner/IT อนุมัติใน T72; บันทึก audit fields/retention และ success evidence ตามข้อมูลที่ Connector ส่งได้จริง; แยก launch failure, user cancel, export missing/invalid, import validation failure และ apply failure; ห้ามแสดง completed/success หากไม่มีหลักฐาน; บังคับใช้ identity/permissions ที่ตกลง ใช้ credential ใน Connector เท่านั้นและไม่ persist credential ใน Planning Progress; บันทึกข้อมูลอ่อนไหวให้น้อยที่สุด.
  - AC ที่ครอบคลุม: AC-I16, AC-I17, AC-I24
  - Dependency/blocker: T71-T74 ผ่านและ contract คงที่; security owner/IT อนุมัติใน T72

- [!] T76: (SUPERSEDED — preview/import นอกขอบเขต; test ย้ายไปอยู่ในแต่ละ task T78–T84) Tests สำหรับ mapping, launch, preview/import, cancel/error และ security boundaries
  - ไฟล์: tests ใหม่/ที่มีอยู่ตาม module ที่อนุมัติ; QA อัปเดตสถานะในเอกสาร
  - ทำอะไร: ใช้ fake supported-launch adapter และ fixture export ที่ไม่มีข้อมูลจริง; ตรวจ selected/ไม่มี selection, ไม่สั่ง Run, mapping, invalid/duplicate/missing fields, preview ไม่เขียนก่อน confirm, cancel ไม่เปลี่ยนข้อมูล, confirm ผ่าน service validation/role/audit/write-back, error ไม่รายงาน success, ไม่มี credential/direct DB access. Qt ใช้ QApplication offscreen ตาม convention; ทดสอบ Connector/DB จริงเฉพาะ manual check ที่ owner อนุมัติและไม่ใช้ production data.
  - AC ที่ครอบคลุม: AC-I13, AC-I15, AC-I16, AC-I17, AC-I20, AC-I22, AC-I23, AC-I24
  - Dependency/blocker: T72-T75 เสร็จและ contract คงที่; implementation approval

- [!] T77: (SUPERSEDED — export/import นอกขอบเขต; เอกสาร = T84, E2E = T85) เอกสาร, build/package และ end-to-end handoff verification
  - ไฟล์: README.md, `packaging/`/build files (เฉพาะเมื่อ deployment model ที่ยืนยันต้องเปลี่ยน), tests/manual checklist
  - ทำอะไร: บันทึก prerequisite/version/configuration ที่อนุมัติ, วิธีเปิด Connector และ export/import, role/security, cancel/error recovery และ known limitations; เปลี่ยน build/package เฉพาะเมื่อ executable/resource ต้อง bundle ตามหลักฐาน; ตรวจ package clean install โดยไม่มี credential และ end-to-end ด้วย Connector รุ่นที่ระบุ โดยผู้ใช้ยังเป็นผู้กด Run เอง.
  - AC ที่ครอบคลุม: AC-I15, AC-I16, AC-I17, AC-I19, AC-I22, AC-I24, AC-I25
  - Dependency/blocker: T71-T76 ผ่าน, owner/IT ยืนยัน deployment และ security, implementation approval
  - 09-Dec (developer): T69-T70 done; tests/test_reread_pending.py 14 ใหม่; full `pytest -q` 1512 passed / 0 failed

## Addendum — 2026-12-09 — ผล Discovery T71: Database Connector

- T71 อยู่สถานะ `[!]` blocked pending user decision และการยืนยัน scope/เจ้าของงานแก้จาก owner ของ Database Connector; ผล discovery ไม่อนุมัติ implementation. T72-T77 คงสถานะ `[!]` และห้ามเริ่มงาน implementation.
- หลักฐานที่ตรวจ: README ระบุ workflow GUI (`python database_connect_gui.py`), `Run Group` และ Excel/CSV export เป็นการกระทำใน GUI; เปิดได้หน้าต่างเดียวและเปิดซ้ำยกหน้าต่างเดิม. Targeted source search ไม่พบ `sys.argv`, `argparse`, command dispatcher ใต้ `__main__` หรือ supported external preselection API.
- ข้อสรุปจำกัดเฉพาะ README และ source/repository version ที่ตรวจ: ยังไม่พบ supported launch/preselection contract; นี่ไม่ใช่ข้อพิสูจน์ว่าไม่มีวิธีภายนอกอื่นในทุกเวอร์ชัน. GUI export มีอยู่ แต่ยังไม่มี automated result contract สำหรับยืนยันผลหรือส่งผลกลับ. ไม่ได้ตรวจหรือพิมพ์ runtime SQL/profile secrets.
- ทางเลือก B: ขออนุมัติ scope/design แยกใน Database Connector repo เพื่อเพิ่ม official inter-process launch contract ที่ยกหน้าต่างเดิมขึ้นและเลือก Group/Script ที่ map แล้วให้ผู้ใช้ตรวจและกด Run เอง. ต้องมี owner approval แยกก่อนเริ่มงาน Connector.
- Manual fallback: เปิด Connector ตามปกติ; ผู้ใช้เลือก Group/Script, กด Run และ export CSV/XLSX ผ่าน GUI; จากนั้น Planning Progress รับไฟล์และแสดง preview ก่อนผู้ใช้ยืนยัน import. ยังต้องกำหนด output format, target data/field mapping, ตำแหน่งไฟล์ และ return behavior.
- คำตัดสินที่ต้องได้ก่อนเดินต่อ: เลือกทางเลือก B หรือ manual fallback, ระบุ owner/approval, และยืนยัน output format, target fields/mapping, หลักฐานผลและ return behavior. คงข้อห้าม UI automation, direct-write `tracker.db` และเก็บ credentials ใน Planning Progress.
- **(2026-12-09) ปิดแล้ว:** ผู้ใช้เลือกทางเลือก B (named-pipe contract D1–D8) — ดู Round 22 / T78–T85

## Round 22: handoff จาก Test Progress ไป Database Connector ผ่าน named pipe (09-Dec-2026) — spec/design section "2026-12-09 — Round 22 ..."

> AC = AC-H1..AC-H29 ของ spec Round 22; คำตอบ Q-H1..Q-H7 อยู่ใน design. test ทั้งหมดใช้ fakes (fake transport/connection, fake launcher, fake clock) ค่าสมมติเท่านั้น (`App-A`, `UAT-Profile`, `UAT Checks`, `Check App-A`, `tmp_path`) — ห้ามเปิด pipe จริง, spawn process จริง, ต่อ DB หรืออ่าน `config.toml` / `*.xlsx` / `*.db` จริง. ไม่มี dependency ใหม่ (ctypes / subprocess / json / uuid จาก standard library). คำสั่ง test: `pytest -q`
> ค่าที่ขึ้นกับ Connector T1 (ชื่อ pipe, read mode, timeout) อยู่ในตาราง "ส่วนที่ขึ้นกับ Connector T1" ของ design เท่านั้น

- [x] T78: Config `[connector]` — `ConnectorConfig` / `ConnectorMapping` (ไม่บังคับ)
  - ไฟล์: src/uat_tracker/config.py, tests/test_connector_config.py (ใหม่)
  - ทำอะไร: เพิ่ม dataclass `ConnectorMapping(application, profile_name, group_name, script_name)` + property `complete`, `ConnectorConfig(connector_path: Path | None = None, mappings: tuple = ())`, field `Config.connector` (default_factory) และ `_load_connector(raw, path)` เรียกใน `load_config`; อ่านเฉพาะ `connector_path` + 4 key ของ `[[connector.mapping]]` (key อื่นเพิกเฉย); `connector_path` ขยายด้วย `_expand`, ว่าง = `None`, ไม่ตรวจไฟล์ตอนโหลด; ค่า profile/group/script เก็บตามที่เขียน (ไม่ strip) ไม่ใช่ string / ไม่มี / ช่องว่างล้วน = entry ไม่ครบ (ไม่ error); `ValueError` เมื่อ `[connector]` ไม่ใช่ table, `connector_path` ไม่ใช่ string, `mapping` ไม่ใช่ array of tables, `application` ไม่มี/ว่าง หรือซ้ำหลัง `collapse(cell_text(...))`; test: ไม่มี section → `Config.connector == ConnectorConfig()` และ config เดิมโหลดได้ (`tests/test_short_config.py` ทั้งไฟล์ยังผ่าน), `%VAR%` ขยาย, ค่ามีช่องว่าง/ตัวพิมพ์ผสมเก็บตรง, entry ไม่ครบ, `password`/`host` ใน mapping และใน `[connector]` ไม่อยู่ใน dataclass (`dataclasses.fields` + `repr`), error ทุกกรณีข้างบนมีข้อความระบุ `[connector]`, `project_config` ส่งต่อ `connector`
  - AC ที่ครอบคลุม: AC-H9, AC-H28 (ส่วน config), AC-H2 (ส่วนข้อมูล entry ไม่ครบ)
  - Dependency/blocker: ไม่มี

- [x] T79: Protocol ฝั่ง client แบบ pure — mapping lookup, request, ACK
  - ไฟล์: src/uat_tracker/services/connector_handoff.py (ใหม่: `PROTOCOL_VERSION`, `VERSION_FIELD`, `ACK_STATUSES`, `MAX_ACK_BYTES`, `Outcome`, `HandoffTarget`, `lookup_key`, `find_mapping`, `target_for`, `new_request_id`, `encode_request`, `decode_ack`, `message_key`), tests/test_connector_handoff.py (ใหม่)
  - ทำอะไร: ตาม design — `target_for` คืน `None` เมื่อไม่มี/ไม่ครบ, จับคู่ application ด้วย `lookup_key` (ช่องว่าง/ตัวพิมพ์ไม่สำคัญ, ใช้ค่า `application` เต็มของ item); `encode_request` สร้าง JSON 5 field (`version=1`, `request_id`, 3 ชื่อ) เท่านั้น; `new_request_id` = `uuid4().hex`; `decode_ack` → `BAD_REPLY` ทุกกรณีผิดรูปแบบ (None, เกิน `MAX_ACK_BYTES`, UTF-8/JSON ผิด, ไม่ใช่ object, ไม่มี/ไม่รู้จัก status, id ไม่ตรง) ยกเว้น `{"request_id": null, "status": "invalid"}` → `INVALID`; test: AC-H3 (ส่งค่า exact ไม่ trim/ไม่เปลี่ยนตัวพิมพ์, 2 application คนละ mapping ได้ของตัวเอง), AC-H6 (key set พอดี 5 ตัว, ไม่มี `sql`/`query`/`run`/`auto_run`/`execute`/`action`/`password`/`host`/`port`/`user`/`dsn`), AC-H7 (id 2 ครั้งไม่ซ้ำ, ผ่าน pattern `[A-Za-z0-9_-]{1,64}`, id ไม่ตรง → `BAD_REPLY`), AC-H17 (ทุกกรณีผิดรูปแบบ), ACK 6 สถานะ map ถูก, `message_key` ครบทุก `Outcome`
  - AC ที่ครอบคลุม: AC-H3, AC-H6, AC-H7, AC-H9, AC-H17
  - Dependency/blocker: T78

- [x] T80: `hand_off()` — ลำดับต่อ pipe / launch / retry / owner SID / ACK (inject ได้ทั้งหมด)
  - ไฟล์: src/uat_tracker/services/connector_handoff.py (`HandoffTimeouts`, `HandoffResult`, `PipeNotFound`, `PipeConnectError`, `PipeConnection` / `PipeTransport` Protocol, `launcher_problem`, `launch_connector`, `default_transport` (lazy import `connector_pipe_win`; ถ้ายังไม่มี / ไม่ใช่ Windows → transport ที่ `connect` raise `PipeConnectError`), `hand_off`), tests/test_connector_handoff.py
  - ทำอะไร: ตาม "ลำดับใน `hand_off`" ของ design — ส่ง request ≤ 1 ครั้ง, launch ≤ 1 ครั้ง, ปิด connection ใน `finally`, `except Exception` → `ERROR`, log บรรทัดเดียว (request_id + outcome + launched) ไม่มีชื่อ/payload/path; `launch_connector` = `Popen([str(path)], shell=False, cwd=parent, DEVNULL x3, close_fds=True, creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP บน Windows)`; test (FakeTransport + FakeClock + launcher spy + monkeypatch `subprocess.Popen` สำหรับ `launch_connector`): AC-H11 (ต่อได้ครั้งแรก → ไม่เรียก launcher แม้มี path), AC-H12 (`PipeNotFound` + path `None` → `NO_PATH`, ไม่ launch), AC-H13 (path ไม่มีไฟล์ / ไม่ใช่ `.exe` → `PATH_NOT_FOUND`), AC-H14 (launch 1 ครั้ง argv = `[path]` เท่านั้น ไม่มีชื่อใน argv, retry จนต่อได้ก่อน deadline แล้วส่ง), AC-H15 (ไม่พร้อมจนเกิน deadline → `START_TIMEOUT`, launch 1 ครั้ง, ไม่ write), AC-H16 (launcher raise `OSError` / `PermissionError` → `LAUNCH_FAILED` ไม่ write), AC-H8 (`server_is_current_user=False` → `UNTRUSTED`, ไม่ write, ไม่ launch), `PipeConnectError` ครั้งแรก → `CONNECT_FAILED` ไม่ launch, AC-H18 (read `None` → `ACK_TIMEOUT`), read `OSError` → `BAD_REPLY`, ACK 6 แบบ → outcome ตรง ไม่มี resend (AC-H22, AC-H24 — write ครั้งเดียว), AC-H25 (หลัง ACK ไม่มี read/connect เพิ่ม), AC-H27 (`caplog` ไม่มีชื่อ Profile/Group/Script, ไม่มี JSON, ไม่มี path), exception แปลก → `ERROR` + log แค่ชื่อชนิด, AC-H10 (signature ไม่มี repo/cfg — test ระดับ service ยืนยันว่าเรียกได้โดยไม่มี repo)
  - AC ที่ครอบคลุม: AC-H8, AC-H10, AC-H11, AC-H12, AC-H13, AC-H14, AC-H15, AC-H16, AC-H18, AC-H22, AC-H24, AC-H25, AC-H27
  - Dependency/blocker: T79
  - Developer note (2026-12-11, แก้ตาม review): pipe ตอบ busy แล้วหายไป (231 → 2) = `PipeConnectError` → `CONNECT_FAILED` ไม่ launch (`connector_pipe_win._open`); `decode_ack` จับ `RecursionError` (JSON ซ้อนลึก) → `BAD_REPLY`; `connector_path` ถูก `resolve()` ก่อนตรวจ `.exe`/is_file และใช้ path ที่ resolve แล้วตอน `Popen` (`resolve_launcher`); เก็บ reference ของ `Popen` ใน `_launched` (ตัดตัวที่จบแล้ว) กัน ResourceWarning. test: `tests/test_connector_review_fixes.py`

- [x] T81: i18n key ของปุ่มและผลทุกกรณี
  - ไฟล์: src/uat_tracker/ui/i18n.py, tests/test_connector_handoff.py (หรือ tests/test_ui_connector.py)
  - ทำอะไร: เพิ่ม `tp.connector`, `tp.connector_tip`, `tp.connector_no_map`, `conn.working` และ `conn.<outcome>` ครบทุกค่าของ `Outcome` ตามตาราง i18n ใน design (EN, TH); test: ทุก `message_key(o)` มีใน i18n ทั้ง 2 ภาษา ไม่ว่าง, placeholder EN = TH (`string.Formatter().parse`), ข้อความ 6 สถานะ ACK ต่างกันทุกคู่ (ทั้ง EN และ TH), `conn.ok` ไม่มีคำว่า run สำเร็จ / "ran" / "รันแล้ว" แต่มี `Run Script`, `conn.profile_mismatch` มี `{profile}`, `set_lang("th")` / `("en")` ได้ข้อความตามภาษา, ไม่มีคำว่า `password` / `SQL:` / `{p}` ในข้อความ `conn.*`; test i18n เดิมผ่าน
  - AC ที่ครอบคลุม: AC-H19, AC-H20, AC-H21, AC-H22, AC-H23, AC-H24, AC-H26, AC-H27 (ข้อความ)
  - Dependency/blocker: T79 (`Outcome`)

- [x] T82: ปุ่ม "เปิดใน Database Connector" ในหน้า Test Progress + worker
  - ไฟล์: src/uat_tracker/ui/screens/test_progress.py, tests/test_ui_connector.py (ใหม่)
  - ทำอะไร: ตาม "UI" ของ design — `conn_btn` หลัง `form_btn` ก่อน `up_btn` ทุก role; enable จาก selection จริงของตาราง (`_selected_row_id`, ไม่ใช้ `self.selected`) + `target_for`; tooltip `tp.select` / `tp.connector_no_map` / `tp.connector_tip`; `_select` และท้าย `refresh` เรียก `_update_conn_btn`; `_open_connector` กันซ้ำด้วย `_conn_running` และรัน `hand_off(target, path, transport=default_transport())` ใน `run_in_worker(..., name="connector")`; `_connector_done` → `info` (OK) / `error` (อื่น) ด้วย `t(message_key(...), profile=, group=, script=)` ไม่เรียก `refresh_all`; `_connector_failed` → `conn.error` ไม่แสดง `str(exc)`; test (offscreen, monkeypatch `run_in_worker` / `hand_off` / `default_transport` / `info` / `error`, ctx + repo แบบ test UI เดิม, cfg ที่มี `ConnectorConfig` สมมติ): AC-H1 (ไม่มีแถวเลือก → disabled, คลิกไม่เรียก `hand_off`), AC-H2 (แถวไม่มี / ไม่ครบ mapping → disabled + tooltip มีชื่อ app, ไม่เรียก), AC-H3 (แถวที่มี mapping → `hand_off` 1 ครั้งด้วย target ของแถวนั้น), AC-H4 (สลับแถว → enabled เปลี่ยนทันที), AC-H5 (worker ที่ยังไม่จบ → คลิกซ้ำไม่เรียก `hand_off` ครั้งที่สอง, หลัง done/failed ปุ่มกลับตามแถว), ทุก role (Admin/PMO/QA/BU) เห็นและใช้ได้, AC-H10 (ทุก outcome: `load_items` / pending / ไฟล์ Excel ไม่เปลี่ยน, `refresh_all` ไม่ถูกเรียก), AC-H19–H24 แสดงข้อความ key ที่ถูกด้วยชนิดกล่องที่ถูก (OK = info, อื่น = error), สลับภาษาแล้วข้อความปุ่มเปลี่ยน, AC-H28 (cfg ไม่มี `[connector]` → หน้าเปิดได้, ปุ่ม disabled)
  - AC ที่ครอบคลุม: AC-H1, AC-H2, AC-H3, AC-H4, AC-H5, AC-H10, AC-H19, AC-H20, AC-H21, AC-H22, AC-H23, AC-H24, AC-H25, AC-H26 (สลับภาษา), AC-H28
  - Dependency/blocker: T78, T79, T80, T81
  - Developer note (2026-12-11, แก้ตาม review): `_conn_target` ตั้งค่าใน `__init__`; ถ้า `run_in_worker` raise ทันที → `_connector_failed` (reset `_conn_running`, ปุ่มกลับมา, แสดง `conn.error` ไม่แสดงรายละเอียด). test: `tests/test_ui_connector_review_fixes.py`

- [x] T83: Windows named-pipe transport (ctypes) + ตรวจ owner SID
  - ไฟล์: src/uat_tracker/services/connector_pipe_win.py (ใหม่), tests/test_connector_pipe_win.py (ใหม่)
  - ทำอะไร: ตาม "services/connector_pipe_win.py" ของ design — `WindowsPipeTransport(name_fn, sid_check, api)`, `WindowsPipeConnection`, `server_is_current_user` (fail closed), `default_pipe_name()`, `current_user_sid`, `current_session_id`; `CreateFileW` + `SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION`, `ERROR_FILE_NOT_FOUND` → `PipeNotFound`, `ERROR_PIPE_BUSY` → `WaitNamedPipeW` ภายใน timeout แล้ว `PipeConnectError`, `AllowSetForegroundWindow` best effort, read ด้วย `PeekNamedPipe` + timeout; `ctypes.windll` import แบบ lazy; test ด้วย fake `api` (ไม่เรียก WinAPI จริง, รันได้ทุก OS): map error code ทั้ง 3 แบบ, SID ตรง/ไม่ตรง/ขั้นใดล้ม → `False` และปิด handle ครบ, read timeout → `None`, broken pipe → `OSError`, เกิน `max_bytes`, `name_fn` ที่ inject ถูกใช้, ไม่มี `shell`/`subprocess` ใน module
  - AC ที่ครอบคลุม: AC-H8 (ฝั่ง transport), AC-H18 (read timeout), AC-H29
  - (2026-12-09) ผู้ใช้กำหนดชื่อ pipe / message mode / ACK แล้ว (ดู design "การตัดสินของผู้ใช้ตอน implement") — implement ด้วยค่าดังกล่าว
  - Dependency/blocker: **รอผล Connector T1 (Windows named-pipe security spike)** สำหรับชื่อ pipe (design ความเสี่ยงข้อ 1: ขอให้ชื่อไม่ขึ้นกับ `APP_DIR`), read mode/framing และ flags — โครง + SID check + test ด้วย fake ทำล่วงหน้าได้ถ้าหัวหน้าอนุมัติ แต่ค่าคงที่ต้องปรับตาม T1 ก่อนปิด task. UI (T82) ไม่ขึ้นกับ task นี้ใน test (ใช้ fake)

- [x] T84: เอกสาร README + รัน test ทั้งหมด
  - ไฟล์: README.md, (แก้ source เฉพาะถ้า test ไม่ผ่าน)
  - ทำอะไร: เพิ่มหัวข้อสั้น "Database Connector" ใน README: ปุ่มอยู่ที่ Test Progress, ตั้ง `[connector]` ใน `config.toml` (ตัวอย่างค่าสมมติตาม design, ไม่มี path จริง), ชื่อ Application ไม่สนช่องว่าง/ตัวพิมพ์ แต่ Profile/Group/Script ต้องตรงทุกตัวอักษร, rename แล้วต้องแก้ mapping, ไม่รัน SQL / ผู้ใช้กด `▶ Run Script` เอง, ไม่เก็บ credential; **ไม่แก้** `config.example.toml` / `config.full.example.toml` (design ความเสี่ยงข้อ 8); `pytest -q` ทั้งหมด — test เดิมผ่านโดยไม่แก้ (โดยเฉพาะ `tests/test_short_config.py`, test i18n, test UI เดิมของ Test Progress); grep test ใหม่ไม่มี `subprocess.Popen` จริง / `CreateFileW` จริง / `sqlite3.connect` ไปที่ DB ของ Connector; `tests/test_short_config.py::test_ac_k12_no_real_data` ผ่าน; fail ของ test เดิม → รายงานหัวหน้าก่อนแก้
  - AC ที่ครอบคลุม: AC-H28, AC-H29
  - Dependency/blocker: T78–T82 (T83 ถ้าเสร็จแล้วให้รวมในรอบนี้ด้วย)
  - QA ยืนยันหลังแก้ review (2026-12-11): T78–T84 ผ่าน — connector test 8 ไฟล์ 297 passed (`-W error::ResourceWarning`), full 1823 passed + 2 fail ของ `test_sync_b2.py` (WIP นอกขอบเขต); QA เพิ่ม `tests/test_connector_qa.py`, `tests/test_ui_connector_qa.py` (รวม 231→231→2 = CONNECT_FAILED ไม่ launch, relative `connector_path` resolve ตาม cwd, `_launched` ไม่โตไม่จำกัด, Connector ปิด pipe โดยไม่ส่ง ACK / ไม่มี ACK ใน 5 วินาที → BAD_REPLY / ACK_TIMEOUT ไม่ launch ไม่ retry ปุ่มกลับมาใช้ได้)

- [!] T85: End-to-end กับ Database Connector จริง (manual checklist)
  - ไฟล์: (ไม่มี source) — บันทึกผลใน docs/tasks.md
  - ทำอะไร: บนเครื่อง Windows ของผู้ใช้ด้วยข้อมูลทดสอบ (ไม่ใช้ production / ไม่แสดง credential): (1) Connector เปิดอยู่ → กดปุ่ม → Connector ขึ้นหน้าและเลือก Script ตาม mapping, ไม่มีอะไรรันจนผู้ใช้กด `▶ Run Script`, Planning Progress แสดง `conn.ok`; (2) Connector ปิด + `connector_path` ถูก → เปิดครั้งเดียวแล้วได้ `ok`; (3) path ไม่ตั้ง / ผิด → ข้อความให้เปิดเอง ไม่มี process ใหม่; (4) Profile ไม่ตรง / Script ไม่มี / ชื่อซ้ำ / Connector busy → ข้อความตรงสถานะ; (5) หน้าต่าง Connector ขึ้นหน้าได้จริง (design ความเสี่ยงข้อ 3); (6) ตรวจ app log มีแค่ request_id + status; (7) ข้อมูลโปรเจกต์ไม่เปลี่ยน
  - AC ที่ครอบคลุม: AC-H11, AC-H14, AC-H19–AC-H25 (ยืนยันกับของจริง), AC-H27
  - Dependency/blocker: **รอ Connector T3 (pipe listener) + T4 (ACK จาก main thread)** ซึ่งขึ้นกับ Connector T1 spike และ approval implementation ฝั่ง Connector; และ T83 ฝั่งนี้เสร็จด้วยค่าที่ตรงกับ T1/T3
