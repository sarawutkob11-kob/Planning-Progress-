> review ที่ปิดแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84, review 2026-12-11): `git show 798bdcb:docs/review.md`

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

---

# Code Review — 2026-12-04 (2)

ขอบเขต: change request 2026-12-04 `[source] excel_path` ใน config.toml ไม่บังคับ (T42, T43; S-1..S-5, AC-C1..AC-C16)
ไฟล์ที่ตรวจ: `src/uat_tracker/config.py`, `services/migrate_multi.py`, `services/importer.py`, `services/sync.py`, `services/weekly_data.py`,
`ui/main_window.py`, `ui/app.py`, `ui/weekly.py`, `ui/screens/settings.py`, `config.example.toml`, `README.md`, `packaging/อ่านก่อนใช้งาน.txt`,
`tests/test_optional_excel_path.py` (ใหม่) — ไม่รวม section "config.toml สั้นลง" (AC-K*) ที่ pm กำลังเขียนใน `docs/spec.md`

## สรุป
**ผ่าน** — 🔴 0, 🟡 0, 🟢 6

สิ่งที่ตรวจแล้วถูกต้อง:
- `Config.excel_path: Path | None` คงตำแหน่งแรก ไม่มี default → keyword / positional เดิมใช้ได้ (มี test ยืนยันว่ายังเป็น required) ตรง design ข้อ 1
- `load_config` (`config.py:204-206`): ไม่มี key / ไม่มี `[source]` / ค่าว่าง / มีแต่ช่องว่าง → `None` (ไม่ใช่ `Path("")`); มีค่า → `_expand` เดิม (S-1, S-2, AC-C1, AC-C2)
- `migrate_multi.plan()` (`:95-100`): ค่าใน DB เก่ามาก่อน → config → `ProjectError` ข้อความมี `excel_path`; `migrate()` เรียก `plan()` ก่อนสร้าง backup จึงไม่มีผลข้างเคียง (AC-C6..C8) และ CLI พิมพ์ `NOT DONE` คืน 2 ไม่มี traceback
- `run_import` (`importer.py:105-106`): guard อยู่บรรทัดแรก ก่อนเช็ก `S_PAUSED` (ซึ่ง `force=True` จะล้างค่า) และก่อน `start_run` → ไม่มี import run / setting ถูกเขียน (test ยืนยันว่า paused ไม่ถูกล้าง); ส่ง `source` เองยังทำงาน (AC-C9)
- `SyncService.__init__` (`sync.py:85-86`) raise ก่อน `Path(None)` และก่อนแตะ lock file
- จุดที่ guard เพิ่มนอกตาราง design (ผลจาก QA bug round 1): `SyncThread.run` (`main_window.py:44`), สร้าง thread (`:192`), sync chip (`:257`), `_close_current` (`app.py:141`), `GenerateWorker` (`weekly.py:38`) — ทุกจุดเข้าเฉพาะเมื่อ `excel_path is None` ซึ่งก่อนงานนี้เป็นไปไม่ได้ จึงไม่กระทบพฤติกรรมเดิม (S-2) และมี test คู่ "with excel still ..." ยืนยัน
- จุดใช้งาน `SyncService(...)` ที่เหลือ (`uat_plan.py:218`, `conflicts.py:204`, `settings.py:446`) อยู่ใน worker → `ValueError` แสดงเป็นคำเตือนที่มีคำว่า `Excel` (มี test ครบทั้ง 3 จุด); CLI ทุกคำสั่งเปิดผ่าน `open_project` → cfg มี path จาก `app.db` เสมอ; `main_window.py:321` เข้าเฉพาะเมื่อมี `project_id`
- Settings single-file mode (`settings.py:68/378/398`): ช่องว่างไม่ใช่ `"None"`, Save ช่องว่าง / ช่องว่างล้วนไม่บันทึก, Browse ส่ง start dir `""` (AC-C11)
- เอกสาร: `config.example.toml` คงหัว `[source]` + คอมเมนต์ตามร่าง design (Q1), read-me ขั้นตอนที่ 2 เหลือ `pmo_email` + บอกให้เลือกไฟล์ในโปรแกรม, README เลิกพูด "workbook path" (AC-C5, C13, C14)
- **ข้อมูลจริง**: สแกน diff + test ใหม่ด้วย regex อีเมล / `OneDrive - <ชื่อ>` / ชื่อบริษัท / ชื่อคน → ไม่พบ ใช้เฉพาะ `<Company>`, `Contoso`, `pmo@example.com` (AC-C15) — คำว่า `RAMC UAT` ที่โผล่ใน diff เป็นบรรทัด context เดิมของ `migrate_multi.py:84` (มีใน HEAD อยู่แล้ว ไม่ใช่ของใหม่ในรอบนี้)
- Test: ครอบคลุม AC-C1..C15 ครบ assert จริง (ค่า, ข้อความ error, สถานะ DB / settings / ไฟล์ backup) ไม่แก้ test เดิม (AC-C16)

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- ไม่มี

## 🟢 Suggestion (ทางเลือก)
- [docs/design.md (section 2026-12-04 excel_path, ตาราง "ไฟล์ที่แก้"), docs/tasks.md (T42 รายการไฟล์)] guard ที่เพิ่มจาก QA bug round 1 ใน `ui/app.py:141`, `ui/weekly.py:38`, `ui/main_window.py:44/192/257` ไม่ได้ถูกบันทึกในตาราง design / รายการไฟล์ของ T42 (design เขียนว่า main_window แก้แค่ `:229`) — ไม่ใช่ scope creep (จำเป็นต่อ S-3 "ไม่ crash") แต่ควรเติมให้เอกสารตรงกับโค้ด
- [src/uat_tracker/cli.py:53-56 (`cmd_import`)] จับแค่ `HeaderError, KeyError, FileNotFoundError` ถ้าวันหนึ่ง CLI ส่ง cfg ที่ `excel_path is None` เข้ามา `ValueError` ใหม่จะหลุดเป็น traceback — ตอนนี้ไปไม่ถึงเพราะ CLI เปิดผ่าน `open_project` เสมอ จึงเป็นแค่ข้อสังเกต; ถ้าต้องการกันไว้ให้เพิ่ม `ValueError` ในรายการ except
- [src/uat_tracker/ui/screens/settings.py:398 + ui/main_window.py:192] single-file mode: Save path ใหม่ตอน `excel_path` เดิมเป็น `None` → `ctx.cfg` ได้ path แล้ว แต่ sync thread ไม่ถูกสร้างจนกว่าจะเปิดหน้าต่างใหม่ (chip ค้าง "sync off") — แอปจริงไม่เข้าโหมดนี้แล้ว (Q2) จึงไม่ต้องแก้ในงานนี้
- [src/uat_tracker/ui/screens/conflicts.py:193-204] single-file mode ไม่มีไฟล์: `resolve_conflict` บันทึกการตัดสินแล้วจึงไป `SyncService(...)` ที่ raise → ผู้ใช้เห็นคำเตือน แต่การตัดสินถูกบันทึกแล้ว (ยังไม่ลง Excel) — ไปไม่ถึงในแอปจริงเช่นกัน ถ้าจะเก็บงานให้ตรวจ `cfg.excel_path` ก่อน resolve
- [src/uat_tracker/ui/screens/settings.py:378, services/sync.py:86, services/migrate_multi.py:99] บรรทัดยาวเกิน ~120 ตัวอักษร (PEP 8) — ตามสไตล์ไฟล์เดิมที่มีบรรทัดยาวอยู่แล้ว แต่ `_browse` อ่านยาก แยกตัวแปร `start = ...` ได้
- [tests/test_optional_excel_path.py:318, :391] assert ที่ไม่มีความหมาย: `assert "None" != nwin.file_lab.text()` (ซ้ำกับ `== ""` ที่ `:312`) และ `assert str(root).startswith(str(tmp_path))` (จริงเสมอ) — ลบได้; และ `test_ac_c5_example_config` ผูกกับบรรทัดแรก `# Copy this file` / คำในคอมเมนต์ — ถ้า CR "config.toml สั้นลง" (AC-K*) เขียน `config.example.toml` ใหม่ ต้องปรับ test นี้พร้อมกัน

---

# Code Review — 2026-12-04 (3)

ขอบเขต: change request 2026-12-04 "config.toml สั้นลง เหลือแค่ค่าที่ต้องแก้" (T44, T45; K-1..K-5, AC-K1..AC-K13)
ไฟล์ที่ตรวจ: `config.example.toml`, `config.full.example.toml` (ใหม่), `packaging/อ่านก่อนใช้งาน.txt`, `README.md`, `tests/test_short_config.py` (ใหม่) — ไม่ตรวจการเปลี่ยนของ T42/T43 ซ้ำ (review "(2)" ด้านบน)

## สรุป
**ผ่าน** — 🔴 0, 🟡 2, 🟢 3

