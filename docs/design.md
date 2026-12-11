# Design — uat_tracker

> รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม

---

# 2026-11-25 — หน้าตาใหม่ของเมล Weekly Report และชื่อสถานะ "มีความเสี่ยงล่าช้า"

อ้างอิง: `docs/spec.md` section 2026-11-25 (R1-R16, AC-1 ถึง AC-23)

## ภาพรวมแนวทาง
1. **ชื่อสถานะ** แก้ที่ตาราง label จุดเดียว (`LABEL_TH` / `LABEL_EN` ใน `traffic_light.py`) ทุกที่ที่อ่านตารางนี้ (i18n, alerts, weekly, `daily_job` ที่เขียน Excel) เปลี่ยนตามเอง ส่วนที่เป็นข้อความตายตัว (template JSON, README, คอมเมนต์) แก้ตรงตัว
2. **ข้อมูลรายงาน** `weekly_data.build_data` ยังเป็นที่เดียวที่คำนวณตัวเลข เพิ่มเฉพาะข้อมูลที่หน้าใหม่ต้องใช้ (จำนวนวันที่เลยกำหนดของแอปล่าช้า, รายการแอปข้อมูลไม่ครบ, ช่วง 7 วัน)
3. **หน้าเมล** เขียน `weekly_report.render` ใหม่เป็น HTML แบบ table + inline style ตามแบบที่อนุมัติ แยกเป็นฟังก์ชันย่อยทีละส่วน เหตุผลภาษาไทยสร้างใน `weekly_report` จากตัวเลขใน data (ไม่แตะ `Light.reason`)
4. **เรื่องภายใน** `render` ไม่รับข้อความ AI error / notes อีกต่อไป เรื่องผู้รับไปแสดงในหน้า preview และแจ้ง PMO ผ่าน `alert_pmo`

เหตุผล: ใช้กลไกเดิมให้มากที่สุด (label เดียว, `alert_pmo`, `_queue_traffic_lights` ที่เขียนทับคำเก่าอยู่แล้ว) ไฟล์ที่แก้มีน้อย และ logic ทุกส่วนทดสอบด้วย pytest ได้โดยไม่ต้องใช้ Qt

## ไฟล์ที่แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `services/traffic_light.py` | `LABEL_EN[AMBER] = "At risk of delay"`, `LABEL_TH[AMBER] = "มีความเสี่ยงล่าช้า"`; เพิ่ม `missing_fields(rec)` และให้ `compute` ใช้ (ข้อความ `reason` เหมือนเดิมทุกตัวอักษร) |
| `ui/i18n.py` | แก้คอมเมนต์; เพิ่ม key `wk.invalid` |
| `alerts/templates.py` | ไม่แก้โค้ด (`COLOR_TH` อ่านจาก label) |
| `services/daily_job.py` | แก้ docstring ของ `_queue_traffic_lights` เท่านั้น |
| `resources/project_template.json` | dropdown, conditional format และค่าตัวอย่าง "At risk" -> "At risk of delay" |
| `README.md` | ส่วนสถานะ Traffic Light, R3, Dashboard และ Weekly report ให้ตรงคำใหม่และช่วง 7 วัน |
| `services/weekly_data.py` | `days_ahead` default 7; key `due_next_2_weeks` -> `due_next_7_days`; ใน `delayed_or_at_risk` เพิ่ม `days_late` (กรณี overdue); เพิ่ม key `missing_data: list[{"id","app","fields"}]`; คง `review_queue` ไว้ใน data (ไม่แสดงในเมล) |
| `services/weekly_report.py` | `render(data, ai)` เขียนใหม่; `_reason_th`; ลบ `_KIND`, `_h`, `_table`, `_ai_html` เดิม; `generate` ไม่ส่ง notes เข้า render; `run_weekly` เพิ่ม `alert_pmo` เรื่องอีเมลไม่ถูกต้อง; เพิ่ม `preview_notes(r)` |
| `ui/weekly.py` | `WeeklyPreviewDialog` แสดงบรรทัดจาก `preview_notes(r)` ใต้บรรทัด AI |
| `tests/test_status_labels.py`, `tests/test_weekly.py` | แก้ assertion ที่อ้างคำ/หน้าเดิม และเพิ่ม test ตาม AC |

## Interface สำคัญ

```python
# services/traffic_light.py
def missing_fields(rec: dict) -> list[str]:
    """Blank required fields: 'Total TC', 'Planned Start', 'Planned Finish' (this order)."""

# services/weekly_report.py
def render(data: dict, ai: dict | None) -> tuple[str, str]:
    """(subject, html). Lays out numbers from build_data only; no calculation here."""

def _reason_th(a: dict, threshold: str) -> str:
    """Thai one-line reason for one row of data['delayed_or_at_risk'] (R8)."""

def preview_notes(r: dict) -> list[str]:
    """Lines for the preview dialog: invalid recipients (from r['invalid_recipients'])."""
```

### ส่วนของ `render` (ลำดับตามแบบ)
`_header`, `_summary_line`, `_ai_block` (เมื่อ `ai` ไม่ใช่ None), `_kpis`, `_status_bar`, `_watch_list`, `_overdue_plan`, `_defects`, `_due_week`, `_other`, `_footer` แต่ละตัวคืน `<tr>...</tr>` ของตารางหลักกว้าง 640px หัวข้อใช้ `_heading(th, en)` ตัวเดียว (บรรทัดไทยตัวหนา + บรรทัดอังกฤษเล็กสีเทา)

### `_reason_th` แยกกรณีจากข้อมูลที่มีอยู่
| เงื่อนไข (`reason_kind`, สถานะ, `fail`) | ข้อความ |
|---|---|
| `overdue` | เลยวันจบตามแผน ({planned_finish}) มา {days_late} วัน และยังไม่เสร็จ |
| `fail_rate` + ล่าช้า | Fail {pct_fail} เกินเกณฑ์ {threshold} |
| `fail_rate` + มีความเสี่ยงล่าช้า | มี Fail {fail} เคส ({pct_fail}) แต่ยังไม่เกินเกณฑ์ {threshold} |
| `time` + `fail == 0` | ทดสอบได้ {pct_exec} แต่เวลาผ่านไปแล้ว {pct_time} |
| `time` + `fail >= 1` | ทดสอบได้ {pct_exec} แต่เวลาผ่านไปแล้ว {pct_time} · มี Fail {fail} เคส ({pct_fail}) แต่ยังไม่เกินเกณฑ์ {threshold} |

แอปข้อมูลไม่ครบมาจาก `data["missing_data"]`: "ยังไม่ได้กรอก " + ", ".join(fields)

## Data model / schema
ไม่เปลี่ยน schema ของ DB ค่า internal (Red/Amber/Green) คงเดิม `weekly_report.data_json` ของรายงานใหม่มี key ใหม่ตามตาราง รายงานเก่าไม่แปลง

## ความเสี่ยงและผลกระทบ
- **ข้อมูลที่ส่งให้ AI เปลี่ยนเล็กน้อย** `weekly_ai` ส่ง `data` ทั้งก้อน key ที่เปลี่ยนชื่อหรือเพิ่ม และคำ "At risk of delay" จะไปถึง AI ด้วย prompt ไม่ได้อ้างชื่อ key (ตรวจแล้ว) จึงไม่แก้ prompt
- **ไฟล์ Excel เดิม** ได้ "At risk of delay" แต่ dropdown และ conditional format เดิมยังเป็น "At risk" (ผู้ใช้รับทราบแล้วตาม spec)
- **คอลัมน์ Traffic Light ใน Excel** คำยาวขึ้น อาจตัดคำในไฟล์เดิม ไม่แก้ความกว้างคอลัมน์ (นอก spec)
- **Test ฝั่ง Qt** การแก้ `ui/weekly.py` เป็นแค่เพิ่ม label จาก `preview_notes` logic ทดสอบที่ `preview_notes` ส่วน `tests/test_ui.py` ต้องรันบน Windows ที่มี PySide6
- **Outlook** HTML ใช้ table + inline style ควรส่ง dry-run จริงหนึ่งครั้งหลัง test ผ่าน เพื่อดูหน้าตาใน Outlook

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

# 2026-11-25 — ดาวน์โหลดฟอร์ม Excel Progress เปล่า (Download blank form)

อ้างอิง: `docs/spec.md` section "2026-11-25 — ดาวน์โหลดฟอร์ม Excel Progress เปล่า" (D1-D8, AC-1 ถึง AC-17)

ผู้ใช้อนุมัติตามข้อเสนอทุกข้อ (C1-C5): Q1 ปุ่มอยู่ top bar หน้า Test Progress; Q2 ป้องกันเฉพาะไฟล์ Excel ของโปรเจกต์ปัจจุบัน; Q3 ชื่อเริ่มต้น `Planning Progress Form.xlsx`; Q4 ไม่เปิดไฟล์/โฟลเดอร์ แสดงแค่ข้อความพร้อม path; Q5 คง App ID ที่ซ่อนและ Report By Email / CC Email ไว้ (ผลเหมือน `create_workbook()`) **รอบนี้ผู้ใช้สั่งไม่เขียน test (ข้าม qa-tester)**

## ภาพรวมแนวทาง
1. **แยกส่วนสร้าง workbook** ใน `services/project_template.py` ออกจาก `create_workbook()` เป็น `_build_workbook() -> openpyxl.Workbook` (ย้ายโค้ดบรรทัด `tpl = template()` ถึงจบ loop sheet มาทั้งก้อน ไม่แก้ logic) `create_workbook()` เรียก helper นี้ ส่วนตรวจ `FileExistsError`, `mkdir`, temp `.creating.xlsx` และ `replace` คงเดิมทุกบรรทัด (AC-4)
2. **ฟังก์ชันใหม่ในไฟล์เดียวกัน** `export_blank_form(dest, project_excel)` ใช้ `_build_workbook()` ตัวเดียวกัน จึงได้ไฟล์เหมือน `create_workbook()` ทุกประการโดยอัตโนมัติ (AC-1, AC-2, AC-3, Q5) ไม่มี template แยก
3. **เขียนแบบปลอดภัย** save ลง temp ในโฟลเดอร์ปลายทาง (`tempfile.mkstemp(dir=dest.parent, prefix=".~form-", suffix=".xlsx")` ชื่อไม่ชนกัน) แล้ว `os.replace(tmp, dest)` ถ้า error ใดๆ ลบ temp ใน `except` แล้ว raise ต่อ (AC-5, AC-6)
4. **ปฏิเสธไฟล์ของโปรเจกต์** เทียบ path ก่อนสร้างอะไรทั้งสิ้น ด้วย `os.path.normcase(str(Path(p).resolve()))` (resolve จัดการ relative / `..`, normcase ทำให้ไม่สนตัวพิมพ์บน Windows) ตรงกัน -> raise `FormIsProjectFile` (AC-7)
5. **UI** ปุ่มใหม่ใน top bar หน้า Test Progress ก่อนปุ่ม Upload ใช้ `QFileDialog.getSaveFileName` แบบหน้า History และ `info` / `error` จาก `ui/dialogs.py` ไม่ใช้ worker thread (D7)

เหตุผล: ใช้ template และโค้ดสร้าง workbook ชุดเดียว (ไม่มีโอกาสหน้าตาสองไฟล์เพี้ยนกัน) service อยู่ที่เดียวกับ `create_workbook` ไม่แตะ DB / COM / auth (D5, D6) แก้ 3 ไฟล์ source เท่านั้น

## ไฟล์ที่แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `services/project_template.py` | เพิ่ม `_build_workbook()`, `FormIsProjectFile`, `_same_file()`, `export_blank_form()`; `create_workbook()` เรียก `_build_workbook()` (พฤติกรรมเดิม); เพิ่มบรรทัดใน docstring module |
| `ui/screens/test_progress.py` | `self.form_btn` ใน top bar (ก่อน `self.up_btn`), ตั้งข้อความใน `refresh()`, method `_download_form()` |
| `ui/i18n.py` | key `tp.form`, `tp.form_saved`, `tp.form_is_project`, `tp.form_failed` (EN, TH) ตามตาราง D8 ของ spec |

## Interface สำคัญ

```python
# services/project_template.py
FORM_FILENAME = "Planning Progress Form.xlsx"     # default name in the save dialog (Q3)


class FormIsProjectFile(ValueError):
    """The chosen path is the current project's Excel file (D4). Nothing was written."""


def _build_workbook() -> openpyxl.Workbook:
    """Blank workbook from template(): 3 sheets, headers, styles, validations, cond formats, legend. Not saved."""


def _same_file(a: Path, b: Path) -> bool:
    """True when a and b point to the same path: resolve() + os.path.normcase (case-insensitive on Windows)."""


def create_workbook(path: Path) -> Path:
    """Unchanged behaviour: FileExistsError if path exists; temp '<stem>.creating.xlsx' then replace."""


def export_blank_form(dest: Path, project_excel: Path | None) -> Path:
    """Save a blank form at dest, overwriting an existing file (the save dialog already asked). Returns dest.

    Raises FormIsProjectFile when dest is project_excel (checked first; nothing written, no temp file).
    Raises OSError (e.g. PermissionError) when it cannot be saved; the old dest is untouched, the temp is removed.
    """
```

### ลำดับใน `export_blank_form`
1. `dest = Path(dest)`; ถ้า `project_excel` ไม่ใช่ None และ `_same_file(dest, project_excel)` -> `raise FormIsProjectFile(str(dest))`
2. `wb = _build_workbook()`
3. `fd, name = tempfile.mkstemp(dir=dest.parent, prefix=".~form-", suffix=".xlsx")`; `os.close(fd)`; `tmp = Path(name)` (ถ้า `mkstemp` เองล้มเหลวเพราะโฟลเดอร์เขียนไม่ได้ -> `OSError` ส่งออกไป ไม่มี temp ค้าง)
4. `try: wb.save(tmp); os.replace(tmp, dest)` / `except BaseException: tmp.unlink(missing_ok=True)` (ห่อด้วย `try` กัน error ตอนลบ) แล้ว `raise`
5. `return dest`

ไม่สร้างโฟลเดอร์ปลายทาง (dialog เลือกโฟลเดอร์ที่มีอยู่แล้ว) ไม่เติมนามสกุลใน service (UI ทำ)

### UI (`ui/screens/test_progress.py`)
- `__init__`: `self.form_btn = button("")`; `self.form_btn.clicked.connect(self._download_form)`; `top.addWidget(self.form_btn)` ก่อน `top.addWidget(self.up_btn)` ไม่ซ่อนตาม role (D6, AC-9)
- `refresh()`: `self.form_btn.setText(t("tp.form"))`
- `_download_form()`:
  1. `path, _ = QFileDialog.getSaveFileName(self, t("tp.form"), FORM_FILENAME, "Excel (*.xlsx)")`; `if not path: return` (AC-10, AC-13)
  2. `if not path.lower().endswith(".xlsx"): path += ".xlsx"` (AC-12)
  3. `try: out = export_blank_form(Path(path), self.ctx.cfg.excel_path)`
     - `except FormIsProjectFile: error(self, t("tp.form_is_project")); return` (AC-14)
     - `except OSError: error(self, t("tp.form_failed", p=path)); return` (AC-15)
  4. `info(self, t("tp.form_saved", p=str(out)))` ไม่เปิดไฟล์ / โฟลเดอร์ (AC-11, Q4)

  หมายเหตุ: ถ้าเติม `.xlsx` เอง Qt จะไม่ได้ถามยืนยันเขียนทับสำหรับชื่อใหม่นั้น (ยอมรับตาม spec D7 ที่ให้เติมนามสกุล)

## Data model / schema
ไม่เปลี่ยน ไม่แตะ tracker.db / app.db / config (D5, AC-8)

## ความเสี่ยงและผลกระทบ
- **refactor `create_workbook`** เป็นการย้ายโค้ดล้วน ถ้าย้ายพลาดจะกระทบการสร้างโปรเจกต์ใหม่ (`services/projects.py`) ต้องคงส่วน `FileExistsError` / `.creating.xlsx` / `replace` ไว้ใน `create_workbook` ตามเดิม
- **ไม่มี test รอบนี้** (ผู้ใช้สั่ง) AC ทั้งหมดไม่ได้ถูกยืนยันด้วย pytest ใหม่ และ AC-17 ไม่ได้ถูกตรวจโดย qa-tester แนะนำให้ developer รัน `pytest -q` ชุดเดิมหลัง T29 อย่างน้อยหนึ่งครั้ง (เพื่อยืนยันว่า refactor ไม่ทำ test เดิมพัง) และให้ผู้ใช้ลองกดปุ่มเองหนึ่งครั้ง
- **OneDrive / antivirus** อาจล็อกไฟล์ temp ชั่วขณะทำให้ `os.replace` ล้มเหลวเป็น `PermissionError` -> ผู้ใช้เห็น `tp.form_failed` และลองใหม่ได้ ไฟล์เดิมไม่เสีย
- **ป้องกันเฉพาะโปรเจกต์ปัจจุบัน** (Q2) ถ้าผู้ใช้เลือกไฟล์ Excel ของโปรเจกต์อื่น จะถูกเขียนทับได้ (หลังยืนยันใน dialog) ตามที่ผู้ใช้ตัดสิน
- **`.ctx.cfg.excel_path`** ถ้าหน้า Test Progress เปิดได้ แปลว่ามี cfg ของโปรเจกต์อยู่แล้ว ไม่ต้องจัดการกรณี None ใน UI (service รับ None ได้อยู่แล้ว)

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

# 2026-12-04 — ลิงก์ SharePoint ของอีกองค์กร (cross-tenant) -> error `link_other_org`

อ้างอิง: `docs/spec.md` section "2026-12-04 — Change request: ลิงก์ SharePoint ของอีกองค์กร" (X-1 ถึง X-5, AC-X1 ถึง AC-X13) ผู้ใช้ตอบ **Q1: ใช้กติกา X-1 (label แรก) กับทุก host** ไม่มีกรณี "ไม่รู้ tenant"

## ภาพรวมแนวทาง
1. **ตัดสินที่จุดเดียว** เปลี่ยนเฉพาะจุดที่ `resolve_link` raise `link_not_synced` (ไม่มี library match) ตรวจต่อว่า "มี library อย่างน้อย 1 อัน และ tenant ของลิงก์ไม่อยู่ใน tenant ของ library ใดเลย" -> `AttachmentDirError("link_other_org", ...)` ไม่เช่นนั้น `link_not_synced` เดิม `resolve_file_link` เรียก `resolve_link` อยู่แล้ว (ข้อ 6 ของลำดับเดิม) จึงได้กติกาเดียวกันอัตโนมัติ ลำดับตรวจ `link_invalid` / `link_sharing` / `link_not_xlsx` อยู่ก่อนข้อนี้ทั้งหมด (AC-X8 ไม่ต้องทำอะไรเพิ่ม) `resolve_attachment_link` / `set_attachment_link` / `resolve_excel_link` / `import_project_link` / `relink_link` ส่ง exception ผ่านโดยไม่แตะ (AC-X9 ไม่มีอะไรถูกบันทึกเพราะ error เกิดก่อนเขียน)
2. **ส่ง org ผ่าน attribute ที่มีค่า default** `AttachmentDirError` และ `ExcelLinkError` รับ keyword-only `org: str = ""`, `orgs: str = ""` เพิ่ม ทุกจุดที่สร้าง exception เดิม (positional 3 ตัว รวมใน test) ไม่ต้องแก้ code อื่นมีค่า `""`
3. **UI ส่ง kwargs เพิ่มเสมอ** ตรวจแล้ว `t(key, **kw)` = `s.format(**kw)` (`ui/i18n.py:660`) `str.format` **ไม่ error เมื่อมี kwargs เกิน** (error เฉพาะ placeholder ที่ขาด) จึงส่ง `org=exc.org, orgs=exc.orgs` ทุกครั้งได้โดยข้อความเดิมที่มีแค่ `{p}` ไม่เปลี่ยน ไม่ต้องแยกกรณีตาม code

เหตุผล: งานเล็ก แก้ 1 จุดตัดสินใน resolver + ส่งข้อมูลผ่าน exception ที่มีอยู่ ไม่มี dependency / network / schema ใหม่ ทดสอบได้ด้วย `SyncedLibrary` ปลอมเหมือน section ก่อน

## ไฟล์ที่แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `services/projects.py` | `AttachmentDirError.__init__` / `ExcelLinkError.__init__` เพิ่ม `*, org: str = "", orgs: str = ""` เก็บเป็น `self.org` / `self.orgs`; docstring ของ `ExcelLinkError` เพิ่ม code `link_other_org` (path = ลิงก์ที่ clean แล้ว) และ docstring `resolve_attachment_link` |
| `services/sharepoint_link.py` | เพิ่ม `link_tenant()`; `resolve_link` ตัดสิน `link_other_org`; `_file_error` รับ `org` / `orgs` และมีข้อความ `link_other_org`; `resolve_file_link` ส่ง `exc.org` / `exc.orgs` ต่อ; บรรทัดใน docstring module |
| `ui/projects.py` | `link_error_text` ส่ง `org=exc.org, orgs=exc.orgs` |
| `ui/screens/settings.py` | 2 จุด (`:258` วางลิงก์โฟลเดอร์, `:287` เลือกโฟลเดอร์) เป็น `t(f"proj.att_{exc.code}", p=exc.path, org=exc.org, orgs=exc.orgs)` (จุด `:287` ไม่เคยได้ `link_other_org` แต่แก้ให้เหมือนกันเพื่อไม่ให้มีสองรูปแบบ ผลลัพธ์เดิมไม่เปลี่ยน) |
| `ui/i18n.py` | key ใหม่ `proj.att_link_other_org` (ต่อจาก `proj.att_link_not_found`) และ `proj.xl_link_other_org` (ต่อจาก `proj.xl_link_not_synced`) EN + TH |

## Interface

```python
# services/projects.py
class AttachmentDirError(ProjectError):
    def __init__(self, code: str, path: Path | str, message: str, *, org: str = "", orgs: str = "") -> None:
        ...  # self.code, self.path (str), self.org, self.orgs

class ExcelLinkError(ProjectError):
    def __init__(self, code: str, path: Path | str, message: str, *, org: str = "", orgs: str = "") -> None: ...


# services/sharepoint_link.py
def link_tenant(host: str) -> str:
    """Tenant of a SharePoint host (X-1): first DNS label, casefolded, '-my' suffix removed.
    'Northwind-my.SharePoint.com' -> 'northwind'. Any host (Q1); '' for an empty host."""

def resolve_link(link: str, libraries: list[SyncedLibrary] | None = None) -> Path:
    """... Raises AttachmentDirError (link_invalid / link_sharing / link_not_synced / link_other_org)."""

def _file_error(code: str, text: str, org: str = "", orgs: str = "") -> ExcelLinkError: ...
```

