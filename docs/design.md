# Design — uat_tracker

> รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม
> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/design.md` (คงไว้เฉพาะ section "Live contract — Database Connector handoff" ท้ายไฟล์)
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026) — Weekly Report mail, blank form, cross-tenant link, optional excel_path, short config, Status dropdown, date window: `git show 15a97aa:docs/design.md`

---

# 2026-11-25 — ลบโปรเจกต์ (Delete project)

อ้างอิง: `docs/spec.md` section "2026-11-25 — ลบโปรเจกต์ (Delete project)" (D1-D12, AC-1 ถึง AC-33) ผู้ใช้อนุมัติ A1-A8 ตามที่เขียน

## ภาพรวมแนวทาง
1. **service ใหม่ไฟล์เดียว** `services/delete_project.py` (แยกจาก `projects.py` เพราะมีงานไฟล์/zip/rollback แบบเดียวกับ `clear_project.py`) ใช้ `ProjectError` เดิมเป็น error ทุกกรณี ทำให้ CLI เดิม (`except ProjectError -> "NOT DONE: ..." exit 2`) และ UI (`error(self, friendly(exc))`) รองรับโดยไม่ต้องเพิ่มกลไก
2. **ลำดับ fail safely** ตาม A4: ตรวจ -> zip (เขียนเป็น `.part` แล้ว `os.replace` เมื่อเสร็จ) -> rename โฟลเดอร์เป็น `projects/.deleting-<id>-<stamp>` -> transaction ของ `app.db` (ลบแถว + event "deleted") -> `rmtree` โฟลเดอร์ชั่วคราว จุดที่แตะไฟล์ระบบผ่าน helper ระดับ module `_rename` / `_rmtree` เพื่อให้ test monkeypatch ได้ตรงจุด
3. **กันชั้นที่สองใน DB** migration `002_project_delete.sql` แทน trigger เดิมด้วย trigger ที่ abort เฉพาะแถว `archived = 0`
4. **id ไม่ใช้ซ้ำ** `AppDb.next_project_id()` นับ max จาก `project.id` รวมกับ `project_event.project_id`
5. **UI** ปุ่มแดงใต้ตาราง Archived ใน `_project_card` + `DeleteProjectDialog` (โครงเดียวกับ `ClearProjectDialog`) รันใน worker ที่เปิด `AppDb` ของตัวเอง (แบบ `relink_flow` เพราะ sqlite connection ข้าม thread ไม่ได้)
6. **CLI** `project delete <project> [--confirm-name NAME]` ใช้ service เดียวกัน

เหตุผล: ใช้ `require_manager`, `ProjectError`, `DANGER_QSS`, `run_in_worker`, รูปแบบ backup ของ `clear_project._backup` ที่มีอยู่แล้ว ไม่แตะ `clear_project.py` (feature ชั่วคราวที่จะถูกถอดออก จึงไม่ใช้ i18n key `danger.*` ร่วมกัน) ไม่เปลี่ยน schema ตาราง

## ไฟล์ที่สร้าง / แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `storage/migrations_app/002_project_delete.sql` (ใหม่) | `DROP TRIGGER project_no_delete;` แล้วสร้างใหม่ชื่อเดิม `BEFORE DELETE ON project WHEN OLD.archived = 0 BEGIN SELECT RAISE(ABORT, 'archive the project before deleting it'); END;` + คอมเมนต์อธิบายว่าเปลี่ยนนโยบาย "never deleted" (ห้ามแก้ `001_app.sql`) |
| `storage/app_db.py` | เพิ่ม `delete_project(project_id)`; แก้ `next_project_id()` ให้รวม id จาก `project_event` |
| `services/delete_project.py` (ใหม่) | `delete_project(...)`, `DeleteResult`, `DeleteLocked`, `what_is_deleted(...)`, helper `_rename`, `_rmtree`, `_write_backup` |
| `services/projects.py` | แก้ docstring บรรทัด "Archive only ... No delete." เท่านั้น (D12) |
| `ui/projects.py` | เพิ่ม `DeleteProjectDialog`; แก้ docstring ของ module |
| `ui/screens/settings.py` | `_project_card`: ปุ่ม `self.del_btn` ข้างปุ่ม Restore selected; เพิ่ม `_delete_archived()` |
| `ui/i18n.py` | key ใหม่ `proj.delete*`, `work.deleting` (EN + TH) |
| `cli_project.py` | subcommand `delete`, docstring / help ของ `project` |
| `README.md` | ส่วน Settings (บรรทัด ~291), คำสั่ง `project` (~332-333) และย่อหน้าสั้นเรื่องลบโปรเจกต์ + `delete-backups` |
| `tests/test_delete_project.py` (ใหม่, QA) | test ของ service / migration / CLI / UI ตาม AC |

## Interface สำคัญ

```python
# storage/app_db.py
class AppDb:
    def delete_project(self, project_id: str) -> None:
        """DELETE FROM project WHERE id=?. Caller wraps in transaction(); the trigger aborts unarchived rows."""

    def next_project_id(self) -> str:
        """p001, p002 ... one more than the highest id ever used (project table + project_event)."""