สิ่งที่ตรวจแล้วถูกต้อง:
- **default ในโค้ดตรงกับ `config.full.example.toml` ทุกตัว** (เทียบกับ `src/uat_tracker/config.py` ทีละ key): `backend "sqlite"` (`:208`), `data_dir` = `DEFAULT_DATA_DIR` (`:12`, `:207`), window `2026-08-01` / `2027-03-31` (`:209-210`), `fail_threshold 0.05`, `dry_run true` (`:146` literal `True`), `pmo_email ""`, `send_account ""`, `run_deadline 09:30`, `bot_url` = `DEFAULT_BOT_URL` (`:20`, ตัวอักษรตรงกัน), `bot_api_key ""`, `bot_key_header "Authorization"`, `attachment_max_mb 25`, `attachment_types` 11 ชนิดลำดับเดียวกับ `DEFAULT_ATTACHMENT_TYPES` (`:16-17`), `[sync]` 5 / 60 / 10 / `[1,2,5,10,15,30]` (`:39-42`), `backup_dir` คอมเมนต์ (default `None` = `<data_dir>/backups` ซึ่งเท่ากับค่าในคอมเมนต์เมื่อ data_dir เป็น default), `[weekly_ai] model "claude-opus-5-5"` / `server_fallback true` / prices `[4.0, 20.0]` (`:48-49`), `[features] enable_clear_project false` (`:214`), `[headers]` คอมเมนต์ (default `{}`)
- `config.full.example.toml` = `config.example.toml` หลัง T43 ทุกตัวอักษร ยกเว้นบรรทัด 1 ที่เปลี่ยนเป็นหัวไฟล์อ้างอิง 2 บรรทัด (diff ยืนยัน; ไม่ขึ้นต้น `# Copy this file` จึงไม่ชนกับ AC-C5) — และ `OLD_LONG` ใน test มี guard `test_old_long_embedded_matches_full_reference` กันไม่ให้สองที่เพี้ยนกัน
- `config.example.toml` 12 บรรทัด (<= 15), ASCII ไม่มี BOM, top-level `{"alerts","source"}`, `alerts` 3 key พอดี, `[source]` ว่าง + คอมเมนต์ `excel_path` / `Relink` / `migrat` (AC-C5 ยังผ่าน)
- คอมเมนต์ไฟล์สั้นถูกต้อง: `dry_run` = โหมดทดสอบ ส่งไป `pmo_email` เท่านั้น (ตรง `AlertsConfig`), `send_account` = SMTP address / blank = Outlook default (ตรง `config.py:28`), ปุ่ม "Import Excel" / "Relink file..." ตรงกับไฟล์ full
- `build.ps1` ไม่แตะ (`:87` copy `config.example.toml` -> `config.toml` เหมือนเดิม; ไฟล์ full อยู่ root เป็น `.toml` จึงไม่เข้า zip ตาม Q2)
- read-me: ขั้นตอนที่ 2 เหลือ `pmo_email` + `send_account` (เฉพาะหลายบัญชี), บอก `ค่าเริ่มต้น` + ติดต่อผู้ดูแลระบบ, คง `นำเข้าไฟล์ Excel` / Relink / ข้อควรรู้ `dry_run`, ไม่มี `excel_path` (AC-K10, AC-C13); README `:21` / `:329` ตาม design (AC-K11)
- **ข้อมูลจริง**: ทั้ง 5 ไฟล์ไม่มีอีเมลจริง / ชื่อองค์กร / ชื่อคน — ใช้เฉพาะ `<Company>`, `pmo@example.com`, `dummy-key`; `OneDrive - ` ตามด้วย `<Company>` เท่านั้น; URL เดียวคือ `api.bot.or.th` (API สาธารณะ มีอยู่แล้วใน HEAD)
- Test: ครอบคลุม AC-K1..K12 ครบและ assert จริง (เทียบ `Config ==` ทั้ง object + ทีละ field, เทียบกับ dataclass default เพื่อจับ literal drift, ไฟล์ BOM / ไฟล์คอมเมนต์ล้วน / TOML พัง / ไม่มีไฟล์) ไม่แก้ test เดิม — รันซ้ำ `tests/test_short_config.py` + `tests/test_optional_excel_path.py` = 75 passed
- Scope: ไม่แตะ `config.py`, `build.ps1`, `config.demo.toml`, `services/edits.py` ตาม out of scope

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [config.full.example.toml:2] คำแนะนำ "copy only the lines you want to change into config.toml (keep the [section] line above them)" ชวนให้ copy หัว `[alerts]` ซ้ำ — `config.toml` สั้นมี `[alerts]` อยู่แล้ว ถ้า Admin copy `[alerts]` + `fail_threshold = 0.1` ไปต่อท้ายไฟล์ จะได้ `TOMLDecodeError: Cannot declare ('alerts',) twice` (ลองแล้ว) -> `cli.py:135` `load_config` ไม่จับ error นี้ exe (`--noconsole`) จึงเปิดไม่ขึ้นด้วยข้อความที่ผู้ใช้ไม่เข้าใจ — ไม่ทำข้อมูลเสียแต่เป็นกับดักที่เกิดจากการทำตามคำแนะนำตรง ๆ — แนวทางแก้: เปลี่ยนถ้อยคำเป็นประมาณ "copy only the lines you want to change into config.toml, under the same [section] (add the [section] line only if config.toml does not have it yet - [alerts] is already there)"
- [config.example.toml:5-6, packaging/อ่านก่อนใช้งาน.txt:28-29] ไฟล์สั้นและ read-me นำเสนอ `dry_run` / `pmo_email` ใน config.toml เป็นสวิตช์หลัก (read-me เพิ่มคำว่า "dry_run = true อยู่ใน config.toml") แต่ `apply_overrides` (`config.py:236-239`) ให้ค่าที่ Save ในหน้า Settings ของแอปชนะ config เสมอ (`services/settings.py:18` เขียน `settings.dry_run` ทุกครั้งที่กด Save) — สถานการณ์: เคยกด Save ใน Settings ตอน live แล้วภายหลังแก้ config.toml กลับเป็น `dry_run = true` เพื่อทดสอบ ค่าใน config ไม่มีผล อีเมลยังส่งจริง พฤติกรรมนี้มีอยู่ก่อนงานนี้ (ไม่ใช่ regression) แต่ไฟล์สั้นทำให้ config ดูเป็นที่ตั้งค่าเดียว — แนวทางแก้ (เฉพาะถ้อยคำ ไม่แตะโค้ด): เติมคอมเมนต์สั้นในไฟล์สั้น เช่น `# pmo_email / dry_run: once saved in the app's Settings, the Settings value wins` และใน read-me ข้อควรรู้ บอกว่าเปลี่ยนโหมดทดสอบได้ในหน้า Settings และค่าใน Settings มีผลเหนือ config.toml

## 🟢 Suggestion (ทางเลือก)
- [README.md:328] แถวตารางเดียวกับที่แก้ (`:329`) อ้าง "`config.py` ... its loader line 201" แต่ loader อยู่ `config.py:214` แล้ว (เลื่อนจาก T42) — แก้เลขบรรทัดหรืออ้างชื่อ (`load_config`, `features`) แทนเลขบรรทัด
- [config.full.example.toml:1] "Every value below is the built-in default" — `excel_path` (คอมเมนต์) ไม่ใช่ default (default = ไม่ตั้ง) อาจเติม "(commented lines are optional examples)" ให้ชัด ไม่กระทบการใช้งาน
- [tests/test_short_config.py:115-118, :127-128] `_load` เขียนทับ `config.toml` ใน `tmp_path` เดียวกันได้หลายครั้งในบาง test (เช่น `test_ac_k9_old_long_with_changed_values` ใช้ชื่อ default ครั้งแรกแล้ว `old.toml`) — ปัจจุบันถูกต้องเพราะ `load_config` อ่านทันที แต่ตั้งชื่อไฟล์ให้ต่างกันทุกครั้งจะอ่านง่ายและกันพลาดเมื่อแก้ test ภายหลัง

---

# Code Review — 2026-12-08

ขอบเขต: change request 2026-12-04 "dropdown Status ในไฟล์ Excel (3 ชีต)" (T46-T49; V-1..V-9, AC-V1..AC-V18)
ไฟล์ที่ตรวจ: `src/uat_tracker/excel/status_validation.py` (ใหม่), `excel/writer.py`, `services/project_template.py`, `services/importer.py`, `services/sync.py`, `tests/conftest.py`, `tests/test_projects.py`, `tests/test_t15_template_docs.py`, `tests/test_status_dropdown.py` (ใหม่)

## สรุป
**ผ่าน** (ไม่มีปัญหาที่ต้องแก้ก่อน merge) — 🔴 0, 🟡 3, 🟢 7