### `link_tenant`
`label = host.strip().casefold().split(".")[0]`; ถ้า `label.endswith("-my")` -> `label[:-3]`; คืน `label` (AC-X1) ไม่ใช้ `str.removesuffix` ก็ได้ (ผลเหมือนกัน)

### การเปลี่ยนใน `resolve_link`
1. `libs = synced_libraries() if libraries is None else libraries` **ก่อน** loop (เดิมเรียกใน `for` ตรง ๆ ตอนนี้ต้องใช้ list ซ้ำหลัง loop ห้ามเรียก `synced_libraries()` สองครั้ง)
2. loop จับคู่เดิมทุกตัวอักษร
3. `best is None`:
   - `text = clean_link(link)`; `org = link_tenant(host)`
   - `lib_orgs = sorted({link_tenant(_namespace(lib)[0]) for lib in libs} - {""})`
   - `if lib_orgs and org not in lib_orgs:` -> `raise AttachmentDirError("link_other_org", text, f"The link is in another organisation's SharePoint ({org}); OneDrive on this PC syncs only {orgs}: {text}", org=org, orgs=", ".join(lib_orgs))` (AC-X2..X4)
   - ไม่เช่นนั้น `raise AttachmentDirError("link_not_synced", ...)` บรรทัดเดิม (AC-X5 tenant เดียวกัน, AC-X6 ไม่มี library)
   - หมายเหตุ: `lib_orgs` ว่างเมื่อ library ทุกตัวไม่มี host (registry เสีย) -> ถือว่าไม่มี library -> `link_not_synced` (เข้ากับ X-2 "ไม่มี library sync เลย")

### การเปลี่ยนใน `_file_error` / `resolve_file_link`
- `_file_error(code, text, org="", orgs="")`: เพิ่ม `"link_other_org": f"The link is in another organisation's SharePoint ({org}); OneDrive on this PC syncs only {orgs}: {text}"` ใน `messages`; `return ExcelLinkError(code, text, ..., org=org, orgs=orgs)`
- `except` ตัวสุดท้ายของ `resolve_file_link` (หลัง `resolve_link`) -> `raise _file_error(exc.code, text, exc.org, exc.orgs) from exc` (`path` = ลิงก์ที่ clean แล้ว เหมือน code อื่น AC-X2) `except` ตัวแรก (จาก `link_location`) ไม่ต้องแก้
- **ห้าม**เขียน literal `_file_error("link_other_org"` หรือ `ExcelLinkError("link_other_org"` ใน source: code นี้ไหลผ่าน `exc.code` เท่านั้น (ดูความเสี่ยงเรื่อง `test_qa_every_excel_link_code_raised_in_source_has_key`)

### UI (X-4)
- `link_error_text(exc)` -> `t(f"proj.xl_{exc.code}", p=exc.path, org=exc.org, orgs=exc.orgs)` ครอบคลุมทุก flow ที่ใช้อยู่แล้ว (import จากลิงก์ `:159`, `:169`, relink จากลิงก์ `:232`, `:251` ใน worker) ทุกจุดอยู่ก่อน `confirm` หรือเป็น `failed` ของ worker -> `confirm` ไม่ถูกเรียก (AC-X10)
- Settings `:258` / `:287` ตามตาราง flow วางลิงก์โฟลเดอร์ใช้ `proj.att_link_other_org` (AC-X10)

### i18n (X-5)
placeholder `{p}`, `{org}`, `{orgs}` ครบทั้ง EN / TH (AC-X11) ต้องมี `Add an account` ทั้งสองภาษา; xl อ้างชื่อปุ่มด้วยค่าจริงของ `proj.import` / `proj.relink` (EN `"Import Excel"` / `"Relink file…"`, TH `"นำเข้าไฟล์ Excel"` / `"เลือกไฟล์ใหม่ (Relink)…"`); att อ้าง `proj.att_choose` (EN `"Choose folder…"`, TH `"เลือกโฟลเดอร์…"`) (AC-X12) ร่างข้อความ (developer ปรับถ้อยคำได้ตราบความหมายตรง X-5):

- `proj.xl_link_other_org`
  - EN: `This link is in the SharePoint/OneDrive of another organisation ({org}):\n{p}\n\nOneDrive on this PC syncs only {orgs}. Files can't be synced across organisations, so Sync / "Add shortcut to My files" won't work.\n\nTo fix: (1) download / Save a copy of the file into your organisation's OneDrive, then use "Import Excel" / "Relink file…" and share that file with the other team so they can edit it; (2) ask the owner to move the file to a place your organisation syncs; (3) if you have an account in that organisation, add it in OneDrive (Settings > Account > Add an account), then Sync.`
  - TH: `ลิงก์นี้อยู่ใน SharePoint/OneDrive ของอีกองค์กร ({org}):\n{p}\n\nOneDrive บนเครื่องนี้ sync ได้เฉพาะของ {orgs} และ sync ข้ามองค์กรไม่ได้ (กด Sync / "Add shortcut to My files" จะใช้ไม่ได้)\n\nวิธีแก้: (1) ดาวน์โหลด / Save a copy ไฟล์มาไว้ใน OneDrive ขององค์กรคุณ แล้วกด "นำเข้าไฟล์ Excel" / "เลือกไฟล์ใหม่ (Relink)…" และแชร์ไฟล์นั้นให้ทีมอีกฝั่งแก้ไข (2) ขอให้เจ้าของย้ายไฟล์ไปไว้ที่ที่องค์กรคุณ sync ได้ (3) ถ้ามีบัญชีขององค์กรนั้น ให้เพิ่มบัญชีใน OneDrive (Settings > Account > Add an account) แล้วกด Sync`
- `proj.att_link_other_org` — เหมือนข้างบนแต่เป็น "โฟลเดอร์" / "folder": (1) ดาวน์โหลดไฟล์ในโฟลเดอร์มาไว้ในโฟลเดอร์ใน OneDrive ขององค์กรคุณ แล้วกด `"Choose folder…"` / `"เลือกโฟลเดอร์…"` และแชร์โฟลเดอร์นั้นให้ทีมอีกฝั่ง (2) ขอให้เจ้าของย้ายโฟลเดอร์ (3) Add an account เหมือนกัน

ข้อความ `proj.xl_link_not_synced` / `proj.att_link_not_synced` ไม่แตะ (AC-X13)

## Data model / schema
ไม่เปลี่ยน

## ความเสี่ยงและผลกระทบ
- **test เดิมที่จะ fail เพราะพฤติกรรมใหม่ตาม spec (AC-X13 สั่งให้รายงานหัวหน้าก่อนแก้)** ตรวจแล้วมี 4 จุด ทั้งหมดเป็น library tenant `t` กับลิงก์ tenant `other` (หรือกลับกัน) ซึ่งตาม X-2 ต้องเป็น `link_other_org`:
  1. `tests/test_sharepoint_link.py:183` `test_ac9_not_synced` พารามิเตอร์ library `https://other.sharepoint.com/...` + ลิงก์ `t.sharepoint.com` คาด `link_not_synced`
  2. `tests/test_excel_link.py:520-521` `AC19_CASES` ลิงก์ `https://other.sharepoint.com/...` + library `t` คาด `link_not_synced` (กรณีนี้ถูกดึงต่อไปใช้ใน `AC31_CASES` `:1344` ของ test UI ด้วย ถ้าเปลี่ยน code เป็น `link_other_org` filter ของ AC31 จะตัดกรณีนี้ทิ้งเอง)
  3. `tests/test_excel_link.py:675` (`ids="other-host"`) ลิงก์ `other.sharepoint.com` คาด `link_not_synced`
  4. `tests/test_excel_link_i18n.py:104` `test_ac37_att_link_unchanged` snapshot ทุก key ที่ขึ้นต้น `proj.att_link` -> key ใหม่ `proj.att_link_other_org` (ชื่อบังคับโดย X-4) ทำให้ไม่เท่ากัน
  ข้อเสนอ (รอหัวหน้า / ผู้ใช้อนุมัติ): ข้อ 1-3 เปลี่ยน host ของ library/ลิงก์เป็น tenant เดียวกันแต่ต่าง host (เช่น `t-my.sharepoint.com`) เพื่อคงเจตนาเดิม "host อื่นใน tenant เดียวกัน -> `link_not_synced`" หรือเปลี่ยนค่าที่คาดเป็น `link_other_org`; ข้อ 4 ให้ snapshot ไม่นับ `proj.att_link_other_org` ไม่มี test เดิมอื่นที่ชน (ตรวจ `link_not_synced` ใน `tests/` ทั้งหมดแล้ว กรณีอื่นใช้ `[]` หรือ host `t` เดียวกัน)
- **test i18n ที่จับ literal code** `test_qa_every_excel_link_code_raised_in_source_has_key` (`tests/test_excel_link_i18n.py:230`) ค้น regex `(ExcelLinkError|_file_error)\("link_..."` แล้วบังคับว่าต้องอยู่ใน `LINK_CODES` เดิม ถ้า developer เขียน literal `link_other_org` ในสองรูปนั้น test จะ fail -> ออกแบบให้ code ไหลผ่าน `exc.code` (ดูด้านบน) ส่วน key ใน dict `messages` ไม่ชน regex
- **การเรียก `synced_libraries()`** ต้องเก็บเป็น list ครั้งเดียว (อ่าน registry) ถ้าเรียกซ้ำผลอาจต่างกันและช้าลง test ที่ monkeypatch `synced_libraries` ด้วย lambda ไม่กระทบ
- **false positive ข้ามองค์กร** ผู้ใช้ที่ sync แค่ OneDrive ส่วนตัว (`fabrikam-my`) แล้ววางลิงก์ site ในองค์กรตัวเอง (`fabrikam.sharepoint.com/sites/...`) ยังได้ `link_not_synced` ถูกต้องเพราะตัด `-my` แล้ว tenant เดียวกัน; vanity domain / `*.sharepoint.us` ใช้ label แรกตรงตัว (Q1) อาจได้ `link_other_org` ทั้งที่องค์กรเดียวกัน — ยอมรับตามที่ผู้ใช้ตัดสิน
- **ผลกระทบกับส่วนเดิม** constructor ของ exception เพิ่มเฉพาะ keyword-only ที่มี default -> ทุกที่ที่สร้างแบบเดิมทำงานเหมือนเดิม; การส่ง `org` / `orgs` เกินใน `t()` ไม่เปลี่ยนข้อความเดิม

## หมายเหตุ T41 — OneDrive ส่วนตัวไม่ใช่ tenant (X-6, AC-X14..X17)
- `services/sharepoint_link.py`: เพิ่ม `is_personal_host(host) -> bool` = `host.strip().casefold().endswith("docs.live.net")`
- `_other_org_error`: ถ้า `is_personal_host(host)` ของลิงก์ -> คืน `None` (คง `link_not_synced`); `lib_orgs` คำนวณเฉพาะ library ที่ host ไม่ใช่ personal -> ถ้ามีแค่ library ส่วนตัว `lib_orgs` ว่าง -> `link_not_synced` (AC-X14) และ `orgs` ไม่มี `d` ปน (AC-X15)
- loop match path ใน `resolve_link` ไม่แตะ (AC-X17); `synced_libraries()` ยังเรียกครั้งเดียว; code `link_other_org` ยังไหลผ่าน `exc.code` เท่านั้น

---

# 2026-12-04 — `[source] excel_path` ใน config.toml ไม่บังคับ

อ้างอิง: `docs/spec.md` section "2026-12-04 — Change request: [source] excel_path ใน config.toml ไม่บังคับ" (S-1..S-5, AC-C1..AC-C16) ผู้ใช้ตอบ **Q1: คงหัว `[source]` ใน config.example.toml โดย `excel_path` เป็นคอมเมนต์**; **Q2: ไม่ลบช่อง Excel ของ single-file mode / `settings.excel_path` ในงานนี้**

## ภาพรวมแนวทาง
1. **`Config.excel_path: Path | None` โดยไม่ใส่ default และไม่ย้ายตำแหน่ง** field ยังเป็นตัวแรก (required) เปลี่ยนแค่ type hint -> การสร้างแบบ keyword `Config(excel_path=..., data_dir=...)` และแบบ positional ใช้ได้เหมือนเดิม ไม่มีปัญหา "non-default argument follows default argument" (ถ้าใส่ `= None` ต้องย้ายไปหลัง `data_dir` ซึ่งเปลี่ยนลำดับ positional โดยไม่จำเป็น) ทุกที่ที่สร้าง `Config` ตรวจแล้ว: source มีจุดเดียว (`load_config`) และ test ทุกจุดใช้ keyword (`tests/conftest.py:104`, `test_projects.py:48/298/314`, `test_excel_link.py:42`, `test_link_other_org.py:67`, `test_t15_template_docs.py:54`, `test_ui_relink_link.py:63`)
2. **`load_config`** ลบ `raise ValueError(... is required)`; `excel_path = _expand(v) if (v := str(src.get("excel_path", "")).strip()) else None` -> ไม่มีบรรทัด / ไม่มี `[source]` / ค่าว่าง ได้ `None` (ไม่ใช่ `Path("")`) มีค่า -> `_expand` เดิม (AC-C1, AC-C2)
3. **ป้องกันที่จุดใช้งาน (guard เฉพาะกรณี `None`)** ไม่เปลี่ยน flow เดิมเมื่อมีค่า (S-2) แต่ละจุดเพิ่มเงื่อนไขเดียว ไม่มี helper / exception class ใหม่ ใช้ `ProjectError` (migrate) และ `ValueError` (import / sync) ที่มีอยู่
4. **เอกสาร** แก้ข้อความเท่านั้น

เหตุผล: ในแอปจริง cfg ที่ใช้งานมาจาก `projects.project_config` ซึ่งแทน `excel_path` จาก `app.db` เสมอ (AC-C3 ผ่านอยู่แล้วโดยไม่ต้องแก้ code) จุดที่เหลือเป็น fallback / single-file mode จึงแก้แค่ guard ให้ไม่ crash และข้อความชัด

## ไฟล์ที่แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `src/uat_tracker/config.py` | `Config.excel_path: Path \| None` (ตำแหน่งเดิม ไม่มี default); `load_config` ไม่บังคับ `excel_path`; `apply_overrides` ไม่เปลี่ยน logic (ถ้าไม่มี `settings.excel_path` ค่าเดิม `None` คงอยู่เอง AC-C4) |
| `src/uat_tracker/services/migrate_multi.py` | `plan()` ถ้า DB เก่าไม่มีค่า และ `base.excel_path is None` -> `raise ProjectError(...)` ก่อนสร้าง `MigrationReport` |
| `src/uat_tracker/services/importer.py` | `run_import`: ถ้า `source` และ `cfg.excel_path` เป็น `None` ทั้งคู่ -> `raise ValueError(...)` **บรรทัดแรกของฟังก์ชัน** (ก่อนเช็ก `S_PAUSED` ซึ่งอาจเขียน setting และก่อน `repo.start_run`) |
| `src/uat_tracker/services/sync.py` | `SyncService.__init__`: `cfg.excel_path is None` -> `raise ValueError(...)` ก่อน `Path(...)` |
| `src/uat_tracker/services/weekly_data.py` | `:132` `"project": cfg.project_name or (cfg.excel_path.stem if cfg.excel_path else "")` |
| `src/uat_tracker/ui/main_window.py` | `:229` `self.file_lab.setText(cfg.excel_path.name if cfg.excel_path else "")`; `:318` ไม่แก้ (เข้าเฉพาะเมื่อมี `project_id` ซึ่ง cfg มี path เสมอ) |
| `src/uat_tracker/ui/screens/settings.py` | `:68` `QLineEdit(str(cfg.excel_path) if cfg.excel_path else "")`; `:378` start dir `str(cfg.excel_path.parent) if cfg.excel_path else ""`; `:398` `excel_path=excel if excel and (cfg.excel_path is None or excel != str(cfg.excel_path)) else None` (ช่องว่าง -> ไม่บันทึก) |
| `src/uat_tracker/ui/screens/test_progress.py` | ไม่แก้ (`export_blank_form` รับ `None` อยู่แล้ว S-3) |
| `config.example.toml` | คงหัว `[source]`; บรรทัด `excel_path` เป็นคอมเมนต์ + คำอธิบาย EN (ร่างด้านล่าง) section อื่นไม่แตะ |
| `packaging/อ่านก่อนใช้งาน.txt` | ขั้นตอนที่ 2 เหลือ `[alerts] pmo_email`; เพิ่มบรรทัดว่าไฟล์ Excel ของโปรเจกต์เลือกในแอป ("นำเข้าไฟล์ Excel" / Relink); บรรทัด `config.toml ... ต้องแก้ก่อนใช้งานครั้งแรก` -> "ต้องใส่ pmo_email ก่อนใช้งานครั้งแรก" (หรือความหมายเดียวกัน) |
| `README.md` | `:21` เป็น "...: data folder and date window. The Excel file of each project is chosen in the app (Import Excel / Relink); `[source] excel_path` is only needed for the one-time `project migrate`." |

## Interface / ข้อความ error

```python
# config.py
@dataclass(frozen=True)
class Config:
    excel_path: Path | None       # None = not set in config.toml; a project's cfg always has it (app.db)
    data_dir: Path
    ...

# services/migrate_multi.py  (ใน plan หลังอ่าน settings.excel_path)
if r and r[0]:
    old_excel = Path(r[0])
elif base.excel_path is not None:
    old_excel = Path(base.excel_path)
else:
    raise ProjectError(f"Don't know where the Excel file of the old data is: {old_db} has no settings.excel_path. "
                       "Add [source] excel_path to config.toml, then run the migration again.")

# services/importer.py  (บรรทัดแรกของ run_import)
if source is None and cfg.excel_path is None:
    raise ValueError("No Excel file for this project: choose it in the app (Import Excel / Relink).")

# services/sync.py  (SyncService.__init__)
if cfg.excel_path is None:
    raise ValueError("No Excel file to sync: choose the project's Excel file in the app (Import Excel / Relink).")
```

- ข้อความ migrate มีคำว่า `excel_path` (AC-C6); CLI `project migrate` จับ `ProjectError` อยู่แล้ว (`cli_project.py:143-149` พิมพ์ `NOT DONE: ...` ไปที่ stdout คืน 2) ไม่ต้องแก้ CLI (AC-C8) `migrate()` เรียก `plan()` ก่อนทุกอย่าง จึงไม่มี `migration-backup` / project ใหม่
- ข้อความ import / sync มีคำว่า `Excel` และไม่ใช่ `TypeError` / `AttributeError` (AC-C9) และ raise ก่อนเขียน DB
- ข้อความเป็นภาษาอังกฤษ ไม่เพิ่ม i18n key (ตามข้อจำกัดของ spec)

### ร่าง `config.example.toml` ส่วน `[source]` (AC-C5, AC-C15)
```toml
[source]
# Not needed: choose each project's Excel file in the app ("Import Excel" / "Relink file...").
# Only for the one-time move of old single-file data (project migrate), when the old data
# does not know its workbook: remove the # below and set the path.
# excel_path = "%USERPROFILE%/OneDrive - <Company>/<file>.xlsx"
```
(ข้อความมี `excel_path`, `Relink`, `migrat` ในบรรทัดคอมเมนต์; `tomllib` ได้ `source == {}` ไม่มี key active)

## Data model / schema
ไม่เปลี่ยน (`app.db` / `tracker.db` / `settings.excel_path` คงเดิม ตาม Q2)

## ความเสี่ยงและผลกระทบ
- **test เดิมที่อาจต้องแก้: ตรวจแล้วไม่พบ** ไม่มี test ที่คาด `ValueError ... excel_path is required`; การสร้าง `Config` ใน test ใช้ keyword ทั้งหมดและลำดับ field ไม่เปลี่ยน; จุดที่ควรเฝ้าดูตอนรัน `pytest -q` (คาดว่าผ่านโดยไม่แก้):
  - `tests/test_projects.py:356-357` โหลด `config.example.toml` จริง ตรวจแค่ `enable_clear_project is False` -> ยังผ่านเมื่อ `excel_path` เป็นคอมเมนต์
  - `tests/test_t15_template_docs.py:44` `test_readme_no_old_words` อ่าน `README.md` -> ข้อความใหม่บรรทัด 21 ต้องไม่มีคำเก่าตาม regex `OLD` / `OLD_TH` ของ test นั้น (ห้ามใช้ชื่อสถานะ Traffic Light เดิม)
  - `tests/test_hardening.py:97`, `tests/test_projects.py:354`, `tests/test_weekly.py:415/420` เขียน config ที่มี `excel_path = "x.xlsx"` -> ยังผ่าน (S-2)
  - test ที่ใช้ `ucfg` / `scfg` / `cfg.excel_path` ใน single-file mode ทั้งหมดมีค่า path -> ไม่เข้า guard ใหม่
  ถ้าพบ test เดิมที่ fail เพราะงานนี้ ให้รายงานหัวหน้าก่อนแก้ (AC-C16)
- **mypy / type** จุดอื่นที่ใช้ `cfg.excel_path` โดยตรง (`main_window.py:318`, `services/sync.py` หลัง guard, `test_progress.py:238`) ทำงานกับ cfg ของโปรเจกต์ซึ่งมีค่าเสมอ ไม่ต้องแก้; ถ้ามีจุดใหม่ในอนาคตต้องเช็ก `None` เอง
- **ลำดับ guard ใน `run_import`** ต้องอยู่ก่อนเช็ก `S_PAUSED` (กรณี `force=True` จะเขียน `S_PAUSED = None`) และก่อน `start_run` มิฉะนั้นจะมี import run / setting ถูกเขียนทั้งที่ไม่มีไฟล์ (AC-C9)
- **Settings single-file mode** เดิม `str(None)` จะได้ `"None"` ในช่อง -> แก้ทั้งค่าเริ่มต้นและการเปรียบเทียบตอน Save; ช่องว่างไม่บันทึก `settings.excel_path` (AC-C11)
- **config.toml ของผู้ใช้เดิม** ที่ยังมีค่า (รวม path placeholder `<Company>` ที่ไม่มีไฟล์จริง) ทำงานเหมือนเดิม (S-2); `config.demo.toml` ไม่แตะ
- **ผลกระทบกับส่วนเดิม** ไม่มี: ทุกการเปลี่ยนใน code เข้าเฉพาะเมื่อ `excel_path is None` ซึ่งก่อนงานนี้เป็นไปไม่ได้

---

# 2026-12-04 — config.toml สั้นลง เหลือแค่ค่าที่ต้องแก้

