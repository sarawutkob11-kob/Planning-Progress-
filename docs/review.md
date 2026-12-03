# Code Review — 2026-12-03

ขอบเขต: งานเล็กนอก spec (ผู้ใช้อนุมัติแล้ว) — build แอปเป็น `.exe` ไฟล์เดียวด้วย PyInstaller (`--onefile --noconsole`)
ไฟล์ที่ตรวจ: `src/uat_tracker/launch.py` (ใหม่), `src/uat_tracker/services/scheduler.py`, `src/uat_tracker/ui/app.py` (`create_shortcut`),
`packaging/planning_progress.py`, `packaging/make_zip.py`, `packaging/อ่านก่อนใช้งาน.txt`, `build.ps1`, `tests/test_launch_exe.py`, `.gitignore`
รัน test ที่เกี่ยวข้อง (`tests/test_launch_exe.py` + scheduler) ผ่านทั้งหมด; 7 ตัวที่ fail อยู่แล้วบน HEAD ไม่เกี่ยวกับงานนี้ (ไม่ได้แตะ delete_project / ui / dashboard)

## สรุป
**ผ่าน** — 🔴 0, 🟡 3, 🟢 7

สิ่งที่ตรวจแล้วถูกต้อง:
- โหมดไม่ frozen เหมือนเดิมทุกตัวอักษร
  - `scheduler._cmd`: `'"' + pythonw + '"' + " -m uat_tracker" + ' --config "…"' …` ได้สตริงเดิม (`prefix` = `" -m uat_tracker"`) และ test `test_scheduler_command_unchanged_when_not_frozen` เทียบกับสูตรเดิมตรง ๆ แล้ว รวมถึง test เดิมใน `test_hardening.py` / `test_projects.py` ยังผ่าน
  - `create_shortcut`: `" ".join(["-m", "uat_tracker", '--config "…" ui'])` ได้ `-m uat_tracker --config "…" ui` ตรงกับของเดิม และ `TargetPath` มาจาก logic `pythonw()` ตัวเดิม