สิ่งที่ตรวจแล้วถูกต้อง:
- **ไฟล์จริงปลอดภัย**: ทางเขียนมีทางเดียวคือ `SyncService` -> `file_lock` -> `self.backup(...)` -> `write_workbook` / `write_status_validation` -> `ComWorkbook` (`sync.py:236-243` backup ก่อน opener เสมอ); import / `check_snapshot` อ่านจาก snapshot ด้วย `zipfile` + `iterparse` อย่างเดียว ไม่เรียก opener; openpyxl เขียนเฉพาะ template ไฟล์ใหม่ (`project_template._add_status_dv`) และ `OpenpyxlSheet` (tests)
- **ไม่แตะของเดิม**: COM ทำบน `Range(Cells(2,c), Cells(1048576,c))` เท่านั้น (`writer.py:635-683`) `Validation.Delete()` ของ Excel ลบเฉพาะเซลล์ใน range (DV หลายคอลัมน์เหลือส่วนอื่น) ไม่แตะค่า / สูตร / format; openpyxl `remove_column` แยก range ซ้าย / ขวา / แถว 1 ถูกต้อง; `ensure` รันหลัง `apply_writes` (`writer.py:365-367`) ช่วงจึงไม่ถูกตัดจาก insert row; `save()` เฉพาะเมื่อมีการเปลี่ยนจริง (AC-V6)
- **ไม่ซ่อมวน**: `done_sha` (`sync.py:223`, `:265-266`) + read-back ตรวจซ้ำ + `_dv_retry_waiting` (ยอมแพ้แล้วรอไฟล์เปลี่ยน) — ไฟล์เวอร์ชันเดียวกันถูกลองซ่อมไม่เกิน 1 ครั้ง; ผล manual ของ QA (run รอบ 2 ไม่ทำอะไร, content hash เท่าเดิม) ยืนยัน
- **lock / retry**: `WorkbookLocked` / `WorkbookBusy` -> ตาราง `retry_minutes` เดียวกับ `_retry`, alert ครั้งเดียวผ่าน `S_ERROR_ALERTED`; `SyncBusy` ข้ามเงียบ; `_repair_status_dv` จับทุก exception (`pull()` คืนค่าและ raise เหมือนเดิม); COM ทุก method ผ่าน `_busy_retry`, `status_validation_ok` / `_list_separator` ส่ง busy error ต่อให้ `com_call` retry ไม่กลืน
- **`_in_write`**: ตั้งใน `flush` / `init_ids` / งานซ่อม ภายใต้ lock + `try/finally` ทำให้ `pull()` ภายในไม่พยายามเอา `file_lock` ซ้อน (msvcrt lock ต่อ handle จะได้ `SyncBusy`) — เป็น attribute ต่อ instance; UI สร้าง `SyncService` ใหม่ทุกครั้ง (`ui/screens/*.py`) จึงไม่มีการแชร์ flag ข้าม thread การกันข้าม thread / process ใช้ `file_lock` ตามเดิม; manual import ที่ถือ `sync_locked` -> ซ่อมใน poll ถัดไป (design ความเสี่ยงข้อ 8)
- **paused / blocked / conflict copy**: `pull()` paused คืนก่อนซ่อม, `_repair_status_dv_once` เช็ค `S_PAUSED` / `S_BLOCKED` / `conflict_copies()` ก่อน lock, `init_ids` ส่ง `status_dv=not paused` (AC-V15)
- **importer**: บันทึก `S_STATUS_DV` ใน transaction เดียวกับ `_sync_sheet` เฉพาะเมื่อ source คือไฟล์ของโปรเจกต์ (`_is_project_file`), error ของการตรวจไม่ทำให้ import fail (`_NOT_CHECKED`)
- **แหล่งเดียว**: รายการอ่านจาก `parsing.status` ตอนเรียก, ตรวจ `,` / `;` / ความยาว < 255; `status_validation.py` ไม่ import `writer.py`
- **conftest**: `build_workbook(..., status_dv=True)` ใช้ `set_openpyxl_status_dv` ตัวเดียวกับโค้ด = สภาพไฟล์หลังซ่อม ทำให้ test เดิมไม่ต้องแก้ (นอกจาก 2 จุดที่อนุมัติ ซึ่งยังตรวจ Traffic Light `F2:F1048576` + Status DV พอดี 2 ตัว); `except Exception: return` ใน helper ใช้เฉพาะกรณี header ทดสอบที่ map ไม่ได้ ยอมรับได้ใน fixture; QA รายงาน 7 failed เท่ากับ baseline เดิม
- **ข้อมูลจริง**: grep diff + ไฟล์ใหม่ทั้งหมดไม่พบอีเมลจริง / ชื่อองค์กร / ชื่อคน / path ส่วนตัว — ใช้ `App-A`, `Tester One`, `example.com` เท่านั้น
- **Scope**: ไม่แตะ `reader.py`, `parsing/status.py`, `sheets.py`, `tools/build_template.py`, UI, config ตาม design

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [src/uat_tracker/excel/writer.py:652] **ยังไม่ได้ทดสอบกับ Excel จริงที่ list separator = `;`** (design T49 กำหนดไว้ แต่ manual ทำเฉพาะ comma) และการตรวจฝั่ง COM split ด้วยทั้ง `[,;]` และ separator ของเครื่อง — สถานการณ์: ถ้าสมมติฐาน "Formula1 ผ่าน COM ใช้ separator ของเครื่อง" ผิดบนเครื่อง `;` Excel จะได้ dropdown ค่าเดียว `Not Start;In progress;Blocked;Complete` แบบ Error style = **Stop** -> ผู้กรอกพิมพ์ / เลือกค่า Status ที่ถูกต้องไม่ได้เลย; read-back จับได้และ log `failed` แต่ DV ที่ผิดยังค้างในไฟล์ และ `status_validation_ok` จะ split `;` แล้วถือว่า "ถูก" -> `_flush` ไม่แก้ให้ ส่วน snapshot ยังบอก missing -> ทุกครั้งที่ไฟล์เปลี่ยนจะ backup + เปิด Excel 1 รอบโดยไม่ save (ไม่วนในเวอร์ชันเดียว แต่สะสม backup) — เครื่องในออฟฟิศที่เป็น locale ไทย / อังกฤษใช้ `,` จึงโอกาสต่ำ — แนวทางแก้: (1) ทำ manual test `;` ตาม T49 ก่อนใช้กับเครื่องที่ตั้ง region แบบยุโรป และ/หรือ (2) ใน `status_validation_ok` split ด้วย separator ของเครื่องอย่างเดียว (ให้รายการรวมเป็นค่าเดียวถูกมองว่าผิด) และ/หรือ (3) เมื่อ read-back ไม่ผ่าน ให้ log ข้อความที่บอกชัดว่าต้องตรวจ dropdown ในไฟล์ด้วยมือ
- [src/uat_tracker/services/sync.py:211-214, :254, :265-266] **(ข้อสังเกต QA) warning ชีต protect ซ้ำหลังซ่อม และซ้ำทุกเวอร์ชันไฟล์** — ลำดับจริง: pull แรก log `warning` (sha1) -> งานซ่อมตั้งชีตอื่น log `ok` ที่ต่อท้าย "not set on Test Progress: sheet is protected" (จาก `ensure` ที่เห็น `is_protected`) -> read-back ได้ sha2 แต่ `done` เก็บ `warned_sha` = sha1 -> pull ถัดไป log `warning` อีก (sha2) = 3 บรรทัดสำหรับเหตุการณ์เดียว; หลังจากนั้นทุกครั้งที่ผู้ใช้ save ไฟล์ (sha ใหม่) จะมี warning อีก 1 บรรทัด ไฟล์ที่ save วันละหลายสิบครั้งทำให้ sync log รก ไม่มีผลกับข้อมูล / ไฟล์ จึงไม่ใช่ 🔴 และเป็นไปตามถ้อยคำ design ("ครั้งเดียวต่อเวอร์ชันไฟล์") — แนวทางแก้: ใน `_write_status_dv` หลัง read-back ตั้ง `warned_sha = after["sha"]` เมื่อ `after["protected"]` ยังเหมือนเดิม (ตัดบรรทัดที่ 3) และพิจารณาเก็บเป็น "ชุดชีตที่เตือนแล้ว" แทน sha (เตือนใหม่เมื่อชุดชีต protect เปลี่ยน ไม่ใช่ทุกครั้งที่ save) — ถ้าเปลี่ยนเกณฑ์ต้องถามผู้ใช้เพราะต่างจาก Q4 ที่อนุมัติ; ปรับ assert `<= n_warn + 1` ใน `tests/test_status_dropdown.py:1422` ให้แน่นขึ้นตามพฤติกรรมที่เลือก
- [src/uat_tracker/excel/writer.py:671-683] **ไม่มีการตรวจ flush path กับ Excel จริง** — manual ของ QA ยืนยันงานซ่อม (validation-only) และรอบ 2 ที่ snapshot ผ่าน (ไม่เปิด Excel) แต่ยังไม่ยืนยันว่า `ComSheet.status_validation_ok` คืน `True` บน DV ที่ Excel ตั้งเอง (`Validation.Type` / `AlertStyle` / `IgnoreBlank` / `InCellDropdown` / `Formula1` ผ่าน COM ของ range 1,048,575 เซลล์) — สถานการณ์: ถ้าคืน `False` เสมอ (เช่น property ใดอ่านไม่ได้แล้วตก except) ทุก write-back จะ `Delete` + `Add` ใหม่ 3 ชีต และข้อความ log ทุกบรรทัดต่อท้าย "Status drop-down set on: ..." (ไม่ทำข้อมูลเสีย แต่ขัด AC-V6/ข้อความเดิมต้องเหมือนเดิม) — แนวทางแก้: เพิ่มขั้น manual 1 ข้อ: แก้ค่าในแอป 1 cell -> flush กับไฟล์ demo ที่มี DV แล้ว ตรวจว่าข้อความ log ไม่มี "Status drop-down"

## 🟢 Suggestion (ทางเลือก)
- [src/uat_tracker/excel/writer.py:671-676] `set_status_validation` ทำ `Delete()` ก่อน `Add()` — ถ้า `Add` ล้มด้วย error ที่ไม่ใช่ busy ในไฟล์ที่ผู้ใช้เปิดอยู่และ AutoSave on (ไม่ใช่ `ours` จึงไม่ `Close(False)`) การลบ DV เดิมของคอลัมน์ Status จะถูก AutoSave เก็บไว้ ขณะที่ `done_sha` ทำให้ไม่ลองใหม่ในเวอร์ชันนั้น ผลคือคอลัมน์ไม่มี DV (DV เดิมก็ผิดอยู่แล้ว ผลกระทบต่ำ) — ถ้าต้องการ อาจ log ให้ชัดว่า "drop-down removed but not set"
- [src/uat_tracker/services/sync.py:250-251] กรณี `set_on` ว่างแต่ `skipped` มี "Excel refused: ..." ถูก log เป็น result `ok` — ควรเป็น `failed` / `warning` เพื่อให้ PMO เห็นในตัวกรอง error
- [src/uat_tracker/services/sync.py:252-253] งานซ่อมที่สำเร็จล้าง `S_ERROR_ALERTED` ซึ่งใช้ร่วมกับคิว write-back — ถ้าคิวเดิมยังอยู่ใน episode error การล้างนี้ทำให้ได้อีเมล "changes not written for 30 minutes" ซ้ำอีกฉบับในรอบยอมแพ้ถัดไป (กรณีหายาก)
- [src/uat_tracker/services/sync.py:600, src/uat_tracker/cli_sync.py:85] ข้อความ "read Excel: ..." ใช้ `sync_events(1)[0]` = event ล่าสุด หลังงานซ่อม event ล่าสุดจะเป็นของ read-back ("0 item(s) changed") หรือบรรทัด warning แทนผลของการอ่านจริง — แสดงผลผิดเล็กน้อยใน console ของ watch / `sync once`
- [src/uat_tracker/services/sync.py:568] `restore()` -> `pull(force=True)` นอก lock -> ถ้าไฟล์ที่ restore ไม่มี DV แอปจะซ่อม (backup + ใส่ DV) ทันที ตรงตาม "ซ่อมอัตโนมัติ" แต่ผู้ใช้อาจแปลกใจว่าไฟล์ที่เพิ่ง restore ถูกแก้ต่อ — ควรบอกในคู่มือ / release note
- [src/uat_tracker/excel/status_validation.py:109-110] `_covers_column` ยอมรับ DV ที่เริ่มแถว 1 (`min_row <= 2`) ว่าครบ ขณะที่ V-5 / AC-V2 บอก "แถว 1 ไม่มี DV" — snapshot จะไม่ซ่อมกรณีผู้ใช้ตั้ง DV ทั้งคอลัมน์ `I:I` เอง (ไม่เสียหาย แค่ header มี dropdown) ถ้าต้องการเคร่งตาม spec ใช้ `min_row == FIRST_ROW`
- [src/uat_tracker/services/sync.py:66, src/uat_tracker/excel/status_validation.py:143] type hints ขาดบางจุด (`_dv_note(report)`, `set_openpyxl_status_dv(ws, ...)`) — เติม `WriteReport` / `Worksheet` เพื่อให้ตรง style ของโปรเจกต์

---

# Code Review — 2026-12-08 (2)

ขอบเขต: T50 (แก้ 🟡 ข้อ 1-2 ของ "Code Review — 2026-12-03" exe launcher) + test ยืนยัน 🟡 ข้อ 3 ของ "Code Review — 2026-12-08" (flush path)
ไฟล์ที่ตรวจ (git diff vs `14b66d0`): `packaging/planning_progress.py` (`is_scheduled`, `log_uncaught`, `main`), `tests/test_launch_exe.py`, `tests/test_status_dropdown.py` (test fake COM ใหม่ 1 ตัว), `docs/tasks.md` (T50)
หมายเหตุ: เครื่องที่ตรวจไม่มี pytest ใน `.venv` / Python ระบบ จึงรัน test ซ้ำไม่ได้ — ตรวจจากการอ่านโค้ดเทียบกับ `cli.py`, `logs.py`, `services/scheduler.py`

## สรุป
**ผ่าน** (ไม่มีปัญหาที่ต้องแก้ก่อน merge) — 🔴 0, 🟡 2, 🟢 4