อ้างอิง: `docs/spec.md` section "2026-12-04 — Change request: config.toml สั้นลง เหลือแค่ค่าที่ต้องแก้" (K-1..K-5, AC-K1..AC-K13) ผู้ใช้ตอบ: **Q1** คงบล็อก `[source]` + คอมเมนต์ `excel_path` ในไฟล์สั้น; **Q2** ไม่ใส่ `config.full.example.toml` ใน zip (ไม่แตะ `build.ps1`); **Q3** คง date window default เดิม; **Q4** ไม่ใส่ `bot_api_key` ในไฟล์สั้น
ต่อยอดจาก section ด้านบน (T42/T43) — ไม่แก้ section นั้น และต้องไม่ทำให้ AC-C1..AC-C16 ถดถอย

## ภาพรวมแนวทาง
1. **ไม่แก้ source code** (`config.py` ไม่แตะ) ทุก key มี default ในโค้ดแล้วหลัง T42 และ default เท่ากับค่าในไฟล์ยาวทุกตัว (ตรวจแล้ว ดูตารางด้านล่าง) จึงเป็นงานเอกสาร / ไฟล์ตัวอย่างล้วน ๆ
   - **ไม่ refactor literal ซ้ำใน `load_config`** (เช่น `a.get("dry_run", True)`, `"2026-08-01"`) แม้ spec อนุญาต: ไม่จำเป็นต่อ AC ใด, เพิ่มความเสี่ยงโดยไม่ได้ประโยชน์กับผู้ใช้ และ AC-K5 / AC-K6 ตรวจค่าเท่ากันอยู่แล้ว ถ้าวันหลัง literal กับ dataclass default เพี้ยนกัน test จะจับได้
2. **ย้ายไฟล์ยาวเดิมไปเป็น `config.full.example.toml`** (ของเดิมเกือบทั้งหมด เปลี่ยนแค่หัวไฟล์) แล้วเขียน `config.example.toml` ใหม่แบบสั้นตาม K-1
3. **เอกสาร** แก้ข้อความ read-me + README ตาม K-5
4. **test ใหม่** `tests/test_short_config.py` ฝังไฟล์ยาวเดิมเป็น string (ตาม spec) ไม่แก้ test เดิม

ตรวจ default (`config.py`) เทียบไฟล์ยาว: `backend` `"sqlite"` (`:208`), `data_dir` `DEFAULT_DATA_DIR` (`:207`), window `"2026-08-01"` / `"2027-03-31"` (`:209-210`), `AlertsConfig` / `SyncConfig` / `WeeklyAiConfig` dataclass default (`:24-56`) รวม `prices == {"claude-opus-5-5": (4.0, 20.0)}` (`[4.0, 20.0]` ในไฟล์ยาวถูกแปลงเป็น tuple `(4.0, 20.0)` -> เท่ากัน), `enable_clear_project False` (`:214`), `header_overrides {}` (`:211`) -> `Config` ของไฟล์สั้น / ไฟล์ว่าง / ไฟล์ยาว `==` กัน (ภายใต้ `delenv("UAT_BOT_API_KEY")`)

## ไฟล์ที่สร้าง / แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `config.full.example.toml` (ใหม่, root) | **copy จาก `config.example.toml` ใน working tree ปัจจุบัน (67 บรรทัด, หลัง T43)** — ไม่ใช่ `git show HEAD:` เพราะ T43 ยังไม่ commit; เปลี่ยนเฉพาะบรรทัด 1 เป็นหัวไฟล์อ้างอิง (ร่างด้านล่าง) ที่เหลือคงทุก section / คอมเมนต์ / ค่า active เดิม (`excel_path`, `backup_dir`, `[headers."Test Progress"]` ยังเป็นคอมเมนต์) |
| `config.example.toml` | เขียนใหม่แบบสั้นตามร่างด้านล่าง (11 บรรทัด) |
| `packaging/อ่านก่อนใช้งาน.txt` | บรรทัด 6 + ขั้นตอนที่ 2 + ข้อควรรู้ ตามร่างด้านล่าง; คง encoding / BOM เดิมของไฟล์ |
| `README.md` | `:21` เขียนใหม่ (ร่างด้านล่าง); `:329` แถวตาราง เปลี่ยนคอลัมน์แรกจาก `config.example.toml` เป็น `config.full.example.toml` (คอลัมน์สอง the `[features]` section คงเดิม); ส่วนอื่นไม่แตะ |
| `tests/test_short_config.py` (ใหม่) | test AC-K1..AC-K12 (qa-tester) |
| `src/uat_tracker/config.py`, `build.ps1`, `config.demo.toml`, `run-demo.cmd`, `services/edits.py` | **ไม่แตะ** |

`build.ps1` ไม่ต้องแก้: copy `config.example.toml` -> `config.toml` ตามเดิม (zip ได้ไฟล์สั้นอัตโนมัติ) และ read-me หยิบ `packaging\*.txt` ไฟล์แรก ไฟล์ใหม่เป็น `.toml` ที่ root จึงไม่ถูกหยิบเข้า zip (ตาม Q2)

## ร่างเนื้อหา

### `config.example.toml` (AC-K1, AC-K2, AC-C5, AC-C15)
```toml
# Copy this file to config.toml and adjust. Only the settings most people change are here;
# anything not listed uses the built-in default (all settings: config.full.example.toml).

[alerts]
pmo_email = ""      # PMO address: dry-run copies and warnings go here
dry_run = true      # test mode: every email goes to pmo_email only. false ONLY when the PMO says go live
send_account = ""   # Outlook account to send from (SMTP address); blank = Outlook default

[source]
# Not needed: choose each project's Excel file in the app ("Import Excel" / "Relink file...").
# Only for the one-time project migrate of old single-file data: remove the # below and set the path.
# excel_path = "%USERPROFILE%/OneDrive - <Company>/<file>.xlsx"
```
ข้อบังคับจาก test เดิม (AC-C5): บรรทัดแรกขึ้นต้น `# Copy this file`; มีหัว `[source]` ที่ไม่มี key active; บรรทัดคอมเมนต์มี `excel_path`, `Relink`, `migrat`; บรรทัด `# excel_path = ...` ต้องขึ้นต้นด้วย `#` ตามด้วย `excel_path =` (test uncomment ด้วย regex `^#\s*(excel_path\s*=)` แล้วต้องโหลดได้) และต้องเป็นบรรทัดเดียวในไฟล์ที่ match regex นั้น; ASCII ล้วน, ไม่มี BOM

### `config.full.example.toml` หัวไฟล์ (แทนบรรทัด 1 เดิม)
```toml
# Reference list of ALL settings. Every value below is the built-in default, so do NOT copy this whole file:
# copy only the lines you want to change into config.toml (keep the [section] line above them).
```
ห้ามขึ้นต้นบรรทัดแรกด้วย `# Copy this file` (ไม่ใช่ไฟล์ให้ copy ทั้งไฟล์) ส่วนที่เหลือ = บรรทัด 2-68 ของไฟล์ยาวเดิมทุกตัวอักษร

### `packaging/อ่านก่อนใช้งาน.txt` (AC-K10, AC-C13, AC-C15)
- บรรทัด 6: `config.toml            ไฟล์ตั้งค่า (มีแค่ค่าที่ต้องแก้) ต้องใส่ pmo_email ก่อนใช้งานครั้งแรก`
- ขั้นตอนที่ 2 (ระหว่าง `  2.` กับ `  3.`):
  ```
    2. เปิด config.toml ด้วย Notepad แล้วแก้ในส่วน [alerts]
         pmo_email    = อีเมล PMO
         send_account = อีเมลบัญชี Outlook ที่ใช้ส่ง (ใส่เฉพาะเมื่อ Outlook มีหลายบัญชี)
       ค่าอื่นที่ไม่อยู่ในไฟล์ โปรแกรมใช้ค่าเริ่มต้นให้เอง ถ้าต้องปรับค่าขั้นสูง ให้ติดต่อผู้ดูแลระบบ
       บันทึกไฟล์ให้ชื่อยังเป็น config.toml และอยู่ในโฟลเดอร์เดียวกับ PlanningProgress.exe
       ไฟล์ Excel ของแต่ละโปรเจกต์ไม่ต้องใส่ใน config.toml ให้เลือกในโปรแกรม ("นำเข้าไฟล์ Excel" / Relink)
  ```
- ข้อควรรู้ `dry_run` คงเดิม (มีคำว่า `dry_run` อยู่แล้ว) อาจเติม "(อยู่ใน config.toml)" ได้
- ข้อบังคับจาก AC-C13: ห้ามมีข้อความ `[source] excel_path`; ทุกบรรทัดที่มี `excel_path` ต้องมี `ไม่ต้อง` (ร่างนี้ไม่มี `excel_path` เลย); ขั้นตอนที่ 2 ต้องมี `pmo_email` และไม่มี `excel_path`; **ห้ามมีสตริง `  2.` หรือ `  3.` (สองช่องว่าง + เลข + จุด) ที่อื่นก่อนขั้นตอนนั้น** เพราะ test ใช้ `split("  2.")[1].split("  3.")[0]`

### `README.md` `:21` (AC-K11, AC-C14, test_t15)
```
Then edit `config.toml` (copied from `config.example.toml`): it holds only `pmo_email`, `dry_run` and `send_account`; every other setting uses the built-in default (see / copy single lines from `config.full.example.toml`). The Excel file of each project is chosen in the app (Import Excel / Relink); `[source] excel_path` is only needed for the one-time `project migrate`.
```
ข้อบังคับ: บรรทัดนี้ต้องเป็นบรรทัดแรกของ README ที่มีทั้ง `config.toml` และ `edit` และต้องมี `Relink` หรือ `Import Excel` (AC-C14 ใช้ `next(...)` หาบรรทัดแรก); ไม่มี `workbook path`, ไม่มีวลี `data folder and date window`; ห้ามมีคำ `At risk` ที่ไม่ตามด้วย ` of delay` / `มีความเสี่ยง` ที่ไม่ตามด้วย `ล่าช้า` (`test_t15_template_docs.test_readme_no_old_words`)

## Interface สำคัญ
ไม่มี interface ใหม่ / ไม่เปลี่ยน signature `load_config(path: str | Path | None = None) -> Config` ใช้ตามเดิม

แนวทาง test (`tests/test_short_config.py`) สำหรับ qa-tester:
```python
ROOT = Path(__file__).resolve().parents[1]
SHORT = ROOT / "config.example.toml"
FULL = ROOT / "config.full.example.toml"
OLD_LONG = """# Copy this file to config.toml and adjust.\n..."""   # ไฟล์ยาวเดิม 67 บรรทัด ฝังทั้งไฟล์ (AC-K3, AC-K9)

@pytest.fixture(autouse=True)
def _no_bot_env(monkeypatch): monkeypatch.delenv("UAT_BOT_API_KEY", raising=False)

def _load(tmp_path: Path, text: str, name: str = "config.toml") -> Config: ...   # write utf-8 แล้ว load_config
```
- AC-K3 / K4 / K6 / K8 เทียบด้วย `==` ของ `Config` และ `dataclasses.replace(base, alerts=dataclasses.replace(base.alerts, pmo_email=...))` / `sync=...` สำหรับ "ต่างเฉพาะ field เดียว"
- AC-K8: ข้อความ = ไฟล์สั้น + `"\n[sync]\npoll_s = 30\n"` (ไม่มี `[sync]` ในไฟล์สั้น จึงไม่ซ้ำ section)
- AC-K9: แก้ `OLD_LONG` ด้วย `str.replace` ทีละค่า (`fail_threshold = 0.05` -> `0.1`, `dry_run = true` -> `false`, `pmo_email = ""` -> `"pmo@example.com"`, `date_window_start = 2026-08-01` -> `2026-09-01`, `poll_s = 60 ` -> `poll_s = 30 `, `enable_clear_project = false` -> `true`) และ assert ว่า replace เจอจริง (`old in text`)
- AC-K12: ใช้ regex เดียวกับ `test_ac_c15_no_real_data` (copy ไม่ import ข้ามไฟล์ test) กับ 3 ไฟล์

## Data model / schema
ไม่เปลี่ยน (ไม่มี key ใหม่ / ลบ key, `app.db` / `tracker.db` ไม่แตะ)

## ความเสี่ยงและผลกระทบ
- **test เดิมที่อ่านไฟล์ที่แก้ (คาดว่าผ่านโดยไม่แก้ ถ้า fail ให้รายงานหัวหน้าก่อน AC-K13):**
  - `tests/test_optional_excel_path.py::test_ac_c5_example_config` — ต้องการ `# Copy this file` บรรทัดแรก, `[source]` ไม่มี key active, คอมเมนต์มี `excel_path` / `Relink` / `migrat`, uncomment แล้วโหลดได้ -> ร่างไฟล์สั้นรองรับครบ (เสี่ยงถ้าคำว่า `migrate` / `Relink` หายตอนปรับถ้อยคำ)
  - `tests/test_optional_excel_path.py::test_ac_c13_read_me` — เสี่ยงที่สุด: split ด้วย `"  2."` / `"  3."` และกฎบรรทัด `excel_path` ต้องมี `ไม่ต้อง` (ดูข้อบังคับใน read-me)
  - `tests/test_optional_excel_path.py::test_ac_c14_readme` — บรรทัดแรกที่มี `config.toml` + `edit` ต้องมี `Relink`/`Import Excel`; ถ้าถ้อยคำใหม่ไม่มีคำว่า `edit` จะไปเจอบรรทัดอื่น หรือ `StopIteration`
  - `tests/test_optional_excel_path.py::test_ac_c15_no_real_data[example|read-me]` — placeholder เท่านั้น
  - `tests/test_projects.py:350-357 test_clear_project_is_off_by_default` — ไฟล์สั้นไม่มี `[features]` -> ได้ default `False` ผ่าน
  - `tests/test_t15_template_docs.py:44 test_readme_no_old_words` — README ห้ามมีคำสถานะเก่า
  - ไม่มี test อื่นอ่าน `config.example.toml` (ตรวจด้วย grep แล้ว: มีแค่ 2 ไฟล์ข้างบน)
- **copy ผิดเวอร์ชัน** ถ้า developer สร้างไฟล์ full จาก `git show HEAD:config.example.toml` จะได้เวอร์ชันก่อน T43 (มี `excel_path` active ที่ path ไม่มีจริง) -> AC-K6 (`excel_path is None`) fail; ต้อง copy จาก working tree ก่อนเขียนไฟล์สั้นทับ
- **`OLD_LONG` ใน test** ต้องเป็นไฟล์ยาวหลัง T43 (67 บรรทัด) ทุกตัวอักษร ถ้าฝังผิด AC-K3 / AC-K9 จะไม่ได้ตรวจของจริง; แนะนำ qa-tester ฝังเนื้อหาเดียวกับ `config.full.example.toml` บรรทัด 2-68 + บรรทัด 1 เดิม
- **ผู้ใช้เดิม** (`config.toml` แบบยาว / `config.demo.toml`) ไม่กระทบ: loader ไม่เปลี่ยน (K-4, AC-K9)
- **default date window `2026-08-01..2027-03-31` ยังตายตัวในโค้ด** (Q3) ตอนนี้ผู้ใช้จะไม่เห็นค่านี้ใน config.toml อีก ถ้าโปรเจกต์ไม่ได้ตั้ง window ใน Settings วันที่นอกช่วงจะเข้า review queue โดยผู้ใช้ไม่รู้ว่ามาจาก config — เป็นพฤติกรรมเดิม แจ้งไว้เพื่อ change request ภายหลัง; ข้อความ `services/edits.py:98` ที่บอก "change the window in config.toml" ยังถูกต้อง (เติม `[rules]` ได้) แต่ผู้ใช้จะต้องไปดูไฟล์ full ซึ่งไม่อยู่ใน zip (Q2) — นอก scope
- **ผู้ใช้ zip ไม่มีไฟล์ full** (Q2) Admin ต้องเอาไฟล์จาก repo เอง read-me จึงบอกให้ติดต่อผู้ดูแลระบบ
- `PART_Hardening.md` / `docs/review.md` อ้าง `config.example.toml` เป็นบันทึกประวัติ ไม่แก้

---

# 2026-12-04 — dropdown Status ในไฟล์ Excel (3 ชีต)

อ้างอิง: `docs/spec.md` section "2026-12-04 — Change request: dropdown Status ในไฟล์ Excel (3 ชีต)" (V-1..V-9, AC-V1..AC-V18) ผู้ใช้อนุมัติตามข้อแนะนำทุกข้อ: **Q1** ทั้งคอลัมน์ใต้ header (`<col>2:<col>1048576`); **Q2** title `Invalid Status`, message `Choose a Status from the list: <list>`; **Q3** ตรวจทุก import / auto sync จาก snapshot เขียนเฉพาะเมื่อไม่ครบ; **Q4** ชีต protect -> ข้าม + warning ใน sync log ไม่เข้าคิว retry; **Q5** template โปรเจกต์ใหม่ + blank form มี dropdown ด้วย (อนุมัติแก้ test เดิม `tests/test_projects.py:120`, `tests/test_t15_template_docs.py:68`); **Q6** Status ว่างได้

## ภาพรวมแนวทาง
1. **กฎแหล่งเดียว** module ใหม่ `excel/status_validation.py` (ไม่ import `writer.py` เพื่อกัน import วน) เก็บ: กฎต่อชีต (`StatusRule` สร้างจาก `parsing.status.TASK_STATUSES` / `DEFECT_STATUSES` **ตอนเรียก** ไม่ copy ค่า), ตัวช่วย openpyxl (สร้าง DV / ตรวจว่าครบ / ตัดคอลัมน์ Status ออกจาก DV เดิม) และฟังก์ชันตรวจ snapshot (อ่าน XML ใน zip ตรง ๆ) ทุกที่ (template, `OpenpyxlSheet`, การตรวจ snapshot, conftest) ใช้ตัวเดียวกัน
2. **ตรวจ (อ่านอย่างเดียว)** ใน `run_import` หลัง `read_sheets`: ใช้ตำแหน่งคอลัมน์ Status ที่ `read_sheets` หาได้อยู่แล้ว (รวม header override) ตรวจ DV จาก **snapshot** แล้วบันทึกผลลง setting `sync.status_dv` ของโปรเจกต์ (ใน transaction เดียวกับ import) — import ไม่เปิด / ไม่เขียนไฟล์จริงเหมือนเดิม ทุกทางที่ import (Import from Excel, import โปรเจกต์, cli, auto sync, Relink -> pull ถัดไป) จึงได้ผลตรวจเหมือนกัน
3. **ซ่อม (V-4a)** ใน `SyncService.pull()` หลัง import (และทุกครั้งที่ `pull()` ถูกเรียกแม้ไฟล์ไม่เปลี่ยน เพื่อรับงานจาก manual import และรอบ retry) ถ้า setting บอกว่าไม่ครบ -> `file_lock` -> `backup` -> `write_status_validation(opener, ...)` (validation-only ไม่ตรวจ row, ไม่เขียน App ID) -> save -> read-back `pull(force=True)` ทางเดียวกับ write-back เดิม
4. **Write-back (V-4b)** `write_workbook` เรียก `ensure_status_validation` **หลัง** `apply_writes` (หลัง insert row แล้ว ช่วงจึงไม่ถูกเลื่อน / ตัด) ในรอบเปิดไฟล์เดียวกัน save ครั้งเดียว; ถ้าครบอยู่แล้วไม่แก้อะไร (ไม่ทำให้ save เพิ่ม)
5. **COM** ตั้งค่าบน range `Cells(2,c):Cells(1048576,c)` เท่านั้น: `Validation.Delete()` (Excel ลบเฉพาะเซลล์ใน range — DV ที่ครอบหลายคอลัมน์เหลือส่วนนอก Status เอง = V-5) แล้ว `Validation.Add(...)` ใช้ list separator ของเครื่อง (ดูหัวข้อ Formula1 ด้านล่าง) ทุก method ผ่าน `_busy_retry` เดิม
6. **ไม่เปลี่ยน schema** ใช้ตาราง settings เดิม (2 key ใหม่) และ sync log เดิม (`kind="write"`)

เหตุผลที่ไม่ทำแบบอื่น: (ก) ตรวจผ่าน COM ทุก pull = เปิด Excel ทุก sync ช้าและขัด V-3; (ข) openpyxl `load_workbook(read_only=False)` อ่าน DV ได้แต่ต้องโหลดทั้ง workbook ทุก pull (ไฟล์จริงมีรูป / หลายชีต) — อ่าน `<dataValidation>` จาก XML ใน zip เร็วกว่าและไม่แตะ reader เดิม; (ค) ซ่อมเฉพาะใน `flush` (ไม่ใช่ `pull`) จะไม่ผ่าน AC-V8 และไฟล์ที่ไม่มีการแก้จากแอปจะไม่ถูกซ่อม (Q3)

## Formula1 ผ่าน COM กับ list separator (ข้อจำกัดใน spec)
- ในไฟล์ (XML) Excel เก็บรายการเป็น `"A,B,C"` คั่น comma เสมอ ไม่ขึ้นกับ locale -> การตรวจ snapshot / openpyxl เทียบ `formula1 == '"' + ",".join(items) + '"'` ได้ตรง ๆ
- แต่ `Validation.Add(Formula1=...)` ผ่าน COM ตีความ **ตาม locale ของ UI** (เหมือนพิมพ์ในกล่อง Data Validation) บนเครื่องที่ list separator เป็น `;` ถ้าส่ง `"A,B,C"` Excel จะได้รายการเดียวชื่อ `A,B,C` (ไม่ error) -> dropdown ผิดแบบเงียบ
- **วิธีที่ใช้:** `ComSheet` อ่าน separator ของเครื่องจาก `ws.Application.International(XL_LIST_SEPARATOR)` (`XL_LIST_SEPARATOR = 5` = `xlListSeparator`) แล้วส่ง `Formula1 = sep.join(items)` (ไม่มีเครื่องหมายคำพูด) ถ้าอ่านไม่ได้ (error ที่ไม่ใช่ busy) หรือได้ค่าว่าง -> ใช้ `","`
  - `status_rule()` ตรวจตอนสร้างกฎ: ไม่มีค่าใดมี `,` หรือ `;` และ `len(list_text) < 255` (ขีดจำกัด Formula1) ไม่เช่นนั้น `ValueError` (ป้องกันวันที่มีคนแก้ค่าคงที่)
  - **ตรวจซ้ำแบบปลอดภัย 2 ชั้น:** (1) `ComSheet.status_validation_ok` เทียบรายการโดย split ด้วย `,` / `;` / separator ของเครื่อง (เพราะค่า `Validation.Formula1` ที่อ่านกลับผ่าน COM ก็เป็นรูปแบบ local) (2) หลังซ่อมสำเร็จ read-back `pull(force=True)` ตรวจ snapshot ที่ Excel save แล้ว (XML = รูปแบบกลาง) ถ้าชีตที่เพิ่งตั้งยังไม่ผ่าน -> log `failed` "Status drop-down was set on X but is not right when the file is read back" และ **ไม่ซ่อมซ้ำกับไฟล์เวอร์ชันนั้น** (guard ด้วย sha ดูด้านล่าง) -> ไม่วนซ่อม ไม่สร้าง backup ซ้ำทุก poll
  - **architect ไม่มี Excel จริงให้ทดสอบในรอบนี้** — T49 มีขั้นตอน manual บนเครื่อง Windows จริง: ตั้ง Region > Additional settings > List separator = `;` แล้วสั่งซ่อม 1 ไฟล์ demo ตรวจว่า dropdown มี 4 / 6 ค่าแยกกัน และ snapshot ผ่านการตรวจ; ทำซ้ำด้วย `,` ถ้าผลกับ `;` ไม่ใช่ 4 / 6 ค่า (คือ Excel ใช้ comma เสมอ) ให้หยุดและรายงานหัวหน้า (แก้ได้โดยบังคับ `","` ใน `_list_separator` จุดเดียว)