- โหมด frozen: `/TR` = `"<exe>" --config "<abs config>" [--project id] run-daily --scheduled` มีการ quote path ที่มีช่องว่างครบ, สั้นกว่าเดิม (ไม่มี `-m uat_tracker`) จึงเสี่ยงชนข้อจำกัด 261 ตัวน้อยลง; shortcut `TargetPath` = exe ไม่ต้อง quote เอง (WScript.Shell จัดการ), `Arguments` quote config แล้ว
- `--noconsole` (`sys.stdout/stderr = None`): `cli.main` ลูป `reconfigure` จับ `AttributeError` ไว้แล้ว; `print()` เมื่อ `file`/`sys.stdout` เป็น `None` จะไม่ทำอะไร (ไม่ raise); argparse `_print_message` กลืน `AttributeError`; `logs.setup` ใช้แค่ `RotatingFileHandler` ไม่มี `StreamHandler`; ไม่มีโค้ดส่วน UI/job ที่ใช้ `input()` (มีแค่ `getpass` ในคำสั่ง CLI `ai-key set` ซึ่งไม่ใช่ทางใช้งานของ exe)
- resource ที่อ่านด้วย `importlib.resources` (migrations*.sql, project_template.json) ถูกเก็บด้วย `--collect-data uat_tracker`; ไฟล์ non-py ใน `src/uat_tracker` มีแค่ .sql และ .json เท่านั้น ไม่มีข้อมูลบริษัท/ config ส่วนตัวติดเข้า exe
- zip มีแค่ exe + `config.toml` (คัดลอกจาก `config.example.toml` ที่ `pmo_email = ""`, `bot_api_key = ""`, `excel_path` เป็น placeholder `<Company>`) + read-me ไม่มี secret หรือ config ส่วนตัว; `dist/` อยู่ใน `.gitignore` และ work/spec ของ PyInstaller ไปอยู่ที่ `%TEMP%` ไม่ปนใน repo
- `build.ps1` บน PS 5.1: ไฟล์เป็น ASCII ล้วน (ไม่มีปัญหา encoding แบบไม่มี BOM), ใช้ array splatting `& $py @pyiArgs` จึงรองรับ path ที่มีช่องว่าง (path โปรเจกต์มี "OneDrive - …"), เช็ค `$LASTEXITCODE` ทุกจุดที่เรียก native, ถามก่อนเขียนทับ exe/โฟลเดอร์/zip และข้ามได้ด้วย `-Force`, ทุกจุดที่ล้มจบด้วย `exit 1`

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [packaging/planning_progress.py:66-70] error ที่ไม่ได้คาดไว้ถูกจับเป็น `Exception` แล้วโชว์แค่ `"{type}: {msg}"` ใน MessageBox **โดยไม่ log traceback** — เดิม (pythonw) exception ที่หลุดออกจาก `cli.main` จะไปถึง `sys.excepthook` ที่ `logs._hook_uncaught` ตั้งไว้และถูกเขียนลง `app.log`/`jobs.log` เป็น `CRITICAL Uncaught error` พร้อม traceback แต่ตอนนี้ไม่ถึง hook แล้ว — ผลกระทบ: read-me บอกผู้ใช้ให้ "ดู log ที่ app.log" แต่ใน log จะไม่มีอะไรเลยสำหรับ error ที่หลัง `logs.setup` (เช่น DB/Outlook/COM พังตอนเปิดโปรเจกต์) ทำให้วิเคราะห์ปัญหาจากเครื่องผู้ใช้ไม่ได้ — แนวทางแก้: ใน `except Exception` เรียก `logging.getLogger("uat_tracker").critical("Uncaught error", exc_info=True)` ก่อน `show_error` (handler จะมีอยู่แล้วถ้า `logs.setup` ทำงานไปแล้ว) และอาจเพิ่ม test ที่ assert ว่ามีการ log
- [packaging/planning_progress.py:68-69 ร่วมกับ services/scheduler.py:_create_args] MessageBox แบบ modal ขึ้นใน **scheduled run** ด้วย — task สร้างด้วย `/IT` (รันในเซสชันผู้ใช้) และค่า default ของ schtasks คือ "ไม่เริ่ม instance ใหม่ถ้าตัวเก่ายังรัน" + time limit 72 ชม. สถานการณ์จริง: `run-daily --scheduled` ตอน 08:30 ล้มก่อนเข้า job (เช่น ผู้ใช้เปลี่ยนชื่อ/ลบ `config.toml`, `app.db` เสีย, `open_project` error) → กล่อง error ค้างบนจอจนกว่าจะมีคนกด OK → ถ้าผู้ใช้ไม่อยู่ (ลา/วันหยุดยาว) task วันถัดไปถูกข้ามเพราะ instance เดิมยังรันอยู่ ซึ่งต่างจากพฤติกรรมเดิมที่ process จบทันทีและ log ไว้ — แนวทางแก้: ถ้า argv มี `--scheduled` ให้ log อย่างเดียวแล้ว return 1 (ไม่โชว์ MessageBox) หรือใช้ `MessageBoxTimeoutW`/flag ที่ไม่ block
- [tests/test_launch_exe.py] ไม่มี test ของ `create_shortcut` ทั้งสองโหมด — เกณฑ์ของงานคือ "โหมดไม่ frozen ต้องเหมือนเดิมทุกตัวอักษร" แต่ปัจจุบันมี test ยืนยันเฉพาะ scheduler; การเปลี่ยน `Arguments` เป็น `" ".join([...])` ถูกต้องจากการอ่านโค้ด แต่ไม่มีอะไรกันถดถอย — แนวทางแก้: monkeypatch `win32com.client.Dispatch` ด้วย fake object ที่เก็บ `TargetPath`/`Arguments` แล้ว assert เทียบกับสูตรเดิม (`-m uat_tracker --config "<abs>" ui`) และโหมด frozen (`--config "<abs>" ui`, TargetPath = exe)