สิ่งที่ตรวจแล้วถูกต้อง:
- **log traceback**: `except Exception` เรียก `log_uncaught()` ก่อนเสมอ (`planning_progress.py:84`) -> `critical("Uncaught error", exc_info=True)` ข้อความเดียวกับ `logs._hook_uncaught` (`logs.py:71`) จึง grep log ได้แบบเดิม; หลัง `logs.setup` logger มี `RotatingFileHandler` + level INFO -> CRITICAL ลง `app.log` / `jobs.log` พร้อม traceback (test `test_t50_traceback_reaches_jobs_log_file` อ่านไฟล์จริง); ไม่ log ซ้ำกับ `sys.excepthook` เพราะ exception ถูกจับก่อนถึง hook
- **ไม่ raise ทุกกรณี**: ก่อน `logs.setup` logger ไม่มี handler -> `logging.lastResort` (WARNING) -> stream `sys.stderr` เป็น `None` ใน `--noconsole` -> `Handler.handleError` เช็ค `sys.stderr` ก่อนพิมพ์ จึงไม่ raise; handler ล้ม (ดิสก์เต็ม / ไฟล์ log ถูกล็อก) ก็ไป `handleError` เช่นกัน; `try/except Exception: pass` ครอบอีกชั้น (test `broken_get_logger`)
- **`--scheduled` ทุกรูปแบบที่ระบบสร้าง**: `scheduler._cmd` (`scheduler.py:47`) วาง `--scheduled` เป็น token สุดท้ายเสมอ ทั้ง daily / weekly, มี / ไม่มี `--project`, path มีช่องว่าง (quote แล้ว Windows split เป็น token เดียว) — `build_argv` ไม่เติมอะไรเพราะมี `--config` + คำสั่งแล้ว และไม่เคยเติม / ลบ `--scheduled`; `is_scheduled` เทียบ token ตรงตัว จึงไม่ติดกับ path ที่มีคำว่า `--scheduled` อยู่ในค่า `--config` (QA มี test ทั้ง 4 combination จาก `task_command` / `weekly_task_command` ตัวจริง + ตำแหน่งอื่น)
- **โหมด UI** ยังแสดง MessageBox เหมือนเดิม และ `SystemExit` / `KeyboardInterrupt` ยัง re-raise ทั้งสองโหมด (parametrize เพิ่ม argv scheduled แล้ว)
- **ImportError** ของ `uat_tracker.cli` (install เสีย) อยู่ใน `try` จึง log + box เช่นกัน
- **flush path (🟡 ข้อ 3 ของ review ก่อนหน้า)**: ค่า `REAL_EXCEL_DV` ตรงกับที่ COM คืนจริง (Formula1 ไม่มี `=` / quote, int / bool) -> `status_validation_ok` (`writer.py:644-653`) คืน `True` ทั้ง 3 ชีตทั้งแบบ `_TupleApp` (dynamic dispatch) และไม่มี `Delete` / `Add` / `set` ใน log ของ fake, `_dv_note` ว่าง — ประกอบกับผล manual ของ QA บน Excel จริง ถือว่าข้อ 3 ปิดได้
- **ข้อมูลจริง**: grep diff ไม่พบอีเมล / ชื่อองค์กร / ชื่อคน / path ส่วนตัว — ใช้ `Sample App`, `p002`, `C:/x/config.toml`, `C:/a b/...` เท่านั้น
- **Scope**: แก้เฉพาะ `packaging/planning_progress.py` ตามที่ T50 ระบุ ไม่แตะ `cli.py` / `logs.py` / scheduler; `docs/tasks.md` T50 ตรงกับโค้ด

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [packaging/planning_progress.py:67-73, :85 ร่วมกับ src/uat_tracker/cli.py:135-137] **scheduled run ที่ล้มก่อน `logs.setup` หายเงียบ ไม่มีทั้ง MessageBox และ log** — ใน `cli.main` ลำดับคือ `load_config(args.config)` (`:135`) แล้วค่อย `logs.setup(...)` (`:137`) สถานการณ์จริง: ผู้ใช้ย้าย / เปลี่ยนชื่อโฟลเดอร์ exe หรือลบ `config.toml` (scheduler เก็บ path แบบ absolute) -> `FileNotFoundError`; แก้ `config.toml` แล้ว TOML พัง (เช่น copy `[alerts]` ซ้ำตามที่ review 2026-12-04 (3) เตือน) -> `TOMLDecodeError`; `date_window_start > date_window_end` -> `ValueError`; หรือ `logs.setup` เองล้ม (สร้างโฟลเดอร์ `logs` ไม่ได้) — ทั้งหมดนี้ logger `uat_tracker` ยังไม่มี handler -> ไป `lastResort` -> `sys.stderr is None` -> ข้อความหาย และเพราะ `--scheduled` จึงไม่มี MessageBox ด้วย ผลคือ alert รายวัน / รายงานรายสัปดาห์หยุดทุกวันโดยไม่มีร่องรอยนอกจาก "Last Run Result 0x1" ใน Task Scheduler (ก่อน T50 อย่างน้อยยังมีกล่อง error) — test `test_t50_no_log_setup_and_no_console_never_raises` assert แค่ "ไม่ raise" จึงยืนยันพฤติกรรมเงียบนี้ไว้ — แนวทางแก้: ใน `log_uncaught` (หรือใน `main` เมื่อ `is_scheduled`) ถ้า logger `uat_tracker` ยังไม่มี handler ให้ fallback เรียก `logs.setup(DEFAULT_DATA_DIR, "jobs")` (หรือเขียนลง `<โฟลเดอร์ exe>\logs\jobs.log`) ภายใน `try` ก่อน `critical(...)` แล้วเพิ่ม test ที่ assert ว่ามีไฟล์ log พร้อม traceback เมื่อ `cli.main` ล้มก่อน setup (เช่น `load_config` ของ path ที่ไม่มี)
- [tests/test_launch_exe.py, src/uat_tracker/ui/app.py `create_shortcut`] **🟡 ข้อ 3 ของ "Code Review — 2026-12-03" ยังค้าง** — T50 ปิดเฉพาะข้อ 1-2; ยังไม่มี test ของ `create_shortcut` ทั้งสองโหมด (grep `create_shortcut` / `TargetPath` / `Arguments` ใน `tests/` ไม่พบ) จึงไม่มีอะไรกันถดถอยของสูตร `-m uat_tracker --config "<abs>" ui` (ไม่ frozen) และ `--config "<abs>" ui` + `TargetPath` = exe (frozen) — แนวทางแก้: เพิ่ม test ด้วย fake `win32com.client.Dispatch` ตามที่ review เดิมเสนอ หรือบันทึกใน `docs/tasks.md` ว่าเลื่อนออกไปโดยหัวหน้า / ผู้ใช้รับทราบ

## 🟢 Suggestion (ทางเลือก)
- [tests/test_status_dropdown.py:1093-1113] docstring บอก "no save for the DV" แต่ test ไม่ได้ assert จำนวน `book.saved` และเรียก `ensure_status_validation` ตรง ๆ แทนการผ่าน `write_workbook` (flush จริง) — ผลลัพธ์ยังถูกต้องเพราะไม่มี `Add` / `Delete` แต่ถ้าต้องการให้ตรงชื่อ "flush path" อาจเรียก `W.write_workbook(...)` กับ `ComBook` แล้ว assert `report.status_dv_set == []` และข้อความ log ของ sync ไม่มี "Status drop-down"
- [packaging/planning_progress.py:62-64] `is_scheduled` เทียบ token ตรงตัว ขณะที่ argparse ยอมคำย่อ (`--sched`) — scheduler ไม่เคยสร้างแบบนั้น จึงไม่กระทบการใช้งานจริง ถ้าต้องการให้สอดคล้องกับ cli 100% ให้ระบุ docstring ว่ารองรับเฉพาะรูปแบบที่ `scheduler._cmd` สร้าง
- [packaging/planning_progress.py:70] `import logging` ภายในฟังก์ชัน — เป็น stdlib ไม่มีทาง import ล้ม ย้ายไปบนสุดของไฟล์ได้ตาม PEP 8 (ยังคง `try` ไว้สำหรับ handler)
- [packaging/planning_progress.py:71] ข้อความ log ไม่บอกว่าเป็นคำสั่งอะไร (`run-daily` / `run-weekly` / `ui`) — ก่อน `logs.set_project` บรรทัดจะเป็น `[-]` อาจเติมชื่อคำสั่ง เช่น `critical("Uncaught error (%s)", cmd, exc_info=True)` (หลีกเลี่ยงการ log path config เต็มเพื่อไม่ให้ชื่อโฟลเดอร์ OneDrive ขององค์กรไปอยู่ใน log ที่อาจถูกแนบส่งต่อ)

---

# Code Review — 2026-12-09

ขอบเขต: uncommitted changes เทียบ HEAD `6ebc182` — T53–T56 (cleanup: test ล้าสมัย 7 ตัว, `scheduler._schtasks` + `CREATE_NO_WINDOW`, `build.ps1`, `requirements-build.txt`, README) และ T60–T68 (date window ต่อโปรเจกต์: `services/date_window.py` ใหม่, `projects.py`, `migrate_multi.py`, `edits.py`, `items.py`, `resolve.py`, `ui/i18n.py`, `ui/dialogs.py`, screens conflicts/defects/history/settings, `config.full.example.toml`, test ใหม่ 4 ไฟล์)
อ้างอิง: `docs/spec.md` section "2026-12-09 — Change request: ช่วงวันที่ของโปรเจกต์ (date window)" (section PostgreSQL ที่ตามมายกเลิกแล้ว ไม่ตรวจ), `docs/design.md` section เดียวกัน
รัน test: `tests/test_date_window.py`, `tests/test_date_window_qa.py`, `tests/test_scheduler_no_window.py`, `tests/test_build_script.py`, `tests/test_delete_project.py` — 123 passed (QA รันทั้งชุดแล้ว 1498 passed / 0 failed)

## สรุป
**ผ่าน** — 🔴 0, 🟡 2, 🟢 7