## ไฟล์ที่สร้าง / แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `src/uat_tracker/excel/status_validation.py` (ใหม่) | ค่าคงที่, `StatusRule`, `status_rule`, `status_ref`, `new_openpyxl_dv`, `dv_matches`, `column_ok`, `remove_column`, `set_openpyxl_status_dv`, `StatusDvCheck`, `check_snapshot`, `status_dv_message` |
| `src/uat_tracker/excel/writer.py` | `SheetLike` + 3 method; `ComSheet` / `OpenpyxlSheet` implement; `WriteReport` + 2 field; `StatusDvReport`, `ensure_status_validation`; `write_workbook(..., *, status_dv=True)`; `write_status_validation` ใหม่ |
| `src/uat_tracker/services/importer.py` | `S_STATUS_DV`; หลัง `read_sheets` ตรวจ snapshot แล้วบันทึก setting (เฉพาะเมื่อ source คือ `cfg.excel_path`) ไม่ทำให้ import fail |
| `src/uat_tracker/services/sync.py` | `S_STATUS_DV_RETRY`; flag `_in_write`; `pull()` เรียก `_repair_status_dv`; `_flush` / `init_ids` ตั้ง flag + ต่อข้อความ log; `status()` รวม error ของงานซ่อม |
| `src/uat_tracker/services/project_template.py` | `_build_workbook` ใส่ Status DV ทั้ง 3 ชีต (ทั้ง `create_workbook` และ `export_blank_form` ได้ผ่านฟังก์ชันนี้) |
| `tests/conftest.py` (qa-tester, **ต้องอนุมัติ** ดูความเสี่ยงข้อ 1) | `build_workbook(..., status_dv: bool = True)` ใส่ Status DV ที่ถูกต้องให้ไฟล์ fixture โดย default |
| `tests/test_projects.py:120`, `tests/test_t15_template_docs.py:68` (qa-tester, อนุมัติแล้ว) | เปลี่ยนจาก "DV ของ Test Progress มีตัวเดียว" เป็น "Traffic Light DV `'"On track,At risk of delay,Delayed"'` ยังอยู่ (ครอบ `F2:F1048576` เดิม)" |
| `tests/test_status_dropdown.py` (ใหม่, qa-tester) | AC-V1..V17 |
| ไม่แตะ | `excel/reader.py`, `parsing/status.py`, `excel/sheets.py`, `tools/build_template.py`, `resources/project_template.json`, UI, config |

## Interface สำคัญ

### `excel/status_validation.py`
```python
from openpyxl.worksheet.datavalidation import DataValidation
from ..parsing import status as status_mod          # อ่าน status_mod.TASK_STATUSES ตอนเรียก (AC-V1 monkeypatch)
from .sheets import DEFECT_LIST, TEST_PROGRESS, UAT_PLAN

XL_MAX_ROW = 1_048_576
FIRST_ROW = 2
ERROR_TITLE = "Invalid Status"
STATUS_KEY = "status"                                # field key ใน SHEETS

@dataclass(frozen=True)
class StatusRule:
    sheet: str
    items: tuple[str, ...]
    @property
    def list_text(self) -> str: ...                  # ",".join(items)  (รูปแบบในไฟล์)
    @property
    def formula1(self) -> str: ...                   # '"' + list_text + '"'  (openpyxl / XML)
    @property
    def error_message(self) -> str: ...              # "Choose a Status from the list: " + ", ".join(items)

def status_rule(sheet: str) -> StatusRule: ...
    # UAT Plan / Test Progress -> TASK_STATUSES, Defect List -> DEFECT_STATUSES; ชีตอื่น KeyError
    # ValueError ถ้าค่ามี "," หรือ ";" หรือ len(list_text) >= 255

def status_ref(col: int) -> str: ...                 # 1-based -> "I2:I1048576"

def new_openpyxl_dv(rule: StatusRule, col: int) -> DataValidation: ...
    # type="list", formula1=rule.formula1, allow_blank=True, showErrorMessage=True, errorStyle="stop",
    # errorTitle=ERROR_TITLE, error=rule.error_message, showDropDown ไม่ตั้ง (True = ซ่อนลูกศรใน OOXML), sqref=status_ref(col)

def dv_matches(dv: DataValidation, rule: StatusRule) -> bool: ...
    # type == "list", formula1 == rule.formula1, errorStyle in (None, "stop"), showErrorMessage, allow_blank,
    # not showDropDown  (ไม่ตรวจข้อความ error — Excel เก็บตามที่ตั้ง)

def column_ok(dvs: Iterable[DataValidation], col: int, rule: StatusRule) -> bool: ...
    # "ครบ" = มี DV ที่ dv_matches และมี CellRange เดียวใน sqref ที่ครอบ (col, 2..1048576) ทั้งช่วง
    #         และไม่มี DV อื่นที่ intersect คอลัมน์ col แถว >= 2

def remove_column(sqref: str | MultiCellRange, col: int) -> MultiCellRange: ...
    # ตัดเซลล์ (col, แถว >= 2) ออก: CellRange ที่ครอบ col แยกเป็นซ้าย [min_col..col-1], ขวา [col+1..max_col]
    # และแถว 1 ของ col (ถ้า min_row == 1) ช่วงที่ไม่โดน col คงเดิม

def set_openpyxl_status_dv(ws, col: int, rule: StatusRule) -> None: ...
    # DV เดิมที่ intersect -> sqref = remove_column(...); ว่างแล้วลบ DV ออกจาก ws.data_validations;
    # แล้ว ws.add_data_validation(new_openpyxl_dv(rule, col))  (ใช้ใน OpenpyxlSheet, template, conftest)

@dataclass(frozen=True)
class StatusDvCheck:
    missing: tuple[str, ...]                         # ชีตที่ยังไม่ครบ (รวมชีต protect)
    protected: tuple[str, ...]                       # ชีตที่มี <sheetProtection sheet="1|true">

def check_snapshot(snapshot: Path, status_cols: dict[str, int]) -> StatusDvCheck: ...
    # status_cols: ชื่อชีต -> คอลัมน์ Status 1-based. เปิดเฉพาะ snapshot ด้วย zipfile:
    # xl/workbook.xml (<sheet name r:id>) + xl/_rels/workbook.xml.rels (Id -> Target) -> path ชีต;
    # ElementTree.iterparse ชีตนั้น เก็บ {main}dataValidation -> DataValidation.from_tree(el) และ {main}sheetProtection;
    # clear element ระหว่างทาง (ไฟล์ใหญ่). DV ใน extLst (x14) ไม่นับ. ไม่ใช้ opener / ไม่แตะไฟล์จริง

def status_dv_message(set_on: Sequence[str], skipped: Sequence[tuple[str, str]]) -> str: ...
    # "Status drop-down set on: UAT Plan, Defect List" + "; Status drop-down not set on Test Progress: sheet is protected"
```

### `excel/writer.py`
```python
XL_LIST_SEPARATOR = 5                                # Application.International(xlListSeparator)
XL_VALIDATE_LIST, XL_VALID_ALERT_STOP, XL_BETWEEN = 3, 1, 1

class SheetLike(Protocol):                           # + 3 method
    def is_protected(self) -> bool: ...
    def status_validation_ok(self, col: int, rule: StatusRule) -> bool: ...
    def set_status_validation(self, col: int, rule: StatusRule) -> None: ...

class ComSheet:
    def _status_range(self, col): ...                # ws.Range(ws.Cells(2, col), ws.Cells(XL_MAX_ROW, col))
    @_busy_retry
    def is_protected(self) -> bool: ...              # bool(ws.ProtectContents)
    @_busy_retry
    def status_validation_ok(self, col, rule) -> bool: ...
        # v = range.Validation; Type == 3, AlertStyle == 1, ShowError, IgnoreBlank, InCellDropdown, และ
        # re.split(r"[,;]|<sep>", Formula1) == list(rule.items). Excel raise (0x800A03EC) เมื่อ range ไม่มี /
        # มี validation ปนกัน -> คืน False; error ที่ is_busy_error -> raise ต่อ (ให้ com_call retry)
    def _list_separator(self) -> str: ...            # str(ws.Application.International(5)) หรือ "," (ดูหัวข้อ Formula1)
    @_busy_retry
    def set_status_validation(self, col, rule) -> None: ...
        # v = range.Validation; v.Delete(); v.Add(3, 1, 1, sep.join(rule.items))   # positional: Type, AlertStyle, Operator, Formula1
        # v.IgnoreBlank = True; v.InCellDropdown = True; v.ShowError = True
        # v.ErrorTitle = ERROR_TITLE; v.ErrorMessage = rule.error_message
        # ทั้ง method ถูก retry ทั้งก้อนเมื่อ busy (Delete + Add ซ้ำได้ ผลเหมือนเดิม) — ห้ามแตะ range คอลัมน์อื่น

class OpenpyxlSheet:                                 # tests only
    def is_protected(self) -> bool: ...              # bool(ws.protection.sheet)
    def status_validation_ok(self, col, rule) -> bool: ...   # column_ok(ws.data_validations.dataValidation, col, rule)
    def set_status_validation(self, col, rule) -> None: ...  # set_openpyxl_status_dv(ws, col, rule)

@dataclass
class WriteReport:                                   # + 2 field (default ว่าง — ของเดิมไม่กระทบ)
    status_dv_set: list[str] = field(default_factory=list)
    status_dv_skipped: list[tuple[str, str]] = field(default_factory=list)   # (sheet, reason)

@dataclass
class StatusDvReport:
    set_on: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)

def ensure_status_validation(book: BookLike, sheet_defs: dict[str, SheetDef]) -> StatusDvReport: ...
    # ต่อชีต: header_values -> header_label -> map_headers(sd) -> col = columns["status"] + 1; rule = status_rule(name)
    # status_validation_ok -> ข้าม (ไม่แก้); is_protected -> skipped (name, "sheet is protected");
    # set_status_validation: WriterError (WorkbookBusy จาก com_call) raise ต่อ; Exception อื่น -> skipped
    # (name, f"Excel refused: {exc}") ชีตอื่น / ค่าเซลล์ทำต่อ (ไม่ให้ปัญหา validation บล็อก write-back เดิม)

def write_workbook(opener, path, sheet_defs, writes, rows, *, status_dv: bool = True) -> WriteReport: ...
    # report = apply_writes(...)  (ไม่แก้ apply_writes)
    # if status_dv: r = ensure_status_validation(book, sheet_defs) -> report.status_dv_set / _skipped
    # save เมื่อ written or ids_written or id_column_added or status_dv_set   (ครบแล้ว + ไม่มี writes -> ไม่ save, AC-V6)
    # except mapping / close เหมือนเดิม

def write_status_validation(opener, path: Path, sheet_defs: dict[str, SheetDef]) -> StatusDvReport: ...
    # validation-only (V-4a): เปิด -> ensure_status_validation -> save เมื่อ set_on -> close (finally)
    # ไม่เรียก _check_rows_unmoved / ไม่เขียน App ID (ไม่ fail ด้วย RowsMoved); except mapping เหมือน write_workbook
```

### `services/importer.py`
```python
S_STATUS_DV = "sync.status_dv"     # JSON {"sha": str, "missing": [sheet...], "protected": [sheet...]} หรือ None = ครบ
```
ใน `run_import` หลัง `data = read_sheets(...)`:
- `cols = {name: d.headers.columns["status"] + 1 for name, d in data.items()}` -> `check_snapshot(snapshot, cols)` ใน `try/except Exception` (log warning, **ไม่ทำให้ import fail**, ไม่บันทึก setting รอบนั้น)
- บันทึกใน `with repo.transaction()` เดียวกับ `_sync_sheet`: `set_setting(S_STATUS_DV, json.dumps({...}) if check.missing else None)` **เฉพาะเมื่อ** `source` คือ `cfg.excel_path` (เทียบ `os.path.normcase(resolve())`) — cli `import --source <อื่น>` ไม่ทำให้ไปซ่อมไฟล์ของโปรเจกต์ผิดเวอร์ชัน

### `services/sync.py`
```python
S_STATUS_DV_RETRY = "sync.status_dv_retry"
# JSON {"attempts": int, "first_failed_at": iso|None, "next_attempt_at": iso|None, "last_error": str,
#       "done_sha": str|None, "warned_sha": str|None}

class SyncService:
    _in_write: bool = False          # True ระหว่าง _flush / init_ids / งานซ่อม (ถือ file_lock อยู่) -> pull() ไม่ซ่อม (กัน lock ซ้อน)

    def pull(self, force: bool = False) -> ImportResult | None: ...
        # เดิม + : if not S_PAUSED: res = (import เดิม ถ้า force หรือไฟล์เปลี่ยน, ไม่งั้น None)
        #           if not self._in_write: self._repair_status_dv(fresh=res is not None)
        #           return res      (ค่าที่คืนเหมือนเดิมทุกกรณี; exception ของ import เดิมยัง raise เหมือนเดิม)

    def _repair_status_dv(self, fresh: bool) -> None: ...   # ห้าม raise ออก (AC-V14)
```
ลำดับใน `_repair_status_dv`:
1. อ่าน `S_STATUS_DV`; ไม่มี -> ลบ `S_STATUS_DV_RETRY` (ถ้ามี) แล้วจบ
2. `to_fix = missing - protected`; ถ้ามี `protected` และ `warned_sha != sha` -> `_log("write", "warning", "Status drop-down not set on <sheets>: sheet is protected")` แล้วเก็บ `warned_sha` (Q4: ไม่เข้าคิว retry, log ครั้งเดียวต่อเวอร์ชันไฟล์)
3. `to_fix` ว่าง -> จบ; `S_PAUSED` / `S_BLOCKED` / `conflict_copies()` มี -> จบ ไม่เขียน (ไม่ตั้ง blocked เอง ปล่อยให้ `_flush` ทำตามเดิม)
4. `done_sha == sha` -> จบ (ลองกับไฟล์เวอร์ชันนี้แล้ว ไม่วนซ่อม)
5. รอบ retry: ถ้า `not fresh` และ (`next_attempt_at` > now หรือ (`attempts > 0` และ `next_attempt_at is None` = ยอมแพ้แล้ว รอไฟล์เปลี่ยน)) -> จบ; `fresh` (ไฟล์เปลี่ยน) ลองทันทีเหมือน `retry_now`
6. `with file_lock(...)` (ได้ `SyncBusy` -> จบเงียบ ๆ ลองใน pull ถัดไป), `_in_write = True`:
   `backup = self.backup("before setting the Status drop-down")` **ก่อน** `write_status_validation(self.opener, self.path, defs)` (`defs` = `with_overrides(...)` เหมือน `_flush`)
   - `WorkbookLocked` / `WorkbookBusy` -> `attempts += 1`, `next_attempt_at` = `first_failed_at + retry_minutes[attempts-1]` แบบเดียวกับ `_retry`; เกินรายการ -> `next_attempt_at = None`, `_log("write", "error", ...)` และ `_alert` ครั้งเดียวต่อ episode ผ่าน `S_ERROR_ALERTED` เดิม (title "Excel sync error: Status drop-down not set for 30 minutes"); ไม่ยอมแพ้ -> `_log("write", "retry", ...)`
   - `WriterError` อื่น / `HeaderError` / `Exception` -> `_log("write", "failed", ...)` + `done_sha = sha` (ไม่วน)
   - สำเร็จ -> `_log("write", "ok", status_dv_message(...))` (มีบรรทัดเฉพาะเมื่อ set_on หรือ skipped ไม่ว่าง), ลบสถานะ retry, `S_ERROR_ALERTED = None`; แล้ว read-back `self.pull(force=True)` (ยังถือ lock, `_in_write` True); ถ้า setting ใหม่ยังมีชีตใน `set_on` -> `_log("write", "failed", "... not right when the file is read back ...")`; เก็บ `done_sha` = sha ใหม่ใน setting ไม่ว่าผลจะเป็นอย่างไร
   - `finally: _in_write = False`

`_flush` / `init_ids`: ตั้ง `_in_write = True` ตลอดช่วงที่ถือ lock (`try/finally`); `pull()` ภายในจึงไม่ซ่อม (write-back ทำ ensure เองอยู่แล้ว) และ read-back หลังเขียนจะอัปเดต `S_STATUS_DV` เป็น `None`
- `_flush`: ข้อความ log เดิม + `"; " + status_dv_message(...)` เฉพาะเมื่อ `report.status_dv_set` / `_skipped` ไม่ว่าง (ไฟล์ที่ครบแล้วข้อความเหมือนเดิมทุกตัวอักษร)
- `init_ids`: `write_workbook(..., status_dv=not self.repo.get_setting(S_PAUSED))` (AC-V15: ตอน paused ไม่ใส่ DV; การเขียน App ID ตอน paused เป็นพฤติกรรมเดิม ไม่เปลี่ยน) ข้อความ log ต่อแบบเดียวกัน; `WriterError` path เดิม
- `status()`: งานซ่อมที่ยอมแพ้ (`attempts > 0` และ `next_attempt_at is None` และยังมี `S_STATUS_DV`) นับเป็น `"error"` (ลำดับความสำคัญเดิม paused > blocked > error) และ `last_error` ใช้ของงานซ่อมถ้าไม่มีของคิวเดิม

### `services/project_template.py`
ใน `_build_workbook` หลังวน `sd["validations"]` ของ template: `col = map_headers([header_label(h) for h in heads], list(SHEETS[name].fields), name, SHEETS[name].blank_first_as).columns["status"] + 1` แล้ว `set_openpyxl_status_dv(ws, col, status_rule(name))` (ถ้า template JSON ในอนาคตมี DV บนคอลัมน์ Status อยู่แล้ว `set_openpyxl_status_dv` จะตัดออกให้เหลือตัวเดียว) Traffic Light DV ไม่เปลี่ยน

## แนวทาง test (qa-tester)
- ไฟล์ใหม่ `tests/test_status_dropdown.py`; ข้อมูลสมมติ (`App-A`, `Tester One`, `pmo@example.com`); ตรวจผลด้วย `openpyxl.load_workbook(path)[sheet].data_validations.dataValidation`
- workbook ที่ไม่มี DV: `build_workbook(path, status_dv=False)` (หลังแก้ conftest); คอลัมน์ Status ของ fixture: UAT Plan คอลัมน์ที่ `map_headers` เลือก (fixture มี "Status" ซ้ำ 2 คอลัมน์) — หาโดย `map_headers` ห้าม hard-code ตัวอักษร
- AC-V7: snapshot แต่ละแบบสร้างด้วย openpyxl (`DataValidation(..., errorStyle="warning")`, `sqref="H2:H100"`, formula1 ผิด) เรียก `check_snapshot` ตรง ๆ และ monkeypatch opener ให้ fail ถ้าถูกเรียก
- AC-V13 / V14: fake COM ws ต่อยอด pattern `QaComWs` + `Application.International(5)` คืน `","` (และอีกเคส `";"` ต้องได้ `Formula1 == "Not Start;In progress;Blocked;Complete"`) + `Range(a, b).Validation` ที่บันทึกการเรียก (`Delete`, `Add(*args)` positional -> map เป็น Type/AlertStyle/Operator/Formula1) และ busy ด้วย `_QaComError(QA_BUSY)` + `qa_no_sleep`
- AC-V14 (ส่วน sync): opener ที่ raise `WorkbookLocked` / `WorkbookBusy` -> `pull()` ไม่ raise, ไฟล์ hash เท่าเดิม, `S_STATUS_DV_RETRY.attempts == 1`; เลื่อน `clock` ผ่าน `retry_minutes[0]` แล้ว `pull()` (ไฟล์ไม่เปลี่ยน) -> opener ถูกเรียกอีก
- AC-V15 init_ids paused: ตรวจว่าไฟล์หลังเรียก **ไม่มี** Status DV (opener อาจถูกเรียกเพื่อ App ID ตามพฤติกรรมเดิม); pull / flush paused / blocked: opener ไม่ถูกเรียกเลย
- AC-V16: แก้ 2 จุดที่อนุมัติ + test ใหม่ตรวจ 3 ชีตของ `create_workbook` และ `export_blank_form`

## Data model / schema
ไม่เปลี่ยน schema; settings ใหม่ 2 key ต่อโปรเจกต์ (`sync.status_dv`, `sync.status_dv_retry`) ใน `tracker.db` ของโปรเจกต์ (ตาราง settings เดิม); sync log ใช้ `kind="write"` result `ok` / `retry` / `error` / `failed` / `warning`

## ความเสี่ยงและผลกระทบ
1. **(ต้องให้ผู้ใช้อนุมัติก่อน T48) test เดิมจำนวนมากจะ fail ถ้า fixture ไม่มี Status DV** — `tests/conftest.py::build_workbook` สร้างไฟล์ไม่มี DV ดังนั้นหลังงานนี้ทุก `svc.pull()` ใน test เดิมจะมีการซ่อม 1 ครั้ง (backup เพิ่ม, opener ถูกเรียกเพิ่ม, sync log บรรทัดเพิ่ม, hash ไฟล์เปลี่ยน) ซึ่งขัดกับ assert เดิมใน `test_sync.py`, `test_bugfixes.py` (`mutating_opener` นับ calls, `sha(...) == disk`, `sync_events`), `test_hardening.py`, `test_t14_amber_label.py`, `test_status_labels.py`, `test_weekly.py`, `test_link_other_org.py`, `test_ui*.py` เป็นต้น (grep พบ assert เรื่อง backups / sync_events / calls 36 จุดใน 8 ไฟล์) **ข้อเสนอ:** แก้ `conftest.build_workbook` ให้ใส่ Status DV ที่ถูกต้องโดย default (`status_dv: bool = True`, ใช้ `set_openpyxl_status_dv` ตัวเดียวกับโค้ด; header ที่ map ไม่ได้ -> ข้ามเงียบ ๆ) = สภาพของไฟล์จริงหลังซ่อมแล้ว; test เดิมไม่ต้องแก้สักไฟล์ และ test ใหม่ส่ง `status_dv=False` ไม่มีทางอื่นที่ผ่าน AC-V8 (pull ต้องเขียน) โดยไม่แตะ fixture
   - test ที่สร้าง workbook เองไม่ผ่าน `build_workbook` (`tests/test_excel_link.py` ใช้ `openpyxl.Workbook()`; `tests/test_projects.py` / `test_ui_relink_link.py` ใช้ template ซึ่งจะมี DV แล้วหลัง T46) ต้องรันดูใน T49 ถ้า fail เพราะซ่อม ให้รายงานหัวหน้า ห้ามแก้เอง