# services/delete_project.py
BACKUP_DIR_NAME = "delete-backups"          # <root>/delete-backups/<id>_<yyyymmdd-HHMMSS>.zip
TEMP_PREFIX = ".deleting-"                   # <root>/projects/.deleting-<id>-<stamp>/
DB_FILES = ("tracker.db", "tracker.db-wal", "tracker.db-shm")

class DeleteLocked(ProjectError):
    """Folder could not be renamed (file in use). Nothing deleted; backup_zip is kept."""
    backup_zip: Path

@dataclass(frozen=True)
class DeleteResult:
    project_id: str
    name: str
    backup_zip: Path
    leftover: Path | None                    # temp folder that could not be fully removed (D5.3)

def project_dir(base: Config, project_id: str) -> Path:
    """<root>/projects/<id>"""

def what_is_deleted(base: Config, project: dict) -> dict[str, str]:
    """For CLI / dialog text: {"folder": ..., "excel": ..., "backup_dir": ...}. Reads nothing."""

def delete_project(base: Config, appdb: AppDb, person: Person, project_id: str, *,
                   typed_name: str) -> DeleteResult:
    """Delete one ARCHIVED project for good (D1-D9). Raises ProjectError (DeleteLocked when the folder is in use)."""

def _write_backup(base: Config, project: dict, folder: Path | None, person: Person, stamp: str) -> Path:
    """Zip written as <name>.zip.part then os.replace -> <name>.zip. Any error: .part and temp db removed, re-raised."""

def _rename(src: Path, dst: Path) -> None:    # os.rename; monkeypatch point for AC-12
def _rmtree(path: Path) -> None:              # shutil.rmtree; monkeypatch point for AC-14


# ui/projects.py
class DeleteProjectDialog(QDialog):
    def __init__(self, base: Config, person: Person, project: dict, parent=None) -> None: ...
    # attrs for tests: self.typed (QLineEdit), self.go (QPushButton), self.result: DeleteResult | None


# ui/screens/settings.py
class SettingsScreen:
    def _delete_archived(self) -> None: ...   # self.del_btn.clicked
