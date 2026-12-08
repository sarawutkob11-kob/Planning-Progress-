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
