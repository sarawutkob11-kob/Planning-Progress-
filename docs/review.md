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

---

# Code Review — 2026-12-04

ขอบเขต: change request 2026-12-04 `link_other_org` (T39, T40) — ลิงก์ SharePoint ของอีกองค์กร (cross-tenant)
ไฟล์ที่ตรวจ: `src/uat_tracker/services/projects.py`, `src/uat_tracker/services/sharepoint_link.py`, `src/uat_tracker/ui/i18n.py`,
`src/uat_tracker/ui/projects.py`, `src/uat_tracker/ui/screens/settings.py`, `tests/test_excel_link.py`, `tests/test_excel_link_i18n.py`,
`tests/test_sharepoint_link.py`, `tests/test_link_other_org.py` (ใหม่) และ section 2026-12-04 ใน `docs/spec.md` / `docs/design.md` / `docs/tasks.md`
ผล QA ที่รายงาน: 1166 passed / 7 failed (baseline เดิมบน HEAD ไม่เกี่ยวกับงานนี้)

## สรุป
**ต้องแก้** — 🔴 1, 🟡 2, 🟢 4

สิ่งที่ตรวจแล้วถูกต้อง:
- กติกา X-2 ตรง spec: ตัดสินที่จุดเดียว (`resolve_link` เมื่อ `best is None`) → `resolve_file_link` ได้ผลเดียวกันผ่าน `except AttachmentDirError` ตัวท้าย; ลำดับ `link_invalid` / `link_sharing` / `link_not_xlsx` อยู่ก่อนทั้งหมด (AC-X8); library ว่าง หรือ library ทุกตัวไม่มี host → `lib_orgs` ว่าง → `link_not_synced` (AC-X6)
- `host` จาก `link_location` เป็น `parts.hostname.casefold()` อยู่แล้ว และ `_namespace` ก็ casefold host → `link_tenant` เทียบแบบ case-insensitive ถูกต้อง, ไม่มี port ปน (ใช้ `hostname`)
- `synced_libraries()` ถูกเรียกครั้งเดียว (`libs` เก็บก่อน loop) มี test ยืนยัน
- `org` / `orgs` เป็น keyword-only มีค่า default `""` → ทุกจุดสร้าง exception เดิมไม่ต้องแก้; `resolve_file_link` ส่ง `exc.org` / `exc.orgs` ต่อ และ `path` ยังเป็นลิงก์ที่ clean แล้ว (AC-X2)
- `t()` = `str.format(**kw)` → kwargs เกินไม่กระทบข้อความเดิม (มี test `test_ac_x13_extra_kwargs_do_not_change_old_texts`); ค่า `org` ที่มาจากลิงก์ของผู้ใช้ถูกแทนค่าเป็นข้อความธรรมดา (format ไม่ตีความซ้ำ) ไม่มีช่อง format injection
- UI: `link_error_text` ครอบคลุม import / relink (ทั้งก่อน confirm และใน worker `failed`), Settings ทั้ง 2 จุด → `confirm` ไม่ถูกเรียกเมื่อ resolver raise; service ไม่บันทึกอะไรเพราะ error เกิดก่อนเขียน (AC-X9)
- i18n 2 key ใหม่มี `{p}` / `{org}` / `{orgs}` ครบทั้ง EN/TH, มี `Add an account`, อ้างชื่อปุ่มตามค่าจริงของ `proj.import` / `proj.relink` / `proj.att_choose`; `*_link_not_synced` ไม่เปลี่ยน (AC-X11..X13)
- ไม่มี literal `ExcelLinkError("link_other_org"` / `_file_error("link_other_org"` (regex test เดิมยังมีความหมาย); test เดิม 3 ไฟล์ที่แก้ เปลี่ยนเฉพาะตามที่หัวหน้าอนุมัติ (host `t-my` tenant เดียวกัน / snapshot ยกเว้น key ใหม่) เจตนาเดิมยังอยู่
- test ใหม่ assert จริงทุกข้อ (code, org, orgs, path, สถานะ DB, ข้อความ UI, จำนวนครั้ง confirm/error) ครอบคลุม AC-X1..X13 ครบ และไม่อ่าน registry จริง (autouse `boom`)
- Scope: ไม่มีงานเกิน spec (helper `_other_org_error` แยกออกมาจาก `resolve_link` ต่างจาก design เล็กน้อยแต่ผลเหมือนกัน)