```

### ลำดับใน `delete_project` (ทุกข้อก่อนข้อ 6 ไม่เปลี่ยนอะไรเลย)
1. `require_manager(base, appdb, person)` -> ProjectError "Not allowed..." (AC-2)
2. `project = appdb.get_project(project_id)`; `None` -> `ProjectError(f"Unknown project {project_id}")` (AC-5)
3. `project["archived"] != 1` -> `ProjectError("Archive the project before deleting it")` (AC-3)
4. `typed_name.strip() != project["name"].strip()` -> `ProjectError("The typed name does not match the project name")` (AC-4, ตรงตัว ไม่ casefold)
5. `folder = project_dir(...)`; ถ้า `Path(excel_path).resolve()` อยู่ใต้ `folder.resolve()` -> `ProjectError` บอกให้ย้ายไฟล์ Excel ออก / Relink ก่อน (**เลือก abort** ตาม AC-7) ไม่สร้าง zip
6. `stamp = now("%Y%m%d-%H%M%S")`; `zpath = _write_backup(...)` ถ้า `OSError` / `sqlite3.Error` -> `ProjectError("Backup failed, nothing deleted: ...") from exc` (AC-10)
   - เนื้อ zip: ถ้ามี `folder/tracker.db` -> copy ด้วย `sqlite3.backup` ไปไฟล์ชั่วคราวใน `delete-backups/` แล้วเขียนเป็น `tracker.db` (ปิดทั้งสอง connection ใน `finally`); ทุกไฟล์อื่นใน `folder.rglob("*")` ตาม path สัมพัทธ์ ยกเว้น `DB_FILES` ที่ชั้นบนสุด; `manifest.json` = ทุก field ของแถว project (`PROJECT_COLS`) ที่ระดับบนสุด + `deleted_at`, `deleted_by` (`person.editor`), `data_dir`
   - ไม่มี `folder` -> zip มีแค่ `manifest.json` (AC-15)
7. ถ้ามี `folder`: `tmp = folder.parent / f"{TEMP_PREFIX}{id}-{stamp}"`; `_rename(folder, tmp)` ถ้า `OSError` -> `raise DeleteLocked(...)` ข้อความ "files of this project are in use: close other app windows / Excel / Explorer and try again. Backup kept: <zip>" (AC-12)
8. `with appdb.transaction(): appdb.delete_project(id); appdb.log_event(action="deleted", detail=f"name={name}; excel={excel_path}; backup={zpath}")` ถ้า error ใดๆ -> `_rename(tmp, folder)` (ถ้า rename กลับไม่ได้ `log.error` และใส่ path ชั่วคราวในข้อความ) แล้ว `raise ProjectError("Could not update app.db, nothing deleted: ...") from exc` (AC-13)
9. `_rmtree(tmp)` ถ้า `OSError` -> `log.warning("... folder left: %s", tmp)` และ `leftover = tmp if tmp.exists() else None` ไม่ raise (AC-14)
10. `log.info(...)` แล้วคืน `DeleteResult`

ข้อควรระวัง: service ไม่เปิดไฟล์ Excel ไม่เรียก `validate_workbook` / `copy_shared` / `open_project` (AC-6) connection ไปที่ tracker.db ทั้งหมด (`_with_repo` ใน `require_manager`, ตัว backup) ต้องปิดก่อนข้อ 7

### UI
- `_project_card` (ภายใน `if self.manager:` และ `if arch:` เดิม): วาง `ub` (Restore selected) และ `self.del_btn = button(t("proj.delete"))` + `setStyleSheet(DANGER_QSS)` ใน `QHBoxLayout` เดียวกัน (AC-23)
- `_delete_archived`: `row = self.arch_table.currentRow()`; `row < 0` -> return (AC-27); `dlg = DeleteProjectDialog(app.base, app.person, self.arch_rows[row], self)`; ถ้า `dlg.exec()` -> ทำแบบ `_unarchive` (`app.win.retranslate()` ถ้ามี + `self.ctx.refresh_all()`) (AC-25)
- `DeleteProjectDialog`: หัวข้อ `proj.delete_title` (มีชื่อ), รายการลบ `proj.delete_list` (ใส่ path โฟลเดอร์จาก `what_is_deleted`), รายการที่ไม่แตะ `proj.delete_kept_list` (มี path Excel และคำว่าไม่ถูกแตะ), `proj.delete_backup` (path `delete-backups`), ช่อง `proj.delete_type`, ปุ่ม `self.go` (`proj.delete_go`, `DANGER_QSS`, disabled จนพิมพ์ชื่อตรงด้วยกติกา `strip()` เดียวกับ service) (AC-24)
  - `_go`: `run_in_worker(self, t("work.deleting"), job, done, failed, name="delete-project")` โดย `job` เปิด `projects.open_app_db(base)` เอง แล้ว `close()` ใน `finally`
  - `done(res)`: `self.result = res`; `info(self, t("proj.delete_done", p=res.backup_zip) + ("\n" + t("proj.delete_left", p=res.leftover) if res.leftover else ""))`; `self.accept()`
  - `failed(exc)`: `self.go.setEnabled(True)`; `error(self, friendly(exc))` dialog ไม่ปิด รายการ Archived ไม่ถูก refresh (AC-26)
- i18n key ใหม่ (EN + TH ไม่ว่าง, AC-28): `proj.delete`, `proj.delete_title`, `proj.delete_will`, `proj.delete_list`, `proj.delete_kept`, `proj.delete_kept_list`, `proj.delete_backup`, `proj.delete_type`, `proj.delete_go`, `proj.delete_done`, `proj.delete_left`, `work.deleting` ข้อความ error จาก service เป็นภาษาอังกฤษเหมือน `ProjectError` อื่นในระบบ

### CLI (`cli_project.py`)
- `d = ps.add_parser("delete", help="delete an ARCHIVED project for good (backup zip first; Excel file not touched)")`, `d.add_argument("project")`, `d.add_argument("--confirm-name", default=None)`
- ใช้ flow เดิม: ไม่มี profile -> 3, `find_project` ไม่เจอ -> "Unknown project" 2
- พิมพ์สิ่งที่จะถูกลบจาก `what_is_deleted` ก่อนเสมอ; ไม่มี `--confirm-name` -> พิมพ์บรรทัดสุดท้าย `NOT DONE: type the project name: --confirm-name "<name>"` return 2 (ไม่เรียก service)
- มี `--confirm-name` -> `delete_project(..., typed_name=args.confirm_name)` ชื่อผิด / ยังไม่ Archive / ไม่ใช่ manager -> `ProjectError` -> except เดิมพิมพ์ `NOT DONE: ...` return 2
- สำเร็จ: `Deleted <id> '<name>'. Backup: <zip>` (+ `Folder left, delete it yourself: <path>` ถ้ามี) return 0
- แก้ docstring module และ help ของ `project` ให้มี `delete`

## Data model / schema
- `app.db` `user_version` 1 -> 2 ด้วย `002_project_delete.sql` (trigger เท่านั้น ไม่เปลี่ยนตาราง) runner `_migrate` เดิมรองรับไฟล์ถัดไปอยู่แล้ว
- `project_event` ได้ action ใหม่ `"deleted"` แถวเก่าไม่ถูกแตะ (ไม่มี FK)
- ไฟล์ใหม่บนดิสก์: `<root>/delete-backups/<id>_<stamp>.zip` (ไม่ลบอัตโนมัติ) และอาจมี `<root>/projects/.deleting-<id>-<stamp>/` ค้างถ้าลบไม่หมด

## ความเสี่ยงและผลกระทบ
- **`require_manager` / `can_manage` เปิด tracker.db ของทุกโปรเจกต์** ถ้าโปรเจกต์ที่จะลบไม่มีโฟลเดอร์ (AC-15) `open_repository` จะสร้าง `projects/<id>/tracker.db` เปล่าขึ้นมาใหม่ระหว่างตรวจสิทธิ์ ผลคือ zip มี tracker.db เปล่า และโฟลเดอร์ถูก rename/ลบตามปกติ ผลลัพธ์ยังผ่าน AC-15 แต่ test ไม่ควร assert ว่า zip มี **แค่** `manifest.json` ถ้าไม่ได้ตรวจก่อน (ดู spec gap ในรายงาน) ไม่แก้ `_with_repo` เพราะนอก spec
- **Windows file lock** การ rename ล้มเหลวเมื่อมีโปรแกรมใดถือไฟล์ในโฟลเดอร์ (ตั้งใจ ใช้เป็นตัวตรวจ) แต่ OneDrive / antivirus อาจถือไฟล์ชั่วคราวทำให้ต้องกดซ้ำ ข้อความ error บอกให้ลองใหม่
- **sqlite connection ข้าม thread** worker ต้องเปิด `AppDb` ของตัวเอง ห้ามใช้ `app.appdb` ของ UI thread
- **test เดิม (AC-33)** `tests/test_projects.py::test_archive_hides_and_restores` ยิง `DELETE FROM project` ทั้งตารางขณะที่มีแถว `archived = 0` -> trigger ใหม่ยัง abort ด้วย `IntegrityError` test จึงยังผ่าน แค่คอมเมนต์ `# never deleted` ล้าสมัย `tests/test_auth.py:224` เป็น trigger ของ `app_user` ไม่เกี่ยว
- **ผู้ลบเสียสิทธิ์ manager** ถ้าโปรเจกต์ที่ลบเป็นที่เดียวที่เป็น Admin/PMO หลัง `refresh_all` ปุ่มต่างๆ จะหาย (พฤติกรรมตาม spec)
- **zip ใหญ่** ถ้า `backups/` ในโฟลเดอร์มี workbook backup มาก การลบใช้เวลานาน (รันใน worker แล้ว)
- **`[sync] backup_dir` ภายนอก** ไม่ถูกแตะ (A8) เพราะ service ทำงานเฉพาะ `projects/<id>/`