สิ่งที่ตรวจแล้วถูกต้อง:
- **backfill ใน `open_app_db`** (`projects.py:135-141`, `date_window.py:806-827`): SELECT แรกนอก transaction ใช้แค่ตัดสินว่าต้องเขียนไหม (ไม่มีงาน -> ไม่เปิด write transaction เลย จึงไม่แย่ง lock ตอน startup ปกติ) แล้ว **query ซ้ำภายใน `BEGIN IMMEDIATE`** — ถ้า UI กับ scheduled job / CLI เปิด `app.db` พร้อมกัน ตัวที่สองรอ busy_timeout (10s, WAL) แล้วเห็นว่าไม่มีแถว NULL เหลือ จึงไม่มี event ซ้ำ (idempotent ภายใต้ concurrency จริง ไม่ใช่แค่รันซ้ำทีละรอบ); error ใด ๆ ใน body ถูก ROLLBACK โดย `AppDb.transaction` แล้ว `open_app_db` log warning และเปิดต่อได้ — `project_config` ยัง fallback เป็นค่า config เหมือนเดิม จึงพฤติกรรมไม่ต่างจากก่อนงานนี้; ทุกจุดที่เปิด `app.db` ผ่าน `open_app_db` (CLI `_pick_project`, `cli_project.handle`, `ui/app.py`, `ui/projects.py`, migrate) ยกเว้น `SqliteRepository` ที่แค่ `AppDb(...).close()` เพื่อสร้าง schema ซึ่งไม่ต้อง backfill — มี test `test_every_app_db_opener_goes_through_open_app_db` กันไว้
- `_new_project` / `migrate_multi` ใส่ `window_start/end` ใน `insert_project` ภายใน transaction เดียวกัน (W-1); migrate ใช้ `base.window_*` = ค่าที่ข้อมูลเดิมใช้อยู่ (AC-W8); Create ไม่อ่าน `[rules]` (Q2) — `window_from_dates` ไม่รับ `base`
- สูตร: `_shift` ใช้ divmod บนเดือนรวม ข้ามปีถูก, `month_end` ใช้ `calendar.monthrange` (ก.พ. / ปีอธิกสุรทิน), `_rank` = `max(1, ceil(p*n/100))` แบบ integer ล้วน (test เทียบกับ ceil จริงทุก n); `dates_in_workbook` อ่านบน copy ใน `TemporaryDirectory`, ใช้ normalizer ตัวเดียวกับ import จึงไม่นับ ambiguous / bad / นอก SANITY (`1/4/1900`), history เป็น tuple ของ ISO string ถูกต้อง; อ่านล้มเหลว -> fallback สูตร Create + log (ไม่ทำให้ import ล้ม)
- **error subclassing**: `OutsideWindowEditError(OutsideWindow, EditError)` / `OutsideWindowResolveError(OutsideWindow, ResolveError)` — MRO ถูก (`super().__init__(msg)` ไปถึง `Exception`), `str(exc)` เป็นอังกฤษไม่มี `config.toml`; ทุก `except EditError` เดิม (`daily_job.py:186`, `cli_sync.py:150`, dialogs, screens) ยังจับได้; `_resolve_error` เก็บข้อมูล window ไว้ตอน re-wrap ใน `resolve_conflict` และใช้ `from exc`; ทุก UI call site ที่ error นอก window โผล่ได้ (UpdateDialog, AddTask/AddApplication/Defect dialogs, defects status, history restore, conflicts 2 จุด) เปลี่ยนเป็น `error_text(exc)` ครบ — error อื่นยังได้ `str(exc)` เหมือนเดิม
- `check_in_window` ค่าว่างผ่าน, เทียบ ISO string แบบเดิม — ไม่มีการเปลี่ยนพฤติกรรมเมื่อ window ไม่เปลี่ยน (เดิม items.py ไม่มี hint `config.toml` ตอนนี้ข้อความเหมือนกัน 3 จุดตาม W-5)
- **Settings reread (W-6) thread safety**: `job()` ใช้แค่ `cfg` (frozen dataclass) + `editor` (str) ที่ capture บน UI thread, เปิด `SqliteRepository` ของ thread ตัวเองผ่าน `project_repo`, ถือ `sync_locked` ระหว่าง `run_import`; `done` / `failed` รันบน UI thread ผ่าน signal ของ `Job`; `restart_sync()` เรียกบน UI thread หลัง `reload_cfg()` จึง SyncThread ใหม่ได้ window ใหม่; window ไม่เปลี่ยน -> ไม่ reread / ไม่ restart (AC-W20 มี test monkeypatch ทั้ง `run_import` และ `SyncService.pull`)
- i18n: 3 key มีครบ EN/TH placeholder ตรงกัน (test ตรวจ), วันที่แสดงผ่าน `fmt` (DD-Mon-YYYY), ชื่อ field ผ่าน `field_label` (แปลตามภาษา)
- T53: การแก้ test เดิมเป็นไปตามพฤติกรรมที่อนุมัติแล้ว (migration ล่าสุดคำนวณจากไฟล์แทน hard-code `2`, ลำดับคอลัมน์ Test Progress, `getOpenFileNames`) — ยังคง assert จริงทุกตัว ไม่มีการลด assertion; T56 test ผ่าน `write_workbook` จริงและ assert `saved == 1`, `closed == 1` แล้ว (ปิด 🟢 ของ review 2026-12-08)
- T54: ทุก `subprocess.run` ของ schtasks ผ่าน `_schtasks` (`getattr(..., 0)` ปลอดภัยนอก Windows); T55: `build.ps1` ยัง ASCII ล้วน, ไม่ติดตั้ง package เอง, `-File` + `.Count -ne 1` กัน read-me ผิดไฟล์, pin `pyinstaller==6.22.3` ตรงกับที่ติดตั้งใน venv build จริง
- **ความเป็นส่วนตัว**: grep diff + ไฟล์ใหม่ ไม่พบชื่อบริษัท / อีเมลจริง / ชื่อคน / path ส่วนตัว — ใช้ `<Company>`, `Contoso`, `pmo@example.com`, `Tester One` เท่านั้น
- Scope: ตรง W-1..W-8; ไม่มีปุ่ม "คำนวณใหม่", ไม่แตะสิทธิ์ `set_window`, ไม่แตะกติกา parse วันที่

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [src/uat_tracker/ui/screens/settings.py:419-433 ร่วมกับ src/uat_tracker/services/sync.py:73-81, :321-330] **reread หลังเปลี่ยน window ชน `SyncBusy` แล้วไม่มีทางสั่งอ่านใหม่จาก UI** — `_reread_after_window` เรียก `app.restart_sync()` *ก่อน* เริ่ม job; SyncThread ใหม่เข้า loop ทันทีและเรียก `flush()` ทุก 1 วินาทีซึ่งถือ `sync.lock` (ถ้ามี pending write ที่ครบเวลา `_flush` จะ pull + เขียนผ่าน COM ถือ lock หลายวินาที) ส่วน `file_lock` เป็น non-blocking (`LK_NBLCK`) — ถ้า job ของ worker ขอ lock ตอนนั้น (หรือ daily job กำลังรัน) จะได้ `SyncBusy` -> แสดง `sync.busy_retry` "ลองใหม่อีกสักครู่" แต่การกด Save อีกครั้งไม่ reread เพราะ window เท่าเดิมแล้ว (`window_changed=False`), ปุ่ม "Import from Excel" มีเฉพาะตอน paused และ sync ไม่อ่านเพราะ sha ไฟล์ไม่เปลี่ยน — ผลคือวันที่ที่ควรกลับมายังเป็น `NULL` + review `out_of_window` ค้าง จนกว่าจะมีคนแก้ไฟล์ Excel (สิ่งที่ W-6 / US-4 ตั้งใจแก้) ข้อมูลไม่เสียหายจึงไม่ใช่ 🔴 — test `test_settings_save_reread_busy_shows_error_window_kept` ยืนยันแค่ว่าแสดง error — แนวทางแก้ (เลือกอย่างใดอย่างหนึ่ง): (ก) ทำ reread ก่อนแล้วค่อย `restart_sync()` ใน `done`/`failed` (stop sync เก่าก่อน job), (ข) ใน `job` retry ขอ lock สั้น ๆ (เช่น 5 ครั้ง ห่าง 1s) ก่อนยอมแพ้, หรือ (ค) เมื่อ reread ไม่สำเร็จ ให้ทำเครื่องหมายว่าต้องอ่านใหม่ (เช่น setting `sync.force_pull` ที่ `SyncService.pull` ตรวจแล้ว `force=True` ครั้งเดียว) เพื่อให้ sync รอบถัดไปอ่านด้วย window ใหม่เอง และปรับข้อความ error ให้ไม่บอก "ลองใหม่" ถ้าลองใหม่ไม่ได้ผล
- [src/uat_tracker/ui/i18n.py:554-557] **ข้อความ TH ชี้ไป "Settings > โปรเจกต์" แต่เมนูภาษาไทยชื่อ "ตั้งค่า"** (`nav.settings` = `("Settings", "ตั้งค่า")` บรรทัด 17) — ผู้ใช้ UI ภาษาไทยจะไม่เห็นคำว่า "Settings" ในเมนู ขัดกับเป้าของ US-3 ("บอกว่าแก้ที่ไหนในแอป") ส่วน AC-W16 บังคับให้ TH มีคำว่า `Settings` — แนวทางแก้ที่ผ่านทั้งสองข้อ: `... แก้ช่วงวันที่ได้ที่ ตั้งค่า (Settings) > โปรเจกต์` (หรืออ้าง `t("nav.settings")` ผ่าน placeholder) แล้วอัปเดต test ภาษา TH

## 🟢 Suggestion (ทางเลือก)
- [src/uat_tracker/services/projects.py:135-141 ร่วมกับ src/uat_tracker/storage/app_db.py:36-44] ถ้า `COMMIT` ใน `AppDb.transaction` เองล้ม (เช่น disk I/O error) จะไม่มี ROLLBACK (except ครอบแค่ body) — ก่อนงานนี้ error ลอยขึ้นไปหยุดโปรแกรม แต่ตอนนี้ `open_app_db` กลืน exception แล้วคืน connection ที่ยังค้างใน transaction ทำให้ `transaction()` ครั้งถัดไป (create / set_window) ล้มด้วย "cannot start a transaction within a transaction" — โอกาสเกิดต่ำมาก (WAL + `BEGIN IMMEDIATE`) แก้ได้ด้วย `if appdb.conn.in_transaction: appdb.conn.execute("ROLLBACK")` ใน except ของ `open_app_db`
- [src/uat_tracker/services/date_window.py:819-820] เติมเฉพาะคอลัมน์ที่ว่าง: ถ้ามีแถวที่ `window_start` ถูกตั้งแต่ `window_end` เป็น NULL (หรือกลับกัน) และค่าที่มีอยู่เลยค่า config อีกฝั่ง จะได้ `start > end` ลง DB โดยไม่ตรวจ (ทุกวันที่กลายเป็นนอก window) — `set_window` ตั้งคู่เสมอจึงแทบไม่เกิด อาจเพิ่ม guard: ถ้า `ws > we` ให้ใช้คู่ของ config ทั้งคู่
- [src/uat_tracker/ui/screens/settings.py:391-412] `set_window` commit ก่อน `save_settings` — ถ้า `save_settings` raise (`PermissionDenied`) window ถูกบันทึกแล้วแต่ return ก่อน `reload_cfg` / restart / reread ทำให้ sync ที่รันอยู่ยังใช้ window เก่า (อาการ B2) จนเปิดโปรเจกต์ใหม่ — พิจารณาย้าย `set_window` ไปหลัง `save_settings` หรือทำ restart/reread แม้ขั้นหลังล้ม
- [src/uat_tracker/ui/app.py:121-131 (ถูกเรียกใหม่จาก settings.py:421)] `restart_sync` -> `SyncThread.stop()` -> `wait(10000)` บน UI thread อาจค้างหน้าจอได้ถึง 10s ถ้า sync กำลังเขียน Excel อยู่ (pattern เดิมจาก Import / Clear แต่ตอนนี้เกิดบ่อยขึ้นทุกครั้งที่เปลี่ยน window) — ถ้าแก้ 🟡 ข้อ 1 ด้วยแนวทาง (ก) ให้ย้าย stop ไปไว้ใน worker ด้วย
- [src/uat_tracker/services/projects.py:316-320] โปรเจกต์ใหม่ไม่มี `project_event` action `"window"` สำหรับค่าเริ่มต้นที่คำนวณให้ (มีแค่ `created` / `imported`) — ประวัติไม่บอกว่า window เริ่มต้นมาจากข้อมูลหรือสูตร Create; อาจต่อท้าย detail เช่น `; window 2027-01-01 .. 2028-06-30 (from 154 dates)` (spec ไม่บังคับ)
- [src/uat_tracker/services/date_window.py:777-801] import โปรเจกต์อ่าน workbook สองรอบ (คำนวณ window + import ครั้งแรก) — ไฟล์ใหญ่บน OneDrive จะช้าขึ้นเท่าตัว ยอมรับได้ตอนนี้; ถ้าเป็นปัญหาค่อย cache ผล `read_sheets`
- [src/uat_tracker/services/date_window.py:839] `OutsideWindow.__init__` รับ 4 argument แต่ `self.args == (message,)` — `pickle`/`copy` ของ exception นี้จะล้ม (`__reduce__` เรียก `cls(*args)`) ปัจจุบันไม่มีจุดไหน pickle (Qt signal ส่ง object ตรง) ถ้าอนาคตใช้ multiprocessing ให้เพิ่ม `__reduce__`