2. **Formula1 / list separator** ดูหัวข้อด้านบน — ยังไม่ได้ทดสอบกับ Excel จริง มี guard ไม่วนซ่อม + manual check ใน T49
3. **ไม่วนซ่อม** การซ่อมเปลี่ยนไฟล์ -> pull ถัดไปเห็นไฟล์ใหม่ ปกติตรวจผ่าน; ถ้าไม่ผ่าน (Excel ปฏิเสธ, separator ผิด) `done_sha` กันไม่ให้ลองซ้ำกับไฟล์เวอร์ชันเดิม แต่ถ้าผู้ใช้ save ไฟล์ใหม่จะลองอีก 1 ครั้งต่อเวอร์ชัน (backup 1 ไฟล์ต่อครั้ง) — ยอมรับได้และเห็นใน sync log
4. **Excel ที่เปิดอยู่ (AutoSave on) ของ PMO** งานซ่อมเขียนเข้า Excel ที่เปิดอยู่ตามกลไกเดิม; ถ้าผู้ใช้กำลังพิมพ์ในเซลล์ -> busy -> retry; `Validation.Delete` + `Add` บน range ทั้งคอลัมน์ไม่เลื่อนแถว / ไม่แตะค่า (V-6)
5. **ชีต protect ที่ snapshot ไม่บอก** (protect หลัง snapshot) -> `ensure` ตรวจ `ProtectContents` อีกชั้นแล้ว skipped; error COM อื่นจาก `Validation.*` ถูกจับต่อชีต -> write-back ค่าเซลล์ไม่ถูกบล็อก (แตกต่างจาก error อื่นใน `write_workbook` ที่กลายเป็น `WorkbookBusy`)
6. **openpyxl `insert_cols` / `insert_rows` ไม่เลื่อน DV** (เฉพาะ test path) ถ้า App ID ถูกแทรกก่อนคอลัมน์ Status DV เก่าจะค้างที่คอลัมน์เดิม; ไฟล์จริง (COM) Excel เลื่อนให้เอง ใน fixture App ID อยู่หลัง Status ทุกชีต จึงไม่กระทบ
7. **`ComSheet.status_validation_ok` กับ DV ที่ครอบหลายคอลัมน์และกฎตรงพอดี** COM จะบอกว่าครบ (ไม่แยก) — ยอมรับ (snapshot check ก็ถือว่าครบเพราะครอบทั้งช่วง)
8. **manual import (UI / cli) ถือ `sync_locked`** ไม่ซ่อมทันที: บันทึก setting แล้ว SyncThread ซ่อมใน `pull()` รอบ poll ถัดไป (`poll_s`, default 60 s) หรือเมื่อไฟล์เปลี่ยน — ตรง Q3 แต่ไม่ใช่ "ทันที" หลังกดปุ่ม
9. **`tools/build_template.py`** ถ้าวันหลังสร้าง template ใหม่จากไฟล์จริงที่มี Status DV แล้ว JSON จะมี DV ของ Status ติดมา — `set_openpyxl_status_dv` ตัดซ้ำให้ (ไม่แก้ tool ในรอบนี้)
10. **performance** `check_snapshot` อ่าน XML 3 ชีตด้วย iterparse ต่อ import (ไม่โหลดเซลล์ลง memory); ไม่เปิด Excel เมื่อครบ

---

# 2026-12-09 — ช่วงวันที่ของโปรเจกต์ (date window) ต่อโปรเจกต์ ไม่ผูกกับค่าตายตัว / config.toml

อ้างอิง: `docs/spec.md` section "2026-12-09 — Change request: ช่วงวันที่ของโปรเจกต์ (date window) ..." (W-1..W-8, AC-W1..AC-W24) ผู้ใช้อนุมัติตามข้อแนะนำทุกข้อ: **Q1** Import = P5 − 3 เดือน .. P95 + 3 เดือน (ต้องมี >= 10 วันที่) ไม่พอใช้สูตร Create, Create = เดือนที่สร้าง − 6 .. + 18 เดือน; **Q2** `[rules] date_window_*` ใช้แค่เติมค่าครั้งเดียวให้โปรเจกต์เดิม + โหมด single-file; **Q3** โปรเจกต์เดิมคงค่าที่ใช้อยู่ (ไม่คำนวณใหม่)

## ภาพรวมแนวทาง
1. **module ใหม่ `services/date_window.py`** รวมทุกอย่างของ window ที่เป็นของใหม่: คำนวณค่าเริ่มต้น (สูตร Create / สูตรจากข้อมูล), อ่านวันที่จาก workbook บน copy, เติมค่าโปรเจกต์เดิม (backfill) และ exception "นอก window" ที่ UI แปลได้ — `projects.py`, `edits.py`, `items.py`, `resolve.py` เรียกใช้ ไม่มี logic ซ้ำหลายที่
2. **ตั้ง window ตอนสร้างแถวโปรเจกต์** `_new_project` (ทางเดียวของ create / import / import link) คำนวณ window แล้วใส่ใน `insert_project` dict เดียวกัน (transaction เดียว ไม่มี event เพิ่ม); migrate single-file ใส่ค่าจาก `base` ตรง ๆ
3. **อ่านวันที่จากไฟล์ตอน Import ด้วยกติกาเดิมทั้งหมด** copy ไฟล์ (`copy_shared` แบบ `validate_workbook`) -> `read_sheets` -> `NORMALIZERS` ด้วย `SANITY = DateWindow(2000-01-01, 2099-12-31)` แล้วเก็บค่าจาก `item.fields[k]` และ `item.fields[k + "_history"]` ของทุก `k in DATE_FIELDS` — ได้เฉพาะ token ที่ parse ชัดเจน (ambiguous / bad / นอก sanity ถูกตัดไปเป็น problem โดย normalizer อยู่แล้ว) และใช้แถวชุดเดียวกับที่ import จะเห็นจริง (ข้าม group header, Grand Total, แถว Defect ว่าง) โดยไม่ต้องเขียน parser ใหม่ (AC-W7)
4. **backfill ใน `projects.open_app_db(base)`** ทุกเส้นทางที่เปิด `app.db` ผ่านฟังก์ชันนี้: UI (`ui/app.py:215`, `ui/projects.py`), CLI ทุกคำสั่งที่ใช้โปรเจกต์ (`cli._pick_project`), `cli_project`, scheduled job (`run-daily` / `run-weekly --scheduled` ผ่าน `cli.main` -> `_pick_project`) และ `migrate_multi` — จึงครบ UI / CLI / scheduled job ในจุดเดียว และ `base` ที่ส่งเข้ามาคือ config.toml ของเครื่องนั้น (= ค่าที่โปรเจกต์ใช้อยู่จริง) `storage/sqlite_repo.py:45` สร้าง `AppDb` เพื่อ migrate schema อย่างเดียว ไม่ต้อง backfill (เปิดโปรเจกต์ทุกทางผ่าน `open_app_db` ก่อนเสมอ)
5. **error นอก window** exception class ใหม่ที่ยังเป็น `EditError` / `ResolveError` เหมือนเดิม (caller เดิมและ `tests/test_sync.py::test_dates_outside_window_refused` (`match="window"`) ไม่กระทบ) แต่มี `field`, `value`, `start`, `end` ให้ UI แปลด้วย `t("proj.window_out", ...)` ผ่านตัวช่วยเดียว `error_text(exc)` (แบบเดียวกับ `AttachmentDirError` + `proj.att_<code>`)
6. **อ่านใหม่หลังเปลี่ยน window (W-6)** Settings `_save` เมื่อ window เปลี่ยน -> `app.restart_sync()` (SyncThread ใหม่ได้ cfg ที่มี window ใหม่) -> งาน background `projects.reread_after_window(cfg, repo, editor)` = `run_import` ไฟล์เดิมแม้ sha เท่าเดิม

### ผลการตรวจ importer กับ re-import ไฟล์เดิม (sha เดิม) — ข้อที่ pm ให้ยืนยัน
**ไม่ต้องแก้ importer** `run_import` ไม่เทียบ sha (การข้ามไฟล์ที่ไม่เปลี่ยนอยู่ที่ `SyncService.pull` -> `file_changed()` เท่านั้น) เมื่อเรียกตรงด้วย window ใหม่:
- `normalize` ให้ `item.fields[k]` = วันที่ (เดิม `NULL`) -> `_sync_sheet` เห็นเป็น `changed` -> `update_item` + audit (AC-W18 ค่ากลับมา)
- `_sync_reviews`: key ของ review `(item_id, field, raw, "out_of_window", token)` ไม่อยู่ใน `current` แล้ว -> review ที่ `open` ถูก set เป็น `superseded` (ไม่อยู่ใน `open_reviews()`) = AC-W18; หด window -> problem ใหม่ -> `insert_review` + field เป็น `NULL` = AC-W19 (ถ้ามี review key เดียวกันที่ PMO resolve ไปแล้ว จะไม่สร้างซ้ำ = พฤติกรรมเดิม)
- conflict `actual_after_planned` ไม่เกิดจากการอ่านซ้ำ เพราะต้องมี `baseline != raw` (ข้อความในเซลล์ไม่เปลี่ยน)
- field ที่มี pending write-back / conflict เปิดอยู่ยังถูก freeze ตาม `_apply_sync_rules` เดิม (ถูกต้อง)
สิ่งที่ขาดจริงคือ **ไม่มีใครเรียก import** หลังเปลี่ยน window (sha เท่าเดิม) และ **SyncThread ถือ cfg เก่า** (`AppController.open_project` สร้าง `SyncThread(ctx.cfg)` ครั้งเดียว) — แก้ใน Settings ตามข้อ 6

เหตุผลที่เลือก `run_import` (channel `import`, editor = ผู้ที่บันทึก Settings) แทน `SyncService.pull(force=True)`: audit ของค่าที่กลับมาจะเป็น "Excel import" โดย PMO ที่เปลี่ยน window ไม่ใช่ "Edited in Excel (last saved by ...)" ที่ชี้ผิดคน ผลต่อ item / review เท่ากัน (spec W-6 ระบุ "เทียบเท่า" ไม่บังคับ method)

## ไฟล์ที่สร้าง / แก้

| ไฟล์ | สิ่งที่เปลี่ยน |
|---|---|
| `src/uat_tracker/services/date_window.py` (ใหม่) | ค่าคงที่, `month_start`, `month_end`, `window_for_create`, `window_from_dates`, `dates_in_workbook`, `backfill_windows`, `OutsideWindow` (mixin), `window_message`, `check_in_window` |
| `src/uat_tracker/services/projects.py` | `open_app_db` เรียก `backfill_windows`; `_new_project(..., dates=())` ใส่ `window_start` / `window_end` ใน `insert_project`; `_import_file` อ่านวันที่ก่อนสร้าง; `reread_after_window` (ใหม่) |
| `src/uat_tracker/services/migrate_multi.py` | `insert_project` (บรรทัด ~190) ใส่ `window_start` / `window_end` = `base.window_start` / `base.window_end` |
| `src/uat_tracker/services/edits.py` | `OutsideWindowEditError(OutsideWindow, EditError)`; บรรทัด 95-98 ใช้ `check_in_window` |
| `src/uat_tracker/services/items.py` | `_in_window` ใช้ `check_in_window(..., OutsideWindowEditError)` |
| `src/uat_tracker/services/resolve.py` | `OutsideWindowResolveError(OutsideWindow, ResolveError)`; บรรทัด 67-69 ใช้ `check_in_window`; จุด re-wrap `EditError -> ResolveError` (บรรทัด ~148, ~157) คงข้อมูล window |
| `src/uat_tracker/ui/i18n.py` | `proj.window_out` (ใหม่), `proj.window_note` (แก้), `proj.window_rereading` (ใหม่) |
| `src/uat_tracker/ui/dialogs.py` | `error_text(exc) -> str` (ใหม่); 4 จุด `except (EditError, PermissionDenied)` ใช้ `error(self, error_text(exc))` |
| `src/uat_tracker/ui/screens/conflicts.py` (2 จุด), `defects.py` (1), `history.py` (1) | `error(self, error_text(exc))` แทน `str(exc)` |
| `src/uat_tracker/ui/screens/settings.py` | `_save` จำว่า window เปลี่ยน -> `_reread_after_window()` (ใหม่) |
| `config.full.example.toml` | คอมเมนต์ใต้ `[rules]` (ค่า active คงเดิม, ASCII) |
| `README.md` | แถว "Date window" (บรรทัด 55) |
| `tests/test_date_window.py` (ใหม่, qa-tester) | AC-W1..W23 |
| ไม่แตะ | `config.py` (default คงเดิม AC-K5 / AC-W13), `parsing/dates.py`, `services/normalize.py`, `services/importer.py`, `services/sync.py`, `services/review_suggest.py`, schema / migration SQL, `config.example.toml`, `config.demo.toml` |

## Interface สำคัญ

### `services/date_window.py` (ใหม่)
```python
from __future__ import annotations
import calendar, logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from ..config import Config
from ..parsing.dates import DateWindow, fmt
from ..storage.app_db import AppDb

SANITY = DateWindow(date(2000, 1, 1), date(2099, 12, 31))   # ใช้ตอนอ่านวันที่เพื่อคำนวณ window เท่านั้น
MIN_DATES = 10
CREATE_MONTHS_BEFORE = 6
CREATE_MONTHS_AFTER = 18
DATA_MARGIN_MONTHS = 3
P_LOW, P_HIGH = 5, 95                                        # percent (จำนวนเต็ม — ห้ามใช้ float, ดูด้านล่าง)
SYSTEM_EDITOR = "system"

def month_start(d: date, months: int = 0) -> date: ...       # วันที่ 1 ของเดือน (d + months เดือน)
def month_end(d: date, months: int = 0) -> date: ...         # วันสุดท้ายของเดือน (d + months เดือน) ด้วย calendar.monthrange
    # เลื่อนเดือนด้วย index = d.year * 12 + (d.month - 1) + months -> divmod(index, 12)

def window_for_create(today: date) -> tuple[date, date]: ...
    # (month_start(today, -6), month_end(today, +18))  AC-W1: 2026-12-09 -> 2026-06-01..2028-06-30;
    # AC-W2: 2027-08-31 -> 2027-02-01..2029-02-28

def window_from_dates(dates: Sequence[date], today: date) -> tuple[date, date]: ...
    # len(dates) < MIN_DATES -> window_for_create(today)   (รวม 0 ค่า = Create; Create ส่ง dates=() มาทางนี้)
    # s = sorted(dates); n = len(s); nearest-rank: rank(p) = (p * n + 99) // 100  (= ceil(p/100 * n) แบบ integer
    #   — float 0.05 * 60 = 3.0000000000000004 จะ ceil ผิดเป็น 4)
    # p5 = s[rank(P_LOW) - 1]; p95 = s[rank(P_HIGH) - 1]
    # -> (month_start(p5, -3), month_end(p95, +3))
    # AC-W4: 21 ค่า (20 ปกติ + 29/09/2028; 1/4/1900 ไม่นับเพราะนอก SANITY) -> rank 2 / rank 20 -> 2026-05-01..2027-06-30

def dates_in_workbook(path: Path, header_overrides: dict | None = None) -> list[date]: ...
    # read-only บน copy: TemporaryDirectory(ignore_cleanup_errors=True) + copy_shared(path, copy)
    # defs = [with_overrides(sd, header_overrides or {}) for sd in SHEETS.values()]
    # data = read_sheets(copy, defs); items = NORMALIZERS[name](data[name].rows, SANITY)
    # เก็บ date.fromisoformat(v) จาก it.fields[k] (ถ้าไม่ว่าง) และทุกค่าใน it.fields[k + HISTORY_SUFFIX]
    # สำหรับ k in DATE_FIELDS ที่มีใน it.fields  — นับทั้งค่าปัจจุบันและประวัติ (token ที่ชัดเจนทุกตัว ตาม W-2)
    # exception ส่งต่อ (caller ตัดสินใจ)

def backfill_windows(appdb: AppDb, base: Config, now: str) -> list[str]: ...
    # W-3. คืน id ที่เติม. ตรวจก่อนด้วย SELECT (ไม่มี NULL -> return [] ไม่เปิด write transaction)
    # with appdb.transaction(): อ่านซ้ำ projects(include_archived=True) ที่ window_start หรือ window_end เป็น NULL/""
    #   ws = p["window_start"] or base.window_start.isoformat(); we = p["window_end"] or base.window_end.isoformat()
    #   (เติมเฉพาะคอลัมน์ที่ว่าง = ค่าที่ project_config ใช้อยู่จริง)
    #   appdb.update_project(id, window_start=ws, window_end=we)
    #   appdb.log_event(ts=now, project_id=id, editor=SYSTEM_EDITOR, action="window", detail=f"{ws} .. {we} (migrated)")
    # idempotent: รอบสองไม่มีแถว NULL -> ไม่มี event (AC-W11); โปรเจกต์ที่ตั้งแล้วไม่ถูกแตะ (AC-W9 C)

class OutsideWindow(Exception):
    """Mixin: a date outside the project's window. UI text: t('proj.window_out', ...)."""
    field: str; value: str; start: date; end: date        # value = ISO date ที่ผู้ใช้ใส่
    def __init__(self, field: str, value: str, start: date, end: date) -> None:
        super().__init__(window_message(field, value, start, end))
        self.field, self.value, self.start, self.end = field, value, start, end

def window_message(field: str, value: str, start: date, end: date) -> str: ...
    # EN สำหรับ CLI / log (ไม่ผ่าน i18n): f"{field}: {fmt(value)} is outside this project's date window "
    # f"({fmt(start)} - {fmt(end)}). An Admin, PMO or User BU/PM can change the window in Settings > Project."
    # มี "window" (test เดิม match="window"), มี "Settings", ไม่มี "config.toml"

def check_in_window(cfg: Config, field: str, iso: str | None, exc_cls: type[OutsideWindow]) -> None: ...
    # iso ว่าง -> ผ่าน; cfg.window_start.isoformat() <= iso <= cfg.window_end.isoformat() -> ผ่าน; ไม่งั้น raise exc_cls(field, iso, cfg.window_start, cfg.window_end)
```
`date_window.py` import `excel.reader`, `excel.sheets`, `services.normalize`, `domain.models` แบบ lazy ใน `dates_in_workbook` (กัน import วนกับ `projects.py` / `edits.py`)

### `services/projects.py`
```python
def open_app_db(base: Config) -> AppDb:
    appdb = AppDb(base.root_dir / "app.db")
    try:
        backfill_windows(appdb, base, now_iso())
    except Exception:                    # sqlite busy ฯลฯ: ไม่ขวางการเปิดแอป; project_config ยัง fallback = base (ค่าเท่าเดิม)
        log.warning("Could not set the date window of older projects", exc_info=True)
    return appdb

def _new_project(base, appdb, person, name, excel_path, action, detail, dates: Sequence[date] = ()) -> dict:
    ts = now_iso()
    ws, we = window_from_dates(dates, date.fromisoformat(ts[:10]))     # "วันที่สร้าง / นำเข้า" = ts เดียวกับ created_at
    # insert_project({... เดิม ..., "window_start": ws.isoformat(), "window_end": we.isoformat()}) ใน transaction เดิม
    # ไม่มี event "window" เพิ่ม (event "created" / "imported" และ detail เดิมไม่เปลี่ยน — test เดิมที่ตรวจรายการ event ผ่าน)

# create_project: _new_project(..., dates=())   -> สูตร Create
# _import_file (ทั้ง import_project และ import_project_link): หลัง validate / ตรวจชื่อซ้ำ / name ผ่านแล้ว
#     dates = _workbook_dates(base, path)
#     _new_project(..., dates=dates)

def _workbook_dates(base: Config, path: Path) -> list[date]:
    """dates_in_workbook(path, base.header_overrides); error ใด ๆ -> log.warning แล้วคืน [] (= สูตร Create)
    ไม่ทำให้ import fail: ไฟล์ผ่าน validate แล้ว และการ import ครั้งแรกจะรายงานปัญหาของไฟล์เองตามเดิม"""

def reread_after_window(cfg: Config, repo, editor: str) -> ImportResult | None:
    """W-6: read the project's Excel file again with cfg's (new) window, even if the file did not change.
    None = nothing read: no file set / file missing / reading paused (Clear project data)."""
    # if cfg.excel_path is None or not Path(cfg.excel_path).exists() or repo.get_setting(S_PAUSED): return None
    # return run_import(cfg, repo, editor=editor)        # channel import, force=False
    # caller ถือ sync lock เอง (UI: sync_locked(cfg))
```

### `services/edits.py`, `items.py`, `resolve.py`
```python
# edits.py
class OutsideWindowEditError(OutsideWindow, EditError):
    pass
# บรรทัด 95-98:  for f, v in new.items(): if f in DATE_FIELDS: check_in_window(cfg, f, v, OutsideWindowEditError)

# items.py
def _in_window(cfg, f, v):
    if f in DATE_FIELDS:
        check_in_window(cfg, f, v, OutsideWindowEditError)

# resolve.py
class OutsideWindowResolveError(OutsideWindow, ResolveError):
    pass
# บรรทัด 67-69: check_in_window(cfg, base, iso, OutsideWindowResolveError)   (field = base field ของ review)
# จุด re-wrap `except EditError as exc: raise ResolveError(str(exc))` (resolve_conflict ~148, ~157):
#     if isinstance(exc, OutsideWindow): raise OutsideWindowResolveError(exc.field, exc.value, exc.start, exc.end) from exc
#     raise ResolveError(str(exc))
```
MRO: `OutsideWindow` และ `EditError` / `ResolveError` ต่างเป็น `Exception` ตรง ๆ -> `class X(OutsideWindow, EditError)` ใช้ได้; `__init__` ของ mixin เรียก `super().__init__(msg)` ครั้งเดียว