---

# 2026-11-26 — นำเข้า / เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์ SharePoint

อ้างอิง: `docs/spec.md` section "2026-11-26 — นำเข้า / เปลี่ยนไฟล์ Excel ของโปรเจกต์จากลิงก์ SharePoint" (E-1 ถึง E-15, AC-1 ถึง AC-38) และ "การตัดสินใจของผู้ใช้ (26-Nov-2026)" ท้าย section: **Q1 ไม่มีปุ่มแยก** ปุ่ม `proj.import` เดิมถามก่อนว่า "เลือกไฟล์…" หรือ "วางลิงก์ SharePoint…"; Q2 ลิงก์อยู่ใน event detail เท่านั้น; Q3/Q4 banner และ CLI นอกขอบเขต; Q5 สิทธิ์ `require_manager`; Q6 มีหน้าต่างยืนยัน; E2, E6 ตามข้อเสนอ

## ภาพรวมแนวทาง
1. **resolver ของไฟล์ต่อยอดของเดิม ไม่แก้ของเดิม** ฟังก์ชันใหม่ `resolve_file_link(link, libraries=None)` ใน `services/sharepoint_link.py` ทำการตรวจเฉพาะของไฟล์ก่อน (Office Online ที่ไม่มี path -> `link_sharing`, `.`/`..`, ต้องลงท้าย `.xlsx`) แล้ว **เรียก `resolve_link(...)` เดิม** เพื่อจับคู่ library (prefix ยาวที่สุด + `MountPoint` + ส่วนที่เหลือ) error `AttachmentDirError` จาก `link_location` / `resolve_link` ถูกแปลงเป็น `ExcelLinkError` code เดิม ทำให้ `resolve_link`, `link_location`, `resolve_attachment_link`, `set_attachment_link` ไม่ถูกแตะเลย (AC-12)
2. **exception ใหม่แยกจากไฟล์แนบ** `ExcelLinkError(ProjectError)` ใน `services/projects.py` (โครงเดียวกับ `AttachmentDirError`: `code`, `path`) **ไม่** subclass `AttachmentDirError` เพื่อไม่ให้ `except AttachmentDirError` ในหน้า Settings แปลเป็นข้อความ "โฟลเดอร์" ผิด UI แปลด้วย `t(f"proj.xl_{code}", p=path)` (E-15) เป็น subclass ของ `ProjectError` จึงไม่มีที่ไหนที่ catch `ProjectError` อยู่แล้วต้องแก้
3. **service ใช้ทางเดิม** แยกตัวกลางของ `import_project` / `relink` ออกเป็น `_import_file` / `_relink_file` (ย้ายโค้ดล้วน) ที่รับ `link_url: str | None` ฟังก์ชันเดิมเรียกด้วย `None` (detail และพฤติกรรม `OSError` เหมือนเดิมทุกตัวอักษร AC-27) ฟังก์ชันใหม่ `import_project_link` / `relink_link` = ตรวจสิทธิ์ (+ หาโปรเจกต์) -> `resolve_excel_link` -> ตัวกลางเดียวกันด้วย `link_url` ทุกการตรวจ (workbook, ชื่อไฟล์ซ้ำ, ชื่อโปรเจกต์, App ID 80%) จึงเป็นโค้ดชุดเดียว
4. **อ่านไฟล์ไม่ได้ (E-8)** เฉพาะเมื่อ `link_url` ไม่ใช่ None: `OSError` จาก `validate_workbook` / `app_ids_in` (ทั้งคู่ผ่าน `copy_shared`) -> `ExcelLinkError("link_unreadable", path)` ห่อเฉพาะสองจุดนี้ (ไม่ห่อการเขียน app.db / tracker.db เพื่อไม่ให้แปลผิดว่า "ไม่มีอะไรถูกบันทึก")
5. **UI** ปุ่ม `proj.import` เดิม (sidebar + `NoProjectWindow` ทั้งคู่เรียก `AppController.import_project`) -> `import_choice()` (QMessageBox 2 ปุ่ม + Cancel) -> `import_project_flow` เดิม หรือ `import_link_flow` ใหม่ ส่วนอ่านไฟล์ครั้งแรกใน worker แยกออกจาก `import_project_flow` เป็น `_read_new_project` ให้ทั้งสอง flow ใช้ หน้า Settings เพิ่มปุ่ม `proj.relink_link` ข้างปุ่ม Relink -> `relink_link_flow` (โครงเดียวกับ `relink_flow` + getText + confirm)

