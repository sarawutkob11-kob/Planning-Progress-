# Spec — uat_tracker

> หมายเหตุ: ไฟล์นี้สร้างครั้งแรกในรอบนี้ งานรอบก่อน (T1–T12) ใช้ "ต้องการ" ใน `docs/tasks.md` เป็นเกณฑ์ และผลตรวจอยู่ใน `docs/review.md` รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม
> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/spec.md`
> งานที่เสร็จแล้ว/ยกเลิกถูกตัดออก (11-Dec-2026) — Sync B1–B5, Weekly Report mail, attachment folder, blank form, cross-tenant link, optional excel_path, short config, Status dropdown, date window, Multi-PC PostgreSQL (ยกเลิก): `git show 15a97aa:docs/spec.md`

---

# 2026-11-25 — ลบโปรเจกต์ (Delete project)

> requirement ผู้ใช้: "ต้องการให้สามารถลบโปรเจคออกได้" ข้อที่ผู้ใช้ตัดสินใจแล้วอยู่ใน "การตัดสินใจของผู้ใช้" ท้าย section ข้อที่ PM ตั้งเป็นสมมติฐานไว้ทำเครื่องหมาย **(สมมติฐาน — รอยืนยัน)**

## เป้าหมาย
ตอนนี้ระบบทำได้แค่ Archive (ซ่อนไว้ ข้อมูลยังอยู่ ย้อนกลับได้) ตามนโยบายเดิม "No delete" (`services/projects.py` docstring, trigger `project_no_delete` ใน `storage/migrations_app/001_app.sql`) โปรเจกต์ที่เลิกใช้หรือสร้างผิด (เช่น โปรเจกต์ทดสอบ) จึงค้างอยู่ในรายการ Archived และในโฟลเดอร์ข้อมูลตลอดไป รอบนี้เพิ่มการลบโปรเจกต์ที่ Archive แล้วออกถาวร: เอาออกจาก `app.db` และลบโฟลเดอร์ข้อมูล `<root>/projects/<id>/` โดยทำ backup zip ก่อนเสมอ และไม่แตะไฟล์ Excel ของผู้ใช้

ผู้ได้ประโยชน์: Admin / PMO ที่ดูแลรายการโปรเจกต์บนเครื่อง ให้รายการสะอาดและไม่มีข้อมูลค้าง

## ขอบเขต (In scope)
- **D1 service** ฟังก์ชันลบโปรเจกต์ใหม่ (เช่น `services/projects.py` `delete_project(base, appdb, person, project_id, *, typed_name)` หรือไฟล์ใหม่ `services/delete_project.py` เลือกโดย architect) ที่ทำตามลำดับ: ตรวจสิทธิ์ -> ตรวจว่า Archive แล้ว -> ตรวจชื่อที่พิมพ์ -> สร้าง backup zip -> ลบ (แบบ fail safely ตาม D4) -> บันทึก event
- **D2 สิทธิ์และเงื่อนไข** เฉพาะ Admin หรือ PMO (กติกาเดียวกับ Archive คือ `require_manager`: Admin/PMO ของโปรเจกต์ใดก็ได้) ลบได้เฉพาะโปรเจกต์ที่ `archived = 1` และต้องพิมพ์ชื่อโปรเจกต์ให้ตรง (ตัดช่องว่างหน้า/หลัง เทียบแบบตรงตัว เหมือน `clear_project`)
- **D3 สิ่งที่ถูกลบ**
  - แถวของโปรเจกต์ในตาราง `project` ของ `app.db`
  - ทั้งโฟลเดอร์ `<root>/projects/<id>/` (tracker.db และไฟล์ -wal/-shm, attachments, snapshots, previews, backups ของ workbook ที่อยู่ในโฟลเดอร์นี้ และไฟล์อื่นทั้งหมดในโฟลเดอร์)
- **D3a สิ่งที่ไม่ถูกลบ / ไม่ถูกแตะ**
  - ไฟล์ Excel ของโปรเจกต์ (`excel_path`) ห้ามเปิด อ่าน เขียน ย้าย หรือลบ
  - แถวเดิมใน `project_event` ของโปรเจกต์นั้น (ประวัติเก็บไว้) **(สมมติฐาน — รอยืนยัน)**
  - ไฟล์ log กลาง `<root>/logs/*.log`, `<root>/clear-project.log`, `<root>/clear-backups/` (backup จาก Clear project data ของโปรเจกต์นั้นที่เคยทำไว้)
  - โฟลเดอร์ workbook backup ที่ตั้งไว้นอกโฟลเดอร์โปรเจกต์ผ่าน `[sync] backup_dir` ใน config (ถ้ามี) **(สมมติฐาน — รอยืนยัน)**
  - โปรเจกต์อื่นทั้งหมด และ shared settings ใน `app.db` (holiday, PMO email, ภาษา, model)
- **D4 backup ก่อนลบ** **(สมมติฐาน — รอยืนยัน)**
  - ไฟล์ `<root>/delete-backups/<id>_<yyyymmdd-HHMMSS>.zip` (นอกโฟลเดอร์ที่ถูกลบ จึงยังอยู่หลังลบ และไม่ถูกลบอัตโนมัติ ตามนโยบาย "backup ไม่ถูกลบ")
  - เนื้อหา: `tracker.db` ที่ copy ด้วย SQLite backup API (ได้ข้อมูลที่ยังอยู่ใน -wal ด้วย เหมือน `clear_project._backup`), ไฟล์อื่นทุกไฟล์ในโฟลเดอร์โปรเจกต์ตามโครงสร้างเดิม (ยกเว้น `tracker.db`, `tracker.db-wal`, `tracker.db-shm`) และ `manifest.json` ที่มีแถว `project` เดิมทั้งแถวจาก `app.db` (id, name, excel_path, created_at, created_by, archived_at, window_start, window_end), เวลาที่ลบ และผู้ลบ
  - ถ้าสร้าง zip ไม่สำเร็จ (ดิสก์เต็ม, อ่านไฟล์ไม่ได้) ต้องหยุด ไม่ลบอะไรเลย และไม่ทิ้งไฟล์ zip ที่ไม่สมบูรณ์ไว้
- **D5 ลบแบบ fail safely** (กรณีไฟล์ถูก lock เช่น โปรเจกต์เปิดอยู่ในแอปอีกหน้าต่าง / scheduled job / Windows Explorer / OneDrive ถือไฟล์) **(สมมติฐาน — รอยืนยัน เรื่องวิธี)**
  1. ก่อนแก้ `app.db` ให้ "กัน" โฟลเดอร์ก่อน โดย rename `projects/<id>/` เป็นชื่อชั่วคราว (เช่น `projects/.deleting-<id>-<stamp>/`) ถ้า rename ไม่ได้ (ไฟล์ถูก lock / PermissionError / OSError) ให้หยุดทันที: แถวใน `app.db` ยังอยู่ครบ โฟลเดอร์ยังอยู่ชื่อเดิม ไม่มี event "deleted" แจ้ง error ที่บอกว่าไฟล์ถูกใช้งานอยู่ให้ปิดโปรแกรม/หน้าต่างอื่นแล้วลองใหม่ และบอก path ของ backup zip ที่สร้างไว้แล้ว (zip นี้เก็บไว้ ไม่ลบ)
  2. ลบแถว `project` และเพิ่ม event "deleted" ใน transaction เดียวของ `app.db` ถ้า transaction ล้มเหลว ให้ rename โฟลเดอร์กลับเป็นชื่อเดิม แล้วแจ้ง error
  3. ลบโฟลเดอร์ชั่วคราวทิ้ง ถ้าลบได้ไม่หมด (ไฟล์บางไฟล์ถูก lock) ถือว่าการลบโปรเจกต์สำเร็จแล้ว (`app.db` ไม่มีโปรเจกต์นี้) แต่ต้องแจ้งผู้ใช้ว่าเหลือโฟลเดอร์ใดค้างอยู่ให้ลบเองภายหลัง และบันทึก warning ลง file log
  4. ถ้าไม่มีโฟลเดอร์ `projects/<id>/` อยู่เลย (เคยถูกลบด้วยมือ) ยังลบแถวใน `app.db` ได้ backup zip มีแค่ `manifest.json`
- **D6 DB migration** เพิ่ม `storage/migrations_app/002_*.sql` ที่ drop trigger `project_no_delete` แล้วสร้าง trigger ใหม่ที่ยอม DELETE เฉพาะแถวที่ `archived = 1` (แถวที่ยังไม่ Archive ยัง abort) เป็นการกันชั้นที่สองนอกเหนือจาก service **(สมมติฐาน — รอยืนยัน)** ห้ามแก้ไฟล์ `001_app.sql` เดิม และแก้คอมเมนต์ "never deleted" ในจุดที่เกี่ยวข้องให้ตรงพฤติกรรมใหม่
- **D7 event** เพิ่มแถว `project_event` action `"deleted"` ที่มี `project_id`, `editor` และ `detail` ประกอบด้วยชื่อโปรเจกต์, `excel_path` และ path ของ backup zip แถว event เก่าของโปรเจกต์นั้นเก็บไว้ทั้งหมด **(สมมติฐาน — รอยืนยัน)**
- **D8 id ไม่ถูกใช้ซ้ำ** `appdb.next_project_id()` ปัจจุบันนับจาก max ของ id ที่อยู่ในตาราง `project` เท่านั้น ถ้าลบโปรเจกต์ที่ id สูงสุด id นั้นจะถูกใช้ซ้ำกับโปรเจกต์ใหม่ ทำให้ event เก่า, ชื่อ backup zip และ clear-backups ปนกับโปรเจกต์ใหม่ ต้องแก้ให้ id ใหม่มากกว่า id ที่เคยใช้ทั้งหมด (เช่น นับจาก `project` + `project_event` ด้วย) **(สมมติฐาน — รอยืนยัน)**
- **D9 ชื่อไฟล์ว่างให้ใช้ใหม่** หลังลบ ชื่อไฟล์ Excel ของโปรเจกต์ที่ลบไม่ถูกนับใน `duplicate_reason` / `import_project` / `relink` อีก (เป็นผลจากการเอาแถวออกจาก `app.db` อยู่แล้ว) จึง import ไฟล์ Excel เดิมเป็นโปรเจกต์ใหม่ได้ ส่วน create ด้วยชื่อเดิมในโฟลเดอร์เดิมยังถูกบล็อกตามกติกาเดิม เพราะไฟล์ Excel ยังอยู่ในโฟลเดอร์นั้น
- **D10 UI (Settings)** ในการ์ดโปรเจกต์ของหน้า Settings (`ui/screens/settings.py` ส่วนรายการ "Archived projects" ข้างปุ่ม "Restore selected") เพิ่มปุ่มสีแดง (ใช้ `DANGER_QSS`) "ลบโปรเจกต์ที่เลือกถาวร" / "Delete selected permanently" แสดงเฉพาะ manager และเฉพาะเมื่อมีรายการ Archived กดแล้วเปิด dialog แบบเดียวกับ `ClearProjectDialog` (`ui/projects.py`):
  - บอกชื่อโปรเจกต์ สิ่งที่จะถูกลบ (D3) สิ่งที่ไม่ถูกแตะ โดยเฉพาะไฟล์ Excel (D3a) และที่เก็บ backup zip (D4)
  - ช่องพิมพ์ชื่อโปรเจกต์ ปุ่มลบสีแดง enable เฉพาะเมื่อชื่อที่พิมพ์ตรง
  - สำเร็จ: แสดง path ของ backup zip (และโฟลเดอร์ที่ค้าง ถ้ามีตาม D5 ข้อ 3) แล้วรายการ Archived ใน Settings ถูก refresh โปรเจกต์ที่ลบหายจากรายการ
  - ไม่สำเร็จ: แสดง error ตาม D5 และรายการไม่เปลี่ยน
  - ไม่มีรายการที่เลือก: ไม่ทำอะไร (เหมือน `_unarchive`)
  - ข้อความทั้งหมดอยู่ใน `ui/i18n.py` ทั้ง EN และ TH
  - ไม่ผูกกับ feature flag `enable_clear_project` (ฟีเจอร์ลบโปรเจกต์ใช้ได้ตลอดสำหรับ manager) **(สมมติฐาน — รอยืนยัน)**
- **D11 CLI** `project delete <project> --confirm-name "<ชื่อโปรเจกต์>"` ใน `cli_project.py` (`<project>` = id หรือชื่อ ตาม `find_project` เดิม) ใช้ service เดียวกับ UI ไม่มี `--confirm-name` หรือชื่อไม่ตรง -> แสดงสิ่งที่จะถูกลบ แล้วจบด้วย "NOT DONE: ..." exit code 2 โดยไม่เปลี่ยนอะไร สำเร็จ -> พิมพ์ path ของ backup zip (และโฟลเดอร์ที่ค้าง ถ้ามี) exit code 0 อัปเดต help/docstring ของ `project` ให้มี `delete` **(สมมติฐาน — รอยืนยัน เรื่องรูปแบบ flag)**
- **D12 เอกสาร** แก้ docstring ของ `services/projects.py` ("Archive only ... No delete."), คอมเมนต์ใน migration ที่เกี่ยวข้อง และ README ส่วนที่อธิบาย Archive / คำสั่ง `project` ให้ตรงกับพฤติกรรมใหม่

## นอกขอบเขต (Out of scope)
- หน้าจอหรือคำสั่ง restore จาก backup zip ของการลบ (ใน zip มี `manifest.json` ไว้กู้ด้วยมือได้ถ้าจำเป็น) และไม่ดัดแปลง `project restore-clear` ให้รองรับ zip นี้
- การลบโปรเจกต์ที่ยังไม่ Archive (ต้อง Archive ก่อนเสมอ) และการลบหลายโปรเจกต์พร้อมกัน
- การลบหรือแก้ไฟล์ Excel ของโปรเจกต์ ไม่ว่ากรณีใด
- การลบ backup zip อัตโนมัติ / การกำหนดอายุ backup
- การลบ user / profile ที่อยู่เฉพาะในโปรเจกต์ที่ถูกลบออกจากที่อื่น (ข้อมูล user อยู่ใน tracker.db ของโปรเจกต์นั้นและหายไปพร้อมโฟลเดอร์)
- การเปลี่ยนกติกาสิทธิ์ของ `require_manager` หรือของ Archive / Unarchive
- การปิดโปรเจกต์ที่เปิดอยู่ในโปรแกรมหรือเครื่องอื่นให้อัตโนมัติ (ถ้าไฟล์ถูก lock ให้ fail ตาม D5)

## User stories
- **US-1** ในฐานะ Admin หรือ PMO ฉันต้องการลบโปรเจกต์ที่ Archive ไว้และไม่ใช้แล้วออกถาวร เพื่อให้รายการโปรเจกต์และโฟลเดอร์ข้อมูลไม่มีของค้าง
- **US-2** ในฐานะ Admin หรือ PMO ฉันต้องการให้ระบบบังคับพิมพ์ชื่อโปรเจกต์และทำ backup ก่อนลบ เพื่อกันการลบผิดและยังกู้ข้อมูลได้ถ้าจำเป็น
- **US-3** ในฐานะเจ้าของไฟล์ Excel ฉันต้องการมั่นใจว่าการลบโปรเจกต์ในแอปไม่แตะไฟล์ Excel ของฉันเลย
- **US-4** ในฐานะผู้ใช้ทั่วไป (ไม่ใช่ Admin/PMO) ฉันต้องไม่สามารถลบโปรเจกต์ได้ เพื่อกันข้อมูลหาย
- **US-5** ในฐานะผู้ดูแลระบบ ฉันต้องการลบโปรเจกต์ผ่าน CLI ได้ด้วยกติกาเดียวกับหน้าจอ

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest โดยใช้ `tmp_path` เป็น root, `AppDb` จริง และโปรเจกต์ที่สร้างด้วย `create_project` / `import_project` หรือ helper ใน `tests/test_projects.py` ไม่ต้องใช้ Excel จริงหรือ COM ส่วน UI ใช้ `QApplication` แบบ offscreen ตามแนวของ `tests/test_ui.py` ส่วนการจำลองไฟล์ถูก lock ใช้ monkeypatch ของฟังก์ชัน rename / rmtree ให้ raise `PermissionError`

### สิทธิ์และเงื่อนไข (D2)
- **AC-1** (สำเร็จ) Given โปรเจกต์ P ที่ Archive แล้ว, ผู้ใช้เป็น Admin หรือ PMO (ทดสอบทั้งสอง role) When เรียก service ลบ P ด้วย `typed_name` = ชื่อ P Then `appdb.get_project(P.id)` เป็น `None`, P ไม่อยู่ใน `appdb.projects(include_archived=True)` และโฟลเดอร์ `<root>/projects/<P.id>/` ไม่มีอยู่
- **AC-2** (ไม่ใช่ manager) Given ผู้ใช้ที่ไม่ได้เป็น Admin/PMO ในโปรเจกต์ใดเลย (เช่น QA) When ลบ P Then raise `ProjectError` (หรือ error class ที่ architect กำหนด) ข้อความบอกว่าไม่มีสิทธิ์ และไม่มีอะไรเปลี่ยน (แถวใน `app.db`, โฟลเดอร์, `project_event`) และไม่มี backup zip ถูกสร้าง
- **AC-3** (ยังไม่ Archive) Given P ที่ `archived = 0` When ลบ P ด้วยชื่อที่ถูก Then raise error ที่บอกว่าต้อง Archive ก่อน ไม่มีอะไรเปลี่ยนและไม่มี backup zip
- **AC-4** (ชื่อไม่ตรง) Given P ที่ Archive แล้ว When `typed_name` ไม่ตรง (เช่น ว่าง, ชื่อโปรเจกต์อื่น, ตัวพิมพ์ต่าง) Then raise error ที่บอกว่าชื่อไม่ตรง ไม่มีอะไรเปลี่ยนและไม่มี backup zip Given `typed_name` = ชื่อ P มีช่องว่างหน้า/หลัง Then ลบได้
- **AC-5** (ไม่มีโปรเจกต์นี้) Given id ที่ไม่มีใน `app.db` When ลบ Then raise error "Unknown project" และไม่มีอะไรเปลี่ยน

### Excel ไม่ถูกแตะ (D3a)
- **AC-6** Given P ที่มีไฟล์ Excel อยู่จริง (บันทึกขนาด, mtime และ hash ไว้ก่อน) และ spy ของ `openpyxl.load_workbook` / opener ของ COM / `copy_shared` When ลบ P สำเร็จ Then ไฟล์ Excel ยังอยู่ที่ path เดิม ขนาด mtime และ hash เท่าเดิม และ spy ไม่ถูกเรียกกับไฟล์นั้น
- **AC-7** Given ไฟล์ Excel ของ P อยู่**ภายใน** `<root>/projects/<P.id>/` (กรณีผิดปกติ) When ลบ P Then ไฟล์ Excel ยังไม่ถูกลบ (ทั้งการ abort พร้อม error ที่ชัดเจนก่อนเปลี่ยนอะไร หรือย้ายไฟล์ไว้ที่อื่นก่อน architect เลือกได้ แต่ห้ามลบไฟล์ Excel)

### Backup (D4)
- **AC-8** (มี zip ก่อนลบ) Given P ที่มี tracker.db ที่มีข้อมูล (เช่น task 3 แถว) และไฟล์แนบ 1 ไฟล์ When ลบ P สำเร็จ Then มีไฟล์ zip ใหม่ 1 ไฟล์ใน `<root>/delete-backups/` ชื่อขึ้นต้นด้วย `<P.id>_`, ผลลัพธ์ของ service คืน path ของ zip นี้, ใน zip มี `tracker.db` ที่เปิดด้วย sqlite ได้และมี task 3 แถว, มีไฟล์แนบตาม path เดิม และมี `manifest.json` ที่มี `id`, `name`, `excel_path` ของ P และชื่อผู้ลบ
- **AC-9** (zip สร้างก่อนลบจริง) Given spy ที่บันทึกลำดับการเรียก When ลบ P Then zip ถูกสร้างเสร็จ (ปิดไฟล์แล้ว) ก่อนที่โฟลเดอร์จะถูก rename/ลบ และก่อนที่แถวใน `app.db` จะถูกลบ
- **AC-10** (backup ล้มเหลว -> ไม่ลบ) Given การสร้าง zip raise `OSError` (monkeypatch) When ลบ P Then error ถูกส่งออก, แถวของ P ยังอยู่ใน `app.db`, โฟลเดอร์ของ P ยังอยู่ครบ, ไม่มี event "deleted" และไม่มีไฟล์ zip ที่ไม่สมบูรณ์เหลือใน `delete-backups/`
- **AC-11** (zip รอดหลังลบ) Given ลบ P สำเร็จ When ตรวจ `<root>/delete-backups/` Then zip ยังอยู่ และ zip ไม่อยู่ภายใต้ `<root>/projects/`

### Fail safely (D5)
- **AC-12** (โฟลเดอร์ถูก lock -> ไม่ลบอะไร) Given การ rename โฟลเดอร์ของ P raise `PermissionError` When ลบ P Then error ที่ส่งออกบอกว่าไฟล์ถูกใช้งานอยู่และมี path ของ backup zip, แถวของ P ยังอยู่ใน `app.db` (ยัง `archived = 1`), โฟลเดอร์ของ P ยังอยู่ชื่อเดิมและไฟล์ครบ, ไม่มี event "deleted", และ backup zip ที่สร้างแล้วยังอยู่
- **AC-13** (app.db ล้มเหลว -> คืนโฟลเดอร์) Given rename โฟลเดอร์สำเร็จแต่การลบแถวใน `app.db` ล้มเหลว (เช่น monkeypatch ให้ transaction raise `sqlite3.OperationalError("database is locked")`) When ลบ P Then error ถูกส่งออก, แถวของ P ยังอยู่, โฟลเดอร์ถูก rename กลับเป็น `<root>/projects/<P.id>/` และไฟล์ครบ, ไม่มี event "deleted"
- **AC-14** (ลบโฟลเดอร์ได้ไม่หมด) Given app.db ถูกอัปเดตสำเร็จแต่การลบโฟลเดอร์ชั่วคราว raise `PermissionError` When ลบ P Then service ไม่ raise, ผลลัพธ์บอก path ของโฟลเดอร์ที่ค้าง, P ไม่อยู่ใน `app.db`, มี event "deleted", มี warning ลง file log (ตรวจด้วย `caplog`) และโฟลเดอร์ที่ค้างไม่ได้ชื่อ `projects/<P.id>` (ไม่ชนกับโปรเจกต์ใหม่)
- **AC-15** (ไม่มีโฟลเดอร์) Given P ที่ Archive แล้วแต่ไม่มีโฟลเดอร์ `projects/<P.id>/` When ลบ P Then ลบสำเร็จ แถวหายจาก `app.db`, มี event "deleted" และ backup zip มี `manifest.json`

### DB migration (D6)
- **AC-16** Given `app.db` เวอร์ชันเดิม (`user_version = 1` ที่มี trigger `project_no_delete`) ที่มีโปรเจกต์อยู่ When เปิดด้วย `AppDb` Then migration ใหม่ทำงาน `user_version` เพิ่มขึ้น และข้อมูลโปรเจกต์เดิมทั้งหมดอยู่ครบ
- **AC-17** Given `app.db` หลัง migration When `DELETE FROM project WHERE id=?` ตรงๆ กับแถวที่ `archived = 0` Then sqlite abort (raise `sqlite3.IntegrityError` หรือ error จาก trigger) และแถวยังอยู่ Given แถวที่ `archived = 1` Then ลบได้

### Event และ id (D7, D8)
- **AC-18** (event) Given P มี event เดิม (created, archived) When ลบ P สำเร็จ Then `appdb.events(P.id)` ยังมี event เดิมทั้งหมด และมี event ล่าสุด action `"deleted"`, editor = ผู้ลบ, detail มีชื่อ P, `excel_path` ของ P และ path ของ backup zip
- **AC-19** (id ไม่ซ้ำ) Given มีโปรเจกต์ p001, p002 แล้วลบ p002 (id สูงสุด) When สร้างโปรเจกต์ใหม่ Then id ใหม่คือ p003 (ไม่ใช่ p002) และ `appdb.events("p003")` ไม่มี event ของโปรเจกต์ที่ถูกลบ

### ชื่อไฟล์ว่าง (D9)
- **AC-20** Given P ที่ import จากไฟล์ `X.xlsx` ถูกลบแล้ว When `import_project` ไฟล์ `X.xlsx` เดิมอีกครั้ง Then import สำเร็จเป็นโปรเจกต์ใหม่ (id ใหม่) และ `duplicate_reason` ไม่อ้างถึงโปรเจกต์ที่ถูกลบ
- **AC-21** Given P ที่สร้างด้วย `create_project` ชื่อ N ในโฟลเดอร์ F ถูกลบแล้ว (ไฟล์ Excel ยังอยู่ใน F) When `create_project` ชื่อ N ในโฟลเดอร์ F Then ยังถูกบล็อกด้วยเหตุผล "already exists in" F (ไม่ใช่เพราะโปรเจกต์ที่ถูกลบ) When `preview_create` ชื่อ N ในโฟลเดอร์อื่น Then ไม่มีปัญหา

### ไม่กระทบโปรเจกต์อื่น
- **AC-22** Given โปรเจกต์ Q (ไม่ Archive) และ R (Archive) อยู่คู่กับ P When ลบ P Then แถว, โฟลเดอร์, tracker.db และไฟล์ Excel ของ Q และ R ไม่เปลี่ยน และ shared settings ใน `app.db` (เช่น `settings.pmo_email`) ไม่เปลี่ยน

### UI (D10)
- **AC-23** (ปุ่มแสดงเมื่อควร) Given manager และมีโปรเจกต์ Archived When เปิดหน้า Settings Then มีปุ่ม Delete (ข้อความจาก `t()`) ใต้รายการ Archived ใช้สไตล์ `DANGER_QSS` Given ผู้ใช้ไม่ใช่ manager หรือไม่มีโปรเจกต์ Archived Then ไม่มีปุ่มนี้
- **AC-24** (dialog ต้องพิมพ์ชื่อ) Given เลือกโปรเจกต์ P ในรายการ Archived แล้วกดปุ่ม Delete When dialog เปิด Then ปุ่มลบใน dialog disabled, ข้อความใน dialog มีชื่อ P และบอกว่าไฟล์ Excel ไม่ถูกแตะ When พิมพ์ชื่อผิด Then ยัง disabled When พิมพ์ชื่อ P ถูก Then enabled
- **AC-25** (สำเร็จ) Given dialog ที่พิมพ์ชื่อถูก When กดลบ Then service ถูกเรียกกับ P, ผู้ใช้เห็นข้อความที่มี path ของ backup zip และหลังปิดข้อความ รายการ Archived ใน Settings ไม่มี P
- **AC-26** (ล้มเหลว) Given service raise error (เช่น ไฟล์ถูก lock) When กดลบ Then แสดง error ผ่าน `error()` และรายการ Archived ยังมี P
- **AC-27** (ไม่ได้เลือก) Given ไม่มีแถวที่เลือก When กดปุ่ม Delete Then ไม่เปิด dialog และไม่เรียก service
- **AC-28** (i18n) Given ทุก key ใหม่ที่ใช้ในฟีเจอร์นี้ When ตรวจ `ui/i18n.py` Then มีทั้งข้อความ EN และ TH ที่ไม่ว่าง

### CLI (D11)
- **AC-29** (สำเร็จ) Given P Archive แล้ว และ profile บนเครื่องเป็น Admin/PMO When รัน `project delete <P.id> --confirm-name "<ชื่อ P>"` (และด้วยชื่อแทน id) Then exit code 0, output มี path ของ backup zip และ P ไม่อยู่ใน `app.db`
- **AC-30** (ไม่ยืนยัน / ยืนยันผิด) Given P Archive แล้ว When รัน `project delete <P.id>` โดยไม่มี `--confirm-name` หรือชื่อไม่ตรง Then exit code 2, output ขึ้นต้นด้วย "NOT DONE:" และไม่มีอะไรเปลี่ยน (รวมถึงไม่มี backup zip)
- **AC-31** (เงื่อนไขอื่น) Given P ยังไม่ Archive / ผู้ใช้ไม่ใช่ manager / ไม่มี profile / project ไม่มีอยู่ When รัน `project delete` Then exit code ไม่ใช่ 0 ตามแบบคำสั่งอื่นใน `cli_project.py` (2 สำหรับ NOT DONE และ Unknown project, 3 สำหรับไม่มี profile) และไม่มีอะไรเปลี่ยน
- **AC-32** `project list` หลังลบ P ไม่แสดง P

### ทั่วไป
- **AC-33** `pytest -q` ผ่านทั้งหมด test เดิมที่ตรวจว่า "ลบโปรเจกต์ไม่ได้" (ถ้ามี เช่น test ที่ยิง `DELETE FROM project` แล้วคาดว่า abort) ต้องปรับให้ตรงกับ AC-17 ห้ามลบ test ทิ้ง และต้องรายงานหัวหน้าว่าแก้ test ใด

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PySide6, SQLite, PEP 8, type hints, pytest
- นโยบายเดิม "No delete" (approved 10-Nov-2026) ถูกเปลี่ยนโดยผู้ใช้ในรอบนี้ เฉพาะโปรเจกต์ที่ Archive แล้ว
- `project_event` ไม่มี foreign key ไปที่ `project` จึงเก็บ event เดิมได้โดยไม่ต้องแก้ schema
- log ไฟล์ของแอปอยู่ที่ `<root>/logs/` (ใช้ร่วมกันทุกโปรเจกต์) ไม่ได้อยู่ใน `projects/<id>/` "logs" ของโปรเจกต์ในที่นี้คือตาราง log ใน tracker.db (sync_event, email_log, job_run ฯลฯ) ซึ่งหายไปพร้อม tracker.db และอยู่ใน backup zip
- โปรเจกต์ที่ Archive แล้วไม่ถูกเปิดเป็นโปรเจกต์ปัจจุบันในแอป (`open_best` เลือกจากโปรเจกต์ที่ไม่ Archive) แต่ทุกจุดที่เปิด tracker.db ของโปรเจกต์ชั่วคราว (`_with_repo` เช่น `role_in`, `can_manage`, `find_person`) ต้องปิด connection ก่อนลบ ถ้า service เองเปิด tracker.db (เช่น ตรวจสิทธิ์ หรือทำ backup) ต้องปิดก่อนขั้น rename ตาม D5
- หลังลบ ถ้าโปรเจกต์ที่ลบเป็นที่เดียวที่ผู้ใช้เป็น Admin/PMO ผู้ใช้จะเสียสิทธิ์ manager (ตาม `can_manage` เดิม) และถ้าลบจนไม่เหลือโปรเจกต์เลย ระบบกลับไปเป็นสถานะ first use (ทุกคนจัดการได้) ซึ่งเป็นพฤติกรรมของกติกาเดิม ไม่ต้องแก้
- `last_project` ใน profile ที่ชี้ไปยังโปรเจกต์ที่ลบไม่ต้องล้าง เพราะ `open_best` / `cli.py` ข้ามไปเองเมื่อหาไม่เจอ (ต้องไม่ error)
- ถ้าทุกโปรเจกต์ถูก Archive จนเข้าหน้า Settings ไม่ได้ ให้ใช้ CLI `project delete` แทน (ไม่ต้องเพิ่มทางเข้า UI ใหม่)
- ขนาด backup zip อาจใหญ่ถ้าโฟลเดอร์ `backups` มี workbook backup จำนวนมาก ยอมรับได้
- รายละเอียดทางเทคนิค (ชื่อฟังก์ชัน, ที่อยู่ของ service, error class, รูปแบบผลลัพธ์) เป็นหน้าที่ architect ตราบที่ผ่าน AC

### สรุปสมมติฐานที่รอผู้ใช้ยืนยัน
- **A1** backup zip เก็บที่ `<root>/delete-backups/<id>_<stamp>.zip` อยู่นอกโฟลเดอร์ที่ถูกลบ เก็บถาวรไม่ลบอัตโนมัติ (D4)
- **A2** เก็บ event เดิมของโปรเจกต์ใน `project_event` และเพิ่ม event "deleted" (D7)
- **A3** migration ใหม่ `002` แทน trigger เดิมด้วย trigger ที่ยอมลบเฉพาะแถว `archived = 1` (D6)
- **A4** วิธี fail safely: สร้าง zip -> rename โฟลเดอร์ -> ลบแถว app.db -> ลบโฟลเดอร์ ถ้า rename ไม่ได้ไม่ลบอะไร ถ้าลบโฟลเดอร์ได้ไม่หมดถือว่าลบสำเร็จแต่แจ้งโฟลเดอร์ที่ค้าง (D5)
- **A5** id โปรเจกต์ไม่ถูกใช้ซ้ำหลังลบ (D8)
- **A6** ฟีเจอร์ลบไม่ผูกกับ feature flag `enable_clear_project` (D10)
- **A7** CLI ใช้ `--confirm-name "<ชื่อ>"` แทนการพิมพ์ชื่อแบบ interactive (D11)
- **A8** workbook backup ที่ตั้งไว้นอกโฟลเดอร์โปรเจกต์ผ่าน `[sync] backup_dir` ไม่ถูกลบและไม่อยู่ใน zip (D3a)

## การตัดสินใจของผู้ใช้ (2026-11-25)
- ลบอะไร: เอาโปรเจกต์ออกจาก `app.db` และลบโฟลเดอร์ `projects/<id>/` (tracker.db, attachments, logs) ห้ามแตะไฟล์ Excel ทำ backup zip ก่อนลบ -> D3, D3a, D4, AC-1, AC-6 ถึง AC-11
- ใครและเมื่อไร: เฉพาะ Admin หรือ PMO (กติกาเดียวกับ Archive) เฉพาะโปรเจกต์ที่ Archive แล้ว ต้องพิมพ์ชื่อโปรเจกต์ยืนยัน (แบบ Clear project data) -> D2, AC-1 ถึง AC-4
- ที่ไหน: หน้า Settings (ข้างรายการ Archived projects) และ CLI `project delete` -> D10, D11, AC-23 ถึง AC-32

## คำถามที่ยังไม่มีคำตอบ
- ขอให้ผู้ใช้ยืนยันสมมติฐาน A1 ถึง A8 ด้านบน (ถ้าไม่ตอบ ใช้ตามที่เขียนไว้)

---

# 2026-11-26 — นำเข้า / เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์ SharePoint (Import Excel from SharePoint)

> requirement ผู้ใช้: "ต้องให้สามารถ Import Excel จาก share point ได้"
> การตัดสินใจที่ผู้ใช้ให้มาแล้ว:
> (1) **วิธีเข้าถึง: ผ่าน OneDrive sync** แบบเดียวกับฟีเจอร์ "วางลิงก์ SharePoint" ของโฟลเดอร์ไฟล์แนบที่อนุมัติแล้ว (`services/sharepoint_link.py`): แปลงลิงก์เป็น path ในเครื่องที่ OneDrive client sync อยู่ (อ่าน registry `HKCU\Software\SyncEngines\Providers\OneDrive`) ไม่ใช้ Graph / MSAL / login จากนั้นใช้ไฟล์ `.xlsx` ในเครื่องนั้นเหมือนไฟล์ local ทุกประการ (การอ่าน import และการเขียนกลับ Excel แบบเดิมยังทำงาน)
> (2) **ขอบเขต: ทั้งสองทาง** (a) นำเข้าโปรเจกต์ใหม่จากลิงก์ไฟล์ SharePoint ที่วาง (คู่กับปุ่ม "นำเข้าไฟล์ Excel" เดิม) และ (b) เปลี่ยนไฟล์ Excel ของโปรเจกต์ที่มีอยู่เป็นไฟล์จากลิงก์ SharePoint (คู่กับ Relink เดิม)
> ข้อที่ PM เสนอค่าเริ่มต้นไว้ทำเครื่องหมาย **(ข้อเสนอ — รอยืนยัน)** และสรุปไว้ท้าย section (E1 ถึง E6)

## เป้าหมาย
ตอนนี้การนำเข้าโปรเจกต์ (`ui/projects.py` `import_project_flow` -> `services/projects.py` `import_project`) และการเปลี่ยนไฟล์ (`relink_flow` -> `relink`) รับได้แค่การเลือกไฟล์ผ่าน `QFileDialog` ผู้ใช้ที่มีแค่ลิงก์ของไฟล์ Excel บน SharePoint (ได้มาจากเมล / Teams) ต้องไปหาเองว่าไฟล์นั้นอยู่ที่ไหนในโฟลเดอร์ OneDrive ของเครื่อง ซึ่งยากและเลือกผิดไฟล์ได้ง่าย รอบนี้ให้วางลิงก์ไฟล์ SharePoint ได้โดยตรง แอปหาไฟล์ที่ OneDrive sync ไว้ในเครื่องให้ แล้วใช้ขั้นตอนนำเข้า / Relink เดิมทั้งหมด

ผู้ได้ประโยชน์: Admin / PMO ที่สร้าง (นำเข้า) โปรเจกต์ หรือย้ายโปรเจกต์ไปใช้ไฟล์ Excel บน SharePoint ของทีม

## ขอบเขต (In scope)
- **E-1 การแปลงลิงก์ไฟล์เป็น path ในเครื่อง** ฟังก์ชันใหม่ (เช่น `resolve_file_link(link) -> Path` ใน `services/sharepoint_link.py` หรือ `services/projects.py` ชื่อจริง architect เลือก) ที่ใช้กลไกเดิมของ `sharepoint_link.py` (`clean_link`, `link_location`, การจับคู่ library ด้วย `UrlNamespace` ที่เป็น prefix ยาวที่สุด, `MountPoint` + ส่วนที่เหลือของ path, ห้าม `.` / `..`) และรับรายการ library แบบ inject ได้ (เหมือน `resolve_link(link, libraries)`) เพื่อให้ test ไม่ต้องอ่าน registry จริง
- **E-2 รูปแบบลิงก์ไฟล์ที่รับ** (query อื่นที่ไม่ใช่ `id` / `RootFolder` เช่น `?web=1`, `?d=...&csf=1&web=1&e=...` ไม่มีผล)
  1. **path ตรง** `https://<t>.sharepoint.com/sites/<Team>/Shared%20Documents/UAT/File.xlsx` (รวมแบบที่มี `?web=1` จาก Excel desktop: File > Info > Copy path และแบบที่มีช่องว่างไม่ encode)
  2. **address bar** ที่มี `?id=` (หรือ `RootFolder=`) ชี้ไปที่ไฟล์ เช่น `.../Forms/AllItems.aspx?id=%2Fsites%2FTeam%2FShared%20Documents%2FUAT%2FFile.xlsx&parent=...` และ `.../_layouts/15/onedrive.aspx?id=%2Fpersonal%2F...%2FFile.xlsx`
  3. **ลิงก์แชร์แบบ path** `/:x:/r/<path>` (ลิงก์ "People with existing access") -> ใช้ `<path>`
- **E-3 ลิงก์ที่ไม่รับ (opaque) -> error ที่บอกวิธีได้ลิงก์ที่ใช้ได้** ลิงก์แชร์แบบ opaque (`/:x:/s/...`, `/:x:/g/...` และ `/:<kind>:/<k>/` อื่นที่ไม่ใช่ `r`) และลิงก์เปิดไฟล์ใน Office Online ที่ไม่มี path (`_layouts/15/Doc.aspx?sourcedoc=...`, `_layouts/15/WopiFrame.aspx?sourcedoc=...`) -> raise error code `link_sharing` (หรือ code ใหม่ที่ architect เลือก) ข้อความแนะนำ: ใน Excel desktop ใช้ File > Info > Copy path หรือใน SharePoint ใช้ Copy link แบบ "People with existing access" แล้ววางใหม่ **ไม่**เดาไฟล์จากพารามิเตอร์ `file=` ของ `Doc.aspx` (ไม่มี path ของโฟลเดอร์)
- **E-4 ลิงก์ต้องชี้ไฟล์ `.xlsx`** หลังแปลงลิงก์ (E-2) segment สุดท้ายต้องลงท้ายด้วย `.xlsx` (ไม่สนตัวพิมพ์) ไม่ใช่ -> error code ใหม่ (เช่น `link_not_xlsx`) **ก่อน**ตรวจ library ที่ sync (ข้อความบอกว่าลิงก์ต้องเป็นไฟล์ .xlsx ไม่ใช่โฟลเดอร์ / ไฟล์ชนิดอื่น เช่น `.xls`, `.xlsm`, `.csv`) ลิงก์โฟลเดอร์ (`/:f:/r/...`, หน้า library ที่ไม่มี `?id=`) เข้ากรณีนี้
- **E-5 ลิงก์ที่ไม่ใช่ URL http(s)** -> error code `link_invalid` (ข้อความสำหรับไฟล์ ไม่ใช่ข้อความ "โฟลเดอร์" เดิม)
- **E-6 library ไม่ได้ sync บนเครื่องนี้** (ไม่มี library ใดที่ host ตรงและ `UrlNamespace` เป็น prefix ของ path) -> error code `link_not_synced` ข้อความบอกวิธีแก้: เปิด library ใน SharePoint กด Sync (หรือ "Add shortcut to My files") รอ OneDrive sync เสร็จแล้วลองใหม่ กรณี shortcut ให้ใช้ปุ่มเลือกไฟล์เดิม ("นำเข้าไฟล์ Excel" / "เลือกไฟล์ใหม่ (Relink)…") แล้วเลือกไฟล์ใน OneDrive ของตน
- **E-7 ไฟล์ยังไม่มีในเครื่อง / หาย** path ในเครื่องที่ได้ไม่มีอยู่ (OneDrive ยัง sync ไม่เสร็จ, โฟลเดอร์ถูกตัดออกใน "Choose folders", ไฟล์ถูกลบ / ย้าย / ลิงก์พิมพ์ผิด) -> error code ใหม่ (เช่น `link_file_not_found`) ที่มี path ในเครื่อง ข้อความแนะนำให้รอ OneDrive sync / ตรวจว่าโฟลเดอร์ไม่ถูกตัดออกจากการ sync / ตรวจลิงก์ แล้วลองใหม่ path ที่มีอยู่แต่เป็นโฟลเดอร์ -> error เดียวกับ E-4
- **E-8 อ่านไฟล์ไม่ได้** ไฟล์มีอยู่ (เช่น placeholder ของ Files On-Demand) แต่การ copy / อ่านเพื่อตรวจ (`validate_workbook` -> `copy_shared`) raise `OSError` (OneDrive ดาวน์โหลดไม่ได้, offline, ไม่มีสิทธิ์) -> error ที่แปลได้ (เช่น code `link_unreadable`) ที่มี path ในเครื่อง ข้อความแนะนำให้ตรวจว่า OneDrive ทำงานและออนไลน์ แล้วลองใหม่ ไม่มี exception หลุดออกไปเป็น crash และไม่มีการบันทึกใด ๆ
- **E-9 (a) นำเข้าโปรเจกต์ใหม่จากลิงก์** service ใหม่ (เช่น `import_project_link(base, appdb, person, *, link) -> dict`) ลำดับ: ตรวจสิทธิ์ (`require_manager` เหมือน `import_project`) -> แปลงลิงก์ (E-1 ถึง E-8) -> ใช้การตรวจเดียวกับ `import_project` ทุกข้อ (`validate_workbook` กับ `header_overrides`, ชื่อไฟล์ซ้ำกับโปรเจกต์ใดก็ได้รวม Archive, ชื่อโปรเจกต์จากชื่อไฟล์ `name_from_file`) -> สร้างโปรเจกต์ด้วย `excel_path` = path ในเครื่องที่แปลงได้ (ไม่เปลี่ยนชื่อไฟล์ ไม่ copy ไฟล์) ผู้สร้างเป็น Admin ของโปรเจกต์ใหม่เหมือนเดิม ถ้าไม่ผ่านข้อใด raise `ProjectError` (หรือ subclass ที่มี code) และไม่มีโปรเจกต์ / event / user ใหม่
- **E-10 (b) เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์** service ใหม่ (เช่น `relink_link(base, appdb, person, project_id, link) -> str`) ลำดับ: ตรวจสิทธิ์ (`require_manager` เหมือน `relink`) -> มีโปรเจกต์ -> แปลงลิงก์ (E-1 ถึง E-8) -> ใช้การตรวจเดียวกับ `relink` ทุกข้อ (`validate_workbook`, ชื่อไฟล์ซ้ำกับโปรเจกต์อื่น, App ID ตรงอย่างน้อย `RELINK_MIN_MATCH` = 80%) -> บันทึก `excel_path` ใหม่ คืนข้อความสรุปเดียวกับ `relink` ถ้าไม่ผ่านข้อใด `excel_path` ไม่เปลี่ยนและไม่มี event
- **E-11 audit / event** (`project_event` ใน `app.db` แบบเดียวกับเดิม)
  - (a) action `"imported"` detail = `"existing file <path ในเครื่อง> (SharePoint: <ลิงก์ที่ clean แล้ว>)"`
  - (b) action `"relinked"` detail = `"<path เดิม> -> <path ใหม่> (<summary>) (SharePoint: <ลิงก์ที่ clean แล้ว>)"`
  - audit ใน tracker.db ของผู้สร้างเป็น Admin (`profile_created`) คงเดิม
  - การนำเข้า / Relink แบบเลือกไฟล์เดิม detail ไม่เปลี่ยน (ไม่มีข้อความ SharePoint)
- **E-12 หลังสำเร็จใช้เหมือนไฟล์ local** โปรเจกต์ที่ได้มี `excel_path` เป็น path ในเครื่องธรรมดา การอ่านครั้งแรก (`run_import` ใน worker เหมือน `import_project_flow`), sync / watcher, การเขียนกลับ Excel ผ่าน COM, backup และ banner "ไม่พบไฟล์ Excel" ทำงานแบบเดิมโดยไม่ต้องแก้
- **E-13 UI (a)** ปุ่มใหม่ "นำเข้าจากลิงก์ SharePoint…" ในที่เดียวกับปุ่ม "นำเข้าไฟล์ Excel" (`t("proj.import")`) ทั้งสองที่: sidebar ของ `MainWindow` (ใต้หรือข้าง `imp_proj_btn`, แสดงเฉพาะเมื่อ `imp_proj_btn` แสดง คือผู้ที่ `can_manage`) และ `NoProjectWindow` (เฉพาะ manager) **(ข้อเสนอ — รอยืนยัน: ตำแหน่ง/รูปแบบ ดู E1)** กดแล้ว:
  1. `QInputDialog.getText` ขอลิงก์ (ยกเลิก หรือข้อความว่าง -> ไม่ทำอะไร)
  2. แปลงลิงก์ + `validate_workbook` (ไม่ผ่าน -> `error()` ข้อความแปลตาม code หรือรายการปัญหาของ workbook)
  3. `confirm()` ที่แสดงลิงก์, path ในเครื่อง, ชื่อไฟล์ และชื่อโปรเจกต์ที่จะได้ (ตอบ "ไม่" -> ไม่สร้างโปรเจกต์)
  4. เรียก service (E-9) แล้วอ่านไฟล์ครั้งแรกใน worker และเปิดโปรเจกต์ใหม่ แบบเดียวกับ `import_project_flow` (`on_done` -> `open_project`)
- **E-14 UI (b)** หน้า Settings การ์ดโปรเจกต์ แถว "ไฟล์ Excel" เพิ่มปุ่ม "เลือกไฟล์ใหม่จากลิงก์ SharePoint…" ข้างปุ่ม Relink เดิม แสดงเงื่อนไขเดียวกับปุ่ม Relink (`self.manager`) กดแล้ว: `getText` ขอลิงก์ (ยกเลิก/ว่าง -> ไม่ทำอะไร) -> `confirm()` ที่แสดงลิงก์และ path ในเครื่อง -> เรียก service (E-10) ใน worker (เหมือน `relink_flow`, ข้อความ `work.relinking`) -> สำเร็จ: `info(t("proj.relinked", s=summary))` แล้ว `open_project(pid)` เหมือนเดิม, ไม่สำเร็จ: `error()` ข้อความแปลตาม code (หรือข้อความ `ProjectError` เดิมสำหรับกรณีที่ไม่มี code เช่น App ID ไม่ถึง 80%)
- **E-15 i18n** ข้อความใหม่ทุกข้อความอยู่ใน `ui/i18n.py` มีทั้ง EN และ TH (ถ้อยคำจริงปรับได้ตราบที่ความหมายตรง) ข้อความ error ของไฟล์**แยก key** จาก `proj.att_link_*` ของโฟลเดอร์ไฟล์แนบ (ข้อความเดิมพูดถึง "โฟลเดอร์" ห้ามแก้ความหมายของ key เดิม) ข้อเสนอ:

  | key | EN | TH |
  |---|---|---|
  | `proj.import_link` | Import from SharePoint link… | นำเข้าจากลิงก์ SharePoint… |
  | `proj.relink_link` | Relink from SharePoint link… | เลือกไฟล์ใหม่จากลิงก์ SharePoint… |
  | `proj.xl_link_title` | SharePoint Excel file link | ลิงก์ไฟล์ Excel บน SharePoint |
  | `proj.xl_link_prompt` | Paste the link of the .xlsx file on SharePoint (in Excel: File > Info > Copy path): | วางลิงก์ของไฟล์ .xlsx บน SharePoint (ใน Excel: File > Info > Copy path): |
  | `proj.import_link_q` | Import the SharePoint file:\n{u}\n\nOneDrive file on this PC:\n{p}\n\nas project '{n}'? The file is not renamed and its other sheets are not touched. | นำเข้าไฟล์บน SharePoint:\n{u}\n\nไฟล์ที่ OneDrive sync บนเครื่องนี้:\n{p}\n\nเป็นโปรเจกต์ '{n}' ใช่ไหม? ไฟล์จะไม่ถูกเปลี่ยนชื่อ และชีตอื่นจะไม่ถูกแตะต้อง |
  | `proj.relink_link_q` | Use the SharePoint file:\n{u}\n\nOneDrive file on this PC:\n{p}\n\nas the Excel file of '{n}'? | ใช้ไฟล์บน SharePoint:\n{u}\n\nไฟล์ที่ OneDrive sync บนเครื่องนี้:\n{p}\n\nเป็นไฟล์ Excel ของ '{n}' ใช่ไหม? |
  | `proj.xl_link_invalid` | This is not a SharePoint file link: {p}\nIn Excel use File > Info > Copy path, then paste it here. | ลิงก์นี้ไม่ใช่ลิงก์ไฟล์บน SharePoint: {p}\nใน Excel ให้ใช้ File > Info > Copy path แล้ววางที่นี่ |
  | `proj.xl_link_sharing` | This kind of link can't be used: {p}\nIn Excel use File > Info > Copy path, or in SharePoint use Copy link with "People with existing access", then paste it here. | ใช้ลิงก์แบบนี้ไม่ได้: {p}\nใน Excel ให้ใช้ File > Info > Copy path หรือใน SharePoint ใช้ Copy link แบบ "People with existing access" แล้ววางที่นี่ |
  | `proj.xl_link_not_xlsx` | The link must point to an Excel .xlsx file (not a folder or another file type): {p} | ลิงก์ต้องชี้ไปที่ไฟล์ Excel .xlsx (ไม่ใช่โฟลเดอร์หรือไฟล์ชนิดอื่น): {p} |
  | `proj.xl_link_not_synced` | OneDrive on this PC does not sync the library of this link:\n{p}\n\nTo fix: open the SharePoint library in the browser, click Sync or "Add shortcut to My files", wait until OneDrive has finished, then try again. With a shortcut, use "Import Excel" / "Relink file…" and pick the file inside your OneDrive. | OneDrive บนเครื่องนี้ยังไม่ได้ sync library ของลิงก์นี้:\n{p}\n\nวิธีแก้: เปิด library ใน SharePoint ด้วยเบราว์เซอร์ กด Sync หรือ "Add shortcut to My files" รอ OneDrive sync เสร็จ แล้วลองใหม่ ถ้าใช้ shortcut ให้กด "นำเข้าไฟล์ Excel" / "เลือกไฟล์ใหม่ (Relink)…" แล้วเลือกไฟล์ใน OneDrive ของคุณ |
  | `proj.xl_link_not_found` | The link points to this file, which is not on this PC yet:\n{p}\nWait until OneDrive has finished syncing, check that its folder is not excluded in OneDrive "Choose folders", or check the link, then try again. | ลิงก์นี้ชี้ไปที่ไฟล์ที่ยังไม่มีบนเครื่องนี้:\n{p}\nกรุณารอ OneDrive sync ให้เสร็จ ตรวจว่าโฟลเดอร์ของไฟล์ไม่ได้ถูกตัดออกใน "Choose folders" ของ OneDrive หรือตรวจลิงก์อีกครั้ง แล้วลองใหม่ |
  | `proj.xl_link_unreadable` | The file can't be read from OneDrive on this PC:\n{p}\nCheck that OneDrive is running and online, then try again. | อ่านไฟล์จาก OneDrive บนเครื่องนี้ไม่ได้:\n{p}\nกรุณาตรวจว่า OneDrive ทำงานและเชื่อมต่ออินเทอร์เน็ตอยู่ แล้วลองใหม่ |

## นอกขอบเขต (Out of scope)
- การเข้าถึง SharePoint โดยตรง (Graph / MSAL / REST / login), การดาวน์โหลดไฟล์มาเก็บเอง, dependency ใหม่
- การสั่งให้ OneDrive sync library / ดาวน์โหลดไฟล์ (เช่น "Always keep on this device") หรือการตรวจสถานะ sync ของ OneDrive
- การ resolve ลิงก์แชร์แบบ opaque (`/:x:/s/`, `/:x:/g/`, `Doc.aspx?sourcedoc=`) ด้วยการเรียก server
- การหาไฟล์ผ่าน shortcut "Add shortcut to My files" (ไม่มี registry ที่จับคู่ URL ได้แบบเดียวกัน ใช้การเลือกไฟล์เดิมแทน)
- การเก็บลิงก์ SharePoint ของไฟล์ Excel ใน column ใหม่ของ `project` / การแสดงลิงก์บนการ์ดโปรเจกต์ (ลิงก์อยู่ใน event detail เท่านั้น ดู Q2)
- การเปลี่ยนการทำงานของปุ่ม "นำเข้าไฟล์ Excel" / Relink แบบเลือกไฟล์เดิม และของฟีเจอร์ลิงก์ SharePoint ของโฟลเดอร์ไฟล์แนบ
- ปุ่มลิงก์ SharePoint ใน banner "ไม่พบไฟล์ Excel" ของ `MainWindow` (ยังใช้ Relink แบบเลือกไฟล์ ดู Q3)
- คำสั่ง CLI (`cli_project.py` import / relink) แบบรับลิงก์ (ดู Q4)
- โหมด single-file (ช่อง Excel path ใน Settings) และการสร้างโปรเจกต์ใหม่ (`create_project`) ลงโฟลเดอร์ SharePoint
- ไฟล์ชนิดอื่นนอกจาก `.xlsx`

## User stories
- **US-1** ในฐานะ Admin หรือ PMO ฉันต้องการวางลิงก์ไฟล์ Excel บน SharePoint เพื่อนำเข้าเป็นโปรเจกต์ใหม่ โดยไม่ต้องไปหาไฟล์เองในโฟลเดอร์ OneDrive ของเครื่อง
- **US-2** ในฐานะ Admin หรือ PMO ฉันต้องการเปลี่ยนไฟล์ Excel ของโปรเจกต์ที่มีอยู่เป็นไฟล์บน SharePoint ด้วยการวางลิงก์ เพื่อย้ายโปรเจกต์ไปใช้ไฟล์กลางของทีม
- **US-3** ในฐานะผู้ใช้ที่วางลิงก์ที่ใช้ไม่ได้ (ลิงก์แชร์ opaque, ไม่ใช่ไฟล์ .xlsx, library ยังไม่ sync, ไฟล์ยังไม่มาถึงเครื่อง) ฉันต้องการเห็นข้อความที่บอกสาเหตุและวิธีแก้ เพื่อแก้เองได้โดยไม่ต้องถามผู้ดูแล
- **US-4** ในฐานะ PMO ฉันต้องการเห็นในประวัติโปรเจกต์ว่าโปรเจกต์ถูกนำเข้า / เปลี่ยนไฟล์จากลิงก์ SharePoint ใด เพื่อตรวจสอบย้อนหลัง

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest โดยใช้ `tmp_path` จำลอง `MountPoint` ของ OneDrive (โฟลเดอร์ธรรมดา), รายการ `SyncedLibrary` ปลอมที่ inject เข้า resolver (หรือ monkeypatch `synced_libraries`) ไม่อ่าน registry จริง, ไฟล์ workbook ที่สร้างด้วย `create_workbook()` / helper ใน `tests/test_projects.py`, `AppDb` จริง ไม่ใช้ Excel / COM ส่วน UI ใช้ `QApplication` แบบ offscreen ตามแนว `tests/test_ui.py` โดย monkeypatch `QInputDialog.getText`, `confirm`, `info`, `error` และ `run_in_worker` (ให้รันทันที) กรณีอ่านไฟล์ไม่ได้จำลองด้วย monkeypatch ให้ `copy_shared` raise `OSError`

ในตัวอย่างข้างล่าง: library ปลอม `L` = `SyncedLibrary("https://t.sharepoint.com/sites/Team/Shared Documents", "<tmp>/OneDrive - Org/Team - Documents")` และไฟล์จริง `F` = `<MountPoint>/UAT/Planning Progress Demo.xlsx`

### การแปลงลิงก์ไฟล์ (E-1 ถึง E-7)
- **AC-1** (path ตรง) Given `L` และลิงก์ `https://t.sharepoint.com/sites/Team/Shared%20Documents/UAT/Planning%20Progress%20Demo.xlsx` (ทดสอบซ้ำแบบมี `?web=1` และแบบช่องว่างไม่ encode และแบบมี `"` / ช่องว่างครอบ) When แปลงลิงก์ Then ได้ path `F`
- **AC-2** (address bar) Given `L` และลิงก์ `https://t.sharepoint.com/sites/Team/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FTeam%2FShared%20Documents%2FUAT%2FPlanning%20Progress%20Demo.xlsx&parent=%2Fsites%2FTeam%2FShared%20Documents%2FUAT` When แปลงลิงก์ Then ได้ path `F`
- **AC-3** (ลิงก์แชร์แบบ path) Given `L` และลิงก์ `https://t.sharepoint.com/:x:/r/sites/Team/Shared%20Documents/UAT/Planning%20Progress%20Demo.xlsx?d=w123&csf=1&web=1&e=abc` When แปลงลิงก์ Then ได้ path `F`
- **AC-4** (library ที่ prefix ยาวที่สุดชนะ) Given library 2 ตัวที่ `UrlNamespace` เป็น `.../sites/Team/Shared Documents` และ `.../sites/Team/Shared Documents/UAT` (MountPoint ต่างกัน) When แปลงลิงก์ของ AC-1 Then ได้ path ใต้ MountPoint ของตัวที่สอง
- **AC-5** (opaque -> error) Given ลิงก์ `https://t.sharepoint.com/:x:/s/Team/EaBcDeF123`, `https://t.sharepoint.com/:x:/g/personal/u/EaBc`, และ `https://t.sharepoint.com/sites/Team/_layouts/15/Doc.aspx?sourcedoc=%7BGUID%7D&file=Planning%20Progress%20Demo.xlsx&action=default` (parametrize) When แปลงลิงก์ Then raise error ที่มี code ของ E-3 และ `path` เป็นลิงก์ที่ clean แล้ว
- **AC-6** (ไม่ใช่ .xlsx) Given ลิงก์ที่ชี้ `.../UAT/Report.xls`, `.../UAT/Report.xlsm`, `.../UAT/Data.csv`, โฟลเดอร์ `.../UAT` (path ตรง), และ `/:f:/r/sites/Team/Shared%20Documents/UAT` (parametrize) When แปลงลิงก์ Then raise error code ของ E-4 แม้จะไม่มี library ที่ sync เลย (ตรวจ .xlsx ก่อน sync)
- **AC-7** (นามสกุลตัวพิมพ์ใหญ่) Given ลิงก์ที่ลงท้าย `.XLSX` และไฟล์นั้นมีอยู่ When แปลงลิงก์ Then ไม่ error
- **AC-8** (ไม่ใช่ URL) Given `"abc"`, `"C:\\x.xlsx"`, `"ftp://t.sharepoint.com/a.xlsx"` (parametrize) When แปลงลิงก์ Then raise error code `link_invalid`
- **AC-9** (ไม่ sync) Given ลิงก์ของ AC-1 แต่รายการ library ว่าง หรือมีแค่ library ของ host / site อื่น When แปลงลิงก์ Then raise error code `link_not_synced` ที่มีลิงก์
- **AC-10** (ไฟล์ยังไม่มีในเครื่อง) Given `L` แต่ไม่มีไฟล์ `F` (ทดสอบทั้งกรณีโฟลเดอร์ `UAT` มีอยู่และไม่มี) When แปลงลิงก์ (ผ่านเส้นทางของ service E-9 / E-10) Then raise error code ของ E-7 ที่มี path `F` และระบบไม่สร้างไฟล์หรือโฟลเดอร์ใด ๆ
- **AC-11** (ปลอดภัย) Given ลิงก์ที่มี segment `..` (เช่น `.../Shared%20Documents/UAT/../../x.xlsx`) When แปลงลิงก์ Then raise `link_invalid` และไม่คืน path นอก MountPoint
- **AC-12** (ไม่ถดถอย) Given test / พฤติกรรมเดิมของลิงก์โฟลเดอร์ไฟล์แนบ (`resolve_link`, `resolve_attachment_link`, `set_attachment_link`) When รัน Then ผลเหมือนเดิมทุกกรณี (รวม `/:f:/r/` ยังรับเป็นโฟลเดอร์ได้)

### (a) นำเข้าโปรเจกต์ใหม่จากลิงก์ (E-8, E-9, E-11, E-12)
- **AC-13** (สำเร็จ) Given ผู้ใช้เป็น Admin/PMO ของโปรเจกต์ใดก็ได้ (หรือยังไม่มีโปรเจกต์เลย), `L` และไฟล์ `F` ที่ผ่าน `validate_workbook` When เรียก service (a) ด้วยลิงก์ของ AC-1 Then มีโปรเจกต์ใหม่ชื่อ `Demo` (จาก `name_from_file`), `excel_path == str(F)`, ผู้เรียกเป็น Admin ของโปรเจกต์ใหม่ และไฟล์ `F` ไม่ถูกเปลี่ยนชื่อ / แก้ไข (bytes เท่าเดิม)
- **AC-14** (event) Given AC-13 Then `appdb.events(<id ใหม่>)` มี action `"imported"` 1 แถว ที่ `editor` = ผู้เรียก และ detail มีทั้ง path `F` และข้อความ `SharePoint: <ลิงก์ที่ clean แล้ว>`
- **AC-15** (ไม่มีสิทธิ์) Given ผู้ใช้ที่เป็นแค่ QA / User BU/PM ในทุกโปรเจกต์ When เรียก service (a) Then raise `ProjectError` ไม่มีสิทธิ์ และไม่มีโปรเจกต์ / event ใหม่ (ตรวจสิทธิ์ก่อนแปลงลิงก์ ไม่ต้องมี library)
- **AC-16** (ชื่อไฟล์ซ้ำ) Given มีโปรเจกต์อื่น (ทดสอบทั้งแบบปกติและแบบ Archive) ใช้ไฟล์ชื่อ `Planning Progress Demo.xlsx` อยู่แล้ว (คนละโฟลเดอร์) When นำเข้าจากลิงก์ของ AC-1 Then raise `ProjectError` แบบเดียวกับ `import_project` และไม่มีโปรเจกต์ใหม่
- **AC-17** (workbook ไม่ถูกต้อง) Given `F` เป็น .xlsx ที่ขาดชีต / header ที่ต้องใช้ When นำเข้าจากลิงก์ Then raise `ProjectError` ที่มีรายการปัญหาเดียวกับ `validate_workbook` และไม่มีโปรเจกต์ใหม่
- **AC-18** (อ่านไฟล์ไม่ได้) Given `F` มีอยู่แต่ `copy_shared` raise `OSError` When นำเข้าจากลิงก์ Then raise error code ของ E-8 ที่มี path `F` (ไม่ใช่ `OSError` ดิบ) และไม่มีโปรเจกต์ / event ใหม่
- **AC-19** (error ของลิงก์ไม่สร้างอะไร) Given แต่ละกรณีของ AC-5, AC-6, AC-8, AC-9, AC-10 When เรียก service (a) Then raise error ตาม code ของกรณีนั้น และจำนวนโปรเจกต์ / event ใน `app.db` ไม่เปลี่ยน
- **AC-20** (ใช้เหมือนไฟล์ local) Given โปรเจกต์จาก AC-13 When `project_config` + `run_import` (เหมือน job ใน `import_project_flow`) Then อ่านข้อมูลจาก `F` ได้เท่ากับการนำเข้าไฟล์เดียวกันด้วย `import_project(path=F)` และ `cfg.excel_path == F`

### (b) เปลี่ยนไฟล์ของโปรเจกต์จากลิงก์ (E-8, E-10, E-11)
- **AC-21** (สำเร็จ) Given โปรเจกต์ P ที่มีรายการ (App ID) อยู่แล้ว ผู้ใช้เป็น Admin/PMO และ `F` มี App ID ของ P ครบ When เรียก service (b) ด้วยลิงก์ของ AC-1 Then `appdb.get_project(P.id)["excel_path"] == str(F)` และค่าที่คืนเท่ากับ summary ที่ `relink(..., F)` จะคืน (`"<n> of <m> App IDs found"`)
- **AC-22** (event) Given AC-21 Then มี event action `"relinked"` ใหม่ 1 แถว detail มี path เดิม, path `F`, summary และ `SharePoint: <ลิงก์ที่ clean แล้ว>`
- **AC-23** (App ID ไม่ถึง 80%) Given `F` มี App ID ของ P น้อยกว่า 80% When เรียก service (b) Then raise `ProjectError` แบบเดียวกับ `relink`, `excel_path` ไม่เปลี่ยน และไม่มี event ใหม่
- **AC-24** (ชื่อไฟล์ซ้ำกับโปรเจกต์อื่น) Given โปรเจกต์อื่น Q ใช้ชื่อไฟล์ `Planning Progress Demo.xlsx` When เปลี่ยนไฟล์ของ P จากลิงก์ของ AC-1 Then raise `ProjectError` แบบเดียวกับ `relink` และ `excel_path` ของ P ไม่เปลี่ยน
- **AC-25** (ไม่มีสิทธิ์ / ไม่มีโปรเจกต์) Given ผู้ใช้ที่ไม่ใช่ Admin/PMO ของโปรเจกต์ใดเลย หรือ `project_id` ที่ไม่มีอยู่ When เรียก service (b) Then raise `ProjectError` (ไม่มีสิทธิ์ / `Unknown project`) และไม่มีอะไรเปลี่ยน
- **AC-26** (error ของลิงก์ไม่เปลี่ยนอะไร) Given แต่ละกรณีของ AC-5, AC-6, AC-8, AC-9, AC-10, AC-18 When เรียก service (b) Then raise error ตาม code ของกรณีนั้น, `excel_path` ของ P ไม่เปลี่ยน และไม่มี event ใหม่
- **AC-27** (ไม่ถดถอย) Given `import_project(path=...)` และ `relink(..., path)` แบบเดิม When เรียก Then detail ของ event เหมือนเดิม (ไม่มีข้อความ `SharePoint`) และ test เดิมของ projects ผ่านโดยไม่ต้องแก้

### UI (E-13, E-14)
- **AC-28** (ปุ่ม (a) แสดงเฉพาะ manager) Given ผู้ใช้ที่ `can_manage` เป็น True / False When เปิด `MainWindow` และ `NoProjectWindow` Then ปุ่มข้อความ `t("proj.import_link")` มองเห็นได้เมื่อ True และไม่แสดงเมื่อ False (ตามเงื่อนไขเดียวกับปุ่ม `t("proj.import")`)
- **AC-29** (a สำเร็จ) Given `getText` คืนลิงก์ของ AC-1 + ok, `confirm` ตอบ yes When กดปุ่ม (a) Then `confirm` ถูกเรียกด้วยข้อความ `t("proj.import_link_q", ...)` ที่มีลิงก์, path `F` และชื่อโปรเจกต์ `Demo`, มีโปรเจกต์ใหม่ใน `app.db`, `info()` ถูกเรียกด้วย `t("proj.imported", ...)` และ `open_project` ถูกเรียกด้วย id ใหม่
- **AC-30** (a ยกเลิก) Given `getText` คืน ok = False หรือข้อความว่าง หรือ `confirm` ตอบ no When กดปุ่ม (a) Then ไม่มีโปรเจกต์ใหม่ และ `error()` / `info()` ไม่ถูกเรียก
- **AC-31** (a error แปลแล้ว) Given ลิงก์ของแต่ละกรณี AC-5, AC-6, AC-9, AC-10 When กดปุ่ม (a) Then `error()` ถูกเรียกด้วยข้อความจาก key `proj.xl_link_*` ที่ตรงกับ code (มี path / ลิงก์อยู่ในข้อความ), `confirm` ไม่ถูกเรียก และแอปไม่ crash
- **AC-32** (ปุ่ม (b)) Given หน้า Settings ของโปรเจกต์ When ผู้ใช้เป็น manager / ไม่ใช่ Then ปุ่ม `t("proj.relink_link")` แสดง / ไม่แสดง ตามเงื่อนไขเดียวกับปุ่ม `t("proj.relink")`
- **AC-33** (b สำเร็จ) Given `getText` คืนลิงก์ของ AC-1, `confirm` ตอบ yes When กดปุ่ม (b) Then `confirm` ถูกเรียกด้วย `t("proj.relink_link_q", ...)` ที่มีลิงก์และ path `F`, `excel_path` ของโปรเจกต์เป็น `F`, `info()` ถูกเรียกด้วย `t("proj.relinked", s=...)` และ `open_project(pid)` ถูกเรียก
- **AC-34** (b ยกเลิก / error) Given `getText` ยกเลิก หรือ `confirm` ตอบ no Then service ไม่ถูกเรียก Given service raise error ที่มี code (เช่น `link_not_synced`) Then `error()` ถูกเรียกด้วยข้อความ `proj.xl_link_*` ที่ตรง code Given service raise `ProjectError` ที่ไม่มี code (เช่น App ID ไม่ถึง 80%) Then `error()` แสดงข้อความของ exception และในทุกกรณี `excel_path` ไม่เปลี่ยนและ `open_project` ไม่ถูกเรียก

### i18n (E-15)
- **AC-35** Given ทุก key ใหม่ในตาราง E-15 (และ key อื่นที่เพิ่มในฟีเจอร์นี้) When ตรวจ `ui/i18n.py` Then มีทั้ง EN และ TH ที่ไม่ว่าง และ placeholder (`{p}`, `{u}`, `{n}`) ตรงกันทั้งสองภาษา และทุก error code ที่ resolver / service ของฟีเจอร์นี้ raise ได้มี key ข้อความที่ตรงกัน
- **AC-36** Given ภาษา TH When render ข้อความปุ่ม (AC-28, AC-32) และข้อความ error ของ AC-31 Then เป็นข้อความภาษาไทย
- **AC-37** Given key เดิม `proj.att_link_*` When ตรวจ Then ข้อความเดิมไม่ถูกแก้

### ทั่วไป
- **AC-38** `pytest -q` ผ่านทั้งหมด ห้ามลบหรือแก้ test เดิม (ถ้าจำเป็นต้องแก้ต้องรายงานหัวหน้าว่าแก้ test ใดเพราะอะไร)

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PySide6, openpyxl, SQLite, PEP 8, type hints, pytest ไม่มี dependency ใหม่ (`winreg` เป็น stdlib)
- ใช้ได้เฉพาะ Windows ที่ติดตั้ง OneDrive client และ sync library ของไฟล์นั้นอยู่ (registry `HKCU\Software\SyncEngines\Providers\OneDrive\<id>`: `UrlNamespace`, `MountPoint`) บนเครื่องอื่น / ไม่มี OneDrive `synced_libraries()` คืน `[]` -> error `link_not_synced`
- `excel_path` ที่บันทึกเป็น path ในเครื่องที่แปลงได้ ณ ตอนนำเข้า (มีชื่อ user / ชื่อองค์กรอยู่ใน path) `app.db` อยู่ในเครื่อง แต่ละเครื่องต้องนำเข้า / Relink เอง เหมือนการเลือกไฟล์เดิม
- ถ้าภายหลัง OneDrive เปลี่ยนตำแหน่ง sync หรือเลิก sync library -> ไฟล์หาย -> banner "ไม่พบไฟล์ Excel" + Relink แบบเดิม (E-12)
- OneDrive Files On-Demand: ไฟล์ที่เป็น placeholder (cloud-only) ถือว่ามีอยู่ การอ่านครั้งแรกทำให้ OneDrive ดาวน์โหลด ถ้าดาวน์โหลดไม่ได้ -> E-8 แอปไม่บังคับ "Always keep on this device"
- การเขียนกลับ Excel ผ่าน COM ไปที่ไฟล์ใน OneDrive ใช้กลไก lock / retry / backup เดิม การชนกันกับคนอื่นที่เปิดไฟล์เดียวกันบน SharePoint / Excel Online (co-authoring) อยู่ในพฤติกรรมเดิมของ OneDrive / AutoSave ซึ่งนอกขอบเขต (ตามที่ section B1–B5 กำหนดไว้)
- ลิงก์แชร์ `/:x:/r/` ใช้ได้เพราะมี path ในตัว ลิงก์แชร์แบบอื่น (`/:x:/s/`, `/:x:/g/`) และลิงก์ Office Online (`Doc.aspx?sourcedoc=`) ไม่มี path ต้องถาม server จึงไม่รับ
- ชื่อฟังก์ชัน, ที่อยู่ของฟังก์ชัน, ชื่อ exception / error code (ยกเว้นที่ใช้ร่วมกับของเดิม `link_invalid`, `link_sharing`, `link_not_synced`), วิธี map code เป็นข้อความ และวิธีแยกข้อความไฟล์ออกจากข้อความโฟลเดอร์ เป็นหน้าที่ architect ตราบที่ผ่าน AC (เช่น `AttachmentDirError` เดิมมีชื่อผูกกับไฟล์แนบ architect อาจเพิ่ม exception ใหม่หรือ reuse ก็ได้)

### สรุปข้อเสนอที่รอผู้ใช้ยืนยัน
- **E1** ปุ่ม (a) "นำเข้าจากลิงก์ SharePoint…" เป็นปุ่มแยก วางที่ sidebar ใต้ปุ่ม "สร้างโปรเจกต์ / นำเข้าไฟล์ Excel" และใน `NoProjectWindow` (E-13)
- **E2** ปุ่ม (b) "เลือกไฟล์ใหม่จากลิงก์ SharePoint…" อยู่ข้างปุ่ม Relink ในการ์ดโปรเจกต์หน้า Settings (E-14)
- **E3** สิทธิ์ใช้กติกาเดิมของ import / relink คือ Admin/PMO ของโปรเจกต์ใดก็ได้ (`require_manager`) (E-9, E-10)
- **E4** มีหน้าต่างยืนยันที่แสดงลิงก์ + path ในเครื่องก่อนนำเข้า / เปลี่ยนไฟล์ทุกครั้ง (Relink แบบเลือกไฟล์เดิมไม่มีหน้าต่างยืนยัน) (E-13, E-14)
- **E5** ลิงก์ SharePoint เก็บเฉพาะใน event detail ไม่เก็บเป็น column ของโปรเจกต์ และไม่แสดงบนการ์ด (E-11)
- **E6** ลิงก์ opaque (`/:x:/s/`, `/:x:/g/`, `Doc.aspx?sourcedoc=`) ไม่รับ แจ้งให้ใช้ Copy path ใน Excel หรือ Copy link แบบ "People with existing access" (E-3)

## คำถามที่ยังไม่มีคำตอบ
- **Q1** ตำแหน่ง / รูปแบบปุ่ม (a): ปุ่มแยกที่ sidebar และหน้าจอ "ยังไม่มีโปรเจกต์" (ข้อเสนอ E1) หรือให้ปุ่ม "นำเข้าไฟล์ Excel" เดิมถามก่อนว่าจะเลือกไฟล์หรือวางลิงก์ (sidebar มีที่จำกัด)
- **Q2** ต้องการเก็บลิงก์ SharePoint ของไฟล์ Excel ไว้กับโปรเจกต์ (column ใหม่ + migration) และแสดงบนการ์ดโปรเจกต์ใน Settings แบบเดียวกับลิงก์โฟลเดอร์ไฟล์แนบหรือไม่ (ข้อเสนอ E5: ไม่ เก็บแค่ใน event detail) ถ้าเก็บ การ Relink แบบเลือกไฟล์ควรล้างลิงก์หรือไม่
- **Q3** banner "ไม่พบไฟล์ Excel" ใน `MainWindow` ควรมีตัวเลือก "เลือกไฟล์ใหม่จากลิงก์ SharePoint…" ด้วยหรือไม่ (ตอนนี้นอกขอบเขต ยังเป็น Relink แบบเลือกไฟล์)
- **Q4** ต้องการให้คำสั่ง CLI `cli_project.py` (import / relink) รับลิงก์ SharePoint ด้วยหรือไม่ (ตอนนี้นอกขอบเขต)
- **Q5** สิทธิ์ (b): ใช้กติกาเดิมของ Relink (Admin/PMO ของโปรเจกต์ใดก็ได้, ข้อเสนอ E3) หรือจำกัดเฉพาะ Admin/PMO ของโปรเจกต์นั้น แบบโฟลเดอร์ไฟล์แนบ
- **Q6** ต้องการหน้าต่างยืนยันก่อนเปลี่ยนไฟล์จากลิงก์ (ข้อเสนอ E4) หรือทำเหมือน Relink เดิมที่ไม่ถาม

## การตัดสินใจของผู้ใช้ (26-Nov-2026) — อนุมัติ spec
- Q1 **ไม่ใช้ปุ่มแยก (แทน E1):** ปุ่ม "นำเข้าไฟล์ Excel" เดิม (`proj.import`) ใน sidebar และ `NoProjectWindow` ถามก่อนว่าจะ "เลือกไฟล์…" หรือ "วางลิงก์ SharePoint…" แล้วไปต่อตาม flow เดิม / flow ลิงก์ (AC ที่อ้างตำแหน่งปุ่มแยกใน E-13 ให้ตีความตามข้อนี้)
- Q2 ไม่เก็บลิงก์เป็น column ของโปรเจกต์ เก็บแค่ใน event detail (ตาม E5)
- Q3 banner "ไม่พบไฟล์ Excel" -> นอกขอบเขตรอบนี้
- Q4 CLI รับลิงก์ -> นอกขอบเขตรอบนี้
- Q5 สิทธิ์ (b) ใช้กติกาเดิมของ Relink: Admin/PMO ของโปรเจกต์ใดก็ได้ (ตาม E3)
- Q6 มีหน้าต่างยืนยันแสดงลิงก์ + path ในเครื่องก่อนนำเข้า / เปลี่ยนไฟล์ (ตาม E4)
- E2 (ปุ่ม (b) ข้าง Relink ในหน้า Settings) และ E6 (ไม่รับลิงก์ opaque) -> อนุมัติตามข้อเสนอ
- **(26-Nov-2026 ภายหลัง) ลิงก์ใน event detail ไม่มี query string:** ข้อความ ` (SharePoint: <url>)` ของ AC-14 / AC-22 ใช้ URL ตรงของไฟล์ในรูป `https://<host>/<path segments ที่ encode แล้ว>` (เช่น `https://t.sharepoint.com/sites/Team/Shared%20Documents/UAT/Demo.xlsx`) สร้างจาก host + path ที่ `link_location` แยกได้ ไม่มี `?web=1`, `?d=...&e=...` หรือ `?id=` (ลิงก์ address bar จะได้ path ของไฟล์จาก `?id=` แทน) ส่วน `exc.path` ของ error ใน AC-5 ยังเป็นลิงก์ที่ผู้ใช้วาง (clean แล้ว) เหมือนเดิม

---

# 2026-12-09 — Discovery: ทำงานร่วมกับ Database Connector และ CBS Account Comparator

> **สถานะ: Discovery เท่านั้น — มีการยืนยัน preference เฉพาะ UX launch mode ใน clarification ด้านล่าง; ยังไม่มี architecture หรือ implementation ที่ผู้ใช้อนุมัติ**
> หัวข้อนี้ไม่อนุมัติการพัฒนา ไม่เลือกเทคโนโลยีหรือ schema และไม่ฟื้นข้อเสนอ PostgreSQL สำหรับหลายเครื่องที่ถูกยกเลิกไว้ก่อนหน้า

## เป้าหมายเชิงธุรกิจ
ค้นหาว่าการเชื่อม Planning Progress กับ Database Connector และ CBS Account Comparator จะช่วยลดการกรอกข้อมูลซ้ำ ลดข้อผิดพลาดจากการส่งต่อ และทำให้ผู้เกี่ยวข้องตรวจสอบผลลัพธ์ได้ดีขึ้นอย่างไร โดยระบุ workflow และข้อมูลที่จำเป็นจริงก่อนเลือกวิธีเชื่อมต่อ ผู้ได้ประโยชน์และผลลัพธ์ทางธุรกิจข้างต้นเป็นสมมติฐานที่ต้องยืนยันกับผู้ใช้และเจ้าของอีกสองโปรแกรม ไม่ใช่ข้อตกลงด้าน scope แล้ว

## ขอบเขตเบื้องต้น (In scope)
- สำรวจวัตถุประสงค์ รุ่นที่ใช้งาน ผู้รับผิดชอบ และ interface/documentation ที่มีของทั้งสามโปรแกรม โดยบันทึกสิ่งที่ยังตรวจสอบไม่ได้เป็นคำถาม
- ระบุ workflow ที่ต้องการรองรับ, ข้อมูลเข้า/ออก, เจ้าของข้อมูลและ source-of-truth แยกตามข้อมูลหรือ field รวมถึงการจัดชั้นข้อมูลที่มีความอ่อนไหว
- เก็บข้อกำหนดเรื่องทิศทางและจังหวะ sync, identity/matching key, duplicate/conflict, authentication/permissions, audit, error/retry/reconciliation, offline และการใช้งานหลายเครื่อง
- เปรียบเทียบ integration patterns ทั้งสามทางเลือกในหัวข้อด้านล่าง และจัดทำข้อเสนอ architecture เป็นร่างพร้อมเหตุผล ความเสี่ยง dependency และคำถามค้าง
- ขอผู้ใช้และเจ้าของระบบที่เกี่ยวข้องทบทวนและอนุมัติบันทึก discovery/architecture ก่อนนำไปทำ detailed implementation spec รอบใหม่

## นอกขอบเขต (Non-goals)
- เขียนโค้ด ติดตั้ง connector/service/database หรือแก้ source code, config, schema, API contract และเอกสารอื่น
- กำหนดว่าระบบใดเป็น master, กำหนด field mapping/business rule หรือสมมติว่าโปรแกรมภายนอกมี API, schema, authentication หรือสิทธิ์ที่พร้อมใช้
- ให้โปรแกรมภายนอกอ่านหรือเขียน `%LOCALAPPDATA%\PlanningProgress\projects\<id>\tracker.db` โดยตรงเป็นค่าเริ่มต้น; ฐานข้อมูลนี้เป็น storage ภายในของ Planning Progress และการเขียนตรงอาจข้ามกติกา validation, audit, role และ sync ที่แอปดูแล
- เลือก shared database, PostgreSQL, รูปแบบไฟล์, protocol, ผู้ให้บริการ หรือความถี่ sync แทนผู้ใช้/เจ้าของระบบ
- ถือว่าการอนุมัติเอกสาร discovery นี้เป็นการอนุมัติให้เริ่มพัฒนา; implementation ต้องมี scope/spec และการอนุมัติแยกตาม workflow ของโครงการ

## ทางเลือก integration ที่ต้องเปรียบเทียบ (ยังไม่เลือก)
| Pattern | อาจเหมาะเมื่อ | ข้อแลกเปลี่ยน / สิ่งที่ต้องตรวจ |
|---|---|---|
| Import/export file (CSV/XLSX/JSON) | ต้องการเริ่มจากการแลกเปลี่ยนเป็นรอบ หรือไม่มี API ที่ทุกฝ่ายพร้อมเปิดใช้ | ต้องตกลง format, version, validation, ผู้สร้าง/รับไฟล์, วิธีส่งและจัดการไฟล์ซ้ำ; ข้อมูลอาจไม่ทันทีและอาจต้องมีขั้นตอนคนตรวจ |
| Shared API/service | มี API หรือเจ้าของระบบพร้อมดูแล service contract และต้องการแลกเปลี่ยนที่ตรวจสิทธิ์/validate เป็นจุดกลาง | ต้องมีการยืนยัน API, versioning, network, authentication, rate/availability, retry และผู้รับผิดชอบปฏิบัติการ; การมี API ยังไม่ยืนยันว่าเปิดให้ใช้ได้ |
| Shared database | ทุกฝ่ายต้องการเข้าถึงข้อมูลร่วมและเจ้าของข้อมูลอนุมัติรูปแบบฐานข้อมูล/การเข้าถึงอย่างชัดเจน | coupling กับ schema และ migrations สูง ต้องกำหนด transaction, least privilege, ownership, backup และการเปลี่ยน schema; ห้ามอนุมานว่าสามารถใช้ฐานข้อมูลภายในของแอปใดร่วมกันได้ |

การเลือกต้องอาศัยหลักฐานเรื่อง API และ schema ที่มีจริง, เจ้าของข้อมูลและสิทธิ์ตัดสินใจ, ความสามารถของแต่ละโปรแกรม, security policy และข้อกำหนดการดำเนินงานของทั้งสามแอป ไม่ใช่ความคุ้นเคยกับเทคโนโลยีใดเทคโนโลยีหนึ่ง

## User stories
- **US-I1** ในฐานะ PMO ฉันต้องการระบุ workflow และข้อมูลที่ต้องแลกเปลี่ยนกับอีกสองโปรแกรมให้ชัด เพื่อประเมินประโยชน์และขอบเขตก่อนอนุมัติการออกแบบ
- **US-I2** ในฐานะเจ้าของข้อมูล/ผู้ดูแลระบบ ฉันต้องการเห็น source-of-truth, สิทธิ์, audit และการจัดการความผิดพลาดของแต่ละทางเลือก เพื่อป้องกันข้อมูลผิดหรือถูกเปิดเผยเกินจำเป็น
- **US-I3** ในฐานะผู้ใช้ Planning Progress ฉันต้องการให้ข้อกำหนดเรื่องการจับคู่รายการ, ข้อมูลซ้ำ/ขัดแย้ง, ความสดใหม่ และการทำงานเมื่อ offline ถูกตกลงก่อนเลือกวิธีเชื่อมต่อ เพื่อให้ผลลัพธ์คาดการณ์ได้

## Acceptance criteria — Discovery
เกณฑ์เหล่านี้ตรวจจากบันทึก discovery และการอนุมัติที่ระบุชัด ไม่ใช่ test การทำงานของ integration; การผ่านเกณฑ์ไม่ใช่การอนุมัติให้เขียนโค้ด

- **AC-I1 (เป้าหมายและ workflow)** Given การทบทวน discovery กับผู้ใช้ When บันทึกเป้าหมายและ workflow ที่ต้องการ Then เอกสารระบุผลลัพธ์ทางธุรกิจ ผู้ใช้ที่ได้ประโยชน์ กรณีใช้งานและลำดับความสำคัญ โดยแยกข้อเท็จจริงออกจากสมมติฐานที่ยังไม่ยืนยัน
- **AC-I2 (ระบบและ interface)** Given ทั้งสามโปรแกรม When จัดทำ inventory Then เอกสารระบุเจ้าของ/ผู้ติดต่อ รุ่นหรือข้อมูลรุ่นที่ยังไม่ทราบ, interface และเอกสารที่มี (หรือระบุว่าไม่มี/ยังไม่ได้รับ) ของแต่ละระบบ โดยไม่แต่ง schema, endpoint หรือ capability ขึ้นเอง
- **AC-I3 (ข้อมูลเข้า/ออกและ source-of-truth)** Given workflow ที่ตกลงไว้ When ทำ data inventory Then ทุกชุดข้อมูล/field ใน scope มี producer, consumer, เจ้าของข้อมูล, source-of-truth และระดับความอ่อนไหวที่ยืนยันแล้ว หรือทำเครื่องหมาย “รอยืนยัน” พร้อมผู้ที่ต้องตอบ
- **AC-I4 (ทิศทางและความสดใหม่)** Given รายการการแลกเปลี่ยน Then ระบุทิศทางของแต่ละ flow (เข้า, ออก, สองทาง หรือยังไม่ทราบ), ตัวกระตุ้น/ความถี่ที่ต้องการ, ความล่าช้าที่ยอมรับได้ และช่วงเวลาที่ต้องทำงาน; ประเด็นที่ยังไม่ตัดสินต้องแสดงเป็นคำถาม ไม่ถูกตั้งค่าเริ่มต้นแทนผู้ใช้
- **AC-I5 (identity และ matching)** Given รายการที่จะเชื่อมข้ามระบบ Then เอกสารระบุ key ที่ใช้จับคู่, ความเป็นเอกลักษณ์/ความคงทน, กรณี key ว่างหรือเปลี่ยน และเจ้าของที่ยืนยัน key; ถ้ายังไม่มี key ที่อนุมัติให้บันทึกเป็น blocker โดยไม่สร้าง mapping เอง
- **AC-I6 (duplicate และ conflict)** Given มีข้อมูลซ้ำหรือค่าจากหลายระบบไม่ตรงกัน Then บันทึกกติกาที่ผู้ใช้/เจ้าของข้อมูลยืนยันสำหรับตรวจพบ, precedence หรือการให้คนตัดสิน, การป้องกันการประมวลผลซ้ำ และผลต่อแต่ละระบบ; ถ้ายังไม่ตกลงให้คงเป็นคำถามเปิด
- **AC-I7 (security และ permissions)** Given แต่ละ pattern ที่นำมาเปรียบเทียบ Then ระบุ identity ที่ใช้เชื่อมต่อ, ผู้มีสิทธิ์อ่าน/เขียน, การเก็บ credential, network boundary และข้อกำหนดด้านข้อมูล/การอนุมัติของทั้งสามแอป โดยระบุช่องว่างที่ต้องให้เจ้าของระบบหรือ IT ตอบ
- **AC-I8 (audit และ failure handling)** Given การเชื่อมต่อหรือการส่งข้อมูลล้มเหลว Then เอกสารกำหนดข้อมูลที่ต้องตรวจสอบย้อนหลัง, การแจ้งเตือน, retry/replay, reconciliation และผู้รับผิดชอบกู้คืน หรือระบุข้อที่ยังไม่มีคำตัดสิน; ห้ามสรุปว่างานสำเร็จหากยังไม่มีหลักฐานยืนยันจากปลายทาง
- **AC-I9 (offline และหลายเครื่อง)** Given ผู้ใช้หรือระบบปลายทางไม่พร้อมใช้งาน Then บันทึกว่าต้องรองรับ read-only, การพัก/ส่งซ้ำ, การทำงาน offline หรือไม่, การป้องกันข้อมูลแยกชุด และความคาดหวังเมื่อใช้หลายเครื่อง; ถ้าไม่ต้องรองรับให้มีคำยืนยันจากผู้ใช้
- **AC-I10 (เปรียบเทียบ pattern)** Given inventory และข้อกำหนดที่รวบรวมได้ When จัดทำ architecture options Then มีการเปรียบเทียบ file import/export (CSV/XLSX/JSON), shared API/service และ shared database ครบทั้งสามแบบ โดยแสดง dependency, ความเหมาะสม, ข้อดี/ข้อจำกัด, ความเสี่ยง security/ownership และประเด็นที่ยังไม่ทราบของแต่ละแบบ; ไม่มีแบบใดถูกระบุเป็นคำตอบที่อนุมัติโดยไม่มีหลักฐานและการตัดสินใจ
- **AC-I11 (บันทึกคำตอบและอนุมัติแยกขั้น)** Given ได้รับคำตอบจากผู้ใช้และเจ้าของระบบ When สรุป discovery Then มีบันทึกคำตอบ/ผู้ยืนยัน/วันที่, รายการคำถามค้าง, option comparison และ architecture draft พร้อมเหตุผล/ความเสี่ยง; architecture มีสถานะ “รออนุมัติ” จนผู้ใช้อนุมัติชัดเจน และการอนุมัตินั้นหมายถึงใช้เป็นฐานทำ spec ขั้นถัดไปเท่านั้น ไม่ใช่ไฟเขียวให้ implement
- **AC-I12 (ไม่แตะระบบ/เอกสารอื่น)** Given งาน discovery นี้ When ตรวจรายการเปลี่ยนแปลง Then เปลี่ยนเฉพาะ section ใหม่นี้ท้าย `docs/spec.md`; ไม่มีการแก้ source code, schema, config หรือเอกสารอื่น

## ข้อจำกัด / ความเสี่ยง / สมมติฐาน
- Planning Progress เป็น desktop app Python/PySide6; อ่าน/เขียน Excel ผ่าน COM และ sync สองทาง มี audit log, roles, project settings และ CLI
- ปัจจุบันข้อมูลของแต่ละโปรเจกต์อยู่ใน SQLite แยกที่ `%LOCALAPPDATA%\PlanningProgress\projects\<id>\tracker.db`; README ระบุว่าเป็นข้อมูลแอปภายใน และ Phase 1 มีข้อจำกัดการใช้งานหลายผู้ใช้/หลายเครื่อง
- ข้อมูลจาก repo ไม่ยืนยัน interface, schema, เจ้าของข้อมูล, รุ่น, security model หรือ workflow ของ Database Connector และ CBS Account Comparator; ต้องขอข้อมูลจากผู้ดูแลทั้งสองระบบ
- การเขียน `tracker.db` โดยตรงอาจข้าม validation, audit, roles, pending writeback และ conflict handling; ห้ามใช้เป็นสมมติฐานของ design หากมีข้อเสนอให้ใช้ shared database ต้องพิสูจน์ ownership, contract, access controls และได้รับอนุมัติจากทุกฝ่ายก่อน
- Section PostgreSQL สำหรับหลายเครื่องใน `docs/spec.md` ถูกทำเครื่องหมายยกเลิกโดยผู้ใช้; discovery นี้เป็นเรื่องใหม่และไม่ทำให้ข้อเสนอนั้นกลับมามีผล
- ความเสี่ยงหลักคือการจับคู่ข้อมูลผิด, แหล่งข้อมูลหลายชุดขัดแย้ง, ข้อมูลอ่อนไหวถูกส่งให้ระบบที่ไม่มีสิทธิ์, และความล้มเหลว/ล่าช้าที่ไม่มีผู้รับผิดชอบ; ยังประเมินระดับความเสี่ยงจริงไม่ได้จนกว่าจะได้คำตอบจากเจ้าของระบบ

## คำถามที่ยังไม่มีคำตอบ (ถามผู้ใช้ก่อนสรุป architecture)
- ต้องการให้ workflow ใดระหว่างสามโปรแกรมทำงานร่วมกัน และงานใดสำคัญที่สุด?
- ต้องแลกเปลี่ยนข้อมูลประเภทใด ใครเป็นเจ้าของ/source-of-truth ของแต่ละข้อมูล?
- ใครดูแล Database Connector และ CBS Account Comparator และมีเอกสาร API/schema หรือข้อมูลตัวอย่างที่ลบข้อมูลจริงแล้วให้ดูหรือไม่?
- ต้องการข้อมูลทันทีหรือเป็นรอบ และต้องทำงานได้แค่ไหนเมื่อ offline หรือใช้หลายเครื่อง?
- มีข้อกำหนด authentication, permissions, audit, data classification หรือ network ที่ IT/เจ้าของระบบบังคับหรือไม่?
- ใครเป็นผู้ตัดสินเมื่อจับคู่ไม่ได้ มีรายการซ้ำ หรือข้อมูลสองระบบไม่ตรงกัน?
- มีข้อจำกัดหรือความชอบด้านไฟล์, API/service หรือ database ที่ผู้ดูแลทั้งสามระบบอนุญาตไว้แล้วหรือไม่?

### Database Connector handoff (ตัดออกแล้ว)
ส่วน Database Connector ของ discovery นี้ (Clarification เรียก Connector / เลือก Test Progress, ผลตรวจ T71, Round 21, Round 22: AC-I13..I36, AC-H1..H29, Q-H1..Q-H7) **เสร็จแล้ว** (commit 798bdcb) — ดูย้อนหลัง `git show 798bdcb:docs/spec.md`; contract ที่ใช้อยู่ดูที่ `docs/design.md` "Live contract — Database Connector handoff"; งานค้างคือ T85 (E2E โดยผู้ใช้). ส่วน CBS Account Comparator ด้านบนยังเป็น discovery ที่เปิดอยู่

---

# 2026-12-11 — Round 23: Database Connector — จับคู่ application กับ Group (เลือกในแอป ไม่ต้องพิมพ์ใน config.toml)

> **สถานะ: ผู้ใช้อนุมัติ spec แล้ว (2026-12-11, จุดอนุมัติที่ 1) — design / tasks: `docs/design.md` + `docs/tasks.md` หัวข้อ Round 23 (T86–)** — ต่อยอดจาก Round 22 (contract ดู `docs/design.md` "Live contract — Database Connector handoff"). งานฝั่ง Database Connector (ข้อ C) อยู่นอก repo นี้ **ผู้ใช้อนุมัติแล้ว (Q-G7)** ให้ทีมแก้และ build exe ใหม่

## เป้าหมาย
ปุ่ม "Open in Database Connector" ของ Round 22 ใช้ยาก: ต้องพิมพ์ `[[connector.mapping]]` ใน `config.toml` เองทุกเครื่อง, ชื่อต้องตรงทุกตัวอักษร, หายเมื่อแตก zip ใหม่ทับ และ 1 application ผูกได้แค่ 1 script ทั้งที่ผู้ใช้ต้องรันหลาย script
รอบนี้ให้ **1 application ผูกกับ 1 Group** ของ Database Connector (profile มากับ group เอง) โดยผู้ใช้ **เลือก group จาก drop-down เดียว** ในแอปตอนกดครั้งแรก เก็บการเลือกไว้ใน `app.db` แล้วครั้งต่อไปกดปุ่มเดียวก็เปิด Connector ที่ group นั้น ผู้ใช้กด "▶ Run Group" (ทุก script) หรือเลือก script แล้วกด "▶ Run Script" เองใน Connector
ผู้ได้ประโยชน์: ผู้ทดสอบ / PMO ที่ใช้หน้า Test Progress คู่กับ Database Connector

## สถานะปัจจุบัน (สำรวจแล้ว)
- Planning Progress: `services/connector_handoff.py` ส่ง request 5 field (`version`, `request_id`, `profile_name`, `group_name`, `script_name`); mapping มาจาก `config.toml` เท่านั้น (`ConnectorConfig.mappings`, key = `collapse(application)`); ปุ่ม disabled ถ้าไม่มี mapping ครบ; `connector_path` มาจาก `config.toml` เท่านั้น, ไม่ค้นหา exe เอง
- Database Connector (`handoff_protocol.py`): `ALLOWED_FIELDS` = 5 field และ **บังคับครบทุก field** (`missing_field` -> `invalid`); `resolve_script_target` หา group ด้วย `profile` + `name` แบบ exact แล้วหา script แบบ exact; ถ้า `profile_name` ≠ profile ที่เลือกอยู่ใน Connector -> `profile_mismatch` (Connector ไม่สลับ profile และไม่ connect เอง)
- Database Connector เก็บ group ใน `script_groups.json` ข้าง exe (`APP_DIR` = โฟลเดอร์ของ exe เมื่อเป็น frozen build) รูปแบบ `{"version":1,"groups":[{"name","profile","scripts":[{"name","query",...}]}]}` และยังอ่านรูปแบบเก่าที่เป็น list ของ group ตรง ๆ ได้; group ที่ไม่มี `name` ถูกข้าม
- exe ปัจจุบัน `dist/DatabaseConnector_2026-12-03/DatabaseConnector.exe` build ก่อนมี handoff (Round 20/21) และในโฟลเดอร์นั้นมี `db_profiles.json` แต่ **ไม่มี** `script_groups.json`
- `app.db` อยู่ที่ root ของแอปบนเครื่องนั้น (`%LOCALAPPDATA%\PlanningProgress\app.db`) ใช้ร่วมทุกโปรเจกต์บนเครื่องเดียวกัน ไม่ได้แชร์ข้ามเครื่อง

## การตัดสินใจในรอบนี้ (เลือกแบบง่ายที่สุด — ผู้ใช้ยืนยันได้ที่จุดอนุมัติ)
- **D23-1 เก็บที่ไหน:** mapping application -> group เก็บใน `app.db` ของ**เครื่องนั้น (per PC)** ใช้ร่วมทุกโปรเจกต์บนเครื่อง, key = `collapse(application)` (ไม่สนช่องว่าง / ตัวพิมพ์ เหมือนเดิม) ไม่เขียนลงไฟล์ Excel ที่แชร์ เหตุผล: Database Connector และ `script_groups.json` ก็เป็นของแต่ละเครื่องอยู่แล้ว และ shared DB ถูกยกเลิกไปแล้ว
- **D23-2 mapping เก็บอะไร:** `profile_name` + `group_name` ตามที่อ่านจาก `script_groups.json` (ค่า exact ไม่ trim) — ผู้ใช้ไม่ได้เลือก profile เอง
- **D23-3 path ของ Connector:** ใช้ path ที่ผู้ใช้เลือกใน dialog (เก็บใน `app.db` per PC) ก่อน ถ้าไม่มีใช้ `[connector] connector_path` ใน `config.toml` (Round 22) ถ้าไม่มีทั้งสอง = ยังไม่รู้ path; `script_groups.json` = ไฟล์ชื่อนี้ใน**โฟลเดอร์เดียวกับ exe** ที่ใช้ launch; ยังคงไม่ค้นหา exe เอง
- **D23-4 `[[connector.mapping]]` เดิมใน config.toml:** ยังใช้ได้เป็น **fallback** ทำงานแบบ Round 22 เดิม (ส่ง script เดียว) เฉพาะ application ที่ยังไม่มี mapping ใน `app.db`; ไม่ import, ไม่แก้ไฟล์ `config.toml`; เมื่อผู้ใช้เลือก group ใน dialog แล้ว mapping ใน `app.db` ชนะเสมอ
- **D23-5 protocol:** คง `version: 1`; `script_name` กลายเป็น optional — request ที่**ไม่มี field `script_name`** = เลือก group อย่างเดียว (ไม่เลือก script ใด — Q-G2); request ที่มี `script_name` = เลือก script แบบ Round 22 (ยกเว้นเรื่อง profile ตาม D23-6)
- **D23-6 สลับ profile ให้ (Q-G1, ใช้กับทั้ง request group-only และ request แบบมี script ของ Round 22):** Connector หา group ด้วย `profile_name` + `group_name` ที่ขอ (ไม่ใช่ใน profile ปัจจุบันเท่านั้นอีกต่อไป) ถ้า profile ที่ขอ ≠ profile ที่เลือกอยู่ Connector **สลับ drop-down profile ให้เอง โดยใช้ขั้นตอนเดียวกับที่ผู้ใช้เลือก profile เองใน drop-down** (`on_profile_selected` -> `load_profile_data`) ซึ่งตามโค้ดปัจจุบันจะ**ปิด connection เดิมของ profile ก่อนหน้า**และล้างสถานะ session (Excel ที่โหลด / parameter) แล้วขึ้น "Not Connected" — ถือว่าปลอดภัยเพราะเป็นพฤติกรรมเดียวกับการสลับด้วยมือ และ Connector ตอบ `busy` อยู่แล้วเมื่อมีงานรัน / dialog ค้าง (ไม่สลับระหว่างรัน); **ไม่ connect และไม่รันอะไร** ผู้ใช้กด Connect เอง; ถ้า profile เท่ากับที่เลือกอยู่ ไม่สลับ connection เดิมคงอยู่; ถ้า profile ที่ขอไม่มีใน profile ที่บันทึกไว้ของ Connector (`db_profiles.json`) -> ไม่เปลี่ยนอะไรและตอบ `profile_mismatch` (ความหมายใหม่: "profile ของ group ไม่มีใน Connector")

## ขอบเขต (In scope)
### A. Planning Progress — mapping และ dialog
1. อ่าน `script_groups.json` ข้าง exe แบบ **read-only** ได้รายการ group (คู่ `profile` + `name`) และจำนวน script ของแต่ละ group; ไม่อ่าน / แสดง / log / เก็บค่า `query` หรือ field อื่นของ script
2. Dialog "เลือก Group" มี **drop-down เดียวที่พิมพ์ค้นหาได้** แสดงชื่อ group เป็นข้อความหลัก และ "<n> scripts · profile <p>" เป็นข้อความรอง; pre-select group ที่ชื่อคล้าย application; ปุ่ม OK / Cancel; ปุ่ม "Browse…" เลือก `DatabaseConnector.exe` เมื่อหา `script_groups.json` ไม่เจอ / ยังไม่มี path
3. ตาราง mapping ใน `app.db` (migration ใหม่ของ `migrations_app`) + path ของ Connector ที่เลือกใน dialog
4. ปุ่ม "Open in Database Connector": ไม่มี mapping -> เปิด dialog -> OK = บันทึก + ส่ง request; มี mapping -> ส่ง request ทันที (ไม่ถาม)
5. บรรทัดข้อมูลใต้/ข้างปุ่มสำหรับแถวที่เลือก: "<app> เปิด group <group> (profile <p>)" + ปุ่ม "Change group" (เปิด dialog อีกครั้ง; OK = บันทึก **และ**เปิด Connector ที่ group ใหม่ — Q-G3)
6. Request แบบ group-only (ไม่มี `script_name`) สำหรับ mapping ใน `app.db`; request แบบมี `script_name` สำหรับ fallback จาก `config.toml`
7. ข้อความ i18n (TH/EN) ใหม่, อัปเดต README หัวข้อ "Database Connector handoff" (วิธีใหม่ + config.toml เป็นทางเลือกเดิม)

### B. Planning Progress — คงกฎ Round 22
- ไม่รันอะไรอัตโนมัติ, ไม่ส่ง SQL / credential / คำสั่ง run, ไม่แตะ project `tracker.db` / Excel / `refresh_all`, pipe และการตรวจ owner SID / timeouts / launch rules เดิมทั้งหมด

### C. Database Connector (repo อื่น — ผู้ใช้อนุมัติแล้ว 2026-12-11, Q-G7)
1. `handoff_protocol.py`: รับ request ที่ไม่มี `script_name` (group-only); ถ้ามี `script_name` ตรวจแบบเดิม; resolve group ด้วย profile + name ที่ขอ แล้วบอกว่าต้องสลับ profile หรือไม่ (ไม่ตอบ `profile_mismatch` เพียงเพราะ profile ปัจจุบันต่างกันอีกต่อไป — D23-6)
2. `database_connect_gui.py`: สลับ profile ตาม D23-6 (ไม่ connect, ไม่รัน); request group-only -> เปิด Script Groups, เลือก group นั้น, แสดงรายการ script ของ group, **ไม่เลือก script ใด** (Q-G2), **ไม่รันอะไร**, ACK `ok`; request แบบมี script -> เลือก script เหมือนเดิม; ข้อความใน log ของ Connector สำหรับ group-only ("เลือก Group ไว้ให้แล้ว — กด Connect ถ้ายังไม่ได้เชื่อมต่อ แล้วกด ▶ Run Group หรือเลือก Script แล้วกด ▶ Run Script เอง") และเมื่อมีการสลับ profile ให้บอกว่าสลับเป็น profile ไหนและต้องกด Connect เอง; ข้อความ `profile_mismatch` เปลี่ยนเป็น "profile ของ group ไม่มีใน Connector"
3. Build `DatabaseConnector.exe` ใหม่ไว้ในโฟลเดอร์ dist **ใหม่** ข้างโฟลเดอร์เดิม (เช่น `dist/DatabaseConnector_<date>/`) **ไม่แตะ** `dist/DatabaseConnector_2026-12-03/`; copy `db_profiles.json` และ `script_groups.json` จากโฟลเดอร์ source ของ Connector ไปวางข้าง exe ใหม่

## นอกขอบเขต (Out of scope)
- เลือก / ผูก script รายตัว หรือหลาย group ต่อ application (1 application = 1 group)
- ลบ mapping จาก UI (เปลี่ยนได้ด้วย "Change group" เท่านั้น), หน้าจัดการ mapping รวม, import/export mapping
- แชร์ mapping ข้ามเครื่อง หรือเขียน mapping ลง Excel / `config.toml`
- แก้ / สร้าง group หรือ script ของ Connector จาก Planning Progress, เขียน `script_groups.json`
- ให้ Connector connect หรือรัน script / group อัตโนมัติ (สลับ drop-down profile อยู่ใน scope ตาม D23-6 แต่ connect ผู้ใช้กดเอง)
- เปลี่ยนวิธีที่ Connector ปิด connection / ล้าง session ตอนสลับ profile (ใช้ของเดิมตามที่เป็นอยู่)
- รับผลการรันกลับมาจาก Connector, อัปเดตสถานะ Test Progress อัตโนมัติ
- ค้นหา `DatabaseConnector.exe` บนเครื่องเอง
- ตรวจล่วงหน้าว่า group ใน mapping ยังอยู่ใน `script_groups.json` ก่อนส่ง (Connector ตอบ `not_found` เอง)

## User stories
- **US-G1** ในฐานะผู้ทดสอบ ฉันต้องการเลือก group ของ Database Connector ให้ application จาก drop-down ครั้งเดียวในแอป เพื่อไม่ต้องพิมพ์ชื่อใน `config.toml`
- **US-G2** ในฐานะผู้ทดสอบ ฉันต้องการกดปุ่มเดียวแล้ว Connector เปิด group ของ application นั้น เพื่อกด Run Group หรือ Run Script ได้เลย
- **US-G3** ในฐานะผู้ทดสอบ ฉันต้องการเห็นว่าแถวที่เลือกจะเปิด group ไหน และเปลี่ยน group ได้ เพื่อแก้เมื่อเลือกผิดหรือ Connector เปลี่ยนชื่อ group
- **US-G4** ในฐานะผู้ใช้ที่อัปเดต Planning Progress ด้วย zip ใหม่ ฉันต้องการให้การจับคู่ยังอยู่ เพื่อไม่ต้องตั้งใหม่
- **US-G5** ในฐานะผู้ใช้ที่ตั้ง `[[connector.mapping]]` ไว้แล้ว ฉันต้องการให้ปุ่มยังใช้ได้เหมือนเดิมจนกว่าจะเลือก group ใหม่

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest (UI ใช้ `pytest-qt` / fake dialog ตามแนวเดิม, pipe / launcher ใช้ fake ตาม Round 22); ข้อ C ทดสอบด้วย pytest ใน repo ของ Database Connector ยกเว้น AC-G30 ที่ผู้ใช้ตรวจเอง (build + E2E)

### อ่านรายการ group (A1, D23-3)
- **AC-G1** Given `script_groups.json` รูปแบบ `{"version":1,"groups":[...]}` ข้าง exe When อ่านรายการ Then ได้ทุก group ที่มี `name` เป็นข้อความไม่ว่าง เป็นรายการ (`profile`, `name`, จำนวน script) ตามลำดับในไฟล์; group ที่ไม่มี `name` / `scripts` ไม่ใช่ list นับเป็น 0 script หรือถูกข้ามตามกติกาเดียวกับ Connector (ไม่มี `name` = ข้าม)
- **AC-G2** Given ไฟล์รูปแบบเก่า (JSON เป็น list ของ group) When อ่าน Then ได้ผลเหมือน AC-G1
- **AC-G3** Given ไฟล์มี `query` / field อื่นใน script When อ่านรายการ Then ผลลัพธ์ที่คืนมาไม่มีค่า `query` หรือ field ของ script ใด ๆ (มีแค่ profile, name, จำนวน) และ log ไม่มีข้อความจากไฟล์
- **AC-G4** Given การอ่านรายการ When อ่านเสร็จ (สำเร็จหรือล้ม) Then ไฟล์ `script_groups.json` ไม่ถูกเปลี่ยน (เนื้อหาและ mtime เท่าเดิม)
- **AC-G5** Given ไม่มี path (ไม่มีทั้งใน `app.db` และ `config.toml`) / exe ไม่มีจริง / ไม่มี `script_groups.json` ข้าง exe / อ่านไม่ได้ (JSON เสีย, ไม่ใช่ UTF-8, โครงสร้างไม่ใช่ dict หรือ list, เปิดไฟล์ไม่ได้) / มีไฟล์แต่ 0 group When อ่านรายการ Then ได้ผลเป็นสถานะที่แยกกันได้ (`no_path`, `path_not_found`, `no_file`, `unreadable`, `empty`) ไม่ raise
- **AC-G6** Given มี path ทั้งที่เลือกใน dialog (`app.db`) และ `connector_path` ใน `config.toml` When หา exe Then ใช้ path จาก `app.db`; Given มีแค่ใน `config.toml` Then ใช้ค่านั้น; path ที่ใช้อ่าน `script_groups.json` และ path ที่ใช้ launch เป็นค่าเดียวกันเสมอ

### Dialog เลือก group (A2)
- **AC-G7** Given อ่านรายการได้ When เปิด dialog Then มี drop-down เดียว แต่ละรายการแสดงชื่อ group และข้อความรอง "<n> scripts · profile <p>"; group ชื่อเดียวกันต่าง profile แสดงเป็นคนละรายการ
- **AC-G8** Given drop-down When พิมพ์ข้อความ Then เหลือเฉพาะรายการที่ชื่อ group มีข้อความนั้น (ไม่สนตัวพิมพ์)
- **AC-G9 (pre-select)** Given application "App-A" When เปิด dialog ครั้งแรก (ยังไม่มี mapping) Then pre-select group แรกตามลำดับในไฟล์ที่ `collapse(name)` เท่ากับ `collapse(application)`; ถ้าไม่มี ใช้ group แรกที่ `collapse(name)` มี `collapse(application)` อยู่ข้างใน หรือกลับกัน; ถ้าไม่มีเลย ไม่ pre-select และปุ่ม OK disabled จนกว่าจะเลือก
- **AC-G10** Given มี mapping อยู่แล้ว (เปิดจาก "Change group") When เปิด dialog Then pre-select group ใน mapping ถ้ายังอยู่ในรายการ ไม่งั้นใช้กติกา AC-G9
- **AC-G11** Given สถานะ `no_path` / `path_not_found` / `no_file` When เปิด dialog Then แสดงข้อความบอกว่าหารายการ group ของ Database Connector ไม่เจอ + ปุ่ม "Browse…" เลือกไฟล์ `.exe`; OK disabled; Given เลือก exe แล้ว Then path ถูกบันทึกใน `app.db` และโหลดรายการใหม่ทันที
- **AC-G12** Given สถานะ `unreadable` / `empty` When เปิด dialog Then แสดงข้อความแยกกัน (อ่านไฟล์ไม่ได้ / ยังไม่มี group ใน Database Connector — ให้สร้าง group ใน Connector ก่อน) OK disabled และยังกด "Browse…" ได้; ข้อความไม่มีเนื้อหาไฟล์
- **AC-G13** Given dialog When กด Cancel / ปิดหน้าต่าง Then ไม่มีการเขียน `app.db`, ไม่ launch / ไม่ส่ง request, mapping เดิม (ถ้ามี) คงเดิม (path ที่เลือกผ่าน "Browse…" ระหว่างนั้นถูกบันทึกแล้วตาม AC-G11)

### เก็บ mapping (A3, D23-1, D23-2)
- **AC-G14** Given migration ใหม่ When เปิด `app.db` เดิม Then ตาราง / key ใหม่ถูกสร้าง ข้อมูลเดิมไม่หาย; เปิดซ้ำไม่ error
- **AC-G15** Given เลือก group แล้วกด OK When บันทึก Then `app.db` มี 1 แถวต่อ `collapse(application)` เก็บ `profile_name` + `group_name` ตรงตามไฟล์ทุกตัวอักษร; บันทึกซ้ำของ application เดียวกัน (เช่น "App-A" กับ " app-a ") แทนที่แถวเดิม ไม่เพิ่มแถว
- **AC-G16** Given mapping บันทึกจากโปรเจกต์หนึ่ง When เปิดอีกโปรเจกต์บนเครื่องเดียวกันที่มี application ชื่อเดียวกัน (ต่างช่องว่าง / ตัวพิมพ์) Then ได้ mapping เดียวกัน
- **AC-G17** Given mapping ใน `app.db` When เปลี่ยน / ลบ `config.toml` แล้วเปิดแอปใหม่ Then mapping และ path ที่เลือกยังอยู่ครบ
- **AC-G18** Given บันทึก mapping / path When ตรวจ Then ไม่มีการเขียน project `tracker.db`, Excel หรือ `config.toml`

### ปุ่มและการส่ง request (A4, A6, D23-4, D23-5)
- **AC-G19** Given แถวที่เลือกมี application ไม่ว่าง When แสดงหน้า Then ปุ่ม enabled ทุก role (มี mapping หรือไม่ก็ตาม); Given ไม่มีแถวที่เลือก หรือ application ว่าง Then disabled + tooltip เดิม; ระหว่างส่ง request กดซ้ำไม่ได้ (เดิม)
- **AC-G20** Given application ไม่มี mapping ใน `app.db` และไม่มีใน `config.toml` When กดปุ่ม Then เปิด dialog; OK -> บันทึก mapping แล้วส่ง request group-only หนึ่งครั้ง; Cancel -> ไม่ส่ง
- **AC-G21** Given มี mapping ใน `app.db` When กดปุ่ม Then ไม่เปิด dialog, ส่ง request group-only ทันที: JSON มี field `version`=1, `request_id`, `profile_name`, `group_name` เท่านั้น (ไม่มี `script_name`) ค่าเท่ากับที่เก็บไว้
- **AC-G22 (fallback)** Given application ไม่มี mapping ใน `app.db` แต่มี `[[connector.mapping]]` ครบใน `config.toml` When กดปุ่ม Then ไม่เปิด dialog และส่ง request 5 field แบบ Round 22 เหมือนเดิมทุก byte; Given มีทั้งสองแหล่ง Then ใช้ `app.db` (group-only); Given `config.toml` mapping ไม่ครบ Then ถือว่าไม่มี -> เปิด dialog
- **AC-G23** Given ผลจาก Connector (`ok` / `not_found` / `ambiguous` / `profile_mismatch` / `invalid` / `busy` และ outcome ฝั่ง client ของ Round 22) When แสดงผล Then ข้อความสำหรับ request group-only อ้างถึง group + profile (ไม่อ้างถึง script); `ok` บอกว่า Connector เลือก profile + group ให้แล้ว ให้กด Connect (ถ้ายังไม่ได้เชื่อมต่อ) แล้วกด Run Group หรือเลือก script แล้วกด Run Script; `not_found` แนะนำ "Change group"; `profile_mismatch` บอกว่า profile ของ group ไม่มีใน Database Connector; `invalid` บอกว่า Database Connector อาจเป็นรุ่นเก่าที่ยังไม่รองรับการเปิดตาม group; ไม่มี path / payload / เนื้อหาไฟล์ในข้อความ
- **AC-G24** Given การกดปุ่มทุกกรณี When ตรวจ Then ไม่มีการส่ง field อื่นนอกจากที่ระบุ, ไม่มี `query` / SQL / credential, app log 1 บรรทัดต่อการส่ง (request_id + outcome) เหมือน Round 22, และ test Round 22 ของ pipe / launch / timeout / owner check ยังผ่าน

### บรรทัดข้อมูลและ Change group (A5)
- **AC-G25** Given แถวที่เลือกมี mapping ใน `app.db` When แสดงหน้า Then บรรทัดข้อมูลแสดง "<app> เปิด group <group> (profile <p>)" (EN: "<app> opens group <group> (profile <p>)") และปุ่ม "Change group" enabled; Given mapping มาจาก `config.toml` Then แสดง group + script + profile และระบุว่ามาจาก config.toml; Given ไม่มี mapping Then แสดงว่ายังไม่ได้เลือก group (กดปุ่มเปิดเพื่อเลือก); Given ไม่มีแถว / application ว่าง Then บรรทัดว่างและ "Change group" disabled; เปลี่ยนแถวแล้วบรรทัดเปลี่ยนตาม
- **AC-G26** Given กด "Change group" When เลือก group แล้ว OK Then บันทึก mapping ใหม่ (แทนที่ของเดิมหรือแทน fallback จาก `config.toml`), บรรทัดข้อมูลอัปเดตทันที **และ**ส่ง request group-only ของ group ใหม่หนึ่งครั้ง (launch Connector ถ้ายังไม่รัน ตามกฎ Round 22) เหมือน AC-G20; Cancel -> ไม่บันทึก ไม่ส่ง

### Database Connector (C — repo อื่น, ผู้ใช้อนุมัติแล้ว)
- **AC-G27 (protocol)** Given request ที่มี `version`, `request_id`, `profile_name`, `group_name` และไม่มี `script_name` When `parse_handoff_request` Then ผ่าน และได้ request ที่ระบุว่าไม่มี script; Given มี `script_name` Then ตรวจและ resolve เหมือน Round 22 ทุกกรณี (test เดิมผ่านทั้งหมด); Given `script_name` เป็น `null` / ว่าง / ไม่ใช่ข้อความ Then `invalid`; field ต้องห้าม / field แปลก / ขาด field อื่น ยัง `invalid` เหมือนเดิม
- **AC-G28 (resolve group, ทั้ง group-only และแบบมี script)** Given request When resolve Then profile ที่ขอไม่มีใน profile ที่บันทึกไว้ของ Connector -> `profile_mismatch`; ไม่พบ group (profile + name exact ใน profile ที่ขอ) -> `not_found`; พบมากกว่า 1 -> `ambiguous`; (แบบมี script) ไม่พบ / ซ้ำ script -> `not_found` / `ambiguous` เหมือนเดิม; พบ 1 -> ผลบอก group (และ script ถ้ามี) และ "ต้องสลับ profile" = profile ที่ขอ ≠ profile ปัจจุบัน; **profile ปัจจุบันต่างกันไม่ทำให้เป็น `profile_mismatch` อีกต่อไป**; ไม่แก้ `groups`
- **AC-G29 (apply group-only)** Given request group-only ที่ resolve ได้ When Connector apply Then หน้าต่าง Script Groups เปิด, group นั้นถูกเลือกและแสดงรายการ script ของ group, **ไม่มี script ใดถูกเลือก**, ไม่เรียก run / connect ใด ๆ, ACK `ok`, log ของ Connector มีแค่ request_id + status + ข้อความ group-only; กรณี busy คงเดิม
- **AC-G29a (สลับ profile)** Given resolve ได้และ profile ที่ขอ ≠ profile ปัจจุบัน (request group-only หรือแบบมี script) When apply Then drop-down profile ถูกตั้งเป็น profile ที่ขอผ่านขั้นตอนเดียวกับการเลือกเอง (`load_profile_data`): connection เดิม (ถ้ามี) ถูกปิด, สถานะเป็น "Not Connected", ไม่มีการ connect / run, แล้วจึงเลือก group / script, ACK `ok` และ log บอกว่าสลับเป็น profile ใดและต้องกด Connect เอง; Given profile ที่ขอ = profile ปัจจุบัน Then ไม่เรียก `load_profile_data` และ connection เดิมยังอยู่; Given Connector busy (มีงานรัน / dialog / grab) Then ตอบ `busy` และไม่สลับ profile (เหมือน Round 22); Given resolve ไม่ได้ Then ไม่สลับ profile
- **AC-G29b (แบบมี script)** Given request แบบมี `script_name` (Round 22) ที่ resolve ได้ When apply Then เลือก script นั้นเหมือน Round 22 (รวมการสลับ profile ตาม AC-G29a) และ test เดิมของ Connector ที่ไม่เกี่ยวกับ profile ปัจจุบันยังผ่าน (test ที่คาดว่าได้ `profile_mismatch` เพราะ profile ปัจจุบันต่างกัน ปรับตาม spec นี้)
- **AC-G30 (build, ตรวจด้วยมือ)** Given อนุมัติแล้ว When build `DatabaseConnector.exe` ใหม่ Then exe อยู่ในโฟลเดอร์ dist ใหม่ (`dist/DatabaseConnector_<date>/`) ข้างโฟลเดอร์เดิม, `dist/DatabaseConnector_2026-12-03/` ไม่ถูกเปลี่ยน, โฟลเดอร์ใหม่มี `db_profiles.json` + `script_groups.json` ที่ copy จากโฟลเดอร์ source ของ Connector; ทดสอบ E2E: ชี้ Planning Progress ไปที่ exe ใหม่ (Browse…) กดปุ่มแล้ว Connector สลับ profile (ถ้าต่าง) และเลือก group โดยไม่ connect / ไม่รัน; บันทึกผลตรวจใน `docs/tasks.md`

### เอกสารและไม่ถดถอย (A7)
- **AC-G31** Given ข้อความใหม่ทั้งหมด When สลับภาษา TH/EN Then มีครบทั้งสองภาษา (test key ครบ); README หัวข้อ "Database Connector handoff" อธิบายวิธีเลือก group ในแอป, การเก็บแบบ per PC, ตำแหน่ง `script_groups.json` และว่า `[[connector.mapping]]` ยังเป็นทางเลือกเดิม
- **AC-G32** Given `pytest -q` When รันทั้งชุด Then ผ่าน (test Round 22 ที่ขัดกับ AC-G19 เรื่องปุ่ม disabled เมื่อไม่มี mapping ถูกปรับตาม spec นี้เท่านั้น)

## ข้อจำกัด / สมมติฐาน
- การสลับ profile (D23-6) ใช้ขั้นตอนเดิมของ Connector จึงมีผลเหมือนสลับด้วยมือ: connection ของ profile เดิมถูกปิด และ Excel / parameter ที่โหลดไว้ใน session ถูกล้าง ผู้ใช้ต้องกด Connect ใหม่ (ใส่รหัสผ่านเองตามปกติ); ไม่สลับระหว่างมีงานรัน เพราะ Connector ตอบ `busy` ก่อนแล้ว
- ถ้า Connector ที่รันอยู่เป็นคนละตัว / คนละโฟลเดอร์กับ exe ที่ Planning Progress รู้จัก รายการ group ใน dialog อาจไม่ตรงกับใน Connector -> อาจได้ `not_found`; แก้ด้วย "Browse…" / "Change group"
- Connector อ่าน `script_groups.json` ครั้งเดียวต่อ session และเขียนกลับเมื่อแก้ group; group ที่เพิ่งสร้างใน Connector จะเห็นใน dialog เมื่อ Connector บันทึกไฟล์แล้ว
- mapping เป็น per PC: แต่ละเครื่องเลือกเองครั้งแรก (ตาม D23-1)
- ไม่มี audit log สำหรับการเลือก / เปลี่ยน group (เหมือนปุ่ม Round 22 ที่ไม่มี audit) — app log บรรทัดเดียวพอ (ไม่มีชื่อไฟล์ / path)
- การแก้และ build Database Connector อยู่นอก repo นี้ (ผู้ใช้อนุมัติแล้ว); ห้าม commit / ลบไฟล์ใน repo ของ Connector โดยไม่ได้รับอนุมัติตามกฎออฟฟิศ; ระหว่างยังไม่ได้ build ใหม่ ส่วน A ทำและ test ได้ด้วย fake แต่ใช้งานจริงกับ exe เก่าไม่ได้ (exe 2026-12-03 ไม่มี handoff เลย)

## การตัดสินใจของผู้ใช้ (2026-12-11)
- **Q-G1:** Connector **สลับ drop-down profile ให้เอง** แต่ไม่ connect และไม่รัน ผู้ใช้กด Connect เอง ใช้กับทั้ง request group-only และ request แบบมี script ของ Round 22 -> D23-6, AC-G28, AC-G29a, AC-G29b; connection ที่เปิดกับ profile อื่นอยู่: ปิดตามขั้นตอนสลับ profile ที่ Connector มีอยู่แล้ว (ปลอดภัยเท่าการสลับด้วยมือ และ busy = ไม่สลับ)
- **Q-G2:** request group-only **ไม่เลือก script ใด** -> AC-G29
- **Q-G3:** OK ใน "Change group" = **บันทึกและเปิด Connector** ที่ group ใหม่ -> AC-G26
- **Q-G4:** mapping แยกต่อเครื่อง (per PC) ตาม D23-1
- **Q-G5:** ทุก role เลือก / เปลี่ยน group ได้ ตาม AC-G19
- **Q-G6:** ใช้กติกา pre-select ตาม AC-G9
- **Q-G7:** อนุมัติให้ทีมแก้ `handoff_protocol.py` / `database_connect_gui.py` และ build exe ใหม่ในโฟลเดอร์ dist ใหม่ (`dist/DatabaseConnector_<date>/`) ไม่แตะโฟลเดอร์เดิม และ copy `db_profiles.json` + `script_groups.json` จากโฟลเดอร์ source ไปข้าง exe ใหม่ -> C3, AC-G30

## คำถามที่ยังไม่มีคำตอบ
- ไม่มี (ตอบครบ 2026-12-11)