### UI
```python
# ui/dialogs.py
def error_text(exc: BaseException) -> str:
    """Translated text for errors that carry data (window); anything else: str(exc) as before."""
    from ..services.date_window import OutsideWindow
    if isinstance(exc, OutsideWindow):
        from .screens.conflicts import field_label           # lazy: กัน import วน dialogs <-> screens
        return t("proj.window_out", field=field_label(exc.field), date=fmt(exc.value),
                 start=fmt(exc.start), end=fmt(exc.end))
    return str(exc)
```
จุดที่เปลี่ยน `error(self, str(exc))` -> `error(self, error_text(exc))`: `ui/dialogs.py:282, 328, 360, 417`, `ui/screens/conflicts.py:197, 260`, `ui/screens/defects.py:199`, `ui/screens/history.py:138` (ข้อความ error อื่นเหมือนเดิมทุกตัวอักษร เพราะคืน `str(exc)`)

```python
# ui/screens/settings.py  _save (ส่วนที่เปลี่ยน)
window_changed = False
if (ws, we) != (cfg.window_start, cfg.window_end):
    projects.set_window(...); self.ctx.base_cfg = projects.project_config(...)    # เดิม
    window_changed = True
save_settings(...); ... (เดิม)
self.api_key.clear()
self.ctx.reload_cfg()
if window_changed:
    return self._reread_after_window()            # info("set.saved") + refresh_all ย้ายไปทำหลังอ่านเสร็จ
info(self, t("set.saved")); self.ctx.refresh_all()  # เดิม (ไม่เปลี่ยน window -> ไม่มี import / restart: AC-W20, AC-12)

def _reread_after_window(self):
    app, cfg, editor = self.ctx.app, self.ctx.cfg, self.ctx.editor
    app.restart_sync()                            # SyncThread ใหม่ใช้ cfg ที่มี window ใหม่ (ปิดช่อง cfg เก่าของ B2)
    def job():
        with project_repo(cfg) as repo, sync_locked(cfg):
            return projects.reread_after_window(cfg, repo, editor)
    def done(_res):  info(self, t("set.saved")); self.ctx.refresh_all()
    def failed(exc): error(self, friendly(exc)); self.ctx.refresh_all()   # window บันทึกแล้ว; อ่านใหม่ได้ด้วย Import from Excel
    return run_in_worker(self, t("proj.window_rereading"), job, done, failed, name="window-reread")
```

### i18n (W-8) — `ui/i18n.py`
| key | EN | TH |
|---|---|---|
| `proj.window_out` (ใหม่) | `{field}: {date} is outside this project's date window ({start} - {end}). An Admin, PMO or User BU/PM can change the window in Settings > Project.` | `{field}: {date} อยู่นอกช่วงวันที่ของโปรเจกต์นี้ ({start} - {end}) ให้ Admin, PMO หรือ User BU/PM แก้ช่วงวันที่ได้ที่ Settings > โปรเจกต์` |
| `proj.window_note` (แก้) | `Set automatically when the project was created or imported. Dates outside this window go to the PMO review queue; widen it if the project runs longer.` | `ตั้งให้อัตโนมัติตอนสร้างหรือนำเข้าโปรเจกต์ วันที่นอกช่วงนี้จะถูกส่งเข้าคิวตรวจของ PMO ถ้าโปรเจกต์ยาวกว่านี้ให้ขยายช่วง` |
| `proj.window_rereading` (ใหม่) | `Reading the Excel file again with the new date window…` | `กำลังอ่านไฟล์ Excel ใหม่ด้วยช่วงวันที่ใหม่…` |

placeholder ตรงกันทั้งสองภาษา (`{field}`, `{date}`, `{start}`, `{end}`); `settings.py:195` ใช้ `label(t("proj.window_note"), "muted", wrap_text=True)` (ข้อความยาวขึ้น)

### เอกสาร (W-7)
`config.full.example.toml` แทนบรรทัด 17 (คอมเมนต์เดียวใต้ `[rules]`) ด้วย (ASCII, ค่า 2 บรรทัดถัดไปคงเดิม):
```toml
# Each project has its own date window, set in the app (Settings > Project) when the project is created
# or imported. These two values are only used once, for older projects that have no window yet, and when
# the app runs without projects (single-file mode). Dates outside the window go to the PMO review queue.
```
`README.md:55`:
`| Date window | Each project has its own date window: set automatically when the project is created or imported, and changed in Settings > Project (Admin, PMO or User BU/PM). A date outside it goes to review. This catches `29/09/2027`, `1/4/1900` and dates that Excel already swapped. |`

## Data model / schema
ไม่เปลี่ยน schema (คอลัมน์ `project.window_start` / `window_end` เดิมจาก `001_app.sql`) ไม่มี migration SQL ใหม่
- หลังงานนี้ทุกแถว `project` มี window (สร้างใหม่: ตอน insert; เดิม: backfill ครั้งแรกที่เปิด `app.db`) — `project_config` ยัง fallback เป็น `base` เมื่อว่าง (เผื่อ backfill ล้ม) และค่าใน `app.db` ชนะเสมอ (AC-W12 ไม่ต้องแก้โค้ด)
- `project_event` ใหม่: action `"window"`, editor `"system"`, detail `"<start> .. <end> (migrated)"` เฉพาะโปรเจกต์ที่ถูก backfill
- `Config` / `load_config` ไม่เปลี่ยน (AC-W13)

## แนวทาง test (qa-tester)
- ไฟล์ใหม่ `tests/test_date_window.py`; ข้อมูลสมมติ (`App-A`, `Tester One`, `pmo@example.com`, `<Company>`, `Contoso`); `tmp_path` ทุกอย่าง
- "วันนี้": `monkeypatch.setattr("uat_tracker.services.projects.now_iso", lambda: "2026-12-09T10:00:00+07:00")` (วันที่สร้าง / นำเข้ามาจาก ts นี้)
- workbook ของ AC-W3 / W4 / W5 / W7: `conftest.build_workbook(path, uat=[...], tp=[...], defects=[...])` ใส่วันที่ใน `uat_row(..., start=..., finish=...)` และ TP / Defect (นับจำนวนวันที่ให้ตรงตามที่ AC กำหนด รวมทุกชีต) ห้ามใช้ `UAT_ROWS` / `TP_ROWS` / `DEF_ROWS` default (มีวันที่ปน)
- AC-W6: fake `SyncedLibrary` / monkeypatch `sharepoint_link.synced_libraries` แบบ `tests/test_excel_link.py`
- AC-W8: ต่อยอด test migrate ใน `tests/test_projects.py:~303` (ข้อมูล single-file ใน `tmp_path`, `base` ที่ window `2026-08-01..2027-12-31`)
- AC-W9..W11: `AppDb(path)` ใส่แถวด้วย `insert_project` (ไม่มี window) + 1 แถวที่ตั้งแล้ว + 1 แถว archived แล้วเรียก `projects.open_app_db(base)` สองครั้ง; AC-W10 ด้วย `load_config` ของไฟล์ toml ที่มี `[rules]`
- AC-W14 / W15: `edit_item`, `add_task` / `add_application` / `add_defect`, `resolve_review` (review `out_of_window` จาก import ของ cfg fixture) -> `pytest.raises(EditError)` / `ResolveError`, `isinstance(exc, OutsideWindow)`, ตรวจ `exc.field/value/start/end`, `"Settings" in str(exc)`, `"config.toml" not in str(exc)` และค่าใน DB ไม่เปลี่ยน
- AC-W16 / W17: `set_lang("th")` / `("en")` + `error_text(exc)` (หรือ `t("proj.window_out", ...)`) ตรวจ `01-Aug-2026`, `31-Mar-2027`, `Settings > Project` (EN); วน key 3 ตัว ตรวจไม่ว่าง + `string.Formatter().parse` placeholder เท่ากัน
- AC-W18 / W19 service: import ด้วย window เดิม -> `projects.set_window` -> `cfg = apply_overrides(project_config(...), repo)` -> `reread_after_window(cfg, repo, "PMO <pmo@example.com>")` ไม่แก้ไฟล์ (ตรวจ sha ไฟล์เท่าเดิม) -> ค่า field + `repo.open_reviews()`; UI: Settings `_save` ด้วย fake app (`restart_sync` spy) + `wait_for_workers()` แบบ test UI เดิม
- AC-W20: spy `projects.reread_after_window` / `run_import` / `SyncService.pull` และ `restart_sync` -> ไม่ถูกเรียกเมื่อ window เท่าเดิม
- AC-W23: อ่านทุกไฟล์ `src/uat_tracker/services/*.py` ไม่มี `change the window in config.toml`

## ความเสี่ยงและผลกระทบ
1. **(ต้องอนุมัติก่อน T67) test เดิมที่จะ fail เพราะ AC-W21:** `tests/test_short_config.py::test_old_long_embedded_matches_full_reference` เทียบ `OLD_LONG` (string ฝังใน test, บรรทัด 51 คือคอมเมนต์ `[rules]` เดิม) กับ `config.full.example.toml` ตั้งแต่บรรทัด 3 ทุกตัวอักษร — แก้คอมเมนต์ตาม W-7 แล้ว test นี้ fail แน่นอน **ข้อเสนอ:** qa-tester แก้เฉพาะบรรทัดคอมเมนต์ `[rules]` ใน `OLD_LONG` ให้ตรงไฟล์ใหม่ (test ยังคุมว่าส่วนอื่นเท่าเดิม และ `test_ac_k6_full_reference_equals_defaults` ยังผ่านเพราะค่า active ไม่เปลี่ยน) — AC-W24 บอกให้รายงานก่อนแก้ test เดิม
2. **test เดิมที่สร้าง / นำเข้าโปรเจกต์ผ่าน service จะได้ window ใหม่** (เดิม `NULL` -> ใช้ `WINDOW` ของ conftest): create = อิงวันที่จริงของเครื่อง (วันนี้ -> 2026-06-01..2028-06-30) ทำให้วันที่ใน fixture เช่น `29/09/2027` อยู่ "ใน" window ของโปรเจกต์ที่ create; import = คำนวณจากวันที่ใน fixture (`UAT_ROWS` ฯลฯ ส่วนใหญ่ Sep-Nov 2026 -> ประมาณ 2026-06..2027-02) — test เดิมใน `test_projects.py`, `test_excel_link.py`, `test_ui_relink_link.py`, `test_status_dropdown.py`, `test_t15_template_docs.py`, `test_link_other_org.py` ที่ตรวจจำนวน review / ค่าวันที่หลัง create / import อาจเปลี่ยน grep เบื้องต้นไม่พบ test ที่ตรวจ `out_of_window` ในเส้นทางโปรเจกต์ (`out_of_window` มีเฉพาะ `test_import.py` / `test_sync.py` ที่ใช้ `cfg` fixture ตรง ๆ ไม่ผ่าน `project_config`) แต่ต้องรันจริงใน T68 ถ้า fail ให้รายงานหัวหน้าก่อนแก้
3. **B2 (AC-8..AC-12) ของ section "Sync bug fixes"** ไม่พบ test ชื่อ / คำอธิบาย B2 / `set_window` ใน `tests/` และโค้ดปัจจุบัน SyncThread ถือ cfg ตอนเปิดโปรเจกต์ (window ไม่อัปเดตหลังเปลี่ยนใน Settings) — งานนี้แก้เฉพาะเส้นทาง Settings (restart sync เมื่อ window เปลี่ยน) หัวหน้าควรยืนยันว่า test AC-8..AC-12 ที่ AC-W24 อ้างถึงมีอยู่จริงหรือไม่ (ถ้าไม่มี AC-W24 ส่วนนั้นตรวจได้แค่ "test ที่มีอยู่ผ่าน")
4. **SyncBusy ระหว่างอ่านใหม่** (sync กำลังเขียน Excel / ซ่อม dropdown ถือ lock) -> window บันทึกแล้วแต่ยังไม่อ่านใหม่ แสดง `sync.busy_retry` เดิม; ผู้ใช้กด "Import from Excel" (UAT Plan) ได้ หรือรอไฟล์เปลี่ยน — ไม่ retry อัตโนมัติ (นอก spec)
5. **โปรเจกต์ที่ paused (Clear project data) / ไฟล์หาย / ยังไม่มีไฟล์** -> ไม่อ่านใหม่ (`reread_after_window` คืน `None`) window ใหม่มีผลตอน Import from Excel / Relink ครั้งถัดไป
6. **audit ของค่าที่กลับมา** เป็น channel `import`, reason "Excel import", editor = ผู้บันทึก Settings (ไม่ใช่ "Edited in Excel") — ตั้งใจ (ดูเหตุผลด้านบน); sync log ไม่มีบรรทัด `pull` สำหรับการอ่านนี้ (เหมือนปุ่ม Import from Excel ใน banner)
7. **backfill ทุกครั้งที่เปิด `app.db`** ปกติเป็น SELECT อย่างเดียว เขียนเฉพาะเมื่อมีแถวว่าง; `BEGIN IMMEDIATE` รอ lock ได้ถึง busy timeout — ล้มเหลว -> log warning และทำงานต่อด้วย fallback เดิม (พฤติกรรมเท่าเดิม) แล้วลองใหม่รอบถัดไป; หลายเครื่อง (app.db แยกกัน) backfill แยกด้วย config ของเครื่องนั้น (ตาม spec)
8. **Import อ่านไฟล์เพิ่มอีกรอบ** (copy + `read_sheets` + normalizer) ไฟล์ใหญ่ / OneDrive ช้าจะใช้เวลาเพิ่มในขั้น import โปรเจกต์ (UI รันใน worker อยู่แล้ว) อ่านล้ม -> ใช้สูตร Create + warning ใน log (ไม่ขวาง import); ไม่แตะไฟล์จริง
9. **นับทั้งค่าปัจจุบันและประวัติ** (เช่น `10/10/2026 => 15/10/2026`) ตาม W-2 "token ที่ได้ค่าวันที่ชัดเจน" — ไฟล์ที่เลื่อนวันหลายรอบจะมีน้ำหนักของประวัติด้วย (P5 / P95 กันค่าโดดอยู่แล้ว)
10. **แถวที่ window ว่างแค่คอลัมน์เดียว** (แก้ DB ด้วยมือเท่านั้น) backfill เติมเฉพาะคอลัมน์ที่ว่างด้วยค่า `base` = ค่าที่ใช้อยู่จริง ถ้าผลได้ start > end จะคงไว้ตามจริง (เหมือนพฤติกรรมเดิม) — ไม่ใส่ logic แก้เพิ่ม
11. **`proj.window_note` ยาวขึ้น** ต้องเปิด `wrap_text` ใน Settings ไม่เปลี่ยนหน้าตาอื่น

---

# 2026-12-09 — Database Connector จากหน้า Test Progress (design draft)

อ้างอิง: `docs/spec.md` section Discovery / clarification 2026-12-09, โดยเฉพาะ AC-I13..I25 และ draft workflow ล่าสุด

> **ถูกแทน (superseded) 2026-12-09:** section นี้และ Addendum T71 ด้านล่างคงไว้เป็นประวัติ การออกแบบที่ใช้จริงอยู่ใน section "2026-12-09 — Round 22: handoff จาก Test Progress ไป Database Connector ผ่าน named pipe" ท้ายไฟล์ ส่วน import ผล export / preview / confirm, audit และ "ไม่สร้าง config key" ด้านล่าง **ไม่ใช้แล้ว**

> **สถานะ: ร่างเพื่อออกแบบเท่านั้น** ผู้ใช้อนุมัติแนวทาง draft เพื่อให้ทำ design ต่อ ไม่ใช่อนุมัติ implementation. รุ่น/executable, interface, mapping, export format และ security ยังไม่ยืนยัน; ห้ามเริ่ม implementation จน T71 ปิด capability gate และมีการอนุมัติ implementation แยก

## ภาพรวมแนวทาง
1. จุดเริ่มที่ออกแบบคือหน้า `Test Progress`: เลือก application row หนึ่งรายการ แล้วกด toolbar action เพื่อเปิด Database Connector. ใช้ selection model เดิม (`SelectRows`, `SingleSelection`, app ID ใน `Qt.UserRole`) และปิด action เมื่อไม่มีแถวที่เลือก. การส่ง selected app context ไป Connector จะทำได้เฉพาะเมื่อ T71 พิสูจน์ช่องทางที่รองรับ; ห้ามอ้างว่ารองรับจากตัว UI ฝั่ง Planning Progress.
2. เป้าหมาย UX คือ preselect `SQL Script Group` และ Script ที่เจ้าของระบบยืนยัน โดยผู้ใช้ตรวจรายละเอียดและกด Run เองใน Connector ทุกครั้ง. `SQL Script` เป็น placeholder เท่านั้น ไม่ใช่ชื่อจริง. Planning Progress ไม่รัน SQL, ไม่กด Run แทนผู้ใช้ และไม่ใช้ brittle UI automation.
3. Connector เป็นผู้รัน SQL และเป็นผู้สร้าง/ส่งออกผล. ข้อเสนอผลกลับยังเป็น draft: ผู้ใช้เลือกไฟล์ที่ export จาก Connector, Planning Progress ตรวจรูปแบบ/เนื้อหาและแสดง preview, แล้วรอผู้ใช้ยืนยันก่อนเปลี่ยนข้อมูล. Format, fields, mapping, export location และหลักฐานสำเร็จต้องยืนยันก่อนออกแบบ importer จริง.
4. การเปลี่ยนข้อมูลหลังยืนยันต้องผ่าน business/service layer ที่มี validation, role checks, audit และ write-back queue (เช่นประเมินการใช้ `services.edits.edit_item` หลังทราบ mapping); ห้ามเขียน `tracker.db` โดยตรงจาก Connector หรือ importer. ห้ามเก็บ DB credentials ใน Planning Progress.
5. ไม่สร้าง schema, config key, connector API, CLI arguments, deep link หรือ protocol ในร่างนี้. จะเลือกที่อยู่ config/mapping และวิธี launch หลังตรวจของจริงและ security policy เท่านั้น.

## Discovery gate และ fallback
T71 เป็นงานแรกและเป็น gate บังคับ: ขอ executable/version และเอกสารจากเจ้าของ Connector/IT; ตรวจ launch, การเปิด Group/Script แบบ preselected, การคงให้ผู้ใช้กด Run เอง, selected-app context (ถ้าจำเป็น) และ export/output ด้วย proof ที่ทำซ้ำได้และไม่ใช้ production data/credential จริงในเอกสาร. บันทึกหลักฐาน, ผู้ยืนยัน, เงื่อนไขและผลของการทดสอบ.

- ถ้า preselection ใช้ไม่ได้ แต่การเปิด Connector แบบปกติและ export รองรับด้วยวิธีที่เจ้าของระบบยืนยัน: เสนอ fallback ให้เปิด Connector ปกติ แล้วผู้ใช้เลือก Group/Script และกด Run เอง; ขอ decision ใหม่ก่อนย้ายจาก preference B ไป fallback A.
- ถ้าไม่มี supported launch หรือ output/export ที่ปลอดภัยและตรวจสอบได้: หยุดงาน implementation และกลับไปขอ decision ใหม่. ห้ามชดเชยด้วยการจำลองคลิก/พิมพ์, อ่านหน้าจอ, หรือ protocol ที่ไม่ได้รับรอง.
- ต่อให้ T71 ผ่าน ก็ยังต้องได้รับอนุมัติ scope/architecture และ security design ก่อน implementation; capability proof ไม่เท่ากับอนุมัติพัฒนา.

## ไฟล์/module ที่คาดว่าจะเกี่ยวข้อง (มีเงื่อนไข)

| พื้นที่ | หน้าที่เมื่อผ่าน gate |
|---|---|
| `src/uat_tracker/ui/screens/test_progress.py` | toolbar action, enabled state ตาม selected application, ส่ง context ที่ยืนยันแล้ว และเปิด flow ตาม supported launcher |
| module/service สำหรับ connector และ mapping (ตำแหน่งยังไม่กำหนด) | ห่อเฉพาะ invocation/output contract ที่พิสูจน์แล้ว; configuration เก็บเฉพาะ mapping ที่เจ้าของยืนยัน ไม่เก็บ credential |
| import service ใหม่หรือ service เดิมที่เหมาะสม (ยังไม่เลือก) | รับ export ที่ตรวจรูปแบบแล้ว, สร้าง preview/validation result, และส่งค่าที่ผู้ใช้ยืนยันผ่าน business service; ไม่ถือ schema หรือ field mapping ล่วงหน้า |
| `src/uat_tracker/ui/i18n.py` และ UI dialog/screen ที่เกี่ยวข้อง | ข้อความ action, preview, confirm, cancel และ error ตาม UX ที่ตกลง |
| `tests/` | unit tests ของ mapping/validation/launch boundary และ Qt interaction ด้วย fake launcher/export; ไม่ต่อ DB จริงของ Connector |
| `README.md` และ `packaging/` (เมื่อจำเป็น) | วิธีตั้งค่าที่อนุมัติ และรวม executable/config resource เฉพาะเมื่อ deployment model ที่เจ้าของระบบยืนยันต้องใช้ |

## Interface / data contract
- **ยังไม่กำหนด interface ของ Connector** จน T71 ระบุ executable/version และช่องทางที่ผู้ผลิต/เจ้าของระบบรองรับ. ห้าม developer สร้าง flags, URL, protocol, import format หรือ output schema เอง.
- UI contract ที่ยืนยันใน draft: action ทำงานกับ selected application เดียว, disabled เมื่อไม่มี selection; การกด action เปิด Connector/flow เท่านั้น ไม่เริ่ม Run.
- ผลลัพธ์ contract: ยังไม่ทราบ. เมื่อได้ตัวอย่าง export ที่อนุมัติแล้วจึงกำหนด parser, required fields, identity key, duplicate/conflict rules, validation errors และ mapping; preview ต้องระบุสิ่งที่จะเปลี่ยน และ cancel/ปิด preview ต้องไม่เปลี่ยนข้อมูล.
- การยืนยัน import ต้องเรียก service ที่ตรวจสิทธิ์และกฎข้อมูล พร้อม audit และ pending write-back ตาม domain. หาก `edit_item` ไม่รองรับ semantics แบบ batch/mapping ที่อนุมัติ ให้เสนอ service layer ใหม่และทดสอบก่อนใช้; ห้ามข้าม domain ไปเรียก repository เพื่อแก้ tracker rows.

## Data model / schema
ไม่อนุมัติการเปลี่ยน schema ใน design นี้. ยังไม่มี mapping หรือ output schema ที่ยืนยัน. จะไม่เพิ่มตาราง/field จนเจ้าของข้อมูลและผู้ใช้ยืนยันข้อมูลเข้า/ออก, source-of-truth, key, duplicates/conflicts และ retention. DB credentials ไม่เป็นส่วนหนึ่งของ config หรือ storage ใน Planning Progress.

