"""TH/EN labels. Every visible label comes from here; the choice is remembered (settings ui.lang)."""

from __future__ import annotations

from ..services.traffic_light import AMBER, GREEN, LABEL_EN, LABEL_TH, RED

TEXT: dict[str, tuple[str, str]] = {      # key: (English, Thai)
    # shell
    "app": ("Planning Progress", "Planning Progress"),
    "app_sub": ("Planning & progress", "ติดตามแผนและผล"),
    "nav.dashboard": ("Dashboard", "แดชบอร์ด"),
    "nav.uat": ("UAT Plan", "แผน UAT"),
    "nav.tp": ("Test Progress", "ความคืบหน้าการทดสอบ"),
    "nav.defects": ("Defect List", "รายการ Defect"),
    "nav.history": ("Edit History", "ประวัติการแก้ไข"),
    "nav.conflicts": ("Conflict Center", "ศูนย์จัดการข้อขัดแย้ง"),
    "nav.settings": ("Settings", "ตั้งค่า"),
    "nav.weekly": ("Weekly Reports", "รายงานประจำสัปดาห์"),
    "search": ("Search apps, tasks, defects", "ค้นหาแอป งาน หรือ defect"),
    "as_of": ("As of", "ข้อมูล ณ"),
    "sync.synced": ("Synced", "ซิงก์แล้ว"),
    "sync.pending": ("Pending {n}", "รอเขียน {n}"),
    "sync.error": ("Sync error", "ซิงก์ผิดพลาด"),
    "sync.blocked": ("Sync stopped", "หยุดซิงก์"),
    "sync.off": ("Sync off", "ปิดซิงก์"),
    "sync.busy_retry": ("Sync running, try again in a moment.", "กำลังซิงก์อยู่ ลองใหม่อีกสักครู่"),
    "quit.wait": ("Please wait: the Excel sync is finishing. The app closes by itself when it is done.",
                  "กรุณารอ: กำลังรอให้การซิงก์ Excel ทำงานจบ แอปจะปิดเองเมื่อเสร็จ"),
    "quit.force": ("Force close", "บังคับปิด (Force close)"),
    "quit.force_warn": ("The sync has not finished yet. If you force close now, a hidden EXCEL.EXE may keep the "
                        "Excel file open (locked) until you end it in Task Manager or sign out.",
                        "การซิงก์ยังไม่จบ ถ้าบังคับปิดตอนนี้ EXCEL.EXE ที่ซ่อนอยู่อาจยังถือไฟล์ Excel ค้างไว้ (ล็อกไฟล์) "
                        "จนกว่าจะปิดใน Task Manager หรือ sign out"),
    "work.reading": ("Reading the Excel file…", "กำลังอ่านไฟล์ Excel…"),
    "work.restoring": ("Restoring the backup…", "กำลังกู้คืนไฟล์สำรอง…"),
    "work.relinking": ("Checking the new file…", "กำลังตรวจไฟล์ใหม่…"),
    "work.clearing": ("Clearing project data…", "กำลังล้างข้อมูลโปรเจกต์…"),
    "work.deleting": ("Deleting the project…", "กำลังลบโปรเจกต์…"),
    "dry_run": ("DRY RUN", "DRY RUN"),
    "live": ("LIVE EMAIL", "ส่งอีเมลจริง"),
    "lang": ("Language", "ภาษา"),
    "all_logged": ("All edits are logged.", "ทุกการแก้ไขถูกบันทึกในประวัติ"),
    "cancel": ("Cancel", "ยกเลิก"),
    "save": ("Save", "บันทึก"),
    "close": ("Close", "ปิด"),
    "ok": ("OK", "ตกลง"),
    "yes": ("Yes", "ใช่"),
    "no": ("No", "ไม่ใช่"),
    "error": ("Not saved", "บันทึกไม่ได้"),
    "done": ("Done", "เรียบร้อย"),
    "none": ("—", "—"),
    "pick_date": ("Pick a date", "เลือกวันที่"),
    "clear": ("Clear", "ล้าง"),
    # tags
    "tag.Overdue": ("Overdue", "เลยกำหนด"),
    "tag.Today": ("Today", "วันนี้"),
    "tag.No target": ("No target", "ไม่มีวันเป้าหมาย"),
    "tag.Red": (LABEL_EN[RED], LABEL_TH[RED]),          # Delayed / ล่าช้า
    "tag.Amber": (LABEL_EN[AMBER], LABEL_TH[AMBER]),    # At risk of delay / มีความเสี่ยงล่าช้า
    "tag.Green": (LABEL_EN[GREEN], LABEL_TH[GREEN]),    # On track / ตามแผน
    "tag.Complete": ("Complete", "เสร็จ"),
    "tag.Missing": ("Missing data", "ข้อมูลไม่ครบ"),
    "tag.Missing data": ("Missing data", "ข้อมูลไม่ครบ"),
    "tag.mismatch": ("Pass+Fail mismatch", "Pass+Fail ไม่ตรง"),
    "tag.not_filled": ("Not filled", "ยังไม่กรอก"),
    "tag.all": ("All", "ทั้งหมด"),
    # dashboard
    "dash.title": ("Dashboard", "แดชบอร์ด"),
    "dash.weekly": ("Generate Weekly Report", "สร้างรายงานประจำสัปดาห์"),
    "auth.not_allowed": ("Your role cannot do this.", "สิทธิ์ของคุณทำรายการนี้ไม่ได้"),
    "wk.generating": ("Building the weekly report (reading Excel, asking Claude for the summary)…",
                      "กำลังสร้างรายงานประจำสัปดาห์ (อ่าน Excel และขอสรุปจาก Claude)…"),
    "wk.preview_title": ("Weekly report WR-{id} - preview", "รายงานประจำสัปดาห์ WR-{id} - ตัวอย่าง"),
    "wk.recipients": ("Recipients ({n}): {w}", "ผู้รับ ({n}): {w}"),
    "wk.recipients_n": ("{n} recipient(s)", "ผู้รับ {n}"),
    "wk.to_dry": ("DRY RUN - goes only to the PMO ({p})", "DRY RUN - ส่งเฉพาะ PMO ({p})"),
    "wk.to_pmo_only": ("no addresses in Test Progress - goes to the PMO only ({p})",
                       "ไม่มีอีเมลใน Test Progress - ส่งเฉพาะ PMO ({p})"),
    "wk.no_pmo": ("PMO email not set: preview file only", "ยังไม่ได้ตั้ง PMO email: บันทึกเป็นไฟล์ preview เท่านั้น"),
    "wk.ai_yes": ("AI summary: {m} ({i} in / {o} out tokens)", "สรุป AI: {m} ({i} / {o} token)"),
    "wk.ai_no": ("No AI summary: {e}", "ไม่มีสรุป AI: {e}"),
    "wk.invalid": ("Skipped {n} invalid address(es) (not in the email): {w}",
                   "ข้ามอีเมลที่ไม่ถูกต้อง {n} รายการ (ไม่แสดงในเมล): {w}"),
    "wk.send": ("Send", "ส่ง"),
    "wk.sent": ("Weekly report: {r}", "รายงานประจำสัปดาห์: {r}"),
    "wk.as_of": ("As of", "ข้อมูล ณ"),
    "wk.trigger": ("How", "วิธี"),
    "wk.status": ("Status", "สถานะ"),
    "wk.cost": ("AI cost", "ค่า AI"),
    "wk.none": ("No weekly reports yet.", "ยังไม่มีรายงานประจำสัปดาห์"),
    "wk.t_scheduled": ("Automatic", "อัตโนมัติ"),
    "wk.t_manual": ("Manual", "กดเอง"),
    "wk.s_preview": ("Preview", "ตัวอย่าง"),
    "wk.s_sent": ("Sent", "ส่งแล้ว"),
    "wk.s_dry_run": ("Dry run", "Dry run"),
    "wk.s_failed": ("Failed", "ล้มเหลว"),
    "wk.s_skipped": ("Skipped", "ข้าม"),
    "wk.s_cancelled": ("Cancelled", "ยกเลิก"),
    "dash.kpi_apps": ("Systems under test", "ระบบที่ทดสอบทั้งหมด"),
    "dash.apps_done": ("{n} complete", "เสร็จแล้ว {n}"),
    "dash.kpi_exec": ("TC executed", "TC ที่ทดสอบแล้ว"),
    "dash.kpi_open": ("Open tasks (UAT Plan)", "งานที่ยังไม่เสร็จ (UAT Plan)"),
    "dash.of": ("of {n}", "จาก {n}"),
    "dash.overdue_n": ("{n} overdue", "เลยกำหนด {n}"),
    "dash.kpi_today": ("Due today", "ครบกำหนดวันนี้"),
    "dash.next": ("Next: {n} on {d}", "ถัดไป: {n} รายการ {d}"),
    "dash.kpi_defects": ("Open defects", "Defect ที่เปิดอยู่"),
    "dash.def_overdue": ("{n} overdue", "เลยกำหนด {n}"),
    "dash.def_notarget": ("{n} no target date", "ไม่มีวันเป้าหมาย {n}"),
    "dash.mail_warn": ("{n} of {m} apps have no Report By Email, so their automatic emails are skipped.",
                       "แอป {n} จาก {m} รายการยังไม่มี Report By Email ระบบจึงข้ามการส่งอีเมลอัตโนมัติ"),
    "dash.view_list": ("View list", "ดูรายการ"),
    "dash.follow": ("Follow up today", "ต้องติดตามวันนี้"),
    "dash.items": ("{n} items", "{n} รายการ"),
    "col.tag": ("Tag", "สถานะ"),
    "col.item": ("Item", "รายการ"),
    "col.detail": ("Detail", "รายละเอียด"),
    "col.owner": ("Owner", "ผู้รับผิดชอบ"),
    "col.action": ("Action", "การดำเนินการ"),
    "dash.remind": ("Send reminder", "ส่งเตือน"),
    "dash.auto": ("Auto email (daily job)", "อีเมลอัตโนมัติ (งานรายวัน)"),
    "dash.incomplete": ("Incomplete apps", "แอปที่ยังทดสอบไม่ครบ"),
    "dash.due2": ("Due within 2 weeks", "ครบกำหนดใน 2 สัปดาห์"),
    "dash.nothing": ("Nothing here.", "ไม่มีรายการ"),
    "d.finish_late": ("Finish {date} · {days} days late", "กำหนดเสร็จ {date} · เลยมา {days} วัน"),
    "d.fix_late": ("Fix target {date} · {days} days late", "วันเป้าหมาย {date} · เลยมา {days} วัน"),
    "d.due_today": ("Due today ({date})", "ครบกำหนดวันนี้ ({date})"),
    "d.past_finish": ("Past Planned Finish {date}, not Complete", "เลย Planned Finish {date} แต่ยังไม่ Complete"),
    "d.fail_high": ("%Fail {pct} above limit", "%Fail {pct} เกินเกณฑ์"),
    "d.behind": ("Executed {exec} behind time {time}", "ทดสอบได้ {exec} ช้ากว่าเวลา {time}"),
    "d.behind_fail": ("{n} failed test case(s)", "มี {n} เคสที่ไม่ผ่าน"),
    "sheet.UAT Plan": ("UAT Plan", "UAT Plan"),
    "sheet.Test Progress": ("Test Progress", "Test Progress"),
    "sheet.Defect List": ("Defect", "Defect"),
    # UAT plan
    "uat.import": ("Import from Excel", "นำเข้าจาก Excel"),
    "uat.add": ("+ Add task", "+ เพิ่มงาน"),
    "f.all": ("All", "ทั้งหมด"),
    "f.in_progress": ("In progress", "กำลังทำ"),
    "f.not_start": ("Not Start", "ยังไม่เริ่ม"),
    "f.no_status": ("No status", "ไม่มีสถานะ"),
    "f.due7": ("Due in 7 days", "ครบกำหนดใน 7 วัน"),
    "f.resched2": ("Rescheduled ≥2", "เลื่อน ≥2 ครั้ง"),
    "uat.owner_all": ("All owners", "ผู้รับผิดชอบทั้งหมด"),
    "col.id": ("ID", "ID"),
    "col.task": ("Task", "งาน"),
    "col.status": ("Status", "สถานะ"),
    "col.planned_first": ("Planned Finish (first)", "กำหนดเสร็จ (ครั้งแรก)"),
    "col.current": ("Current Finish", "กำหนดเสร็จปัจจุบัน"),
    "col.resched": ("Reschedules", "เลื่อน (ครั้ง)"),
    "uat.pick": ("Select a task to see its details.", "เลือกงานเพื่อดูรายละเอียด"),
    "uat.note": ("Note", "หมายเหตุ (Note)"),
    "uat.start": ("Current Start", "เริ่มปัจจุบัน"),
    "uat.finish": ("Current Finish", "เสร็จปัจจุบัน"),
    "uat.linked_tp": ("Linked Test Progress", "Test Progress ที่เกี่ยวข้อง"),
    "uat.timeline": ("Reschedule timeline", "ประวัติการเลื่อนวัน"),
    "uat.defects": ("Linked defects", "Defect ที่เกี่ยวข้อง"),
    "uat.history": ("View full edit history", "ดูประวัติการแก้ไขทั้งหมด"),
    "uat.update": ("Update", "แก้ไข"),
    "uat.from_excel": ("from the Excel cell", "จากเซลล์ Excel"),
    "uat.imported": ("Read {n} change(s) from Excel.", "อ่านการเปลี่ยนแปลงจาก Excel {n} รายการ"),
    # update dialog
    "upd.title": ("Update {id}", "แก้ไข {id}"),
    "upd.status": ("Status", "สถานะ"),
    "upd.start": ("Start date", "วันเริ่ม"),
    "upd.finish": ("Finish date", "วันเสร็จ"),
    "upd.p_start": ("Planned Start", "Planned Start"),
    "upd.p_finish": ("Planned Finish", "Planned Finish"),
    "upd.a_start": ("Actual Start", "Actual Start"),
    "upd.a_finish": ("Actual Finish", "Actual Finish"),
    "upd.remark": ("Remark", "ข้อสังเกต (Remark)"),
    "upd.moved": ("{what} moved {a} → {b} (reschedule #{n})", "{what} เลื่อนจาก {a} → {b} (ครั้งที่ {n})"),
    "upd.reason": ("Reason (required)", "เหตุผล (จำเป็น)"),
    "upd.cause": ("Root cause", "สาเหตุหลัก"),
    "upd.need_af": ("Status Complete needs Actual Finish.", "Status Complete ต้องมี Actual Finish"),
    "upd.af_late": ("Actual Finish is after Planned Finish: move Planned Finish first (with a reason).",
                    "Actual Finish เลย Planned Finish: ต้องเลื่อน Planned Finish ก่อน (พร้อมเหตุผล)"),
    "upd.need_reason": ("Enter the reason for the reschedule.", "กรุณาใส่เหตุผลของการเลื่อนวัน"),
    "upd.executed": ("Executed", "ทดสอบแล้ว"),
    "upd.total": ("Total TC", "Total TC"),
    "upd.pass": ("#Pass", "#Pass"),
    "upd.fail": ("#Fail", "#Fail"),
    "upd.report_by": ("Report By", "Report By"),
    "upd.email": ("Report By Email", "Report By Email"),
    "upd.cc": ("CC Email (; separated)", "CC Email (คั่นด้วย ;)"),
    "upd.tc_result": ("TC/Result Complete", "TC/Result Complete"),
    "upd.bad_email":("Not a valid email address.", "รูปแบบอีเมลไม่ถูกต้อง"),
    # test progress
    "tp.executed": ("Executed / Total", "ทดสอบแล้ว / ทั้งหมด"),
    "tp.pass": ("Pass", "ผ่าน"),
    "tp.fail": ("Fail", "ไม่ผ่าน"),
    "tp.amber": (LABEL_EN[AMBER], LABEL_TH[AMBER]),
    "f.follow": ("Needs follow-up", "ต้องติดตาม"),
    "f.incomplete": ("Incomplete data", "ข้อมูลไม่ครบ"),
    "f.complete": ("Complete", "เสร็จแล้ว"),
    "col.app": ("App", "แอป"),
    "col.reporter": ("Reporter", "ผู้รายงาน"),
    "col.progress": ("Progress", "ความคืบหน้า"),
    "col.passfail": ("Pass / Fail", "ผ่าน / ไม่ผ่าน"),
    "col.pstart": ("Planned Start", "Planned Start"),
    "col.astart": ("Actual Start", "Actual Start"),
    "col.pfinish": ("Planned Finish", "Planned Finish"),
    "col.afinish": ("Actual Finish", "Actual Finish"),
    "col.light": ("Traffic Light", "Traffic Light"),
    "col.upload_tc": ("Upload TC/Result", "Upload TC/Result"),
    "tag.not_uploaded": ("Not uploaded", "ยังไม่อัปโหลด"),
    "tp.upload_short": ("Upload", "อัปโหลด"),
    "tp.has_file": ("Result file uploaded in the app", "อัปโหลดไฟล์ผลทดสอบในแอปแล้ว"),
    "tp.update": ("Update results", "อัปเดตผล"),
    "tp.upload": ("Upload result file", "อัปโหลดไฟล์ผลทดสอบ"),
    "tp.form": ("Download blank form", "ดาวน์โหลดฟอร์มเปล่า"),
    "tp.form_saved": ("Blank form saved:\n{p}", "บันทึกฟอร์มเปล่าแล้ว:\n{p}"),
    "tp.form_is_project": ("This is the project's Excel file. Choose another file name.",
                           "ไฟล์นี้คือไฟล์ Excel ของโปรเจกต์ กรุณาเลือกชื่อไฟล์อื่น"),
    "tp.form_failed": (
        "Can't save the form:\n{p}\nClose the file if it is open in Excel, or choose another folder, "
        "then try again.",
        "บันทึกฟอร์มไม่ได้:\n{p}\nกรุณาปิดไฟล์ถ้าเปิดอยู่ใน Excel หรือเลือกโฟลเดอร์อื่น แล้วลองใหม่"),
    "tp.uploaded": ("Saved. TC/Result Complete is now Complete.", "บันทึกแล้ว TC/Result Complete เป็น Complete"),
    "tp.saved_in": ("Saved in: {p}", "เก็บไฟล์ที่: {p}"),
    "tp.folder_unavailable": (
        "Can't save to the result files folder:\n{p}\nCheck that OneDrive / the network drive is connected and "
        "synced, then try again, or ask an Admin/PMO to change the folder. Nothing was saved.",
        "บันทึกลงโฟลเดอร์เก็บไฟล์ผลทดสอบไม่ได้:\n{p}\nกรุณาตรวจว่า OneDrive / ไดรฟ์เครือข่ายเชื่อมต่อและ sync อยู่ "
        "แล้วลองใหม่ หรือแจ้ง Admin/PMO ให้เปลี่ยนโฟลเดอร์ ยังไม่มีการบันทึกใด ๆ"),
    "tp.up_ok": ("Uploaded ({n}):", "อัปโหลดสำเร็จ ({n} ไฟล์):"),
    "tp.up_failed": ("Not uploaded ({n}):", "อัปโหลดไม่สำเร็จ ({n} ไฟล์):"),
    "tp.up_saved_as": ("{n} (saved as {s})", "{n} (บันทึกเป็น {s})"),
    "tp.up_folder_short": ("can't save to the result files folder", "บันทึกลงโฟลเดอร์เก็บไฟล์ผลทดสอบไม่ได้"),
    "tp.up_dest": ("Destination folder: {p}", "โฟลเดอร์ปลายทาง: {p}"),
    "tp.up_dest_sp": ("OneDrive uploads it to SharePoint: {u}", "OneDrive จะอัปโหลดขึ้น SharePoint: {u}"),
    "tp.up_complete": ("TC/Result Complete is now Complete.", "TC/Result Complete เป็น Complete แล้ว"),
    "tp.select": ("Select an app first.", "กรุณาเลือกแอปก่อน"),
    # Round 22: hand off the selected application to Database Connector (selects a script, runs nothing)
    "tp.connector": ("Open in Database Connector", "เปิดใน Database Connector"),
    "tp.connector_tip": ('Select script "{script}" (group "{group}", profile "{profile}") in Database Connector. '
                         "It does not run anything.",
                         'เลือก Script "{script}" (Group "{group}", Profile "{profile}") ใน Database Connector '
                         "— ไม่รันอะไร"),
    "tp.connector_no_map": ('Choose a Database Connector group for "{app}".',
                            'เลือก Group ของ Database Connector ให้ "{app}"'),
    # Round 23: application -> Database Connector group chosen in the app (app.db, per PC)
    "tp.conn_change": ("Change group", "เปลี่ยน group"),
    "tp.conn_line_group": ("{app} opens group {group} (profile {profile})",
                           "{app} เปิด group {group} (profile {profile})"),
    "tp.conn_line_config": ("{app} opens group {group}, script {script} (profile {profile}) — from config.toml",
                            "{app} เปิด group {group}, script {script} (profile {profile}) — จาก config.toml"),
    "tp.conn_line_none": ("{app}: no Database Connector group chosen yet — press Open in Database Connector "
                          "to choose one",
                          "{app}: ยังไม่ได้เลือก group ของ Database Connector — กด เปิดใน Database Connector "
                          "เพื่อเลือก"),
    "tp.connector_tip_group": ('Open group "{group}" (profile "{profile}") in Database Connector. '
                               "It does not run anything.",
                               'เปิด Group "{group}" (Profile "{profile}") ใน Database Connector — ไม่รันอะไร'),
    "conn.working": ("Opening Database Connector...", "กำลังเปิด Database Connector..."),
    "conn.ok": ('Database Connector has selected script "{script}" (group "{group}"). Check the SQL there and '
                "press ▶ Run Script yourself. Nothing has been run.",
                'Database Connector เลือก Script "{script}" (Group "{group}") ไว้แล้ว ตรวจ SQL แล้วกด ▶ Run Script '
                "ใน Database Connector เอง — ยังไม่มีการรันใด ๆ"),
    "conn.not_found": ('Database Connector did not find group "{group}" / script "{script}" in its current '
                       "profile. Check the names (renamed?) and fix the mapping in config.toml.",
                       'Database Connector ไม่พบ Group "{group}" / Script "{script}" ใน Profile ที่เปิดอยู่ '
                       "ตรวจชื่อ (ถูก rename หรือไม่) แล้วแก้ mapping ใน config.toml"),
    "conn.ambiguous": ('Database Connector found more than one script named "{script}" in group "{group}", so '
                       "it selected none. Give the script a unique name, then fix the mapping.",
                       'Database Connector พบ Script ชื่อ "{script}" ใน Group "{group}" มากกว่าหนึ่งรายการ '
                       "จึงไม่เลือกให้ ตั้งชื่อ Script ไม่ให้ซ้ำแล้วแก้ mapping"),
    "conn.profile_mismatch": ('Profile "{profile}" is not in Database Connector, so nothing was selected. '
                              "Check the profile name (Database Connector switches profile by itself).",
                              'ไม่มี Profile "{profile}" ใน Database Connector จึงไม่ได้เลือกอะไร ตรวจชื่อ Profile '
                              "(Database Connector สลับ Profile ให้เอง)"),
    "conn.invalid": ("Database Connector refused the request (format or version). Ask the administrator to "
                     "check that both programs are up to date.",
                     "Database Connector ปฏิเสธคำขอ (รูปแบบหรือเวอร์ชันไม่ถูกต้อง) แจ้งผู้ดูแลให้ตรวจเวอร์ชัน"
                     "ของทั้งสองโปรแกรม"),
    "conn.busy": ("Database Connector is busy (running something or a window is open). Try again later.",
                  "Database Connector กำลังทำงานหรือมีหน้าต่างค้างอยู่ ลองใหม่ภายหลัง"),
    "conn.no_path": ("Database Connector is not open and its program file (.exe) is not set. Open Database "
                     'Connector yourself, or press "Change group" and choose its .exe with Browse… (or set '
                     "connector_path in config.toml), then try again.",
                     "Database Connector ไม่ได้เปิดอยู่ และยังไม่ได้ตั้งไฟล์โปรแกรม (.exe) กรุณาเปิด "
                     'Database Connector เอง หรือกด "เปลี่ยน group" แล้วเลือกไฟล์ .exe ด้วยปุ่ม Browse… '
                     "(หรือตั้ง connector_path ใน config.toml) แล้วลองใหม่"),
    "conn.path_not_found": ("Database Connector is not open and its program file was not found (or is not an "
                            '.exe). Open Database Connector yourself, or press "Change group" and choose its .exe '
                            "with Browse… (or fix connector_path in config.toml), then try again.",
                            "Database Connector ไม่ได้เปิดอยู่ และไม่พบไฟล์โปรแกรม (หรือไม่ใช่ .exe) กรุณาเปิด "
                            'Database Connector เอง หรือกด "เปลี่ยน group" แล้วเลือกไฟล์ .exe ด้วยปุ่ม Browse… '
                            "(หรือแก้ connector_path ใน config.toml) แล้วลองใหม่"),
    "conn.launch_failed": ("Could not start Database Connector. Open it yourself, then try again.",
                           "เปิด Database Connector ไม่สำเร็จ กรุณาเปิดเอง แล้วลองใหม่"),
    "conn.start_timeout": ("Database Connector did not answer in time after starting. Try again, or open it "
                           "yourself.",
                           "เปิด Database Connector แล้วแต่ต่อไม่ได้ภายในเวลาที่กำหนด ลองใหม่ หรือเปิด "
                           "Database Connector เอง"),
    "conn.connect_failed": ("Could not connect to Database Connector. Try again.",
                            "ต่อ Database Connector ไม่ได้ ลองใหม่"),
    "conn.untrusted": ("Did not connect: the program answering is not Database Connector running as your "
                       "Windows user. Nothing was sent.",
                       "ไม่ได้ส่งคำขอ: โปรแกรมที่ตอบไม่ใช่ Database Connector ที่รันด้วย Windows user ของคุณ"),
    "conn.ack_timeout": ("Database Connector did not reply in time. Nothing is confirmed; check Database "
                         "Connector, then try again.",
                         "Database Connector ไม่ตอบกลับภายในเวลาที่กำหนด ยังไม่ยืนยันผล ตรวจ Database Connector "
                         "แล้วลองใหม่"),
    "conn.bad_reply": ("Database Connector sent a reply that could not be read. Nothing is confirmed.",
                       "Database Connector ตอบกลับไม่ถูกต้อง ยังไม่ยืนยันผล"),
    "conn.error": ("Could not hand off to Database Connector.", "ส่งต่อไป Database Connector ไม่สำเร็จ"),
    "conn.db_error": ("Could not read or save the Database Connector setting on this PC (the app database is busy). "
                      "Nothing was sent. Try again in a moment.",
                      "อ่านหรือบันทึกค่าของ Database Connector บนเครื่องนี้ไม่สำเร็จ (ฐานข้อมูลของแอปไม่ว่าง) "
                      "ยังไม่ได้ส่งอะไร ลองใหม่อีกสักครู่"),
    # Round 23: results of a group-only request (talk about group + profile, never a script)
    "conn.group.ok": ('Database Connector has selected profile "{profile}" and group "{group}". Press Connect '
                      "there (if not connected yet), then ▶ Run Group, or pick a script and press ▶ Run Script. "
                      "Nothing has been run.",
                      'Database Connector เลือก Profile "{profile}" และ Group "{group}" ไว้แล้ว กด Connect '
                      "(ถ้ายังไม่ได้เชื่อมต่อ) แล้วกด ▶ Run Group หรือเลือก Script แล้วกด ▶ Run Script "
                      "— ยังไม่มีการรันใด ๆ"),
    "conn.group.not_found": ('Database Connector did not find group "{group}" in profile "{profile}". Press '
                             '"Change group" to choose again.',
                             'Database Connector ไม่พบ Group "{group}" ใน Profile "{profile}" — กด "เปลี่ยน group" '
                             "เพื่อเลือกใหม่"),
    "conn.group.ambiguous": ('Database Connector has more than one group named "{group}" in profile "{profile}", '
                             'so it selected none. Give the group a unique name, then press "Change group".',
                             'Database Connector มี Group ชื่อ "{group}" ใน Profile "{profile}" มากกว่าหนึ่ง '
                             'จึงไม่เลือกให้ ตั้งชื่อ Group ไม่ให้ซ้ำแล้วกด "เปลี่ยน group"'),
    "conn.group.profile_mismatch": ('Profile "{profile}" of group "{group}" is not in Database Connector. '
                                    "Nothing was selected.",
                                    'ไม่มี Profile "{profile}" ของ Group "{group}" ใน Database Connector '
                                    "— ไม่ได้เลือกอะไร"),
    "conn.group.invalid": ("Database Connector refused the request. It may be an older version that cannot "
                           "open a group yet — update Database Connector.",
                           "Database Connector ปฏิเสธคำขอ — อาจเป็นรุ่นเก่าที่ยังไม่รองรับการเปิดตาม Group "
                           "ให้อัปเดต Database Connector"),
    # Round 23: group picker dialog (no path or file content in any of these)
    "conn.pick_title": ("Choose Database Connector group", "เลือก Group ของ Database Connector"),
    "conn.pick_label": ("Group for {app}", "Group สำหรับ {app}"),
    "conn.pick_secondary": ("{n} scripts · profile {profile}", "{n} scripts · profile {profile}"),
    "conn.pick_browse": ("Browse…", "Browse…"),
    "conn.pick_browse_title": ("Choose DatabaseConnector.exe", "เลือก DatabaseConnector.exe"),
    "conn.pick_missing": ("Could not find the Database Connector group list — press Browse… and choose "
                          "DatabaseConnector.exe.",
                          "หารายการ group ของ Database Connector ไม่เจอ — กด Browse… เลือก DatabaseConnector.exe"),
    "conn.pick_unreadable": ("Could not read the Database Connector group list.",
                             "อ่านรายการ group ของ Database Connector ไม่ได้"),
    "conn.pick_empty": ("Database Connector has no group yet — create a group in Database Connector first.",
                        "ยังไม่มี group ใน Database Connector — สร้าง group ใน Connector ก่อน"),
    # defects
    "def.board": ("Board", "บอร์ด"),
    "def.table": ("Table", "ตาราง"),
    "def.add": ("+ Add Defect", "+ เพิ่ม Defect"),
    "def.days_open": ("{n} days open", "เปิดมา {n} วัน"),
    "def.move": ("Move to", "ย้ายไป"),
    "def.close_or_reject": ("Close or Rejected?", "ปิด (Close) หรือ ปฏิเสธ (Rejected)?"),
    "def.edit": ("Edit defect {id}", "แก้ไข Defect {id}"),
    "def.new": ("New defect", "Defect ใหม่"),
    "def.system": ("System/App.", "System/App."),
    "def.detail": ("Issue / detail", "ปัญหา / รายละเอียด"),
    "def.owner": ("Owner (one person, required)", "ผู้รับผิดชอบ (1 คน, จำเป็น)"),
    "def.target": ("Fix target date (required)", "วันเป้าหมายการแก้ไข (จำเป็น)"),
    "def.severity": ("Severity", "Severity"),
    "def.raised": ("Raised by", "ผู้แจ้ง"),
    "def.date": ("Date found", "วันที่พบ"),
    "col.sev": ("Severity", "Severity"),
    "col.target": ("Fix target", "วันเป้าหมาย"),
    "col.days": ("Days open", "เปิดมา (วัน)"),
    # add task
    "task.new": ("New task", "งานใหม่"),
    "task.group": ("Group", "กลุ่ม"),
    "task.no": ("Task No.", "Task No."),
    "task.name": ("Task name (required)", "ชื่องาน (จำเป็น)"),
    "task.owner": ("Responsible (required)", "ผู้รับผิดชอบ (จำเป็น)"),
    "task.group_fixed": ("The group can't be changed here: it would mean moving the Excel row.",
                         "เปลี่ยนกลุ่มที่นี่ไม่ได้ เพราะต้องย้ายแถวใน Excel"),
    "task.start_time": ("Start time", "เวลาเริ่ม"),
    "task.finish_time": ("Finish time", "เวลาเสร็จ"),
    "task.sub_task": ("Sub task", "งานย่อย (Sub task)"),
    "task.file_path": ("File path", "ที่อยู่ไฟล์ (File Path)"),
    "task.need_name": ("Task name is required.", "ต้องใส่ชื่องาน"),
    "task.need_owner": ("Responsible is required.", "ต้องใส่ผู้รับผิดชอบ"),
    "task.finish_before_start": ("Finish date is before Start date.", "วันเสร็จอยู่ก่อนวันเริ่ม"),
    "task.queued": ("Saved. The Excel row is added at the next sync.", "บันทึกแล้ว แถวใน Excel จะถูกเพิ่มในรอบซิงก์ถัดไป"),
    # history
    "hist.page_all": ("All pages", "ทุกหน้า"),
    "hist.editor_all": ("All editors", "ผู้แก้ไขทั้งหมด"),
    "hist.type_all": ("All types", "ทุกประเภท"),
    "hist.from": ("From", "ตั้งแต่"),
    "hist.to": ("To", "ถึง"),
    "hist.export": ("Export to Excel", "ส่งออกเป็น Excel"),
    "hist.restore": ("Restore", "คืนค่า"),
    "hist.restore_q": ("Put {field} of {item} back to “{old}”? This is saved as a new change.",
                       "คืน {field} ของ {item} เป็น “{old}” ใช่ไหม? ระบบจะบันทึกเป็นการแก้ไขใหม่"),
    "hist.item_filter": ("Item: {id}", "รายการ: {id}"),
    "hist.clear_item": ("Show all items", "แสดงทุกรายการ"),
    "col.date": ("Date", "วันที่"),
    "col.editor": ("Editor", "ผู้แก้ไข"),
    "col.type": ("Type", "ประเภท"),
    "col.page": ("Item / page", "รายการ / หน้า"),
    "col.field": ("Field", "ฟิลด์"),
    "col.old": ("Old", "ค่าเดิม"),
    "col.new": ("New", "ค่าใหม่"),
    "col.reason": ("Reason", "เหตุผล"),
    "type.Reschedule": ("Reschedule", "เลื่อนวัน"),
    "type.Status change": ("Status change", "เปลี่ยนสถานะ"),
    "type.Data edit": ("Data edit", "แก้ไขข้อมูล"),
    "type.Import": ("Import", "นำเข้า"),
    "type.Access": ("Users / profile", "ผู้ใช้ / โปรไฟล์"),
    # conflict center
    "conf.tab_conf": ("Conflicts", "ข้อขัดแย้ง"),
    "conf.tab_rev": ("PMO review queue", "คิวตรวจของ PMO"),
    "conf.none": ("No open conflicts.", "ไม่มีข้อขัดแย้งที่เปิดอยู่"),
    "conf.kind.both_changed": ("Changed in Excel and in the app", "แก้ทั้งใน Excel และในแอป"),
    "conf.kind.actual_after_planned": ("Actual Finish after Planned Finish (Excel)", "Actual Finish เลย Planned Finish (แก้ใน Excel)"),
    "conf.excel": ("EXCEL VALUE", "ค่าใน EXCEL"),
    "conf.app": ("APP VALUE", "ค่าในแอป"),
    "conf.reason": ("Reason (required)", "เหตุผล (จำเป็น)"),
    "conf.reason_ph": ("Why this value is right", "ทำไมค่านี้ถึงถูกต้อง"),
    "conf.use_excel": ("Use Excel value", "ใช้ค่าจาก Excel"),
    "conf.use_app": ("Use app value", "ใช้ค่าจากแอป"),
    "conf.enter_new": ("Enter new value…", "ใส่ค่าใหม่…"),
    "conf.new_value": ("New value for {field}", "ค่าใหม่ของ {field}"),
    "conf.rule": ("Until you choose, neither side is overwritten. Your choice is written to both sides and logged.",
                  "ระหว่างที่ยังไม่เลือก ระบบจะไม่เขียนทับทั้งสองฝั่ง ค่าที่เลือกจะถูกเขียนทั้งสองฝั่งและบันทึกในประวัติ"),
    "conf.need_reason": ("Enter a reason first.", "กรุณาใส่เหตุผลก่อน"),
    "conf.field": ("Field", "ฟิลด์"),
    "fld.start_time": ("Start time", "เวลาเริ่ม"),
    "fld.finish_time": ("Finish time", "เวลาเสร็จ"),
    "fld.earlier": ("earlier value", "ค่าก่อนหน้า"),
    "fld.excel_date": ("Excel date", "วันที่ใน Excel"),
    "rev.intro": ("Values the app refused to guess. Pick a suggestion or enter the value; the clean value is written back to Excel.",
                  "ค่าที่ระบบไม่เดาให้ เลือกค่าที่แนะนำหรือใส่ค่าเอง ระบบจะเขียนค่าที่ถูกต้องกลับลง Excel"),
    "rev.none": ("The review queue is empty.", "ไม่มีรายการรอตรวจ"),
    "col.problem": ("Problem", "ปัญหา"),
    "col.raw": ("Cell as typed", "ค่าที่พิมพ์ในเซลล์"),
    "col.suggest": ("Suggestions", "ค่าที่แนะนำ"),
    "col.other": ("Other value", "ค่าอื่น"),
    "rev.token": ("Problem part: {t}", "ส่วนที่มีปัญหา: {t}"),
    "rev.pick": ("Pick date…", "เลือกวันที่…"),
    "rev.enter": ("Enter value…", "ใส่ค่า…"),
    "rev.drop": ("Remove", "ลบออก"),
    "rev.clear": ("Clear", "ล้าง"),
    "rev.done": ("Resolved. The clean value is written to Excel at the next sync.",
                 "แก้แล้ว ค่าที่ถูกต้องจะถูกเขียนลง Excel ในรอบซิงก์ถัดไป"),
    "prob.ambiguous_date": ("Ambiguous", "กำกวม"),
    "prob.out_of_window": ("Out of window", "นอกช่วงโครงการ"),
    "prob.bad_date": ("Typo", "พิมพ์ผิด"),
    "prob.date_in_time_column": ("Date in time column", "วันที่อยู่ในช่องเวลา"),
    "prob.unknown_status": ("Unknown status", "สถานะไม่รู้จัก"),
    "prob.bad_number": ("Not a number", "ไม่ใช่ตัวเลข"),
    "why.swap": ("Day/month swapped", "วัน/เดือนสลับกัน"),
    "why.both": ("Both readings", "อ่านได้ 2 แบบ"),
    "why.inwin": ("Only reading inside the project window", "อ่านได้แบบเดียวที่อยู่ในช่วงโครงการ"),
    "why.year": ("Typed year fixed", "แก้ปีที่พิมพ์ผิด"),
    "why.month": ("Month name typo fixed", "แก้ชื่อเดือนที่พิมพ์ผิด"),
    "why.drop": ("Remove this part", "ลบส่วนนี้ออก"),
    "why.clear": ("Clear the time cell", "ล้างช่องเวลา"),
    "why.status": ("Closest standard status", "สถานะมาตรฐานที่ใกล้เคียง"),
    # reminder
    "rem.title": ("Send reminder: {id}", "ส่งเตือน: {id}"),
    "rem.to": ("To (email)", "ถึง (อีเมล)"),
    "rem.cc": ("CC (; separated)", "CC (คั่นด้วย ;)"),
    "rem.note": ("Note to include", "ข้อความเพิ่มเติม"),
    "rem.send": ("Send", "ส่ง"),
    "rem.dry": ("Dry run is ON: the email goes to the PMO only.", "โหมด Dry run: อีเมลจะส่งถึง PMO เท่านั้น"),
    "rem.result": ("Reminder: {r}", "ผลการส่งเตือน: {r}"),
    # settings
    "set.title": ("Settings", "ตั้งค่า"),
    "set.excel": ("Excel file", "ไฟล์ Excel"),
    "set.browse": ("Browse…", "เลือกไฟล์…"),
    "set.restart": ("Sync switches to the new file when you press Save.", "sync จะเปลี่ยนไปใช้ไฟล์ใหม่เมื่อกดบันทึก"),
    "set.fail": ("Fail limit X (%)", "เกณฑ์ Fail X (%)"),
    "set.email_time": ("Daily email time", "เวลาส่งอีเมลรายวัน"),
    "set.apply_sched": ("Apply to Windows scheduler", "ตั้งค่าใน Windows Task Scheduler"),
    "set.report_time": ("Weekly report time", "เวลาส่งรายงานประจำสัปดาห์"),
    "set.report_note": ("Mon 09:00 (first workday if Monday is a holiday)",
                        "จันทร์ 09:00 (ถ้าวันจันทร์หยุด ส่งวันทำงานถัดไป)"),
    "set.dry": ("Dry run (emails go to the PMO only)", "Dry run (ส่งอีเมลถึง PMO เท่านั้น)"),
    "set.dry_off_q": ("Turn dry run OFF? Emails will go to the real Report By / CC recipients.",
                      "ปิด Dry run ใช่ไหม? อีเมลจะถูกส่งถึงผู้รับจริง (Report By / CC)"),
    "set.pmo": ("PMO email", "อีเมล PMO"),
    "set.holidays": ("BOT bank holidays", "วันหยุดธนาคาร (BOT)"),
    "set.hol_status": ("Years cached: {y} · last fetch: {f}", "ปีที่มีข้อมูล: {y} · ดึงล่าสุด: {f}"),
    "set.fetch": ("Fetch now", "ดึงข้อมูลตอนนี้"),
    "set.backups": ("Backups", "Backup"),
    "set.backup_dir": ("Folder: {p}", "โฟลเดอร์: {p}"),
    "set.restore": ("Restore selected", "กู้คืนรายการที่เลือก"),
    "set.restore_q": ("Replace the Excel file with backup #{id}? The current file is backed up first. Close the workbook in Excel before continuing.",
                      "แทนที่ไฟล์ Excel ด้วย backup #{id} ใช่ไหม? ระบบจะ backup ไฟล์ปัจจุบันก่อน กรุณาปิดไฟล์ใน Excel ก่อน"),
    "set.email_log": ("Email log", "ประวัติการส่งอีเมล"),
    "set.templates": ("Email templates", "แม่แบบอีเมล"),
    "set.templates_note": ("Thai first, then English. Bodies are shown in the preview files.",
                           "ภาษาไทยก่อน ตามด้วยภาษาอังกฤษ ดูเนื้อหาเต็มได้ในไฟล์ preview"),
    "set.api_key": ("Claude API key", "Claude API key"),
    "set.api_note": ("Paste the key (kept in Windows Credential Manager)",
                     "วาง key (เก็บใน Windows Credential Manager)"),
    "set.api_saved": ("Saved - leave blank to keep it", "บันทึกไว้แล้ว เว้นว่างเพื่อใช้ค่าเดิม"),
    "set.ai_model": ("Claude model", "โมเดล Claude"),
    "set.ai_policy": ("The weekly report sends project data (app/task names, dates, reasons, numbers - no people "
                      "or emails) to Anthropic. Confirm company policy allows it before going live.",
                      "รายงานประจำสัปดาห์ส่งข้อมูลโครงการ (ชื่อแอป/งาน วันที่ เหตุผล ตัวเลข - ไม่มีชื่อคนหรืออีเมล) "
                      "ไปยัง Anthropic กรุณายืนยันว่านโยบายบริษัทอนุญาตก่อนส่งจริง"),
    # Part 5: login, roles, users
    "auth.not_yours": ("Not your row: you can view it but not change it.",
                       "ไม่ใช่รายการของคุณ ดูได้แต่แก้ไขไม่ได้"),
    "auth.read_only": ("Read only: this row is not yours (your role can change only your own rows).",
                       "ดูได้อย่างเดียว: รายการนี้ไม่ใช่ของคุณ (สิทธิ์ของคุณแก้ได้เฉพาะรายการของตัวเอง)"),
    "top.switch": ("Switch user", "เปลี่ยนผู้ใช้"),
    "profile.title": ("Who is using Planning Progress?", "ใครกำลังใช้ Planning Progress?"),
    "profile.sub": ("Your name and email are shown in Edit History. Your email decides your role.",
                    "ชื่อและอีเมลจะแสดงในประวัติการแก้ไข อีเมลเป็นตัวกำหนดสิทธิ์ของคุณ"),
    "profile.first": ("First name", "ชื่อ"),
    "profile.last": ("Last name", "นามสกุล"),
    "profile.email": ("Email", "อีเมล"),
    "profile.save": ("Continue", "ดำเนินการต่อ"),
    "profile.bad_email": ("Type one valid email address.", "กรุณาพิมพ์อีเมลที่ถูกต้องหนึ่งอีเมล"),
    "profile.need_names": ("First name and last name are required.", "กรุณากรอกชื่อและนามสกุล"),
    "profile.known": ("This email is already registered as {n} ({r}). The saved name is used.",
                      "อีเมลนี้ลงทะเบียนแล้วเป็น {n} ({r}) ระบบใช้ชื่อที่บันทึกไว้"),
    "profile.new": ("New email: you start as {r}. The Admin can change it.",
                    "อีเมลใหม่: เริ่มต้นสิทธิ์ {r} Admin เปลี่ยนให้ได้"),
    "profile.inactive": ("{e} is deactivated: ask the Admin.", "{e} ถูกปิดใช้งาน กรุณาติดต่อ Admin"),
    "profile.first_admin": ("First run: nobody uses the app yet. The first person becomes the Admin.",
                            "ใช้งานครั้งแรก: ยังไม่มีผู้ใช้ คนแรกจะเป็น Admin"),
    "profile.first_admin_q": ("Make {n} <{e}> the Admin of Planning Progress? This happens only once.",
                              "ต้องการให้ {n} <{e}> เป็น Admin ของ Planning Progress ใช่ไหม? ทำได้ครั้งเดียวเท่านั้น"),
    "profile.limit": ("No password: anyone using this PC can type any email. Lock Windows (Win+L) when you leave.",
                      "ไม่มีรหัสผ่าน: ใครใช้เครื่องนี้ก็พิมพ์อีเมลใดก็ได้ กรุณาล็อก Windows (Win+L) ทุกครั้งที่ลุกจากเครื่อง"),
    "users.first": ("First name", "ชื่อ"),
    "users.lastname": ("Last name", "นามสกุล"),
    "users.title": ("Users and roles", "ผู้ใช้และสิทธิ์"),
    "users.note": ("Admin only. Users are never deleted: deactivate keeps their history. "
                   "\"Names in Excel\" decide which UAT Plan tasks and defects a QA user owns.",
                   "เฉพาะ Admin ผู้ใช้จะไม่ถูกลบ การปิดใช้งานยังเก็บประวัติไว้ "
                   "\"ชื่อใน Excel\" ใช้ระบุว่างาน UAT Plan และ defect ใดเป็นของผู้ใช้ QA"),
    "users.add": ("+ Add user", "+ เพิ่มผู้ใช้"),
    "users.edit": ("Edit", "แก้ไข"),
    "users.toggle": ("Deactivate / reactivate", "ปิด / เปิดใช้งาน"),
    "users.import": ("Import from Test Progress", "นำเข้าจาก Test Progress"),
    "users.email": ("Email", "อีเมล"),
    "users.name": ("Name", "ชื่อ"),
    "users.role": ("Role", "สิทธิ์"),
    "users.active": ("Active", "ใช้งาน"),
    "users.off": ("Deactivated", "ปิดใช้งาน"),
    "users.last": ("Last used", "ใช้งานล่าสุด"),
    "users.aliases": ("Names in Excel", "ชื่อใน Excel"),
    "users.aliases_help": ("Tick how this person is written in UAT Plan Responsible / Defect Assigned To. "
                           "A cell listing several people counts for each of them.",
                           "เลือกชื่อที่ใช้เขียนบุคคลนี้ในช่อง Responsible ของ UAT Plan / Assigned To ของ Defect "
                           "ช่องที่มีหลายชื่อนับเป็นของทุกคนในช่องนั้น"),
    "users.alias_filter": ("Filter names", "ค้นหาชื่อ"),
    "users.alias_other": ("Other names, separated by ;", "ชื่ออื่น คั่นด้วย ;"),
    "users.add_title": ("Add user", "เพิ่มผู้ใช้"),
    "users.edit_title": ("Edit user", "แก้ไขผู้ใช้"),
    "users.deactivate_q": ("Deactivate {e}? They can no longer sign in. Their history is kept.",
                           "ปิดใช้งาน {e} ใช่ไหม? จะเข้าระบบไม่ได้อีก แต่ประวัติยังอยู่"),
    "users.reactivate_q": ("Reactivate {e}?", "เปิดใช้งาน {e} อีกครั้งใช่ไหม?"),
    "users.import_title": ("Import users from Test Progress", "นำเข้าผู้ใช้จาก Test Progress"),
    "users.import_note": ("Addresses in Report By Email / CC Email that are not users yet. Tick the ones to add, "
                          "check the role, then Save. Nothing is saved before that.",
                          "อีเมลใน Report By Email / CC Email ที่ยังไม่เป็นผู้ใช้ เลือกรายการที่จะเพิ่ม ตรวจสิทธิ์ "
                          "แล้วกดบันทึก ระบบจะไม่บันทึกจนกว่าจะกดบันทึก"),
    "users.import_none": ("No new addresses: Test Progress has no Report By Email / CC Email that is not a user yet.",
                          "ไม่มีอีเมลใหม่ใน Report By Email / CC Email ของ Test Progress"),
    "users.source": ("Found in", "พบใน"),
    "users.apps": ("Apps", "แอป"),
    "users.imported": ("{n} user(s) added.", "เพิ่มผู้ใช้ {n} คนแล้ว"),
    "set.saved": ("Settings saved.", "บันทึกการตั้งค่าแล้ว"),
    # Multi-project add-on
    "proj.label": ("Project", "โปรเจกต์"),
    "proj.new": ("+ New project", "+ สร้างโปรเจกต์"),
    "proj.import": ("Import Excel", "นำเข้าไฟล์ Excel"),
    "proj.new_title": ("New project", "สร้างโปรเจกต์ใหม่"),
    "proj.name": ("Project Name", "ชื่อโปรเจกต์"),
    "proj.folder": ("Folder", "โฟลเดอร์"),
    "proj.pick_folder": ("Choose folder…", "เลือกโฟลเดอร์…"),
    "proj.file_will_be": ("File: {f}", "ไฟล์ที่จะสร้าง: {f}"),
    "proj.create": ("Create", "สร้าง"),
    "proj.created": ("Project '{n}' created: {p}", "สร้างโปรเจกต์ '{n}' แล้ว: {p}"),
    "proj.need_folder": ("Choose the folder for the Excel file.", "กรุณาเลือกโฟลเดอร์สำหรับไฟล์ Excel"),
    "proj.import_title": ("Import an Excel file as a project", "นำเข้าไฟล์ Excel เป็นโปรเจกต์"),
    "proj.import_q": ("Import '{f}' as project '{n}'? The file is not renamed and its other sheets are not touched.",
                      "นำเข้า '{f}' เป็นโปรเจกต์ '{n}' ใช่ไหม? ไฟล์จะไม่ถูกเปลี่ยนชื่อ และชีตอื่นจะไม่ถูกแตะต้อง"),
    "proj.imported": ("Project '{n}' imported: {r}", "นำเข้าโปรเจกต์ '{n}' แล้ว: {r}"),
    "proj.none_title": ("No project yet", "ยังไม่มีโปรเจกต์"),
    "proj.none_manager": ("Create a new project (a new Excel file) or import an existing Excel file.",
                          "สร้างโปรเจกต์ใหม่ (สร้างไฟล์ Excel ใหม่) หรือนำเข้าไฟล์ Excel ที่มีอยู่"),
    "proj.none_user": ("You are not in any project yet. Ask the Admin to add you ({e}).",
                       "คุณยังไม่ได้อยู่ในโปรเจกต์ใด กรุณาติดต่อ Admin เพื่อเพิ่มสิทธิ์ ({e})"),
    "proj.first_admin": ("You will be the Admin of the projects you create.",
                         "คุณจะเป็น Admin ของโปรเจกต์ที่คุณสร้าง"),
    "proj.missing": ("Excel file not found: {p}", "ไม่พบไฟล์ Excel: {p}"),
    "proj.relink": ("Relink file…", "เลือกไฟล์ใหม่ (Relink)…"),
    "proj.relinked": ("Linked: {s}", "เชื่อมไฟล์แล้ว: {s}"),
    "proj.paused": ("Project data was cleared. Reading Excel is paused.",
                    "ข้อมูลของโปรเจกต์ถูกล้างแล้ว ระบบหยุดอ่านไฟล์ Excel ไว้ชั่วคราว"),
    "proj.import_excel": ("Import from Excel", "นำเข้าจาก Excel"),
    "proj.card": ("Project", "โปรเจกต์"),
    "proj.file": ("Excel file", "ไฟล์ Excel"),
    "proj.window": ("Date window", "ช่วงวันที่ที่ยอมรับ"),
    "proj.window_note": ("Set automatically when the project was created or imported. Dates outside this window go "
                         "to the PMO review queue; widen it if the project runs longer.",
                         "ตั้งให้อัตโนมัติตอนสร้างหรือนำเข้าโปรเจกต์ วันที่นอกช่วงนี้จะถูกส่งเข้าคิวตรวจของ PMO "
                         "ถ้าโปรเจกต์ยาวกว่านี้ให้ขยายช่วง"),
    "proj.window_out": ("{field}: {date} is outside this project's date window ({start} - {end}). An Admin, PMO or "
                        "User BU/PM can change the window in Settings > Project.",
                        "{field}: {date} อยู่นอกช่วงวันที่ของโปรเจกต์นี้ ({start} - {end}) ให้ Admin, PMO หรือ "
                        "User BU/PM แก้ช่วงวันที่ได้ที่ ตั้งค่า (Settings) > โปรเจกต์"),
    "proj.window_rereading": ("Reading the Excel file again with the new date window…",
                              "กำลังอ่านไฟล์ Excel ใหม่ด้วยช่วงวันที่ใหม่…"),
    "proj.window_reread_later": ("Settings saved. The Excel file is busy right now, so it will be read again with "
                                 "the new date window automatically at the next sync.",
                                 "บันทึกการตั้งค่าแล้ว ตอนนี้ไฟล์ Excel ไม่ว่าง ระบบจะอ่านไฟล์ใหม่ด้วยช่วงวันที่ใหม่"
                                 "ให้อัตโนมัติในการซิงก์รอบถัดไป"),
    "proj.archive": ("Archive project", "Archive โปรเจกต์"),
    "proj.archive_q": ("Archive '{n}'? It is hidden from the list; all data is kept and it can be restored.",
                       "Archive '{n}' ใช่ไหม? โปรเจกต์จะถูกซ่อน ข้อมูลยังอยู่ครบและนำกลับมาได้"),
    "proj.archived": ("Archived projects", "โปรเจกต์ที่ Archive ไว้"),
    "proj.unarchive": ("Restore selected", "นำกลับมาใช้"),
    "proj.delete": ("Delete selected permanently…", "ลบโปรเจกต์ที่เลือกถาวร…"),
    "proj.delete_title": ("Delete project '{n}' permanently", "ลบโปรเจกต์ '{n}' ถาวร"),
    "proj.delete_will": ("Will be deleted", "สิ่งที่จะถูกลบ"),
    "proj.delete_list": ("The project in the project list, and its whole data folder {p} (database, users and "
                         "roles, attachments, snapshots, workbook backups kept there, logs of this project). "
                         "This can't be undone in the app.",
                         "โปรเจกต์ในรายการโปรเจกต์ และทั้งโฟลเดอร์ข้อมูล {p} (ฐานข้อมูล, ผู้ใช้และสิทธิ์, ไฟล์แนบ, "
                         "สำเนา Excel, backup ของไฟล์ Excel ที่อยู่ในโฟลเดอร์นี้, log ของโปรเจกต์นี้) "
                         "ย้อนกลับในแอปไม่ได้"),
    "proj.delete_kept": ("Not touched", "สิ่งที่ไม่ถูกแตะ"),
    "proj.delete_kept_list": ("The Excel file {p} is not touched (not opened, moved or deleted). Also kept: the "
                              "project history log, the app log files, other projects and shared settings.",
                              "ไฟล์ Excel {p} ไม่ถูกแตะ (ไม่เปิด ไม่ย้าย ไม่ลบ) และยังเก็บไว้: ประวัติของโปรเจกต์, "
                              "ไฟล์ log ของแอป, โปรเจกต์อื่น และค่าที่ใช้ร่วมกัน"),
    "proj.delete_backup": ("A backup zip is made first in {p} (never deleted automatically).",
                           "ระบบจะทำไฟล์ zip สำรองก่อนลบไว้ที่ {p} (ไม่ถูกลบอัตโนมัติ)"),
    "proj.delete_type": ("Type the project name to confirm", "พิมพ์ชื่อโปรเจกต์เพื่อยืนยัน"),
    "proj.delete_go": ("Delete permanently", "ลบถาวร"),
    "proj.delete_done": ("Project deleted. Backup: {p}", "ลบโปรเจกต์แล้ว ไฟล์สำรอง: {p}"),
    "proj.delete_left": ("Some files were in use and are left in {p}. Delete that folder yourself later.",
                         "บางไฟล์ถูกใช้งานอยู่และค้างอยู่ที่ {p} กรุณาลบโฟลเดอร์นี้เองภายหลัง"),
    "proj.shared": ("Shared by all projects", "ตั้งค่าที่ใช้ร่วมกันทุกโปรเจกต์"),
    "proj.shared_note": ("Only an Admin or PMO can change these.", "เฉพาะ Admin หรือ PMO เท่านั้นที่แก้ไขได้"),
    "proj.this": ("This project only", "เฉพาะโปรเจกต์นี้"),
    "proj.switch_pending": ("Saving pending changes to Excel…", "กำลังบันทึกการแก้ไขที่ค้างลง Excel…"),
    "proj.profile_new": ("New email: you get access to the projects whose Test Progress lists this email "
                         "(as QA). Otherwise ask the Admin.",
                         "อีเมลใหม่: จะได้สิทธิ์ QA ในโปรเจกต์ที่มีอีเมลนี้ใน Test Progress ถ้าไม่มี กรุณาติดต่อ Admin"),
    "proj.profile_known": ("This email is already registered as {n}. The saved name is used.",
                           "อีเมลนี้ลงทะเบียนแล้วในชื่อ {n} ระบบใช้ชื่อที่บันทึกไว้"),
    "proj.att_dir": ("Result files folder", "โฟลเดอร์เก็บไฟล์ผลทดสอบ"),
    "proj.att_default": ("Default (this PC): {p}", "ค่าเริ่มต้น (เครื่องนี้): {p}"),
    "proj.att_choose": ("Choose folder…", "เลือกโฟลเดอร์…"),
    "proj.att_reset": ("Use default", "ใช้ค่าเริ่มต้น"),
    "proj.att_note": ("New uploads of this project go here. Files uploaded earlier stay where they are. "
                      "This setting is for this PC only.",
                      "ไฟล์ที่อัปโหลดใหม่ของโปรเจกต์นี้จะเก็บที่นี่ ไฟล์ที่อัปโหลดไปแล้วอยู่ที่เดิม "
                      "ค่านี้ใช้กับเครื่องนี้เท่านั้น"),
    "proj.att_q": ("Save uploaded result files of '{n}' in:\n{p}?",
                   "เก็บไฟล์ผลทดสอบที่อัปโหลดของ '{n}' ที่:\n{p} ใช่หรือไม่"),
    "proj.att_reset_q": ("Use the default folder on this PC for '{n}'?",
                         "ให้ '{n}' กลับไปใช้โฟลเดอร์ค่าเริ่มต้นบนเครื่องนี้ใช่หรือไม่"),
    "proj.att_saved": ("Result files folder saved.", "บันทึกโฟลเดอร์เก็บไฟล์ผลทดสอบแล้ว"),
    "proj.att_not_found": ("Folder not found: {p}", "ไม่พบโฟลเดอร์: {p}"),
    "proj.att_not_writable": ("The app can't write to this folder: {p}", "แอปเขียนไฟล์ลงโฟลเดอร์นี้ไม่ได้: {p}"),
    "proj.att_not_absolute": ("Choose a full folder path: {p}", "กรุณาเลือกโฟลเดอร์แบบ path เต็ม: {p}"),
    "proj.att_inside_data": ("This folder is inside the app's project data and may be deleted with a project. "
                             "Choose another folder: {p}",
                             "โฟลเดอร์นี้อยู่ในข้อมูลโปรเจกต์ของแอปและอาจถูกลบไปพร้อมโปรเจกต์ "
                             "กรุณาเลือกโฟลเดอร์อื่น: {p}"),
    "proj.att_link": ("Paste SharePoint link…", "วางลิงก์ SharePoint…"),
    "proj.att_link_title": ("SharePoint link", "ลิงก์ SharePoint"),
    "proj.att_link_prompt": ("Open the SharePoint folder in the browser and paste the URL from the address bar:",
                             "เปิดโฟลเดอร์ SharePoint ในเบราว์เซอร์ แล้ววาง URL จากแถบที่อยู่ (address bar):"),
    "proj.att_link_q": ("Save uploaded result files of '{n}' in SharePoint:\n{u}\n\nThe app copies them to the "
                        "folder OneDrive syncs on this PC:\n{p}\nOneDrive then uploads them. Continue?",
                        "เก็บไฟล์ผลทดสอบที่อัปโหลดของ '{n}' ที่ SharePoint:\n{u}\n\nแอปจะ copy ไฟล์ไปที่โฟลเดอร์ที่ "
                        "OneDrive sync บนเครื่องนี้:\n{p}\nแล้ว OneDrive จะอัปโหลดขึ้น SharePoint ต่อ ใช่หรือไม่"),
    "proj.att_link_local": ("Local folder synced by OneDrive: {p}", "โฟลเดอร์บนเครื่องที่ OneDrive sync: {p}"),
    "proj.att_link_invalid": ("This is not a SharePoint folder link: {p}\nOpen the folder in the browser and copy "
                              "the URL from the address bar.",
                              "ลิงก์นี้ไม่ใช่ลิงก์โฟลเดอร์ SharePoint: {p}\nกรุณาเปิดโฟลเดอร์ในเบราว์เซอร์ "
                              "แล้ว copy URL จากแถบที่อยู่ (address bar)"),
    "proj.att_link_sharing": ("A sharing link (\"Copy link\") can't be used: {p}\nOpen the folder in the browser "
                              "and copy the URL from the address bar instead.",
                              "ใช้ลิงก์แชร์ (\"Copy link\") ไม่ได้: {p}\nกรุณาเปิดโฟลเดอร์ในเบราว์เซอร์ "
                              "แล้ว copy URL จากแถบที่อยู่ (address bar) แทน"),
    "proj.att_link_not_synced": ("OneDrive on this PC does not sync the library of this link:\n{p}\n\nTo fix: "
                                 "open the SharePoint library in the browser, click Sync or \"Add shortcut to My "
                                 "files\", wait until OneDrive has finished, then try again. With a shortcut, "
                                 "use \"Choose folder…\" and pick the folder inside your OneDrive.",
                                 "OneDrive บนเครื่องนี้ยังไม่ได้ sync library ของลิงก์นี้:\n{p}\n\nวิธีแก้: "
                                 "เปิด library ใน SharePoint ด้วยเบราว์เซอร์ กด Sync หรือ \"Add shortcut to My "
                                 "files\" รอ OneDrive sync เสร็จ แล้วลองใหม่ ถ้าใช้ shortcut ให้กด "
                                 "\"เลือกโฟลเดอร์…\" แล้วเลือกโฟลเดอร์นั้นใน OneDrive ของคุณ"),
    "proj.att_link_not_found": ("The link points to this folder, which is not on this PC yet:\n{p}\nWait until "
                                "OneDrive has finished syncing (or check the link), then try again.",
                                "ลิงก์นี้ชี้ไปที่โฟลเดอร์ที่ยังไม่มีบนเครื่องนี้:\n{p}\nกรุณารอ OneDrive sync "
                                "ให้เสร็จ (หรือตรวจลิงก์อีกครั้ง) แล้วลองใหม่"),
    "proj.att_link_other_org": ("This link is in the SharePoint/OneDrive of another organisation ({org}):\n{p}\n\n"
                                "OneDrive on this PC syncs only {orgs}. Folders can't be synced across "
                                "organisations, so Sync / \"Add shortcut to My files\" won't work.\n\nTo fix: "
                                "(1) download the files in the folder into a folder in your organisation's OneDrive, "
                                "then use \"Choose folder…\" and share that folder with the other team; (2) ask the "
                                "owner to move the folder to a place your organisation syncs; (3) if you have an "
                                "account in that organisation, add it in OneDrive (Settings > Account > Add an "
                                "account), then Sync.",
                                "ลิงก์นี้อยู่ใน SharePoint/OneDrive ของอีกองค์กร ({org}):\n{p}\n\nOneDrive บนเครื่องนี้ "
                                "sync ได้เฉพาะของ {orgs} และ sync ข้ามองค์กรไม่ได้ (กด Sync / \"Add shortcut to My "
                                "files\" จะใช้ไม่ได้)\n\nวิธีแก้: (1) ดาวน์โหลดไฟล์ในโฟลเดอร์มาไว้ในโฟลเดอร์ใน OneDrive "
                                "ขององค์กรคุณ แล้วกด \"เลือกโฟลเดอร์…\" และแชร์โฟลเดอร์นั้นให้ทีมอีกฝั่ง (2) ขอให้เจ้าของ"
                                "ย้ายโฟลเดอร์ไปไว้ที่ที่องค์กรคุณ sync ได้ (3) ถ้ามีบัญชีขององค์กรนั้น ให้เพิ่มบัญชีใน "
                                "OneDrive (Settings > Account > Add an account) แล้วกด Sync"),
    # Project Excel file from a SharePoint link (proj.xl_<ExcelLinkError.code>)
    "proj.import_how": ("How do you want to import the Excel file?", "ต้องการนำเข้าไฟล์ Excel แบบไหน?"),
    "proj.import_file": ("Choose file…", "เลือกไฟล์…"),
    "proj.import_link": ("Import from SharePoint link…", "นำเข้าจากลิงก์ SharePoint…"),
    "proj.relink_link": ("Relink from SharePoint link…", "เลือกไฟล์ใหม่จากลิงก์ SharePoint…"),
    "proj.xl_link_title": ("SharePoint Excel file link", "ลิงก์ไฟล์ Excel บน SharePoint"),
    "proj.xl_link_prompt": ("Paste the link of the .xlsx file on SharePoint (in Excel: File > Info > Copy path):",
                            "วางลิงก์ของไฟล์ .xlsx บน SharePoint (ใน Excel: File > Info > Copy path):"),
    "proj.import_link_q": ("Import the SharePoint file:\n{u}\n\nOneDrive file on this PC:\n{p}\n\nas project "
                           "'{n}'? The file is not renamed and its other sheets are not touched.",
                           "นำเข้าไฟล์บน SharePoint:\n{u}\n\nไฟล์ที่ OneDrive sync บนเครื่องนี้:\n{p}\n\n"
                           "เป็นโปรเจกต์ '{n}' ใช่ไหม? ไฟล์จะไม่ถูกเปลี่ยนชื่อ และชีตอื่นจะไม่ถูกแตะต้อง"),
    "proj.relink_link_q": ("Use the SharePoint file:\n{u}\n\nOneDrive file on this PC:\n{p}\n\nas the Excel file "
                           "of '{n}'?",
                           "ใช้ไฟล์บน SharePoint:\n{u}\n\nไฟล์ที่ OneDrive sync บนเครื่องนี้:\n{p}\n\n"
                           "เป็นไฟล์ Excel ของ '{n}' ใช่ไหม?"),
    "proj.xl_link_invalid": ("This is not a SharePoint file link: {p}\nIn Excel use File > Info > Copy path, "
                             "then paste it here.",
                             "ลิงก์นี้ไม่ใช่ลิงก์ไฟล์บน SharePoint: {p}\nใน Excel ให้ใช้ File > Info > Copy path "
                             "แล้ววางที่นี่"),
    "proj.xl_link_sharing": ("This kind of link can't be used: {p}\nIn Excel use File > Info > Copy path, or in "
                             "SharePoint use Copy link with \"People with existing access\", then paste it here.",
                             "ใช้ลิงก์แบบนี้ไม่ได้: {p}\nใน Excel ให้ใช้ File > Info > Copy path หรือใน SharePoint "
                             "ใช้ Copy link แบบ \"People with existing access\" แล้ววางที่นี่"),
    "proj.xl_link_not_xlsx": ("The link must point to an Excel .xlsx file (not a folder or another file type): {p}",
                              "ลิงก์ต้องชี้ไปที่ไฟล์ Excel .xlsx (ไม่ใช่โฟลเดอร์หรือไฟล์ชนิดอื่น): {p}"),
    "proj.xl_link_not_synced": ("OneDrive on this PC does not sync the library of this link:\n{p}\n\nTo fix: "
                                "open the SharePoint library in the browser, click Sync or \"Add shortcut to My "
                                "files\", wait until OneDrive has finished, then try again. With a shortcut, use "
                                "\"Import Excel\" / \"Relink file…\" and pick the file inside your OneDrive.",
                                "OneDrive บนเครื่องนี้ยังไม่ได้ sync library ของลิงก์นี้:\n{p}\n\nวิธีแก้: "
                                "เปิด library ใน SharePoint ด้วยเบราว์เซอร์ กด Sync หรือ \"Add shortcut to My "
                                "files\" รอ OneDrive sync เสร็จ แล้วลองใหม่ ถ้าใช้ shortcut ให้กด "
                                "\"นำเข้าไฟล์ Excel\" / \"เลือกไฟล์ใหม่ (Relink)…\" แล้วเลือกไฟล์ใน OneDrive ของคุณ"),
    "proj.xl_link_other_org": ("This link is in the SharePoint/OneDrive of another organisation ({org}):\n{p}\n\n"
                               "OneDrive on this PC syncs only {orgs}. Files can't be synced across organisations, "
                               "so Sync / \"Add shortcut to My files\" won't work.\n\nTo fix: (1) download / Save "
                               "a copy of the file into your organisation's OneDrive, then use \"Import Excel\" / "
                               "\"Relink file…\" and share that file with the other team so they can edit it; "
                               "(2) ask the owner to move the file to a place your organisation syncs; (3) if you "
                               "have an account in that organisation, add it in OneDrive (Settings > Account > Add "
                               "an account), then Sync.",
                               "ลิงก์นี้อยู่ใน SharePoint/OneDrive ของอีกองค์กร ({org}):\n{p}\n\nOneDrive บนเครื่องนี้ "
                               "sync ได้เฉพาะของ {orgs} และ sync ข้ามองค์กรไม่ได้ (กด Sync / \"Add shortcut to My "
                               "files\" จะใช้ไม่ได้)\n\nวิธีแก้: (1) ดาวน์โหลด / Save a copy ไฟล์มาไว้ใน OneDrive ของ"
                               "องค์กรคุณ แล้วกด \"นำเข้าไฟล์ Excel\" / \"เลือกไฟล์ใหม่ (Relink)…\" และแชร์ไฟล์นั้นให้"
                               "ทีมอีกฝั่งแก้ไข (2) ขอให้เจ้าของย้ายไฟล์ไปไว้ที่ที่องค์กรคุณ sync ได้ (3) ถ้ามีบัญชีของ"
                               "องค์กรนั้น ให้เพิ่มบัญชีใน OneDrive (Settings > Account > Add an account) แล้วกด Sync"),
    "proj.xl_link_not_found": ("The link points to this file, which is not on this PC yet:\n{p}\nWait until "
                               "OneDrive has finished syncing, check that its folder is not excluded in OneDrive "
                               "\"Choose folders\", or check the link, then try again.",
                               "ลิงก์นี้ชี้ไปที่ไฟล์ที่ยังไม่มีบนเครื่องนี้:\n{p}\nกรุณารอ OneDrive sync ให้เสร็จ "
                               "ตรวจว่าโฟลเดอร์ของไฟล์ไม่ได้ถูกตัดออกใน \"Choose folders\" ของ OneDrive "
                               "หรือตรวจลิงก์อีกครั้ง แล้วลองใหม่"),
    "proj.xl_link_unreadable": ("The file can't be read from OneDrive on this PC:\n{p}\nCheck that OneDrive is "
                                "running and online, then try again.",
                                "อ่านไฟล์จาก OneDrive บนเครื่องนี้ไม่ได้:\n{p}\nกรุณาตรวจว่า OneDrive ทำงานและ"
                                "เชื่อมต่ออินเทอร์เน็ตอยู่ แล้วลองใหม่"),
    "task.new_group":("+ New group…", "+ กลุ่มใหม่…"),
    "task.new_group_title": ("New group title", "ชื่อกลุ่มใหม่"),
    "tp.add": ("+ Add Application", "+ เพิ่ม Application"),
    "app.new": ("New application", "Application ใหม่"),
    "app.name": ("Application (required)", "Application (จำเป็น)"),
    "app.report_by": ("Report By (required)", "Report By (จำเป็น)"),
    "app.email": ("Report By Email", "Report By Email"),
    "app.cc": ("CC Email (separate with ;)", "CC Email (คั่นด้วย ;)"),
    "app.total": ("Total TC", "Total TC"),
    "app.pstart": ("Planned Start (required)", "Planned Start (จำเป็น)"),
    "app.pfinish": ("Planned Finish (required)", "Planned Finish (จำเป็น)"),
    "danger.title": ("Danger zone (temporary, for testing)", "Danger zone (ชั่วคราว สำหรับทดสอบ)"),
    "danger.note": ("Clears this project's data in the app only. The Excel file is never touched.",
                    "ล้างข้อมูลของโปรเจกต์นี้ในแอปเท่านั้น ไฟล์ Excel จะไม่ถูกแตะต้อง"),
    "danger.button": ("Clear project data…", "ล้างข้อมูลโปรเจกต์…"),
    "danger.dialog": ("Clear data of project '{n}'", "ล้างข้อมูลของโปรเจกต์ '{n}'"),
    "danger.cleared": ("Will be cleared", "สิ่งที่จะถูกล้าง"),
    "danger.kept": ("Will be kept", "สิ่งที่จะเก็บไว้"),
    "danger.cleared_list": ("Tasks, applications, defects, reschedule history, Traffic Light history, sync / "
                            "conflicts / review queue, alert and email log, weekly reports, cached "
                            "attachments and Excel copies - for this project only.",
                            "งาน, application, defect, ประวัติเลื่อนวัน, ประวัติ Traffic Light, sync / conflict / "
                            "คิวตรวจ, ประวัติแจ้งเตือนและอีเมล, รายงานประจำสัปดาห์, ไฟล์แนบและสำเนา Excel "
                            "ในเครื่อง - เฉพาะโปรเจกต์นี้"),
    "danger.kept_list": ("The audit log (an entry 'project data cleared' is added), the project and its Excel "
                         "file link, users and roles, settings (X%, dry-run, send time), workbook backups, the "
                         "Excel file itself, shared settings, other projects. A backup zip is made first.",
                         "Audit log (เพิ่มรายการ 'ล้างข้อมูลโปรเจกต์'), ตัวโปรเจกต์และลิงก์ไฟล์ Excel, ผู้ใช้และสิทธิ์, "
                         "การตั้งค่า (X%, dry-run, เวลาส่ง), backup ของไฟล์ Excel, ตัวไฟล์ Excel, ค่าที่ใช้ร่วมกัน, "
                         "โปรเจกต์อื่น ระบบจะทำไฟล์ zip สำรองก่อนล้าง"),
    "danger.live_warning": ("WARNING: 'Clear project data' is turned on while this project is LIVE (dry-run off, "
                            "emails go to real people). Set [features] enable_clear_project = false in config.toml.",
                            "คำเตือน: เปิดฟีเจอร์ 'ล้างข้อมูลโปรเจกต์' อยู่ ขณะที่โปรเจกต์นี้ใช้งานจริง (ปิด dry-run "
                            "อีเมลส่งถึงผู้รับจริง) ให้ตั้ง [features] enable_clear_project = false ใน config.toml"),
    "danger.type": ("Type the project name to confirm", "พิมพ์ชื่อโปรเจกต์เพื่อยืนยัน"),
    "danger.go": ("Clear data", "ล้างข้อมูล"),
    "danger.done": ("Cleared. Backup: {p}", "ล้างข้อมูลแล้ว ไฟล์สำรอง: {p}"),
}

_lang = "en"


def set_lang(lang: str) -> None:
    global _lang
    _lang = "th" if lang == "th" else "en"


def get_lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    en, th = TEXT.get(key, (key, key))
    s = th if _lang == "th" else en
    return s.format(**kw) if kw else s