## 🟢 Suggestion (ทางเลือก)
- [packaging/planning_progress.py:42-49] กรณีขอบของ argv: `["--config"]` (ไม่มีค่า) → ได้ `["--config", "ui"]` argparse เอา `ui` เป็นค่า config แล้ว error "cmd required" → `SystemExit(2)` ถูก re-raise จึง**ปิดเงียบ ๆ** ไม่มี MessageBox; ทำนองเดียวกันกับ `["--project"]` เปล่า หรือคำย่อ `--proj p002` (argparse `allow_abbrev`) ที่ `_without_value_options` ไม่รู้จัก จึงไม่เติม `ui` — ผู้ใช้ปลายทางไม่ได้พิมพ์ argv เอง จึงไม่ใช่ปัญหาจริงในการใช้งานปกติ แต่ถ้าต้องการ อาจแปลง `SystemExit` ที่ code != 0 ในโหมด frozen เป็น MessageBox สั้น ๆ ("อาร์กิวเมนต์ไม่ถูกต้อง")
- [packaging/planning_progress.py] โหมด `--noconsole` ทำให้คำสั่ง CLI อื่น ๆ (`summary`, `ui-shortcut`, `scheduler install --print`, `ai-key set` ที่ใช้ `getpass`) ไม่มี output ให้เห็นเลย — exe เหมาะกับ GUI + scheduled เท่านั้น ควรเขียนไว้ใน docstring/read-me ว่าคำสั่ง CLI ให้ใช้จาก source; โดยเฉพาะ Desktop shortcut ไม่มีปุ่มใน UI ผู้ใช้ exe จะสร้างได้ด้วย `PlanningProgress.exe ui-shortcut` ซึ่งไม่มีข้อความยืนยัน
- [services/scheduler.py:_run, remove*, exists] `subprocess.run(["schtasks", …])` จาก GUI process จะมีหน้าต่าง console ของ schtasks กระพริบ (เหมือนเดิมตอน pythonw ไม่ใช่ regression) — อาจใส่ `creationflags=subprocess.CREATE_NO_WINDOW` ในรอบถัดไป
- [build.ps1:77] เลือก read-me ด้วย `*.txt | Select-Object -First 1` — ถ้าวันหลังมี .txt อื่นใน `packaging/` จะหยิบผิดไฟล์โดยไม่เตือน ระบุชื่อไฟล์ตรง ๆ หรือเช็คว่ามีไฟล์เดียว (ถ้ากังวลเรื่อง encoding ชื่อไฟล์ไทยใน .ps1 แบบ ASCII ก็ใช้ `-Filter "*.txt"` แล้ว assert `Count -eq 1`)
- [build.ps1:8, 36-68] คอมเมนต์ `-NoBuild` อยู่หลังหมายเหตุเรื่อง stderr (ควรอยู่กับตัวอย่างการใช้บรรทัด 2-4) และบล็อก `else { … }` ไม่ได้ย่อหน้า อ่านยาก
- [build.ps1:58-68] `pyinstaller` ไม่ได้ pin เวอร์ชันใน `requirements.lock` (repo pin dependency ไว้แล้วตั้งแต่ Hardening E) — build ซ้ำบนเครื่องอื่นอาจได้ผลต่างกัน; อาจเพิ่ม `requirements-build.txt`
- [build.ps1:19 / dist] `dist\` อยู่ในโฟลเดอร์โปรเจกต์ซึ่งอยู่ใน OneDrive — exe ขนาดหลายสิบ MB + zip จะถูก sync ขึ้น OneDrive ทุก build (ไม่เข้า git เพราะ ignore แล้ว); นอกจากนี้ .pyc ใน exe อาจเก็บ path ตอน build (`C:\Users\<user>\OneDrive - <บริษัท>\…`) ไว้ใน `co_filename` ขึ้นกับเวอร์ชัน PyInstaller — ไม่กระทบ git แต่ถ้าจะแจกนอกองค์กรควรตรวจหรือ build จาก path กลาง ๆ