## ความเสี่ยงและผลกระทบ
- **Capability เป็น blocker จริง:** การมี Connector ติดตั้งไม่ได้พิสูจน์ว่าเปิดจากภายนอก, preselect Group/Script หรือ export ได้; proof ต้องระบุรุ่นและวิธีที่ทดสอบ.
- **Context/selection mismatch:** ยังไม่รู้ว่า Script ต้องรับ application identity หรือ query scope อย่างไร. ห้ามเปิด Connector สำหรับแถวที่ไม่ตรงกับ selection หรือแสดงผลสำเร็จโดยอนุมานจาก process launch.
- **ข้อมูลผิด/ซ้ำ/อ่อนไหว:** ยังไม่มี output fields, matching key, source-of-truth หรือ access policy. จึงยังทำ mapping/import จริงไม่ได้.
- **ผลลัพธ์ไม่เท่ากับ run status:** ถ้า Connector ไม่มี callback/receipt ที่รองรับ Planning Progress จะยืนยันได้เพียงว่าผู้ใช้เลือกไฟล์ export ไม่ใช่ว่า query สำเร็จ; UI/wording ต้องไม่อ้าง success เกินหลักฐาน.
- **Fallback เปลี่ยน UX:** เปิด Connector ปกติให้ผู้ใช้เลือกเองยังต้องได้ decision ใหม่ และต้องคง manual Run; หากไม่มี supported launch/export ให้หยุดและขอคำตัดสิน.
- **ขอบเขตความปลอดภัย:** ห้าม direct-write `tracker.db`, ห้ามเก็บ DB credential ใน Planning Progress และห้าม UI automation; ใช้ Connector identity/credential ตาม policy ที่เจ้าของระบบ/IT อนุมัติเท่านั้น.
- **Build/deployment:** ยังไม่ทราบว่า executable เป็น dependency ที่ติดตั้งแยกหรือ package ร่วม จึงยังระบุการ bundle, path หรือ installer behavior ไม่ได้.

## Addendum — 2026-12-09 — ผล Discovery T71

การตรวจ README ของ Database Connector พบ workflow เปิดด้วย `python database_connect_gui.py`; การใช้ `Run Group` และ export Excel/CSV เป็น GUI actions; README ระบุว่ามีหน้าต่างเดียวและการเปิดซ้ำยกหน้าต่างเดิม. Targeted source search ไม่พบ `sys.argv`, `argparse`, command dispatcher ใต้ `__main__` หรือ supported external preselection API. ยังไม่พบ automated result contract แม้ GUI export จะมีอยู่. ไม่ได้ตรวจหรือพิมพ์ runtime SQL/profile secrets.

ข้อสรุปจำกัดเฉพาะ README และ source/repository version ที่ตรวจ: ยังไม่พบ supported preselection/launch contract; ไม่ใช่หลักฐานว่าวิธีภายนอกอื่นเป็นไปไม่ได้ในทุกเวอร์ชัน. ยังไม่มีผล output format, target data/field mapping หรือ return behavior ที่ตกลงกัน จึงยังออกแบบ interface/import contract ไม่ได้.

- **ทางเลือก B:** ขอ user decision และ owner approval สำหรับ scope/design แยกใน Database Connector repo เพื่อเพิ่ม official inter-process launch contract ที่ยกหน้าต่างเดิมขึ้นและเลือก Group/Script ที่ map แล้วให้ผู้ใช้ตรวจและกด Run เอง.
- **Manual fallback:** เปิด Connector ตามปกติ; ผู้ใช้เลือก Group/Script, กด Run และ export CSV/XLSX ผ่าน GUI; Planning Progress นำไฟล์เข้าเพื่อ validate/preview ก่อนผู้ใช้ยืนยัน import. ทางนี้ยังต้องกำหนดรูปแบบไฟล์, fields/mapping, ที่อยู่ไฟล์ และพฤติกรรมส่งผลกลับ.

T71 จึงเป็น `[!]` blocked pending user decision และ owner approval; T72-T77 ยังคง blocked. ยังไม่มี implementation approval. ห้ามใช้ UI automation, เขียน `tracker.db` โดยตรง หรือเก็บ credentials ใน Planning Progress.

---

# 2026-12-09 — Round 22: handoff จาก Test Progress ไป Database Connector ผ่าน named pipe

อ้างอิง: `docs/spec.md` section "Round 22" (AC-H1..AC-H29), contract ฝั่ง Connector = `database_connect_gui/docs/design.md` decisions D1–D8 + `handoff_protocol.py` (T2 ของ Connector: `PROTOCOL_VERSION = 1`, field `version`, `request_id` ตาม `[A-Za-z0-9_-]{1,64}`, ACK = `{"request_id": <id|null>, "status": <code>}`) และสรุป contract ท้าย `docs/tasks.md` ของ Connector

> แทน section "Database Connector จากหน้า Test Progress (design draft)" ด้านบน งาน import ผล export, preview/confirm, audit ของ draft เดิม **ไม่ทำ** (นอกขอบเขต Round 22)
> **Dependency:** Connector T1 (Windows named-pipe security spike) กำลังทำ — ชื่อ pipe, flags, framing (message/byte mode) และ timeout อาจเปลี่ยน design นี้จึงแยกส่วนนั้นไว้ในจุดเดียวที่ inject ได้ (ดู "ส่วนที่ขึ้นกับ Connector T1")

## คำตอบผู้ใช้ (2026-12-09) สำหรับคำถาม Q-H1..Q-H7
| ข้อ | คำตอบ / การตัดสิน |
|---|---|
| Q-H1 mapping | เก็บใน `config.toml` (untracked) section `[connector]`: `connector_path` + ตาราง `[[connector.mapping]]` แก้ด้วยมือ ไม่มีหน้าจอแก้ mapping. **key ที่ architect เสนอ = ชื่อ Application** (คอลัมน์ Application ของชีต Test Progress) เทียบด้วย `collapse()` (ช่องว่างหลายตัว = ตัวเดียว, ไม่สนตัวพิมพ์) — กติกาเดียวกับที่ importer ใช้ผูกแถว Excel กับ DB (`normalize_test_progress`: `key=(collapse(app),)`) ไม่ใช้ item ID `TP-<No.>` เพราะเปลี่ยนตามเลข No. ในไฟล์. ค่า = `profile_name`, `group_name`, `script_name` (ส่งแบบ exact ไม่ trim) |
| Q-H2 สิทธิ์ | ทุก role ใช้ปุ่มได้ (ไม่มี `ctx.can`) — ปุ่มไม่เปลี่ยนข้อมูล |
| Q-H3 launcher | `connector_path` ชี้ไฟล์ `.exe` ของ Connector; launch ตรง ๆ (`shell=False`) ไม่มี argument / payload ใน command line. design บังคับนามสกุล `.exe` (ไฟล์อื่น = ถือว่า path ใช้ไม่ได้ แบบ AC-H13) |
| Q-H4 audit | ไม่มี audit log ของ handoff (default) — มีแค่ app log บรรทัดเดียวต่อครั้ง (request_id + status) |
| Q-H5 ไม่มี mapping | ปุ่ม disabled + tooltip (default) |
| Q-H6 ปุ่ม | EN `Open in Database Connector` / TH `เปิดใน Database Connector`; อยู่บน toolbar บนสุดของหน้า Test Progress **หลัง** `ดาวน์โหลดฟอร์มเปล่า` และ **ก่อน** `อัปโหลดไฟล์ผลทดสอบ` (กลุ่มปุ่มที่ทำกับแถวที่เลือก; `อัปเดตผล` ที่เป็นปุ่มหลักยังอยู่ขวาสุด) |
| Q-H7 ระดับ mapping | **mapping เดียวใช้ร่วมทุกโปรเจกต์** (ตามชื่อ Application) — ง่ายที่สุด: `config.toml` เป็นไฟล์ต่อเครื่องอยู่แล้ว (เหมือน `connector_path`) และ `project_config()` ใช้ `dataclasses.replace(base, ...)` จึงส่งต่อ `cfg.connector` ไปทุกโปรเจกต์โดยไม่ต้องแก้ ข้อจำกัด: ชื่อ Application เดียวกันในสองโปรเจกต์ได้ Script เดียวกัน (ถ้าต้องแยกในอนาคต ต้องเป็น requirement ใหม่) |

## ภาพรวมแนวทาง
1. **Config** — เพิ่ม `ConnectorConfig` ใน `config.py` อ่าน `[connector]` (ไม่บังคับ). ไม่มี section = `connector_path=None`, ไม่มี mapping, แอปส่วนอื่นเหมือนเดิม (AC-H28). อ่านเฉพาะ 4 key ของ mapping (`application`, `profile_name`, `group_name`, `script_name`) + `connector_path`; key อื่น (เช่น `password`) **เพิกเฉย** ไม่ถูกเก็บใน dataclass จึงหลุดเข้า request ไม่ได้ (AC-H9 — เลือก "เพิกเฉย" ให้เหมือนตัวอ่าน config เดิมที่ไม่สน key ที่ไม่รู้จัก)
2. **Service แบบ pure** `services/connector_handoff.py` — หา mapping, สร้าง request (allowlist 5 field), ตรวจ ACK, ตรวจ path, และ `hand_off()` ที่ทำ flow ทั้งหมดโดยรับ transport / launcher / clock / sleep / request_id เป็น parameter → test ด้วย fake ทั้งหมด (AC-H29). ไม่รับ `repo` / `cfg` ทั้งก้อน จึงแตะ `tracker.db` / Excel ไม่ได้โดยโครงสร้าง (AC-H10, AC-H25)
3. **Transport Windows** `services/connector_pipe_win.py` — ctypes ล้วน (standard library, ไม่เพิ่ม dependency): ต่อ pipe, ตรวจ owner SID ของ server, เขียน/อ่านแบบมี timeout. ทุกค่าที่ขึ้นกับ Connector T1 (ชื่อ pipe, read mode, ขนาด) อยู่ในไฟล์นี้ไฟล์เดียวและ inject ได้
4. **UI** `ui/screens/test_progress.py` — ปุ่มใหม่ enable ตาม selection จริงของตาราง + mapping; กดแล้วรัน `hand_off()` ใน `run_in_worker` เดิม (QThread + modal progress = UI ไม่ค้างและกดซ้ำไม่ได้) แล้วแสดงข้อความตามผลบน UI thread
5. **i18n** — key ใหม่ `tp.connector*` และ `conn.*` (EN/TH) ข้อความแยกตามผลทุกกรณี

## ไฟล์ที่สร้าง / แก้
| ไฟล์ | หน้าที่ |
|---|---|
| `src/uat_tracker/config.py` (แก้) | `ConnectorMapping`, `ConnectorConfig`, `Config.connector`, `_load_connector()` เรียกใน `load_config` |
| `src/uat_tracker/services/connector_handoff.py` (ใหม่) | `Outcome`, `HandoffTarget`, `HandoffTimeouts`, `HandoffResult`, `lookup_key`, `find_mapping`, `target_for`, `encode_request`, `decode_ack`, `launcher_problem`, `launch_connector`, `PipeTransport`/`PipeConnection` (Protocol), `PipeNotFound`/`PipeConnectError`, `default_transport`, `hand_off`, `message_key` |
| `src/uat_tracker/services/connector_pipe_win.py` (ใหม่) | `WindowsPipeTransport`, `WindowsPipeConnection`, `default_pipe_name()`, `server_is_current_user()` (ctypes; import `ctypes.windll` แบบ lazy ในฟังก์ชัน — import module บนเครื่องที่ไม่ใช่ Windows ได้) |
| `src/uat_tracker/ui/screens/test_progress.py` (แก้) | ปุ่ม `conn_btn`, `_selected_row_id`, `_connector_target`, `_update_conn_btn`, `_open_connector`, `_connector_done`, `_connector_failed` |
| `src/uat_tracker/ui/i18n.py` (แก้) | key ตามตาราง i18n ด้านล่าง |
| `README.md` (แก้) | หัวข้อสั้น ๆ วิธีตั้ง `[connector]` ใน `config.toml` (ค่าสมมติ) |
| `tests/test_connector_config.py`, `tests/test_connector_handoff.py`, `tests/test_connector_pipe_win.py`, `tests/test_ui_connector.py` (ใหม่) | test ด้วย fakes ทั้งหมด |

**ไม่แก้** `config.example.toml` / `config.full.example.toml`: `tests/test_short_config.py::test_old_long_embedded_matches_full_reference` เทียบ `OLD_LONG` กับ `config.full.example.toml` ทุกตัวอักษร — เพิ่มแม้แต่ comment จะทำ test เดิม fail (ต้องขออนุมัติแก้ test เดิม). spec ให้ "อาจ" เพิ่ม comment จึงเลือกเขียนใน README แทน

## Config schema (`config.toml` — ค่าสมมติ)
```toml
[connector]
# Path of the Database Connector .exe on this PC (optional). Not set or not found:
# open Database Connector yourself, then press the button again.
connector_path = "%LOCALAPPDATA%/Programs/DatabaseConnector/DatabaseConnector.exe"

# One block per application (name as in the Test Progress sheet; spaces/case do not matter).
# profile_name / group_name / script_name must match Database Connector exactly.
[[connector.mapping]]
application  = "App-A"
profile_name = "UAT-Profile"
group_name   = "UAT Checks"
script_name  = "Check App-A"

[[connector.mapping]]
application  = "App-B"
profile_name = "UAT-Profile"
group_name   = "UAT Checks"
script_name  = "Check App-B"
```
- ใช้ array of tables (`[[connector.mapping]]`) เพราะชื่อ Application มีช่องว่าง / ภาษาไทยได้ ไม่ต้อง quote เป็น TOML key
- `connector_path`: string, ขยาย `%VAR%` / `~` ด้วย `_expand()` เดิม; ว่าง / ไม่มี = `None`. **ไม่ตรวจว่าไฟล์มีอยู่ตอนโหลด** (ตรวจตอนกดปุ่ม — AC-H13 และไฟล์อาจถูกติดตั้งทีหลัง)
- กฎตอนโหลด (error = `ValueError` ข้อความชัดเจนแบบ section อื่นใน `load_config`):
  - `[connector]` ไม่ใช่ table, `connector_path` ไม่ใช่ string, `mapping` ไม่ใช่ array of tables, entry ไม่มี `application` หรือว่าง → `ValueError`
  - `application` ซ้ำ (หลัง `lookup_key`) → `ValueError` `[connector] application "<name>" is listed twice` (ไม่เดาว่าอันไหนถูก — แนวเดียวกับ D4)
  - `profile_name` / `group_name` / `script_name` ไม่มี, ไม่ใช่ string หรือมีแต่ช่องว่าง → เก็บเป็น entry ที่ **ไม่ครบ** (ไม่ error) → ปุ่ม disabled + tooltip (AC-H2)
  - ค่าที่เป็น string เก็บ **ตามที่เขียนทุกตัวอักษร** (ไม่ strip ไม่เปลี่ยนตัวพิมพ์ — AC-H3); การตรวจ "ว่าง" ใช้ `value.strip() == ""` แต่ค่าที่ส่งยังเป็นค่าเดิม

## Interface สำคัญ

### `config.py`
```python
@dataclass(frozen=True)
class ConnectorMapping:
    application: str          # as written in config.toml (match key = lookup_key(application))
    profile_name: str         # exact, "" = not set
    group_name: str
    script_name: str

    @property
    def complete(self) -> bool: ...   # all three non-blank (strip() only for this check)

@dataclass(frozen=True)
class ConnectorConfig:
    connector_path: Path | None = None
    mappings: tuple[ConnectorMapping, ...] = ()

# Config: new field (default keeps every existing Config equality test green)
connector: ConnectorConfig = field(default_factory=ConnectorConfig)

def _load_connector(raw: dict, path: Path) -> ConnectorConfig: ...
```
`apply_overrides` / `project_config` ไม่ต้องแก้ (`dataclasses.replace` คงค่า `connector`)

### `services/connector_handoff.py`
```python
PROTOCOL_VERSION: int = 1                 # Connector handoff_protocol.PROTOCOL_VERSION
VERSION_FIELD = "version"
ACK_STATUSES = ("ok", "not_found", "ambiguous", "profile_mismatch", "invalid", "busy")
MAX_ACK_BYTES = 4096

class Outcome(str, Enum):
    OK = "ok"; NOT_FOUND = "not_found"; AMBIGUOUS = "ambiguous"
    PROFILE_MISMATCH = "profile_mismatch"; INVALID = "invalid"; BUSY = "busy"   # the 6 ACK statuses (D7)
    NO_PATH = "no_path"                   # not running + connector_path not set (AC-H12)
    PATH_NOT_FOUND = "path_not_found"     # not running + path missing / not a file / not .exe (AC-H13)
    LAUNCH_FAILED = "launch_failed"       # OSError etc. from the launcher (AC-H16)
    START_TIMEOUT = "start_timeout"       # launched, pipe not ready before the deadline (AC-H15)
    CONNECT_FAILED = "connect_failed"     # pipe exists but cannot be used (busy instances / access / write error)
    UNTRUSTED = "untrusted"               # pipe server is not the current Windows user (AC-H8)
    ACK_TIMEOUT = "ack_timeout"           # no ACK in time (AC-H18)
    BAD_REPLY = "bad_reply"               # unreadable / wrong ACK (AC-H17)
    ERROR = "error"                       # anything unexpected (logged by type name only)

@dataclass(frozen=True)
class HandoffTarget:
    profile_name: str; group_name: str; script_name: str

@dataclass(frozen=True)
class HandoffTimeouts:                    # Connector proposal; change after Connector T1
    connect_s: float = 2.0                # one connect attempt (WaitNamedPipe)
    startup_deadline_s: float = 10.0      # after launch, keep retrying until this
    retry_interval_s: float = 0.5         # sleep between attempts while starting
    ack_s: float = 5.0                    # > Connector's 2 s main-thread wait, so we get its 'busy'

@dataclass(frozen=True)
class HandoffResult:
    outcome: Outcome
    request_id: str | None
    launched: bool

class PipeNotFound(Exception): ...        # no listener (ERROR_FILE_NOT_FOUND) -> may launch
class PipeConnectError(Exception): ...    # listener exists but connect failed -> never launch

class PipeConnection(Protocol):
    def server_is_current_user(self) -> bool: ...   # owner SID check (D5); fail closed
    def allow_foreground(self) -> None: ...          # best effort, never raises
    def write(self, data: bytes) -> None: ...        # OSError on failure
    def read(self, max_bytes: int, timeout_s: float) -> bytes | None: ...   # None = timeout; OSError = broken
    def close(self) -> None: ...

class PipeTransport(Protocol):
    def connect(self, timeout_s: float) -> PipeConnection: ...   # PipeNotFound / PipeConnectError

def lookup_key(application: str | None) -> str: ...            # collapse(cell_text(application))
def find_mapping(conn: ConnectorConfig, application: str | None) -> ConnectorMapping | None: ...
def target_for(conn: ConnectorConfig, application: str | None) -> HandoffTarget | None: ...  # None = none / incomplete
def new_request_id() -> str: ...                               # uuid.uuid4().hex (32 chars, matches Connector pattern)
def encode_request(target: HandoffTarget, request_id: str) -> bytes: ...
def decode_ack(data: bytes | None, request_id: str) -> Outcome: ...
def launcher_problem(path: Path | None) -> Outcome | None: ... # NO_PATH / PATH_NOT_FOUND / None (usable)
def launch_connector(path: Path) -> None: ...
def default_transport() -> PipeTransport: ...                  # lazy import connector_pipe_win
def hand_off(target: HandoffTarget, connector_path: Path | None, *, transport: PipeTransport,
             launcher: Callable[[Path], None] = launch_connector,
             timeouts: HandoffTimeouts = HandoffTimeouts(),
             clock: Callable[[], float] = time.monotonic,
             sleep: Callable[[float], None] = time.sleep,
             request_id_fn: Callable[[], str] = new_request_id) -> HandoffResult: ...
def message_key(outcome: Outcome) -> str: ...                  # f"conn.{outcome.value}"
```
รายละเอียด:
- `encode_request` → `json.dumps({"version": 1, "request_id": id, "profile_name": ..., "group_name": ..., "script_name": ...}, ensure_ascii=True, separators=(",", ":")).encode("ascii")` — dict สร้างจาก 5 field นี้เท่านั้น (AC-H6). `ensure_ascii` ไม่เปลี่ยนค่าหลัง decode (exact)
- `decode_ack` → `BAD_REPLY` ถ้า: `None`/ว่าง, ยาวเกิน `MAX_ACK_BYTES`, decode UTF-8 / JSON ไม่ได้, ไม่ใช่ object, ไม่มี `status` หรือไม่ใช่ 1 ใน 6, `request_id` ไม่ตรง (AC-H7, AC-H17). **ข้อยกเว้นเดียว:** `{"request_id": null, "status": "invalid"}` → `INVALID` เพราะ `encode_ack` ของ Connector ส่ง `null` เมื่อ parse request ไม่ได้ — ผลยังไม่ใช่สำเร็จ (ดูความเสี่ยงข้อ 4). field อื่นใน ACK เพิกเฉย
- `launcher_problem`: `None` → `NO_PATH`; `not path.is_file()` หรือ `path.suffix.lower() != ".exe"` → `PATH_NOT_FOUND`; ไม่ค้นหา exe อื่นเอง (AC-H12/H13)
- `launch_connector`: `subprocess.Popen([str(path)], shell=False, cwd=str(path.parent), stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL, close_fds=True, creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)` (flags เฉพาะ Windows; อื่น = 0) ไม่รอ process; argv มีแค่ path (AC-H14)

### ลำดับใน `hand_off` (ส่ง request ได้สูงสุดครั้งเดียว, launch สูงสุดครั้งเดียว)
1. `rid = request_id_fn()`; `launched = False`
2. `conn = transport.connect(timeouts.connect_s)`
   - `PipeConnectError` → `CONNECT_FAILED` (ไม่ launch — มี Connector อยู่แต่ใช้ไม่ได้)
   - `PipeNotFound` → ข้อ 3
   - ต่อได้ → ข้อ 4 (**ไม่เรียก launcher แม้ตั้ง path** — AC-H11)