## 🔴 Critical (ต้องแก้ก่อน merge)
- [src/uat_tracker/services/sharepoint_link.py:138, tests/test_link_other_org.py:25-32 และอีก ~50 จุดในไฟล์เดียวกัน, docs/spec.md:1005,1011,1030-1037, docs/design.md (section 2026-12-04)] **ชื่อ tenant จริงของบริษัทและของลูกค้าหลุดเข้าไฟล์ที่ track ใน git** — `fabrikam` / `fabrikam-my.sharepoint.com` / `u_fabrikam_com` (tenant ของบริษัทเอง) และ `northwind` / `Northwind-my.SharePoint.com` / `v_northwind_com` (tenant ขององค์กรภายนอกจากเหตุการณ์จริง) รวมถึงคำบรรยายเหตุการณ์จริงใน spec — ตรวจแล้ว `git grep -i "fabrikam\|northwind" HEAD` = 0 รายการ แปลว่ารอบนี้เป็นครั้งแรกที่นำเข้ามา — ผลกระทบ: repo นี้ push ขึ้น GitHub และผู้ใช้เคย scrub history (2026-11-11) เพื่อเอาข้อมูลบริษัทออก ถ้า commit ตามนี้ ต้อง rewrite history ซ้ำ และเปิดเผยว่าบริษัททำงานกับองค์กรภายนอกใด — แนวทางแก้: เปลี่ยนเป็นชื่อสมมติทั้งหมด เช่น `fabrikam` / `fabrikam-my.sharepoint.com` / `u_fabrikam_example` แทน `fabrikam` และ `northwind` (หรือ `contoso` ซึ่งใช้อยู่แล้วใน test) แทน `northwind` ใน docstring ของ `link_tenant`, test ใหม่ทั้งไฟล์ และ section 2026-12-04 ของ spec/design (คำบรรยายเหตุการณ์ใน spec ใช้ "tenant ลูกค้า" / "tenant ของเรา" แทนชื่อจริง); ลบ `tests/__pycache__/test_link_other_org*.pyc` ไม่จำเป็น (ถูก ignore แล้ว) แต่ควรตรวจ `git grep -i "fabrikam\|northwind"` = 0 ก่อน commit

## 🟡 Warning (ควรแก้)
- [src/uat_tracker/services/sharepoint_link.py:144-153 (`_other_org_error`)] library ที่ไม่ใช่ SharePoint เช่น OneDrive ส่วนตัว (consumer) ที่ `UrlNamespace` = `https://d.docs.live.net/<cid>/` ถูกนับเป็น tenant `d` — สถานการณ์จริง: เครื่องที่ sync ทั้ง OneDrive ของบริษัทและ OneDrive ส่วนตัว วางลิงก์ของอีกองค์กร → ข้อความ "OneDrive on this PC syncs only `<บริษัท>, d`" ซึ่งงงสำหรับผู้ใช้; ถ้าเครื่องมีแค่ OneDrive ส่วนตัว ลิงก์ขององค์กรตัวเองจะได้ `link_other_org` "syncs only d" แทน `link_not_synced` (ข้อความยังพอใช้ได้เพราะวิธีแก้ข้อ 3 แนะนำ Add an account แต่ชื่อ `d` ไม่มีความหมาย) — ผลลัพธ์ไม่ผิดร้ายแรงและ Q1 ตัดสินให้ใช้ label แรกกับทุก host แต่ไม่ได้พิจารณากรณีนี้ — แนวทางแก้ (ถามผู้ใช้ก่อนเพราะเป็นการตีความ Q1): ข้าม host `*.docs.live.net` ตอนคำนวณ `lib_orgs` หรือแสดงเป็น "OneDrive (personal)"; อย่างน้อยเพิ่มหมายเหตุใน design "ความเสี่ยง"
- [tests/test_link_other_org.py:588 (`test_ac_x10_link_error_text`)] เรียก `i18n.set_lang("en")` ตรง ๆ โดยไม่คืนค่าเดิม (test อื่นในไฟล์ใช้ fixture `lang` ที่คืนค่า) — สถานการณ์: ถ้าภาษาก่อนหน้าเป็น `th` test ถัดไปในชุด (ไฟล์อื่นที่พึ่งภาษา default) อาจได้ภาษาผิดขึ้นกับลำดับการรัน → flaky ข้ามไฟล์ — แนวทางแก้: ใช้ fixture `lang` แทน

## 🟢 Suggestion (ทางเลือก)
- [src/uat_tracker/services/sharepoint_link.py:183-193 (`_file_error`)] ข้อความ `link_other_org` (EN) ซ้ำกับ `_other_org_error` ทุกตัวอักษร — ถ้าแก้ถ้อยคำที่หนึ่งต้องจำแก้อีกที่; อาจใช้ `str(exc)` ของ `AttachmentDirError` ต่อ หรือแยกเป็นฟังก์ชัน `_other_org_message(org, orgs, text)` (ระวังไม่ให้ชน regex test ของ T35)
- [tests/test_link_other_org.py:497] `pytest.importorskip("PySide6.QtWidgets")` ระดับ module อยู่กลางไฟล์ → เครื่องที่ไม่มี PySide6 จะ skip **ทั้งไฟล์** รวม test AC-X1..X9/X11..X13 ที่ไม่ต้องใช้ Qt (pattern เดียวกับ `tests/test_excel_link.py:1174` จึงไม่ใช่ regression) — แยกส่วน UI ไปไฟล์ใหม่ หรือย้ายการ skip เข้า fixture `qapp`
- [tests/test_link_other_org.py:401-402, 499-500] import กลางไฟล์ + `# noqa: E402` — ย้ายขึ้นหัวไฟล์ได้ (ยกเว้นส่วนที่ต้องอยู่หลัง importorskip)
- [src/uat_tracker/services/sharepoint_link.py:135-141 (`link_tenant`)] multi-geo tenant (เช่น `<tenant>eur.sharepoint.com`) หรือ vanity domain จะถูกมองเป็นคนละองค์กร → ได้ `link_other_org` ทั้งที่องค์กรเดียวกัน — ยอมรับแล้วตาม Q1 แต่ควรมีหมายเหตุใน docstring ว่าเป็นการอนุมานจาก hostname เท่านั้น