เหตุผล: กลไกแปลงลิงก์ / ตรวจไฟล์ / สร้างโปรเจกต์ / Relink มีอยู่ครบแล้ว งานรอบนี้คือ "ด่านหน้า" สำหรับไฟล์ + ส่งต่อเข้าทางเดิม ไม่มี dependency ใหม่ ไม่เปลี่ยน schema ทุก logic ทดสอบได้ด้วย pytest โดย inject / monkeypatch รายการ `SyncedLibrary` (ไม่อ่าน registry) และ `tmp_path` เป็น MountPoint

## ไฟล์ที่สร้าง / แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `services/sharepoint_link.py` | เพิ่ม `_OFFICE_PAGES`, `resolve_file_link()`; บรรทัดใน docstring module (ลิงก์ไฟล์) ไม่แก้ฟังก์ชันเดิม |
| `services/projects.py` | เพิ่ม `ExcelLinkError`, `resolve_excel_link()`, `validate_link_file()`, `import_project_link()`, `relink_link()`, helper `_validate()`, `_ids()`, `_source()`; แยก `_import_file()` / `_relink_file()` ออกจาก `import_project` / `relink` (พฤติกรรมเดิม); บรรทัดใน docstring module |
| `ui/projects.py` | เพิ่ม `import_choice()`, `_import_choice_box()`, `link_error_text()`, `import_link_flow()`, `relink_link_flow()`; แยก `_read_new_project()` ออกจาก `import_project_flow` (พฤติกรรมเดิม); import `QInputDialog`, `QLineEdit` (มีแล้ว), `QMessageBox` |
| `ui/app.py` | `AppController.import_project()` เรียก `import_choice()` ก่อน |
| `ui/screens/settings.py` | `_project_card`: ปุ่ม `self.relink_link_btn` ข้างปุ่ม Relink; method `_relink_link()` |
| `ui/i18n.py` | key ตามตาราง E-15 + `proj.import_how`, `proj.import_file` (EN + TH) |
| `tests/test_sharepoint_link.py` (ใหม่, QA) | resolver ของไฟล์ + characterization ของ `resolve_link` / `link_location` เดิม (AC-12) |
| `tests/test_excel_link.py` (ใหม่, QA) | service (a)/(b), UI, i18n |

## Interface สำคัญ

```python
# services/projects.py
class ExcelLinkError(ProjectError):
    """A SharePoint link that can't be used as a project's Excel file. `code` picks the UI text proj.xl_<code>.
    Codes: link_invalid, link_sharing, link_not_xlsx, link_not_synced, link_not_found, link_unreadable.
    `path` = cleaned link (first four) or the local path (link_not_xlsx for a folder, link_not_found,
    link_unreadable)."""

    def __init__(self, code: str, path: Path | str, message: str) -> None: ...
    code: str
    path: str


def resolve_excel_link(link: str, libraries: list[SyncedLibrary] | None = None) -> tuple[str, Path]:
    """-> (cleaned link, local .xlsx path that exists). resolve_file_link + exists / not a folder (E-7).
    Reads no file content. Raises ExcelLinkError."""


def validate_link_file(base: Config, path: Path) -> list[str]:
    """validate_workbook(path, base.header_overrides); OSError -> ExcelLinkError('link_unreadable', path)."""


def import_project(base: Config, appdb: AppDb, person: Person, *, path: Path) -> dict:      # unchanged behaviour
def relink(base: Config, appdb: AppDb, person: Person, project_id: str, new_path: Path) -> str:  # unchanged


def import_project_link(base: Config, appdb: AppDb, person: Person, *, link: str) -> dict:
    """(a) E-9: require_manager -> resolve_excel_link -> _import_file(..., link_url=url). Raises ProjectError /
    ExcelLinkError; nothing saved on error."""


def relink_link(base: Config, appdb: AppDb, person: Person, project_id: str, link: str) -> str:
    """(b) E-10: require_manager -> project exists -> resolve_excel_link -> _relink_file(..., link_url=url).
    Returns the same summary as relink()."""


def _import_file(base: Config, appdb: AppDb, person: Person, path: Path, link_url: str | None) -> dict:
    """Body of import_project after require_manager (moved code). detail = f"existing file {path}" + _source(link_url)."""


def _relink_file(base: Config, appdb: AppDb, person: Person, project: dict, new_path: Path,
                 link_url: str | None) -> str:
    """Body of relink after the project lookup (moved code).
    detail = f"{old} -> {new_path} ({summary})" + _source(link_url)."""


def _validate(base: Config, path: Path, link_url: str | None) -> list[str]:
    """validate_workbook; OSError re-raised as is when link_url is None, else ExcelLinkError('link_unreadable')."""


def _ids(path: Path, link_url: str | None) -> set[str]:
    """app_ids_in; same OSError rule as _validate."""


def _source(link_url: str | None) -> str:
    """'' or f' (SharePoint: {link_url})'."""


# services/sharepoint_link.py
_OFFICE_PAGES = ("doc.aspx", "wopiframe.aspx")

def resolve_file_link(link: str, libraries: list[SyncedLibrary] | None = None) -> Path:
    """Local path of a SharePoint .xlsx link (existence NOT checked). Raises ExcelLinkError
    (link_invalid / link_sharing / link_not_xlsx / link_not_synced)."""


# ui/projects.py
def _import_choice_box(parent) -> tuple[QMessageBox, QPushButton, QPushButton]:
    """Box text proj.import_how; buttons proj.import_file, proj.import_link (+ Cancel). Not shown."""

def import_choice(parent) -> str | None:
    """'file' / 'link' / None (Cancel / closed)."""

def link_error_text(exc: ExcelLinkError) -> str:
    """t(f'proj.xl_{exc.code}', p=exc.path)."""

def _read_new_project(parent, base, person, project: dict, on_done=None) -> None:
    """First read of a just-created project in a worker, then info(proj.imported) + on_done(project) (moved code)."""

def import_project_flow(parent, base, appdb, person, on_done=None) -> dict | None:    # unchanged behaviour
def import_link_flow(parent, base, appdb, person, on_done=None) -> dict | None: ...
def relink_link_flow(parent, base, appdb, person, project: dict, on_done=None): ...


# ui/screens/settings.py
class SettingsScreen:
    def _relink_link(self) -> None: ...      # self.relink_link_btn.clicked
```