3. ไม่มี Connector: `p = launcher_problem(connector_path)` ถ้าไม่ `None` → คืน `p` (ไม่ launch, AC-H12/H13). `launcher(path)` raise (`OSError` หรืออื่น) → `LAUNCH_FAILED` (AC-H16). สำเร็จ → `launched = True`, `deadline = clock() + startup_deadline_s` แล้ววน: `remaining = deadline - clock()`; `<= 0` → `START_TIMEOUT` (AC-H15); `connect(min(connect_s, remaining))`; `PipeNotFound`/`PipeConnectError` → `sleep(min(retry_interval_s, remaining))` แล้ววนใหม่ (ไม่ launch ซ้ำ)
4. ได้ `conn` (ปิดใน `finally` เสมอ): `server_is_current_user()` เป็น `False` → `UNTRUSTED` ไม่เขียนอะไร (AC-H8). `allow_foreground()` (best effort — ให้ Connector ยกหน้าต่างขึ้นหน้าได้; Windows ห้าม process ที่ไม่ได้อยู่หน้า steal focus). `write(encode_request(target, rid))` `OSError` → `CONNECT_FAILED`. `read(MAX_ACK_BYTES, ack_s)`: `None` → `ACK_TIMEOUT` (AC-H18); `OSError` (pipe ปิดก่อนตอบ) → `BAD_REPLY`; อื่น → `decode_ack`
5. `except Exception` รอบทั้งหมด → `ERROR`; log `type(exc).__name__` เท่านั้น
6. log บรรทัดเดียว: `log.info("connector handoff %s: %s (launched=%s)", rid, outcome.value, launched)` — ไม่มี payload, ชื่อ, SQL, path (AC-H27). ไม่ retry อัตโนมัติไม่ว่า status ใด (AC-H22, AC-H24) ไม่รอผล execution (AC-H25)

### `services/connector_pipe_win.py` (ctypes, Windows)
```python
PIPE_PREFIX = r"\\.\pipe" + "\\"
def current_user_sid() -> str: ...          # OpenProcessToken + GetTokenInformation(TokenUser) + ConvertSidToStringSidW
def current_session_id() -> int: ...        # ProcessIdToSessionId(GetCurrentProcessId())
def default_pipe_name() -> str: ...         # PLACEHOLDER until Connector T1/T3 fixes the name (see risks 1)

class WindowsPipeTransport:                 # implements PipeTransport
    def __init__(self, name_fn: Callable[[], str] = default_pipe_name,
                 sid_check: Callable[[int], bool] | None = None,   # handle -> same user? (default: server_is_current_user)
                 api: object | None = None) -> None: ...          # api = kernel32/advapi32 wrapper; tests pass a fake
    def connect(self, timeout_s: float) -> "WindowsPipeConnection": ...

class WindowsPipeConnection:                # implements PipeConnection
    def server_is_current_user(self) -> bool: ...
    def allow_foreground(self) -> None: ...
    def write(self, data: bytes) -> None: ...
    def read(self, max_bytes: int, timeout_s: float) -> bytes | None: ...
    def close(self) -> None: ...

def server_is_current_user(handle: int, api: object | None = None) -> bool: ...
```
- `connect`: `CreateFileW(name, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION, None)` (SQOS: server ปลอมตัวเป็นผู้ใช้เราไม่ได้เกินระดับ identification). `ERROR_FILE_NOT_FOUND` → `PipeNotFound`; `ERROR_PIPE_BUSY` → `WaitNamedPipeW(name, ms ที่เหลือ)` แล้วลองใหม่ภายใน `timeout_s` → หมดเวลา `PipeConnectError`; error อื่น → `PipeConnectError`. read mode (`SetNamedPipeHandleState(PIPE_READMODE_MESSAGE)`) ใช้ตามผล Connector T1/T3 — constant `READ_MODE_MESSAGE: bool` ในไฟล์นี้
- `server_is_current_user`: `GetNamedPipeServerProcessId` → `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` → `OpenProcessToken(TOKEN_QUERY)` → `GetTokenInformation(TokenUser)` → `EqualSid` กับ SID ของ process เรา. ขั้นใดล้ม → `False` (fail closed). ปิด handle ทุกตัว
- `allow_foreground`: `AllowSetForegroundWindow(server_pid)` ผลล้มเหลวเพิกเฉย
- `read`: วน `PeekNamedPipe` ทุก 50 ms จนมีข้อมูลหรือครบ `timeout_s` (`None`) แล้ว `ReadFile` หนึ่งครั้ง (`ERROR_MORE_DATA` / เกิน `max_bytes` → คืน bytes ที่เกิน limit ให้ `decode_ack` ตัดเป็น `BAD_REPLY`); `ERROR_BROKEN_PIPE` → `OSError`. ไม่ใช้ overlapped I/O (ง่ายกว่า, timeout ชัด)
- ฟังก์ชันที่ไม่ใช่ Windows: `default_transport()` บนเครื่องอื่นคืน transport ที่ `connect` raise `PipeConnectError` (test ไม่เรียกของจริงอยู่แล้ว)

### ส่วนที่ขึ้นกับ Connector T1 (แก้ได้ในจุดเดียว)
| ค่า | อยู่ที่ | ค่าปัจจุบัน |
|---|---|---|
| ชื่อ pipe | `connector_pipe_win.default_pipe_name()` (inject `name_fn`) | placeholder `\\.\pipe\OFSAA_DatabaseConnector_Handoff_<user SID>_<session id>` — ต้องตรงกับ Connector T3 |
| owner SID check | `connector_pipe_win.server_is_current_user` (inject `sid_check`) | TokenUser ของ server process == ของเรา |
| read mode / framing | `connector_pipe_win.READ_MODE_MESSAGE`, `WindowsPipeConnection.read` | message mode, 1 request : 1 ACK |
| timeout | `connector_handoff.HandoffTimeouts` (inject `timeouts`) | 2 / 10 / 0.5 / 5 วินาที |
| version / field | `connector_handoff.PROTOCOL_VERSION`, `VERSION_FIELD` | `1`, `"version"` (ตาม `handoff_protocol.py` ของ Connector) |

### UI (`ui/screens/test_progress.py`)
```python
self.conn_btn = button("")                         # after form_btn, before up_btn; every role (Q-H2)
self.conn_btn.clicked.connect(self._open_connector)
self._conn_running = False

def _selected_row_id(self) -> str | None: ...       # from table.selectedItems() (NOT self.selected, which survives refresh)
def _connector_target(self) -> tuple[HandoffTarget | None, str]: ...   # (target, tooltip)
def _update_conn_btn(self) -> None: ...             # setEnabled(target is not None and not self._conn_running) + tooltip
def _open_connector(self) -> None: ...
def _connector_done(self, res: HandoffResult) -> None: ...
def _connector_failed(self, exc: BaseException) -> None: ...
```
- `refresh()` ตั้งข้อความปุ่ม `t("tp.connector")` และเรียก `_update_conn_btn()` ท้ายฟังก์ชัน (หลัง `selectRow`); `_select()` เรียก `_update_conn_btn()` ทุกครั้ง (AC-H4)
- `_connector_target`: ไม่มีแถวที่เลือก → `(None, t("tp.select"))` (AC-H1); มีแถว → `application = self._items.get(id, {}).get("application")` → `target_for(self.ctx.cfg.connector, application)`; `None` → `(None, t("tp.connector_no_map", app=<first_line ของชื่อ>))` (AC-H2); มี → `(target, t("tp.connector_tip", script=..., group=..., profile=...))`
- `_open_connector`: ถ้า `_conn_running` หรือ target `None` → return (กันกดซ้ำ — AC-H5; กัน signal ที่ค้าง); ตั้ง `_conn_running = True`, `_update_conn_btn()`; จับ `target` และ `path = self.ctx.cfg.connector.connector_path` ไว้ในตัวแปร (worker ไม่แตะ `ctx` / repo); `run_in_worker(self, t("conn.working"), lambda: hand_off(target, path, transport=default_transport()), self._connector_done, self._connector_failed, name="connector")` — modal progress ของ `run_in_worker` กันคลิกที่อื่นด้วย
- `_connector_done`: `_conn_running = False`, `_update_conn_btn()`; `OK` → `info(self, t("conn.ok", ...))`; อื่น ๆ → `error(self, t(message_key(res.outcome), ...))` (kwargs `profile/group/script` จาก target ที่ส่ง — ข้อความที่ไม่ใช้ placeholder ไม่เป็นไร). **ไม่เรียก** `ctx.refresh_all()` / repo ใด ๆ (AC-H10)
- `_connector_failed` (กันไว้ — `hand_off` ไม่ควร raise): `_conn_running = False`, `_update_conn_btn()`, `error(self, t("conn.error"))` ไม่แสดง `str(exc)` (AC-H27)
- test inject ได้ด้วย monkeypatch `test_progress.hand_off`, `test_progress.default_transport`, `test_progress.run_in_worker` (import ชื่อเข้า module)

### i18n (AC-H26) — key ใหม่ (EN, TH)
| key | EN | TH |
|---|---|---|
| `tp.connector` | Open in Database Connector | เปิดใน Database Connector |
| `tp.connector_tip` | Select script "{script}" (group "{group}", profile "{profile}") in Database Connector. It does not run anything. | เลือก Script "{script}" (Group "{group}", Profile "{profile}") ใน Database Connector — ไม่รันอะไร |
| `tp.connector_no_map` | No Database Connector script is set for "{app}". Add it under [connector] in config.toml. | "{app}" ยังไม่มี mapping ไป Script ของ Database Connector — เพิ่มได้ใน [connector] ของ config.toml |
| `conn.working` | Opening Database Connector... | กำลังเปิด Database Connector... |
| `conn.ok` | Database Connector has selected script "{script}" (group "{group}"). Check the SQL there and press ▶ Run Script yourself. Nothing has been run. | Database Connector เลือก Script "{script}" (Group "{group}") ไว้แล้ว ตรวจ SQL แล้วกด ▶ Run Script ใน Database Connector เอง — ยังไม่มีการรันใด ๆ |
| `conn.not_found` | Database Connector did not find group "{group}" / script "{script}" in its current profile. Check the names (renamed?) and fix the mapping in config.toml. | Database Connector ไม่พบ Group "{group}" / Script "{script}" ใน Profile ที่เปิดอยู่ ตรวจชื่อ (ถูก rename หรือไม่) แล้วแก้ mapping ใน config.toml |
| `conn.ambiguous` | Database Connector found more than one script named "{script}" in group "{group}", so it selected none. Give the script a unique name, then fix the mapping. | Database Connector พบ Script ชื่อ "{script}" ใน Group "{group}" มากกว่าหนึ่งรายการ จึงไม่เลือกให้ ตั้งชื่อ Script ไม่ให้ซ้ำแล้วแก้ mapping |
| `conn.profile_mismatch` | Database Connector is on another profile. Switch it to profile "{profile}" and press Connect there, then try again. | Database Connector เปิด Profile อื่นอยู่ สลับเป็น Profile "{profile}" แล้วกด Connect ใน Database Connector เอง จากนั้นลองใหม่ |
| `conn.invalid` | Database Connector refused the request (format or version). Ask the administrator to check that both programs are up to date. | Database Connector ปฏิเสธคำขอ (รูปแบบหรือเวอร์ชันไม่ถูกต้อง) แจ้งผู้ดูแลให้ตรวจเวอร์ชันของทั้งสองโปรแกรม |
| `conn.busy` | Database Connector is busy (running something or a window is open). Try again later. | Database Connector กำลังทำงานหรือมีหน้าต่างค้างอยู่ ลองใหม่ภายหลัง |
| `conn.no_path` | Database Connector is not open and connector_path is not set in config.toml. Open Database Connector yourself, then try again. | Database Connector ไม่ได้เปิดอยู่ และไม่ได้ตั้ง connector_path ใน config.toml กรุณาเปิด Database Connector เอง แล้วลองใหม่ |
| `conn.path_not_found` | Database Connector is not open and the connector_path in config.toml was not found (or is not an .exe). Open Database Connector yourself, then try again. | Database Connector ไม่ได้เปิดอยู่ และไม่พบไฟล์ตาม connector_path ใน config.toml (หรือไม่ใช่ .exe) กรุณาเปิด Database Connector เอง แล้วลองใหม่ |
| `conn.launch_failed` | Could not start Database Connector. Open it yourself, then try again. | เปิด Database Connector ไม่สำเร็จ กรุณาเปิดเอง แล้วลองใหม่ |
| `conn.start_timeout` | Database Connector did not answer in time after starting. Try again, or open it yourself. | เปิด Database Connector แล้วแต่ต่อไม่ได้ภายในเวลาที่กำหนด ลองใหม่ หรือเปิด Database Connector เอง |
| `conn.connect_failed` | Could not connect to Database Connector. Try again. | ต่อ Database Connector ไม่ได้ ลองใหม่ |
| `conn.untrusted` | Did not connect: the program answering is not Database Connector running as your Windows user. Nothing was sent. | ไม่ได้ส่งคำขอ: โปรแกรมที่ตอบไม่ใช่ Database Connector ที่รันด้วย Windows user ของคุณ |
| `conn.ack_timeout` | Database Connector did not reply in time. Nothing is confirmed; check Database Connector, then try again. | Database Connector ไม่ตอบกลับภายในเวลาที่กำหนด ยังไม่ยืนยันผล ตรวจ Database Connector แล้วลองใหม่ |
| `conn.bad_reply` | Database Connector sent a reply that could not be read. Nothing is confirmed. | Database Connector ตอบกลับไม่ถูกต้อง ยังไม่ยืนยันผล |
| `conn.error` | Could not hand off to Database Connector. | ส่งต่อไป Database Connector ไม่สำเร็จ |

ทุกข้อความไม่มี SQL / credential / payload / path; อ้างได้เฉพาะชื่อ Profile/Group/Script (AC-H27). placeholder ของ EN และ TH ต้องเท่ากัน (แบบ test i18n เดิม)

## Flow สรุป
| สถานการณ์ | launch | ส่ง request | ผลที่แสดง |
|---|---|---|---|
| ไม่มีแถว / ไม่มี mapping | – | – | ปุ่ม disabled + tooltip |
| Connector เปิดอยู่ | ไม่ | 1 ครั้ง | ตาม ACK 6 แบบ / ack_timeout / bad_reply |
| ไม่เปิด, ไม่มี path | ไม่ | ไม่ | `conn.no_path` |
| ไม่เปิด, path ไม่พบ / ไม่ใช่ .exe | ไม่ | ไม่ | `conn.path_not_found` |
| ไม่เปิด, path ใช้ได้ | 1 ครั้ง | 1 ครั้ง (ถ้าต่อทัน) | ตาม ACK / `conn.start_timeout` / `conn.launch_failed` |
| owner SID ไม่ตรง | ไม่ (ถ้าเจอตอนแรก) | ไม่ | `conn.untrusted` |

## Threading
`hand_off` ทำงานใน `Job(QThread)` ของ `run_in_worker` (นานสุด ≈ startup 10 + ack 5 วินาที) — UI thread ไม่ block; modal progress box กันคลิกซ้ำ + flag `_conn_running` กันซ้ำในระดับปุ่ม; callback `done/failed` กลับมาที่ UI thread ผ่าน Qt signal ตาม pattern เดิม. worker ไม่เปิด DB (ไม่ต้องใช้ `project_repo` / `sync_locked`) และไม่แตะ widget

## Data model / schema
ไม่เปลี่ยน schema, ไม่มี migration, ไม่มี setting ใหม่ใน DB. เพิ่มเฉพาะ `Config.connector` (อ่านจาก `config.toml`)

## แนวทาง test (qa-tester)
- ค่าสมมติเท่านั้น (`App-A`, `UAT-Profile`, `UAT Checks`, `Check App-A`, path ใน `tmp_path`); ไม่มี pipe / process / DB ของ Connector จริง (AC-H29)
- `FakeTransport` / `FakeConnection`: สคริปต์ลำดับผล connect (`PipeNotFound` / `PipeConnectError` / connection), `server_is_current_user`, ACK bytes หรือ `None`; บันทึก bytes ที่ write. `FakeClock` (`clock()` + `sleep()` เดินเวลา) และ launcher spy
- AC-H6 / H9: `json.loads(written)` มี key = `{"version", "request_id", "profile_name", "group_name", "script_name"}` พอดี; config ที่มี `password = "x"` ใน mapping / `[connector]` → ไม่มี `"password"` / `"x"` ใน bytes และไม่มีใน `dataclasses.fields`
- AC-H3: mapping ที่มีช่องว่างหน้า/หลัง และตัวพิมพ์ผสม → ส่งตรงทุกตัวอักษร; 2 แถวคนละ mapping → ส่งของแถวที่เลือก
- AC-H10: สร้างโปรเจกต์/repo แบบ test UI เดิม, จด `load_items` + `pending` + sha ของ Excel ก่อน/หลัง flow ทุก outcome
- UI: `QT_QPA_PLATFORM=offscreen`; monkeypatch `run_in_worker` ให้เรียกทันที (หรือไม่เรียก callback เพื่อทดสอบ AC-H5), `hand_off` spy, `info` / `error` spy
- `connector_pipe_win`: fake `api` object (CreateFileW / WaitNamedPipeW / GetNamedPipeServerProcessId / token / EqualSid / PeekNamedPipe / ReadFile / WriteFile) — ทดสอบ mapping ของ error code และ fail-closed ของ SID check บนทุก OS

## ความเสี่ยงและผลกระทบ
1. **(ต้องแจ้ง Connector T1) ชื่อ pipe ต้องคำนวณได้โดยไม่รู้ที่อยู่ของ Connector:** design ฝั่ง Connector เดิมเสนอให้ชื่อ pipe รวม hash ของ `APP_DIR` ของ Connector. ถ้าใช้แบบนั้น Planning Progress จะต่อ Connector ที่เปิดอยู่ไม่ได้เมื่อไม่ได้ตั้ง `connector_path` (ขัด spec ข้อ 6 / AC-H11 ที่ให้ผู้ใช้เปิด Connector เองแล้วลองใหม่) และถ้าคำนวณจาก `connector_path` ก็ต้องรู้กติกา `APP_DIR` (frozen exe vs script). **ข้อเสนอ:** ให้ชื่อ pipe = prefix คงที่ + user SID + session id (ไม่มี `APP_DIR`) — ต้องตกลงกับ Connector T1; จนกว่าจะตกลง `default_pipe_name()` เป็น placeholder
2. **ค่าที่อาจเปลี่ยนหลัง Connector T1:** ชื่อ pipe, message/byte mode, timeout — แยกไว้ในตาราง "ส่วนที่ขึ้นกับ Connector T1"; end-to-end จริงรอ Connector T3 (+T4 สำหรับ ACK จริง)
3. **Foreground:** Windows อาจไม่ยอมให้ Connector ยกหน้าต่างขึ้นหน้า (focus-stealing prevention) จึงเรียก `AllowSetForegroundWindow(pid ของ server)` ก่อนส่ง (ไม่ใช่ UI automation); ถ้ายังไม่ขึ้น หน้าต่างจะกะพริบที่ taskbar — ยืนยันใน E2E
4. **ACK `request_id: null`:** `encode_ack` ของ Connector ส่ง `null` เมื่อ request id ใช้ไม่ได้ design รับเฉพาะ `null` + `invalid` เป็น `INVALID` (อื่น ๆ ที่ id ไม่ตรง = `BAD_REPLY`) — อ่าน AC-H17 แบบเคร่งจะถือว่าเป็น ACK ผิดรูปแบบ; ทั้งสองแบบไม่แสดงสำเร็จ หัวหน้ายืนยันได้ถ้าต้องการให้เป็น `BAD_REPLY` ทั้งหมด
5. **Mapping ตามชื่อ Application:** ถ้าเปลี่ยนชื่อ Application ใน Excel (หรือ Group/Script ใน Connector) mapping จะหลุด → ปุ่ม disabled / `not_found` (ปลอดภัย, ไม่เดา) ต้องแก้ `config.toml` เอง. mapping ใช้ร่วมทุกโปรเจกต์ (Q-H7) และ `config.toml` อยู่ต่อเครื่อง — หลายเครื่องต้องคัดลอก `[connector]` เอง
6. **`ValueError` ตอนโหลด config:** `application` ซ้ำ / โครงสร้างผิด ทำให้แอปเปิดไม่ขึ้นเหมือน error config อื่น (ข้อความบอก section/ชื่อ) — เลือกเพื่อไม่เดา mapping; entry ที่ไม่ครบไม่ทำให้ error
7. **`.exe` เท่านั้น:** path ที่เป็น `.bat` / `.py` ถูกถือว่าใช้ไม่ได้ (Q-H3) — ถ้าต่อไปต้องรองรับ ต้องเป็น requirement ใหม่
8. **Example config ไม่มี `[connector]`:** เพื่อไม่ให้ `test_old_long_embedded_matches_full_reference` fail; ถ้าผู้ใช้อยากให้มี comment ใน `config.full.example.toml` ต้องอนุมัติแก้ `OLD_LONG` ใน test เดิม
9. **ระยะรอสูงสุด ~15 วินาที** (launch + ack) ระหว่างนั้น modal progress กันใช้งานแอป — ยอมรับได้เพราะเป็น bounded; ค่าปรับได้ที่ `HandoffTimeouts`

## การตัดสินของผู้ใช้ตอน implement (2026-12-09, T78–T84) — ใช้แทน placeholder ด้านบน
- **ชื่อ pipe (contract ร่วมกับ Connector):** `\.\pipe\OFSAA_DatabaseConnector_Handoff_v1_<user SID>_<session id>` — ไม่มี hash ของ `APP_DIR` (ปิดความเสี่ยงข้อ 1); `connector_pipe_win.default_pipe_name()`
- **Message-type pipe:** `CreateFileW` + SQOS identification → `PIPE_READMODE_MESSAGE` → ตรวจ owner SID = user ปัจจุบัน (fail closed) → เขียน request UTF-8 JSON 1 message `{"version":1,"request_id":<uuid4 hex>,"profile_name","group_name","script_name"}` (≤ 64 KiB; เกิน → `ERROR` ไม่ส่ง) → อ่าน ACK 1 message ภายใน 5 วินาที → ปิด. Connector ตอบภายใน ~2 วินาที; busy/timeout ฝั่งนั้น = `busy`
- **ACK `request_id: null` + `invalid` → `INVALID`** (ยืนยันความเสี่ยงข้อ 4); id ไม่ตรงแบบอื่น → `BAD_REPLY`
- ตัวอย่าง `[connector]` อยู่ใน README เท่านั้น; ไม่แก้ `config.example.toml` / `config.full.example.toml` / test `OLD_LONG`
- Q-H1..Q-H6 ตามตารางด้านบน (mapping ใน `config.toml`, ทุก role, `.exe` เท่านั้น launch แบบ detached ไม่มี argument, ไม่มี audit มีแค่ app log 1 บรรทัด, ไม่มี mapping = disabled + tooltip, ชื่อ/ตำแหน่งปุ่มตาม Q-H6)
- รายละเอียด implement: `hand_off` อ่าน ACK ด้วย `max_bytes = MAX_ACK_BYTES + 1` เพื่อให้ ACK ที่ยาวเกินถูกตัดเป็น `BAD_REPLY`; `WindowsPipeConnection.read` ที่ข้อความใหญ่เกิน `max_bytes` → `OSError` (→ `BAD_REPLY`); Win32 ทั้งหมดผ่าน object `api` (`_Win32Api` สร้างแบบ lazy) ที่ test ใส่ fake ได้
