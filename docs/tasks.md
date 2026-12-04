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