### ลำดับใน `resolve_file_link` (ทุกข้อไม่แตะดิสก์)
1. `text = clean_link(link)`
2. `host, segs = link_location(text)` — `AttachmentDirError` (`link_invalid` / `link_sharing`) -> `raise ExcelLinkError(exc.code, text, <ข้อความไฟล์>) from exc` (AC-5 `/:x:/s/`, `/:x:/g/`; AC-8)
3. ถ้า segment สุดท้ายของ `urlsplit(text).path` (หลัง `unquote`, casefold) อยู่ใน `_OFFICE_PAGES` -> `ExcelLinkError("link_sharing", text, ...)` (AC-5 `Doc.aspx` / `WopiFrame.aspx`; ตรวจจาก path ของ URL ไม่ใช่ `segs` เพราะ `segs` อาจมาจาก `?id=`; ไม่อ่าน `file=` ตาม E-3)
4. ถ้ามี segment ที่ `strip()` เป็น `.` หรือ `..` -> `ExcelLinkError("link_invalid", text, ...)` (AC-11; ตรวจก่อนข้อ 5 ตามลำดับของ `resolve_link`)
5. `if not segs or not segs[-1].casefold().endswith(".xlsx")` -> `ExcelLinkError("link_not_xlsx", text, ...)` **ก่อน**หา library (AC-6, AC-7; ลิงก์โฟลเดอร์ `/:f:/r/...`, หน้า library ที่ `link_location` ตัด `Forms/*.aspx` ทิ้ง, `.xls`/`.xlsm`/`.csv` เข้าข้อนี้)
6. `return resolve_link(text, libraries)` — `AttachmentDirError("link_not_synced")` -> `ExcelLinkError("link_not_synced", text, ...)` (AC-1 ถึง AC-4, AC-9) (code อื่นจาก `resolve_link` ไม่ควรเกิดหลังข้อ 2-4 ถ้าเกิดให้แปลง code เดิมเหมือนกัน)

`ExcelLinkError` import จาก `.projects` (บรรทัด import เดิมมี `AttachmentDirError` อยู่แล้ว ไม่เกิด import วน เพราะ `projects.py` import `sharepoint_link` แบบ lazy ในฟังก์ชัน)

### ลำดับใน `resolve_excel_link`
1. `from .sharepoint_link import clean_link, resolve_file_link` (lazy แบบ `resolve_attachment_link`)
2. `url = clean_link(link)`; `path = resolve_file_link(url, libraries)`
3. `if not path.exists()` -> `ExcelLinkError("link_not_found", path, ...)` (AC-10 ทั้งกรณีโฟลเดอร์แม่มี / ไม่มี; ไม่ `mkdir` ไม่สร้างอะไร)
4. `if path.is_dir()` -> `ExcelLinkError("link_not_xlsx", path, ...)` (E-7 path ที่เป็นโฟลเดอร์)
5. `return url, path`