---

# Code Review — 2026-12-11

ขอบเขต: uncommitted changes เทียบ HEAD `15a97aa` — Round 23 (T86–T96) + follow-ups T99–T101
- repo นี้: `services/connector_groups.py` (ใหม่), `services/connector_handoff.py`, `storage/app_db.py` + `migrations_app/005_connector_group.sql` (ใหม่), `ui/connector_dialog.py` (ใหม่), `ui/screens/test_progress.py`, `ui/screens/settings.py`, `ui/main_window.py`, `ui/context.py`, `ui/i18n.py`, `README.md`, tests ใหม่ (`test_connector_groups.py`, `test_ui_connector_group.py`, `test_followups_t99_t100.py`, `test_sync_b2.py`) + `test_connector_handoff.py` (เฉพาะ `CONN_KEYS`) — ไม่ตรวจ `run.ps1` (ผู้ใช้แก้เอง) และการตัด docs
- repo Database Connector (`<CONN>`): `handoff_protocol.py`, `database_connect_gui.py` (ส่วน handoff + `load_profile_data` + `select_target`/`refresh_scripts`), tests ที่ปรับ 4 ไฟล์ + ใหม่ `test_handoff_group.py`, `test_handoff_group_qa.py` (ไม่ได้เปิด `db_profiles.json`)
อ้างอิง: `docs/spec.md` / `docs/design.md` section "2026-12-11 — Round 23", `docs/tasks.md` T86–T101
รัน test: repo นี้ — test ที่เกี่ยวข้อง 7 ไฟล์ (connector_groups, ui_connector_group, connector_handoff, ui_connector, ui_connector_qa, followups_t99_t100, sync_b2) 393 passed (มี DeprecationWarning 57 ครั้ง ดู 🟢 ข้อ 1); `<CONN>` — `py -3.12 -m unittest discover -s tests -p "test_handoff*.py"` 230 tests OK (หมายเหตุ: `py` ตัว default ของเครื่อง (3.15) ไม่มี sqlalchemy ทำให้ test GUI import ไม่ได้ ต้องใช้ 3.12 — ไม่ใช่บั๊กของโค้ด)
รับทราบ/ยอมรับแล้ว (ไม่นับเป็นปัญหา): ACK `busy` สำหรับสลับ profile ไม่สำเร็จ, field ค้างบางส่วนเมื่อ load ล้มกลางทาง, scheduler test ล้มเฉพาะ path `.venv` ยาว

## สรุป
**ผ่าน** — 🔴 0, 🟡 2, 🟢 7

สิ่งที่ตรวจแล้วถูกต้อง:
- **ความปลอดภัย handoff (AC-G3/G24, B)**: `encode_request` group-only = 4 key (`version`, `request_id`, `profile_name`, `group_name`) ไม่มี key `script_name` เลย; แบบมี script ยังสร้าง dict ลำดับเดิม + `separators`/`ensure_ascii` เดิม จึงเหมือน Round 22 ทุก byte; ไม่มี SQL / credential / คำสั่ง run; `hand_off` / pipe / owner check / timeouts / log 1 บรรทัดไม่ถูกแตะ; `connector_groups.read_groups` อ่านด้วย `read_bytes()` อย่างเดียว (ไม่เปิดแบบเขียน, ไม่แตะ mtime), เก็บแค่ `profile`/`name`/จำนวน script, ไม่ log อะไร, จับ `OSError` / `UnicodeDecodeError` / `ValueError` / `RecursionError` ครบ ไม่ raise; ข้อความ dialog / ผลลัพธ์ไม่มี path หรือเนื้อหาไฟล์; `_connector_failed` ไม่ใช้ `str(exc)`
- **Thread-safety ฝั่ง Qt**: `_send` อ่าน path จาก `app.db` บน UI thread แล้วส่งเข้า lambda เป็นค่า (`target` frozen dataclass + `Path`) — worker ไม่แตะ `AppDb` (sqlite connection ของ UI thread) หรือ widget; `_connector_done/_failed` รันบน UI thread ผ่าน signal ของ `Job`; dialog อ่านไฟล์บน UI thread (R7 ยอมรับแล้ว)
- **Thread-safety ฝั่ง Tk**: การสลับ profile / เลือก group ทำใน `_drain_handoff` (main-thread poll) เท่านั้น; pipe worker ไม่แตะ Tk; `_handoff_may_apply()` (commit) ถูกเช็ก *ก่อน* การเปลี่ยน UI ครั้งแรกรวมถึงการสลับ profile; `_handoff_ui_blocked()` ใช้ `_is_busy()` ตัวเดียวกับ `_block_if_busy` ใน `on_profile_selected` จึงไม่มีทางที่ `on_profile_selected` จะปฏิเสธเงียบ ๆ หลังผ่าน gate; `connect_database` เป็น synchronous บน main thread จึงไม่มีกรณี handoff แทรกกลาง connect; `_handoff_switching` ถูก reset ใน `finally`
- **ไม่มีอะไรรันอัตโนมัติ**: `_handoff_switch_profile` เรียกแค่ `profile_combo.set` + `on_profile_selected` (load fields + `_reset_profile_session_state`) ไม่มี connect / execute; `select_target(..., None)` -> `refresh_scripts(select_none=True)` ไม่ `selection_set` script, preview ว่าง, `update_buttons()` ทำให้ Run Script disabled; test EXECUTION_METHODS spy ยังผ่าน
- **Protocol (AC-G27/G28)**: `REQUIRED_FIELDS` 4 field ใช้เฉพาะ `missing_field`, allowlist/forbidden เดิม; `script_name` ที่มี key แต่เป็น `null` / ว่าง / ไม่ใช่ str -> `invalid`; `resolve_handoff_target` ตรวจชื่อ -> `profile_name not in known_profiles` (`profile_unknown`) -> group/script exact ใน profile ที่ขอ, ไม่แก้ `groups`, `switch_profile = profile != current`; test เดิมที่ขัด spec ถูกปรับเฉพาะจุด (เปลี่ยนเป็น profile ที่ไม่รู้จัก) ไม่มีการลบ assertion
- **T101**: `load_profile_data` ระหว่าง handoff log แค่ `type(e).__name__` (ไม่มี `str(e)` ที่อาจมี host/user) ไม่ขึ้น messagebox (ไม่ block main thread ระหว่างที่ worker รอ ACK); ไม่สำเร็จ -> คืน combo เป็น `_active_profile` เดิม + ACK `busy` + note คงที่
- **Storage (AC-G14..G18)**: migration 005 `CREATE TABLE IF NOT EXISTS` ใน `BEGIN/COMMIT` ของ `_migrate` เดิม, upsert `ON CONFLICT(app_key)`, ค่าไม่ trim; key = `lookup_key(application)` ทั้งตอนอ่านและเขียน; path อยู่ใน `settings` เดิม; ไม่มีการเขียน `tracker.db` / Excel / `config.toml`
- **UI flow (AC-G19..G26)**: ปุ่ม enabled ทุก role เมื่อมี application; ไม่มี appdb -> พฤติกรรม Round 22; `_pick_and_send` Cancel/ไม่มี selection -> ไม่เขียนไม่ส่ง; OK -> บันทึก -> `_update_conn_btn` -> ส่ง group-only ครั้งเดียว; Change group จาก config fallback ส่ง `current` ของ config เพื่อ pre-select; `GroupPickerDialog.selected()` นับเฉพาะเมื่อ edit text = ชื่อ item ปัจจุบัน และ `set_filter` คืนข้อความที่พิมพ์หลัง proxy เปลี่ยน current index (กัน Qt เขียนทับข้อความ)
- **T100**: `_can_own_sync` คำนวณครั้งเดียว — โหมด project (AppController เป็นเจ้าของ sync) `restart_sync` ไม่ทำอะไร; path ไม่เปลี่ยน -> ไม่ restart (AC-12); `reload_cfg()` ก่อน restart จึง SyncThread ใหม่ได้ `excel_path` ใหม่; `closeEvent` ยังหยุด thread ตัวใหม่ได้ (`_owns_sync`)
- i18n: key ใหม่ครบ EN/TH และ placeholder ตรงกัน (test), `tp.conn_line_group` ตรงตามตัว AC-G25; README อธิบาย per PC, ตำแหน่ง `script_groups.json`, การสลับ profile และ `[[connector.mapping]]` เป็นทางเลือกเดิม (AC-G31)
- **ความเป็นส่วนตัว**: tests / README / ไฟล์ใหม่ใช้ชื่อสมมติ (`FAKE_*`, `example.com`, `Tester One`) ไม่พบชื่อบริษัท / อีเมลจริง / path ส่วนตัว; test ฝั่ง Connector ใช้ `saved_profiles` ปลอมใน memory ไม่อ่าน `db_profiles.json`
- Scope: ตรง A1–A7 / C1–C2 + T99–T101; ไม่มีหน้าจัดการ mapping, ไม่ค้นหา exe, ไม่เขียน `script_groups.json`

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- [src/uat_tracker/ui/main_window.py:207-217 (เรียกจาก ui/screens/settings.py:415-416)] **`restart_sync` ทิ้ง reference ของ SyncThread ที่อาจยังทำงานอยู่ — ขัดกฎ B5 AC-27 / AC-35** ("ทุกเส้นทางที่หยุด sync ... และการ restart ของ B2 ... ไม่มีเส้นทางใดตั้ง reference เป็น `None` โดยไม่ย้ายไปเก็บที่อื่นก่อน"; spec B1–B5 ข้อจำกัดระบุว่า restart ของ B2 ต้องผ่าน AC-27/35) — `SyncThread.stop()` = `stop_event.set()` + `wait(10000)` แล้วบรรทัด 214 ตั้ง `self.sync_thread = None` ทันทีไม่ว่า `wait` จะหมดเวลาหรือไม่ สถานการณ์จริง: ผู้ใช้โหมด single-file เปลี่ยน Excel path ระหว่างที่ sync กำลัง flush ผ่าน COM แล้ว Excel busy (`com_call` retry ได้ถึง ~30s และ stop event ไม่ถูกส่งเข้า `com_call` เพราะ B5 AC-33 ยังไม่ได้ทำ) -> `wait` หมด 10s -> PySide ทำลาย QThread ที่ยังรัน -> `qFatal "QThread: Destroyed while thread is still running"` แอปปิดทันทีและอาจทิ้ง EXCEL.EXE ซ่อนค้างถือไฟล์ (อาการ B5 เดิม); ระหว่างนั้น UI ค้างได้ถึง 10s; และถ้า thread เก่ายังอยู่ ตัวเก่ากับตัวใหม่ทำงานพร้อมกัน (serialize ด้วย `sync.lock` ใน `data_dir` แต่ flush ที่ค้างของตัวเก่ายังเขียนลง P1 หลังกด Save — ขัด AC-10 "P1 ไม่ถูกเขียนหลังการเปลี่ยน" เฉพาะกรณี timeout) — คิวยังอยู่ใน `tracker.db` จึงไม่ถึงขั้นข้อมูลเสียหาย และเป็น pattern เดียวกับ `AppController.restart_sync` (`ui/app.py:121-131`) ที่ค้างมาตั้งแต่ B5 ไม่ถูก implement จึงจัดเป็น 🟡 — แนวทางแก้ขั้นต่ำ (ไม่ต้องทำ B5 ทั้งชุด): ก่อนตั้ง `None` ถ้า `self.sync_thread.isRunning()` ให้ย้ายไปเก็บใน list เช่น `self._retiring` แล้ว `finished.connect(lambda t=th: self._retiring.remove(t))` (+ `deleteLater`) และไม่ start ตัวใหม่จนกว่าตัวเก่าจบ (หรือแจ้ง `sync.busy_retry`); ใช้ helper เดียวกันกับ `AppController` และเพิ่ม test thread ปลอมที่ block ตาม AC-27 — ถ้าเลือกไม่แก้รอบนี้ ให้จดเป็น known risk ใน tasks (QA บันทึกไว้แล้วใน T100) และเปิด task B5 ต่อ
- [`<CONN>`/database_connect_gui.py:11810-11815 (ผ่าน `_handoff_switch_profile` :15133-15149)] **ผลข้างเคียงของการสลับ profile ที่ spec/README ไม่ได้บอก: SQL ในช่อง editor หลักถูกเขียนทับเงียบ ๆ** — `load_profile_data` ทำ `sql_context.delete(1.0, END)` แล้วใส่ `sql_query` ของ profile ใหม่ (ถ้ามีใน profile) สถานการณ์จริง: ผู้ใช้กำลังแก้ SQL ยาวใน Connector (ยังไม่บันทึก, profile A, ไม่มีงานรันจึงไม่ `busy`) แล้วเพื่อนร่วมงาน/ตัวเองกดปุ่มใน Planning Progress ของ application ที่ผูก group ใน profile B -> SQL ที่พิมพ์ค้างหายโดยไม่มีการถาม (นอกจาก connection ที่ปิด และ Excel/parameter ที่ spec D23-6 ระบุไว้) — พฤติกรรมเดียวกับการสลับด้วยมือ (ตามที่ spec อนุมัติ "ใช้ขั้นตอนเดิม") จึงไม่ใช่บั๊กตาม spec แต่ผู้ใช้อนุมัติ D23-6 โดยรู้แค่เรื่อง connection + Excel/parameter — แนวทางแก้: อย่างน้อยเพิ่มใน README ("ข้อความ SQL ในช่องหลักของ Connector ถูกแทนด้วย SQL ของ profile ใหม่") + checklist T98 ข้อ 2 และ note log ของ Connector; ถ้าผู้ใช้ต้องการกันข้อมูลหาย ให้ถามผู้ใช้ก่อน (นอก spec) เช่นตอบ `busy` เมื่อ editor ถูกแก้ไขหลัง load ล่าสุด (`sql_context.edit_modified()`)