### ลำดับใน `import_project_link` / `relink_link`
- (a) `require_manager` (AC-15 ก่อนแปลงลิงก์) -> `url, path = resolve_excel_link(link)` -> `return _import_file(base, appdb, person, path, url)`
- (b) `require_manager` -> `project = appdb.get_project(project_id)` (`None` -> `ProjectError(f"Unknown project {project_id}")` ข้อความเดิม) -> `resolve_excel_link(link)` -> `return _relink_file(base, appdb, person, project, path, url)`
- `_import_file`: `_validate(...)` -> problems -> `ProjectError("This file can't be imported:\n- ...")` (ข้อความเดิม) -> ชื่อไฟล์ซ้ำ (ข้อความเดิม) -> `name_from_file` -> `_new_project(..., "imported", f"existing file {path}" + _source(link_url))`
- `_relink_file`: `_validate` -> problems "can't be linked" -> ชื่อซ้ำ -> `known` / `_ids(new_path, link_url)` / 80% (ข้อความเดิม) -> transaction เดิม detail `f"{project['excel_path']} -> {new_path} ({summary})" + _source(link_url)`
- `excel_path` ที่บันทึก = `str(path)` จาก resolver (ไม่ resolve symlink, ไม่ copy / rename ไฟล์) (AC-13, AC-20, AC-21)

### UI
- **ตัวเลือกวิธีนำเข้า (Q1)** `AppController.import_project`: `how = import_choice(self.win)`; `"file"` -> `import_project_flow(...)` เดิม; `"link"` -> `import_link_flow(self.win, self.base, self.appdb, self.person, on_done=lambda p: self.open_project(p["id"]))`; `None` -> ไม่ทำอะไร ปุ่มใน sidebar / `NoProjectWindow` ไม่แก้ (เงื่อนไขแสดงตาม `can_manage` เดิม) ดังนั้น AC-28 ตีความเป็น: ปุ่ม `proj.import` แสดงเมื่อ manager (เดิม) และกล่องที่ `_import_choice_box` สร้างมีปุ่ม `t("proj.import_link")`
- `_import_choice_box(parent)`: `QMessageBox(QMessageBox.Question, t("app"), t("proj.import_how"), parent=parent)`; `f = box.addButton(t("proj.import_file"), QMessageBox.AcceptRole)`; `k = box.addButton(t("proj.import_link"), QMessageBox.AcceptRole)`; `box.addButton(QMessageBox.Cancel)`; `import_choice` -> `box.exec()` แล้วดู `box.clickedButton()`
- `import_link_flow`:
  1. `link, ok = QInputDialog.getText(parent, t("proj.xl_link_title"), t("proj.xl_link_prompt"))`; `not ok or not link.strip()` -> `return None` (AC-30)
  2. `try: url, path = projects.resolve_excel_link(link); problems = projects.validate_link_file(base, path)` / `except projects.ExcelLinkError as exc: error(parent, link_error_text(exc)); return None` (AC-31); `problems` -> `error(parent, "\n".join(problems))` return None
  3. `confirm(parent, t("proj.import_link_q", u=url, p=path, n=projects.name_from_file(path)))` ไม่ -> return None (AC-29, AC-30)
  4. `p = projects.import_project_link(base, appdb, person, link=url)`; `ExcelLinkError` -> `link_error_text`; `ProjectError` อื่น -> `error(parent, str(exc))`; return None
  5. `_read_new_project(parent, base, person, p, on_done)`; `return p` (AC-29 `info(proj.imported)` + `open_project`)
- `relink_link_flow` (โครงเดียวกับ `relink_flow`):
  1. `getText` ชื่อเรื่องและ prompt เดียวกับข้างบน ยกเลิก/ว่าง -> `return None` ไม่เรียก service (AC-34)
  2. `url, path = projects.resolve_excel_link(link)` ใน UI thread (ไม่อ่านเนื้อไฟล์) `ExcelLinkError` -> `error(link_error_text)` return None
  3. `confirm(parent, t("proj.relink_link_q", u=url, p=path, n=project["name"]))` ไม่ -> return None
  4. `job`: `db = projects.open_app_db(base)` -> `projects.relink_link(base, db, person, project["id"], url)` -> `db.close()` ใน `finally`
  5. `done(summary)`: `info(parent, t("proj.relinked", s=summary))` + `on_done()`; `failed(exc)`: `error(parent, link_error_text(exc) if isinstance(exc, projects.ExcelLinkError) else friendly(exc))` (AC-34 ข้อความ ProjectError ที่ไม่มี code = `str(exc)`)
  6. `run_in_worker(parent, t("work.relinking"), job, done, failed, name="relink-link")`
- Settings `_project_card`: หลัง `row.addWidget(rl)` เพิ่ม `self.relink_link_btn = button(t("proj.relink_link"))`, `clicked -> self._relink_link`, `setVisible(self.manager)` (AC-32 เงื่อนไขเดียวกับ `rl`); `_relink_link` = `_relink` แต่เรียก `relink_link_flow(..., on_done=lambda: app.open_project(pid))` (AC-33)

### i18n (E-15)
key ทั้ง 12 ตัวในตาราง E-15 ของ spec (`proj.import_link`, `proj.relink_link`, `proj.xl_link_title`, `proj.xl_link_prompt`, `proj.import_link_q`, `proj.relink_link_q`, `proj.xl_link_invalid`, `proj.xl_link_sharing`, `proj.xl_link_not_xlsx`, `proj.xl_link_not_synced`, `proj.xl_link_not_found`, `proj.xl_link_unreadable`) และเพิ่มสำหรับ Q1:

| key | EN | TH |
|---|---|---|
| `proj.import_how` | How do you want to import the Excel file? | ต้องการนำเข้าไฟล์ Excel แบบไหน? |
| `proj.import_file` | Choose file… | เลือกไฟล์… |

`proj.import_link` ใช้เป็นข้อความปุ่มที่สองในกล่องเลือก (ข้อความตามตาราง spec) code ทุกตัวของ `ExcelLinkError` ต้องมี key `proj.xl_<code>` (AC-35) ไม่แตะ `proj.att_link_*` (AC-37) หมายเหตุ: `proj.xl_link_not_synced` (TH) อ้าง "นำเข้าไฟล์ Excel" ซึ่งตอนนี้คือปุ่มเดียวกันที่มีตัวเลือก "เลือกไฟล์…" ความหมายยังถูก

## Data model / schema
ไม่เปลี่ยน schema (`app.db` / `tracker.db`) ไม่มี column ลิงก์ (Q2) ลิงก์ที่ clean แล้วอยู่ใน `project_event.detail` ของ action `imported` / `relinked` เท่านั้น `excel_path` เป็น path ในเครื่องธรรมดา

## ความเสี่ยงและผลกระทบ
- **refactor `import_project` / `relink`** ย้ายโค้ดล้วน ถ้าพลาดกระทบการนำเข้า / Relink แบบเดิม ต้องคงข้อความ `ProjectError` ทุกข้อความ, ลำดับการตรวจ และ detail เดิม (`link_url=None` -> `_source` คืน `""`) และให้ `OSError` แบบเดิมยังหลุดออกไปเหมือนเดิมเมื่อไม่ใช่ลิงก์ test เดิมใน `tests/test_projects.py` ต้องผ่านโดยไม่แก้ (AC-27)
- **refactor `import_project_flow`** การย้ายส่วน worker ไป `_read_new_project` ต้องคง `name="import-project"`, ข้อความ `work.reading` และ `on_done(p)`
- **ตรวจไฟล์สองรอบตอนนำเข้า** UI เรียก `validate_link_file` ก่อน confirm แล้ว service ตรวจอีกรอบ (เหมือน flow เลือกไฟล์เดิม) ไฟล์ใน OneDrive ที่เป็น placeholder ถูก copy สองครั้ง ช้าขึ้นเล็กน้อย การตรวจรอบแรกอยู่บน UI thread เหมือนเดิม (ไม่ใช้ worker เพื่อไม่ขยาย scope)
- **`link_unreadable` แคบ** แปลงเฉพาะ `OSError` จาก `validate_workbook` / `app_ids_in` (รวม error ของ `tempfile` ในสองฟังก์ชันนี้ ซึ่งจะถูกรายงานว่า "อ่านไฟล์จาก OneDrive ไม่ได้" ด้วย ยอมรับได้) `OSError` ตอนสร้าง tracker.db ของโปรเจกต์ใหม่ (หลังบันทึกแถวใน app.db แล้ว) ยังหลุดออกไปแบบเดิม
- **ไม่มี test เดิมของ `sharepoint_link.py`** T31 ต้องเขียน characterization test ของ `resolve_link` / `link_location` (รวม `/:f:/r/`, `Forms/AllItems.aspx` ไม่มี `?id=`, `?RootFolder=`) ก่อนหรือพร้อมเพิ่ม `resolve_file_link` เพื่อยืนยัน AC-12
- **AC-10 "ไม่สร้างไฟล์/โฟลเดอร์"** `require_manager` เปิด tracker.db ของโปรเจกต์ที่มีอยู่ (`_with_repo`) ซึ่งอาจสร้างไฟล์ใต้ `<root>/projects/` ได้ test ควร assert ว่าไม่มีอะไรใหม่ใต้ MountPoint (`tmp_path` ของ OneDrive) ไม่ใช่ทั้ง `tmp_path`
- **ตัวพิมพ์ใน path** Windows ไม่สนตัวพิมพ์ `exists()` จึงผ่านแม้ลิงก์ต่างตัวพิมพ์จากโฟลเดอร์จริง `excel_path` ที่บันทึกจะเป็นตัวพิมพ์ตามลิงก์ (ไม่ใช่ตามดิสก์) ไม่มีผลต่อการใช้งานบน Windows
- **ชื่อไฟล์ / โฟลเดอร์ที่ OneDrive เปลี่ยนเอง** (เช่นอักขระที่ Windows ไม่รับ) จะได้ `link_not_found` ผู้ใช้ใช้ปุ่มเลือกไฟล์แทน (นอกขอบเขต)
- **กล่องเลือกวิธีนำเข้า** เพิ่มหนึ่งคลิกให้ผู้ใช้ที่เลือกไฟล์แบบเดิม (ตามที่ผู้ใช้ตัดสิน Q1) ไม่มี test เดิมของ flow นี้ที่ต้องแก้ (ตรวจแล้ว `tests/` ไม่มีการเรียก `import_project_flow` / `imp_proj_btn`)
- **README** spec ไม่ได้สั่งให้แก้ README รอบนี้จึงไม่มี task README (หัวหน้าตัดสินถ้าต้องการ)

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