## 🟢 Suggestion (ทางเลือก)
- [src/uat_tracker/ui/connector_dialog.py:58-60] `QSortFilterProxyModel.invalidateFilter()` deprecated ใน PySide6 6.12 ที่ pin ไว้ (`requirements.lock`) — เกิด DeprecationWarning 57 ครั้งใน test (ถ้ารันด้วย `-W error::DeprecationWarning` test ของ dialog ล้ม 24 ตัว) ไม่มีผลต่อการทำงานภายใต้ `PySide6>=6.7,<7` — แนวทางแก้ที่รองรับทั้ง 6.7 และ 6.12:
  ```python
  def set_text(self, text: str) -> None:
      if hasattr(self, "beginFilterChange"):          # Qt >= 6.10
          self.beginFilterChange()
          self._text = text
          self.endFilterChange(QSortFilterProxyModel.Direction.Rows)
      else:
          self._text = text
          self.invalidateFilter()
  ```
- [src/uat_tracker/ui/screens/test_progress.py:312-319] `_send` ตั้ง `_conn_running = True` แล้วจึงเรียก `appdb.get_setting(...)` **นอก** `try` — ถ้า `app.db` ล็อกนานเกิน busy timeout (`sqlite3.OperationalError`) ปุ่มทั้งสองจะ disabled ค้างจนปิดหน้าจอ; ย้ายการคำนวณ `path` ขึ้นก่อนตั้ง flag หรือรวมเข้าใน `try` เดียวกัน
- [src/uat_tracker/ui/screens/test_progress.py:309 (`_pick_and_send` -> `appdb.set_connector_group`) และ ui/connector_dialog.py:167] เขียน `app.db` บน UI thread โดยไม่จับ `sqlite3.Error` — ถ้าล็อก (scheduled job เปิด `app.db` อยู่) exception หลุดออกจาก slot (log แล้วไม่มีข้อความบอกผู้ใช้) อาจห่อด้วย `error(self, t("conn.error"))`
- [`<CONN>`/database_connect_gui.py:15144-15146 ร่วมกับ :11817-11826] `switched` ดูแค่ `profile_combo.get()` และ `_active_profile` — ถ้า exception เกิดหลังบรรทัด 11817 (เช่น `update_jobs_list`) `load_profile_data` log "⚠ Failed to load profile" แต่ handoff ยังตอบ `ok` + "สลับเป็น Profile ... แล้ว" ข้อความใน log สองบรรทัดขัดกันเอง (โอกาสต่ำ) — อาจให้ `load_profile_data` คืน bool หรือตั้ง flag ใน except แล้วใช้ประกอบ `switched`
- [src/uat_tracker/ui/screens/test_progress.py:251-275, ui/connector_dialog.py:100] ชื่อ application (มาจากไฟล์ Excel ที่แชร์) และชื่อ group/profile แสดงใน `QLabel` / `QMessageBox` ที่เป็น `Qt.AutoText` — ชื่อที่ขึ้นต้นด้วย tag เช่น `<b>` จะถูก render เป็น rich text (ไม่ใช่ช่องโหว่จริงเพราะ Qt ไม่โหลด resource เครือข่าย แต่แสดงผิด) — pattern เดิมของแอป; ถ้าจะกันให้ `setTextFormat(Qt.PlainText)` ที่ `conn_info` และ label ใน dialog
- [src/uat_tracker/ui/screens/settings.py:386 ร่วมกับ :378-380] เทียบ path แบบ string: `QFileDialog` คืน `/` แต่ช่องแสดง `str(Path)` ที่เป็น `\` — เลือกไฟล์เดิมซ้ำผ่าน Browse… จะนับว่าเปลี่ยนและ restart sync (UI ค้างได้ถึง 10s ตาม 🟡 ข้อ 1) ทั้งที่เป็นไฟล์เดิม; เทียบด้วย `Path(excel) != cfg.excel_path` (หรือ `os.path.normcase(os.path.abspath(...))`)
- [src/uat_tracker/ui/context.py:23 / main_window.py:66] ชื่อ `ctx.restart_sync` (single-file, ไม่ทำอะไรในโหมด project) ซ้อนกับ `ctx.app.restart_sync` (โหมด project) อ่านแล้วสับสนว่าตัวไหนทำงานเมื่อใด — docstring ของ `Ctx.restart_sync` ควรบอกตรง ๆ ว่า "no-op เมื่อ AppController เป็นเจ้าของ sync"

---

# Code Review — 2026-12-14

ขอบเขต: uncommitted changes เทียบ HEAD `8e9e854` — Follow-ups 14-Dec T102–T105 (แก้ 🟡1 และ 🟢 ของ "Code Review — 2026-12-11")
- repo นี้: `ui/sync_shutdown.py` (ใหม่), `ui/app.py`, `ui/main_window.py`, `excel/writer.py` (`com_stop_event`), `ui/connector_dialog.py`, `ui/screens/test_progress.py`, `ui/screens/settings.py`, `ui/context.py`, `ui/i18n.py`, tests ใหม่ `test_followups_14dec.py`, `test_followups_14dec_t103.py` + ที่ปรับ `test_hardening.py`, `test_scheduler_no_window.py`, `test_followups_t99_t100.py`
- repo Database Connector (`<CONN>`): `database_connect_gui.py` (`load_profile_data`, `_handoff_switch_profile`, `_handoff_restore_profile`) + `tests/test_handoff_group.py`, `tests/test_handoff_group_qa.py` (ไม่ได้เปิด `db_profiles.json`)
อ้างอิง: spec B5 AC-27..AC-35 (`git show 15a97aa:docs/spec.md`), `docs/design.md` หมายเหตุ T105, `docs/tasks.md` T102–T105
รัน test: repo นี้ — 6 ไฟล์ที่เกี่ยวข้อง (14dec, 14dec_t103, t99_t100, hardening, scheduler_no_window, ui_connector_group) ด้วย `-W error::DeprecationWarning` 182 passed (DeprecationWarning ของ `invalidateFilter` หายแล้ว); `<CONN>` — `py -3.12 -m unittest discover -s tests -p "test_handoff*.py"` 242 tests: ผ่านทั้งหมดในรอบหนึ่ง แต่มีรอบที่ error 1 ข้อใน teardown ของ `test_handoff_e2e` (ไฟล์ที่ไม่ได้แก้ ดู 🟢 ข้อ 7)
รับทราบ/ไม่นับ: `update_jobs_list` นอก try ใน `on_profile_selected` (~11737) ของ Connector (pre-existing — exception จากจุดนี้หลุดออกจาก `_handoff_switch_profile` ก่อนถึง `_handoff_restore_profile`), SQL ใน editor ถูกแทนตอนสลับ profile (🟡2 ของรอบ 12-11 ยังเป็นเรื่องที่ผู้ใช้ต้องตัดสินใจ)

## สรุป
**ผ่าน** — 🔴 0, 🟡 0, 🟢 8

สิ่งที่ตรวจแล้วถูกต้อง:
- **ไม่ทิ้ง QThread ที่ยังรัน (AC-27/28/35)**: ทุกเส้นทางที่หยุด sync (`AppController.restart_sync` / `_close_current` / `quit`, `MainWindow.restart_sync` / `closeEvent` เมื่อ `_owns_sync`) ผ่าน `retire()` ก่อนตั้ง `None` — `retire` เรียก `stop()` แล้ว `keep()` เก็บไว้ใน `RetiredSyncThreads` ถ้ายัง `isRunning()`; `finished` -> `_on_finished` (QObject ของ UI thread -> queued connection, รันบน UI thread) -> นำออกจาก list + `deleteLater()` + `released`; กรณีจบระหว่าง `keep()` มีการเช็กซ้ำหลัง connect; `MainWindow.closeEvent` ในโหมด project ไม่แตะ thread ของ controller (`_owns_sync` False); `win.sync_thread` ถูกอัปเดตเป็น `None` ตอน restart จึงไม่มีใครเรียก method ของ thread ที่ถูก `deleteLater` แล้ว (`_status` แค่เช็ก `is None`)
- **Deferred start ครั้งเดียว**: restart ระหว่างที่ thread เก่ายังรัน -> `_start_pending`; `_start_when_idle` เริ่มเมื่อ `retired.threads()` ว่างทั้งหมด (ไม่ใช่แค่ตัวแรกที่จบ), ล้าง flag ก่อน start, ไม่ start ถ้ามี `sync_thread` แล้ว / `ctx` เป็น None / กำลัง quit; `_close_current` / `quit` / `closeEvent` ล้าง flag; `_start_project_sync` ประเมิน `file_missing` / `S_PAUSED` / `ctx.cfg` ตอน start จริง (ได้ค่าล่าสุด เช่น Clear project ที่ตั้ง paused)
- **ปิดแอป (AC-29..32)**: ไม่มี thread รัน -> `QApplication.quit()` ทันทีไม่มีหน้าต่าง; มี -> `retire(..., 0)` ไม่ block UI + `QuitWaitDialog` poll 200 ms, ปิดเองแล้ว quit เมื่อทุก thread จบ; Esc / ปุ่ม X ไม่ปิดหน้าต่าง; ปุ่ม Force โผล่หลัง `QUIT_FORCE_AFTER_S = 15`; `os._exit` อยู่ที่ `_exit_now` จุดเดียวใน `src/` และเรียกจาก `_force` (คลิกปุ่มของผู้ใช้) เท่านั้น ก่อนหน้านั้น log WARNING (RotatingFileHandler flush ทุก record จึงถึงไฟล์ก่อน `os._exit`); dialog แบบไม่มี parent มี `WA_QuitOnClose` จึงกัน quitOnLastWindowClosed ระหว่างรอ; ข้อความ i18n ครบ EN/TH
- **`com_stop_event` (AC-33/34)**: ใช้ `threading.local` + context manager คืนค่าเดิมใน `finally`; ติดตั้งภายใน `SyncThread.run` (worker thread) จึงไม่กระทบ flush บน UI thread ใน `_close_current` หรือ thread อื่น; เช็กเฉพาะเมื่อ error เป็น busy (error อื่นยัง raise ตามเดิม) ทั้งก่อน sleep และหลัง sleep; ได้ `WorkbookBusy` -> `_flush` -> `_retry` (สถานะ `pending`, ไม่ `failed`) และ `write_workbook` ปิด book ใน `finally`; `ComWorkbook.close()` ไม่ผ่าน `com_call` จึงยังพยายาม `Close`/`Quit` EXCEL.EXE ที่เปิดเองแม้ stop ถูก set
- **T103**: `set_text` ใช้ `beginFilterChange/endFilterChange` เมื่อมี (fallback `invalidateFilter`); `_send` อ่าน `app.db` ก่อนตั้ง `_conn_running` -> error ไม่ทำให้ปุ่มค้าง; `_pick_and_send` / `_browse` จับเฉพาะ `sqlite3.Error` (error อื่นไม่ถูกกลืน — มี test) แสดง `conn.db_error` และไม่ส่งอะไร; `conn_info` + label 3 ตัวใน dialog เป็น `Qt.PlainText`; `_same_path` = `normcase(abspath(normpath))` ทั้งสองฝั่ง, `path is None` -> ถือว่าเปลี่ยน; rename `ctx.restart_own_sync` ครบทุกจุด (grep ไม่พบ `ctx.restart_sync` เหลือ)
- **T104**: monkeypatch `scheduler.app_command` + config path สั้น — guard 261 ตัวอักษรยังอยู่และมี test ยืนยันว่ายังปฏิเสธ path ยาว
- **T105 (Connector)**: `load_profile_data` ตั้ง `_profile_load_ok = False` ตอนเริ่ม และ True เฉพาะเมื่อครบทุกขั้น (คืน bool เดียวกัน); `_handoff_switch_profile` ตั้ง flag เป็น False ก่อน `on_profile_selected` จึงกรณี `_block_if_busy` / profile ไม่อยู่ใน `saved_profiles` (ไม่เรียก load) ไม่ถูกนับว่าสำเร็จ; ล้มหลังตั้ง `_active_profile` แล้ว (🟢 ของรอบ 12-11) ไม่ตอบ `ok` อีกต่อไป; `_handoff_restore_profile`: engine เดิมยังเป็นตัวเดิม -> คืนแค่ combo (ไม่ dispose ไม่ reconnect), ไม่งั้นโหลดค่าที่บันทึกของ profile เดิมด้วย `_handoff_switching=True` (ไม่มี messagebox, log แค่ชื่อ exception) ไม่ connect เอง; log คืนค่าไม่มี credential (มี test); เส้นทาง deferred reset ของ `_reset_profile_connection_state` (busy) ไปไม่ถึงจาก handoff เพราะ `_handoff_ui_blocked` ใช้ `_is_busy()` ที่ครอบเงื่อนไข job/query running เดียวกัน
- ความเป็นส่วนตัว: test ใช้ค่าปลอม (`fake.invalid`, `pmo@example.test`, `FAKE_*`) ไม่พบชื่อบริษัท / อีเมลจริงในไฟล์ที่เปลี่ยน
- Scope: ตรง T102–T105 ไม่มีฟีเจอร์เกิน

## 🔴 Critical (ต้องแก้ก่อน merge)
- ไม่มี

## 🟡 Warning (ควรแก้)
- ไม่มี

## 🟢 Suggestion (ทางเลือก)
- [src/uat_tracker/ui/sync_shutdown.py:47-57] race แคบมากใน `keep()`: ถ้า thread เข้า `QThreadPrivate::finish` (ตอนนี้ `isRunning()` เป็น False แล้วแต่ยังไม่ emit `finished`) ระหว่าง `connect` กับการเช็กซ้ำบรรทัด 52 -> `_release` เรียก `deleteLater()` ทันที แล้ว `finished` ที่ถูก queue ตามมาจะเรียก `_on_finished` ซึ่ง `self.sender()` อาจชี้ไปยัง C++ object ที่ถูกลบแล้ว (PySide สร้าง wrapper จาก pointer ที่ตายแล้ว) — หน้าต่างเวลาระดับ microsecond เฉพาะ restart/quit ที่ thread จบพอดี; ถ้าจะปิดให้สนิท: ในทางเช็กซ้ำให้แค่ลบออกจาก list แต่เลื่อน `deleteLater` ด้วย `QTimer.singleShot(0, ...)` หรือเลิกพึ่ง `sender()` (เช่น `_on_finished` ไล่ลบทุกตัวใน list ที่ `isFinished()`)
- [src/uat_tracker/ui/app.py:120-122 ร่วมกับ :156-160] `open_project` start `SyncThread` ใหม่ทันทีแม้ thread เก่าของ**โปรเจกต์เดียวกัน**ยังอยู่ใน `retired` (เช่น Switch user -> `open_best(keep_current=True)` และ thread เก่าไม่จบใน 10s) ต่างจาก `restart_sync` ที่รอ — ไม่ทำข้อมูลเสียเพราะ `sync.lock` + version guard B1 กันไว้ และ AC-27 ไม่ได้บังคับ แต่ถ้าต้องการพฤติกรรม "ไม่มี sync ซ้อน" ให้ใช้ `_start_pending` แบบเดียวกันเมื่อ `project_id` เดิมยังมี thread ค้าง
- [src/uat_tracker/ui/app.py:158-173] ระหว่างที่ restart รออยู่ (`sync_thread is None`, `_start_pending`) การสลับโปรเจกต์จะข้ามขั้น "เขียน pending ก่อนสลับ" (flush อยู่ใต้ `if self.sync_thread is not None`) — คิวยังอยู่ เขียนเมื่อเปิดโปรเจกต์อีกครั้ง; ถ้าต้องการคงพฤติกรรมเดิมให้เงื่อนไข flush ดู `self.sync_thread is not None or self.retired.threads()`
- [src/uat_tracker/excel/writer.py:537-548 ร่วมกับ services/sync.py:520-544] การหยุดด้วย stop event ถูกนับเป็น retry จริง (`attempts+1`, `next_attempt_at` = +1 นาที, `last_error` = "The sync is stopping…") — หลัง restart ของ B2 thread ใหม่จะยังไม่เขียนรายการนั้นจนครบ 1 นาที (ยกเว้นไฟล์เปลี่ยน -> `retry_now`) และนับรวมในตาราง retry/อีเมล 30 นาที; ระหว่างรอ chip แสดง "Sync off" (`main_window.py:298`) — ไม่ผิด AC-34 แต่ถ้าต้องการให้เขียนต่อเร็ว อาจแยก exception (เช่น subclass `SyncStopping(WorkbookBusy)`) แล้วคืนแถวเป็น pending โดยไม่เพิ่ม attempts
- [src/uat_tracker/ui/screens/test_progress.py:349-353] ข้อความผลลัพธ์ที่มีชื่อ profile/group (`info`/`error` -> `QMessageBox` ใน `ui/dialogs.py:25-41`) ยังเป็น `Qt.AutoText` — 🟢 ของรอบ 12-11 ปิดเฉพาะ `QLabel`; ถ้าจะให้ครบ ใช้ `QMessageBox` ที่ `setTextFormat(Qt.PlainText)` สำหรับข้อความ connector
- [src/uat_tracker/ui/connector_dialog.py:128 และ ui/screens/test_progress.py:252] การ**อ่าน** `app.db` ใน `reload()` (constructor ของ dialog) และ `_connector_state()` (`connector_group`) ยังไม่จับ `sqlite3.Error` — โอกาสต่ำ (อ่านถูก block เฉพาะช่วง commit ของ process อื่น) ผลคือ exception หลุดจาก slot ไม่มีข้อความบอกผู้ใช้
- [`<CONN>`/tests/test_handoff_e2e.py:94-97] teardown `_destroy_root` ล้มเป็นบางครั้ง (`after_cancel` -> `TypeError: deletecommand() argument must be str, not tuple`) — ไฟล์นี้ไม่ได้แก้ในรอบนี้และ error เกิดหลัง assertion (รันซ้ำผ่าน) จึงเป็น flaky ของ helper เดิม; ควรจับ `TypeError` ด้วย หรือข้าม id ที่ไม่ใช่ str เพื่อไม่ให้ QA เห็นผลล้มปลอม
- [tests/test_followups_14dec.py:778-787] `test_t104_scheduler_tests_do_not_depend_on_folder_length` ตรวจข้อความใน source ของไฟล์ test อื่น (`'monkeypatch.setattr(scheduler, "app_command"' in text`, `"> 261" in src`) — เปราะต่อการจัดรูปแบบโค้ด/refactor โดยไม่ได้ทดสอบพฤติกรรม; test ข้างล่าง (`..._guard_still_rejects_a_long_path`) ครอบเจตนาแล้ว อาจลบหรือเปลี่ยนเป็น test พฤติกรรม
