# Spec — uat_tracker

> หมายเหตุ: ไฟล์นี้สร้างครั้งแรกในรอบนี้ งานรอบก่อน (T1–T12) ใช้ "ต้องการ" ใน `docs/tasks.md` เป็นเกณฑ์ และผลตรวจอยู่ใน `docs/review.md` รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม

---

# 2026-11-24 — Sync bug fixes B1–B5

> ปรับปรุง 2026-11-24: ใส่คำตอบของผู้ใช้สำหรับ Q1–Q6 แล้ว (ดู "การตัดสินใจของผู้ใช้" ท้าย section)

## เป้าหมาย
แก้บั๊ก 5 ข้อในระบบ sync 2 ทาง (app <-> Excel ผ่าน COM) ของ `src/uat_tracker/` ที่ทำให้:
- ค่าที่ผู้ใช้แก้ในแอประหว่างที่ sync กำลังเขียนลง Excel ไม่ถูกเขียนลง Excel อีกเลย (DB กับ Excel ไม่ตรงกันถาวร) — B1
- เปลี่ยนช่วงวันที่ (date window) หรือ Excel path ใน Settings แล้ว sync ยังใช้ค่าเก่า ทำให้วันที่ถูกล้างและเกิด audit "Edited in Excel" ปลอม หรือยังอ่าน/เขียนไฟล์เดิม — B2
- sync thread ตายเงียบเมื่อ DB ถูก lock แต่ chip ยังแสดง "Synced" — B3
- ชีต/หัวคอลัมน์ใน Excel หาย ทำให้สร้าง backup ใหม่ทุก 1 วินาทีไม่สิ้นสุด และไม่มีสถานะ retry — B4
- สลับโปรเจกต์หรือปิดแอประหว่าง sync รอบยาว ทำให้แอป crash (qFatal) และอาจทิ้ง EXCEL.EXE ที่ซ่อนอยู่ค้างถือไฟล์ — B5

ผู้ได้ประโยชน์: PMO และผู้ใช้ทุกคนที่แก้ข้อมูลในแอปแล้วคาดหวังว่าค่าจะไปถึง Excel ที่แชร์บน OneDrive รวมถึงผู้ดูแลระบบที่ต้องเชื่อสถานะ sync ที่แสดงบนจอได้

## ลำดับการแก้ (บังคับ)
B1 -> B2 -> B3 -> B4 -> B5 (B5 ทำเป็นข้อสุดท้าย)

## ขอบเขต (In scope)
- **B1** (เดิม #1, High) — `services/sync.py` `_flush` :298-305, `_retry` :365-379, `_fail` :355-363 และ `storage/sqlite_repo.py` `set_pending_state` (รวม Protocol ใน `storage/repository.py`): เพิ่ม version guard ให้การเปลี่ยนสถานะ pending มีผลเฉพาะกับแถวที่ยังเป็นเวอร์ชันเดียวกับตอนที่อ่านมา
- **B2** (เดิม #2, High) — `ui/app.py:116`, `ui/main_window.py:189-192`, `ui/screens/settings.py:66-75, 273-302`, `services/importer.py:113`, `config.py:228-229`: sync ต้องใช้ date window **และ Excel path** ล่าสุดหลังเปลี่ยนใน Settings (ใช้กลไกเดียวกันทั้งสองค่า)
- **B3** (เดิม #3, High) — `services/sync.py:460-463` (`watch`), `ui/main_window.py` `SyncThread.run` และ `_status` :256: watch loop ต้องไม่ตายเมื่อ log ลง DB ไม่ได้ มี exponential backoff และ chip ต้องแสดงสถานะ error เมื่อ sync thread ตายด้วย exception
- **B4** (เดิม #5, Medium) — `services/sync.py:268-274`, `excel/writer.py:312-313`, `:620-624`: `HeaderError` ระหว่างเขียนต้องเข้าสถานะ retry แบบเดียวกับ `WriterError` และสร้าง workbook backup ได้ไม่เกินหนึ่งไฟล์ต่อ error episode
- **B5** (เดิม #4, High) — `ui/main_window.py:51-53`, `ui/app.py:121-136, 150-153, 176-180`, `excel/writer.py` `com_call`: ห้ามทิ้ง reference ของ QThread ที่ยังทำงานอยู่ ปิดแอปต้องแสดงหน้าต่าง "กรุณารอ" และหลัง N วินาทีมีปุ่ม "Force close" และส่งสัญญาณหยุดเข้าไปใน `com_call` เพื่อให้การรอ Excel busy จบได้เร็ว

## นอกขอบเขต (Out of scope / Non-goals)
- ข้อค้นพบอื่นจาก bug hunt (#6–#14)
- การออกแบบ locking ใหม่ของ `BEGIN IMMEDIATE` (รวมถึงประเด็นที่ `BEGIN IMMEDIATE` lock `app.db` ที่ ATTACH ไว้ด้วย) ยกเว้นกรณีที่จำเป็นต้องแก้เล็กน้อยเพื่อให้ AC ของ B3 ผ่านจริง
- พฤติกรรมของ OneDrive / AutoSave
- การเปลี่ยนนโยบาย "backup ไม่ถูกลบ" (ยังคงไม่ลบ backup)
- การ restart sync thread อัตโนมัติเมื่อ thread ตาย (ผู้ใช้ยืนยันว่านอกขอบเขต B3 แค่แสดงสถานะ error)
- `SyncService.init_ids` (`sync.py:344-348`) ที่จับแค่ `WriterError` ทำให้ `HeaderError` หลุดออกไปได้ (ผู้ใช้ยืนยันว่านอกขอบเขต)
- การเปลี่ยนไฟล์ Excel ของโปรเจกต์ในโหมด multi-project ซึ่งทำผ่าน Relink (`relink_flow` -> `open_project`) อยู่แล้ว ไม่ได้ผ่านช่อง Excel path ใน Settings
- ฟีเจอร์ UI ใหม่นอกเหนือจากสถานะ chip (B3) และหน้าต่าง "กรุณารอ" / ปุ่ม "Force close" ตอนปิดแอป (B5)

## User stories
- **US-1 (B1)** ในฐานะผู้ใช้ที่แก้ข้อมูลในแอป ฉันต้องการให้ค่าล่าสุดที่ฉันแก้ถูกเขียนลง Excel เสมอ แม้ฉันจะแก้ระหว่างที่ sync กำลังเขียนค่าก่อนหน้า เพื่อให้ Excel ที่ทีมใช้ร่วมกันตรงกับแอป
- **US-2 (B2)** ในฐานะ PMO ฉันต้องการให้การเปลี่ยนช่วงวันที่หรือ Excel path ใน Settings มีผลกับ sync ทันที เพื่อไม่ให้วันที่ถูกล้าง ไม่มีประวัติ "Edited in Excel" ที่ไม่ได้เกิดขึ้นจริง และ sync ทำงานกับไฟล์ที่ฉันเลือก
- **US-3 (B3)** ในฐานะผู้ใช้ ฉันต้องการให้ sync ทำงานต่อได้เมื่อ DB ถูก lock ชั่วคราว และถ้า sync หยุดทำงานจริง ฉันต้องเห็นบนจอเป็นสถานะ error พร้อมเหตุผล เพื่อไม่เข้าใจผิดว่าข้อมูลถึง Excel แล้ว
- **US-4 (B4)** ในฐานะผู้ดูแลระบบ ฉันต้องการให้ปัญหาชีต/หัวคอลัมน์ใน Excel ถูกจัดการเป็น retry ตามรอบปกติ และไม่สร้างไฟล์ backup ซ้ำ เพื่อไม่ให้ดิสก์เต็มและได้รับการแจ้งเตือนเมื่อแก้ไม่ได้
- **US-5 (B5)** ในฐานะผู้ใช้ ฉันต้องการสลับโปรเจกต์หรือปิดแอปได้โดยแอปไม่ crash ไม่ทิ้ง Excel ที่ซ่อนอยู่ค้างถือไฟล์ และถ้าต้องรอนาน ฉันเลือกบังคับปิดได้โดยรู้ความเสี่ยง

## Acceptance criteria

ทุกข้อทดสอบด้วย pytest ได้ โดยใช้ fake opener / fake COM / fake repo หรือ connection ปลอม (ไม่ต้องใช้ Excel จริง) สำหรับ test ฝั่ง Qt ใช้ `QApplication` แบบ offscreen ตามแนวของ `tests/test_ui.py`

### B1 — version guard ของ pending_writeback

- **AC-1** (แก้ระหว่างเขียน -> ไม่ fail)
  Given รายการ field X มี pending ค่า A ถึงคิว (`_due`) และ fake opener ที่ระหว่าง `write_workbook` เรียก `repo.upsert_pending` ของ X เป็นค่า B **โดยใช้ `created_at` เท่ากับของเดิม** (จำลองการแก้ภายในวินาทีเดียวกัน)
  When `flush(force=True)` ทำงานจนจบ (รวม read-back)
  Then แถว pending ของ X มี `value` = B, `status='pending'`, `attempts=0`, `last_error` เป็น NULL และ **ไม่ใช่** `'failed'` และไม่มีข้อความ "Written, but Excel did not read back the same value" ของ X

- **AC-2** (ค่าใหม่ถูกเขียนในรอบถัดไป)
  Given สถานะหลัง AC-1
  When เรียก `flush(force=True)` อีกครั้ง
  Then fake workbook ได้รับค่า B ที่ cell ของ X และหลัง read-back แถว pending ของ X ถูกล้างออกจากคิว (ไม่อยู่ใน `all_pending()`)

- **AC-3** (`_retry` ไม่ทับแถวที่ถูกแก้)
  Given X มี pending ค่า A ถึงคิว และ fake opener แก้ X เป็นค่า B (upsert) แล้ว raise `WorkbookBusy`
  When `flush(force=True)`
  Then ผลเป็น `retry`, แถวของ X มี `value` = B, `attempts=0`, `next_attempt_at` NULL, `first_failed_at` NULL, `last_error` NULL และอยู่ใน `_due()` ทันที ส่วนรายการอื่นในรอบเดียวกันที่ไม่ถูกแก้ได้ `attempts=1` และ `next_attempt_at` ตามตาราง `retry_minutes` ตามเดิม

- **AC-4** (`_fail` ไม่ทับแถวที่ถูกแก้)
  Given X ถึงคิว และระหว่างรอบ flush X ถูก upsert เป็นค่าใหม่ก่อนที่ sync จะเรียก `_fail` กับ X (ทั้งกรณี fail ก่อนเขียน เช่น "Item is no longer in the Excel file" และกรณี `report.failed` จาก writer)
  When `flush(force=True)`
  Then แถวของ X ยังเป็น `status='pending'` ค่าใหม่ ไม่ถูกตั้งเป็น `'failed'`

- **AC-5** (repository level)
  Given แถว pending ที่อ่านมาเป็น snapshot S แล้วถูก `upsert_pending` เปลี่ยนค่า (created_at เดิมหรือใหม่ก็ได้)
  When เรียก `set_pending_state(..., <version guard จาก S>)`
  Then แถวไม่ถูกเปลี่ยนเลย (ทุกคอลัมน์เหมือนหลัง upsert) และถ้าแถวไม่ถูกแก้ระหว่างนั้น การเรียกเดียวกันอัปเดตได้ตามปกติ

- **AC-6** (ทุกจุดใน sync ส่ง guard)
  Given repo spy ที่บันทึกทุกการเรียก `set_pending_state`
  When รัน flush ครบทุกเส้นทาง (written + read-back fail, `_fail`, `_retry`, reset 'writing' ที่ค้าง, `retry_now`)
  Then ทุกการเรียกจาก `SyncService` ส่ง version guard มาด้วย

- **AC-7** (ไม่ถดถอย)
  Given แถวที่ไม่ถูกแก้ระหว่างเขียน
  When flush
  Then พฤติกรรมเหมือนเดิมทุกกรณี (written -> ล้างจากคิว, read-back ไม่ตรง -> failed, retry ตามตาราง) และ test เดิมทั้งหมด (548) ยังผ่าน

### B2 — date window และ Excel path ล่าสุดหลังเปลี่ยนใน Settings

- **AC-8** (sync ใช้ window ใหม่)
  Given โปรเจกต์ที่ window เดิม W1 และ sync (SyncThread / SyncService) ถูกสร้างก่อนเปลี่ยน, รายการที่มีวันที่อยู่ใน W2 แต่อยู่นอก W1 ถูก import ด้วย W2 แล้ว
  When เปลี่ยน window เป็น W2 ผ่าน Settings (`projects.set_window` + บันทึก) แล้ว sync อ่าน Excel อีกครั้ง (`pull(force=True)` หรือรอบถัดไปของ thread)
  Then วันที่ของรายการนั้นยังอยู่ (ไม่ถูกตั้งเป็น NULL) และไม่มี audit ใหม่ที่ `editor` ขึ้นต้นด้วย "Edited in Excel" สำหรับ field วันที่เหล่านั้น

- **AC-9** (window ที่ sync ใช้ = ค่าใน app.db)
  Given window ของโปรเจกต์ใน `app.db` ถูกเปลี่ยนเป็น W2
  When sync ทำ import รอบถัดไป
  Then `DateWindow` ที่ `run_import` ได้รับ คือ W2 (ตรวจด้วย spy / monkeypatch ของ `run_import` หรือ `DateWindow`)

- **AC-10** (Excel path ใหม่: อ่านและเขียนไฟล์ใหม่)
  Given โหมด single-file (ไม่มี project, ช่อง Excel path แสดงใน Settings) sync ทำงานกับไฟล์ P1 และมีไฟล์ P2 อยู่จริง
  When เปลี่ยน Excel path เป็น P2 ใน Settings แล้วบันทึก จากนั้น sync ทำ `pull` และ `flush` รอบถัดไป
  Then `run_import` อ่านจาก P2, fake opener ถูกเรียกด้วย P2 (ไม่ใช่ P1), backup ถูกสร้างจาก P2 และไฟล์ P1 ไม่ถูกเปิดเขียนหรือแก้ไขหลังการเปลี่ยน

- **AC-11** (Excel path ใหม่: watcher ดูไฟล์ใหม่)
  Given สถานการณ์เดียวกับ AC-10 และ Observer ของ watchdog ถูกแทนด้วย fake ที่บันทึก path ที่ `schedule`
  When เปลี่ยน path เป็น P2 แล้วบันทึก
  Then การ watch ที่ทำงานอยู่หลังการเปลี่ยน schedule โฟลเดอร์ของ P2 และ event ของไฟล์ P2 ทำให้เกิด pull ส่วน event ของ P1 ไม่ทำให้เกิด pull

- **AC-12** (ไม่เปลี่ยนค่า -> ไม่มีผลข้างเคียง)
  Given บันทึก Settings โดยไม่เปลี่ยนทั้ง window และ Excel path
  When `_save`
  Then ไม่มีการ restart sync thread เพิ่ม (ถ้าเลือกแนวทาง restart) และพฤติกรรมเดิมของ Settings (PMO email ล่าสุดตาม T5, dry run ฯลฯ) ยังทำงานเหมือนเดิม

### B3 — watch loop ไม่ตายเงียบ, backoff และ chip สะท้อนสถานะจริง

- **AC-13** (log ลง DB ไม่ได้ -> loop ยังอยู่)
  Given `watch()` ที่ใช้ Observer ปลอม (monkeypatch watchdog), `pull`/`flush` raise และ `repo.log_sync` raise `sqlite3.OperationalError("database is locked")`
  When loop ทำงานอย่างน้อย 3 รอบ แล้ว set `stop`
  Then `watch()` ไม่ raise, ทำงานครบทุกรอบจนถูก stop และข้อผิดพลาดถูกบันทึกลง file log (`logging`, ตรวจด้วย `caplog`) อย่างน้อยรอบละครั้ง

- **AC-14** (`on_event` raise -> loop ยังอยู่)
  Given `on_event` ที่ raise ทุกครั้ง
  When loop ทำงานหลายรอบ
  Then `watch()` ไม่ raise จนกว่าจะ stop

- **AC-15** (exponential backoff สูงสุด 60 วินาที)
  Given `stop` ปลอมที่บันทึกค่า timeout ที่ส่งให้ `stop.wait` และรอบของ loop ที่ error ติดกัน 8 รอบ
  When loop ทำงาน
  Then ค่าที่ส่งให้ `stop.wait` หลัง error รอบที่ 1–8 ตามลำดับคือ 1, 2, 4, 8, 16, 32, 60, 60 วินาที (สูตร `min(2 ** (k - 1), 60)` เมื่อ k = จำนวน error ติดกัน) เพดาน 60 วินาทีเป็นค่าคงที่ที่ตั้งชื่อไว้ในโค้ด

- **AC-16** (reset backoff หลังรอบที่สำเร็จ)
  Given error ติดกัน 4 รอบ (รอ 8 วินาที) แล้วตามด้วยรอบที่สำเร็จ แล้ว error อีกครั้ง
  When loop ทำงาน
  Then หลังรอบที่สำเร็จรอ 1 วินาที (ค่าปกติ) และ error ครั้งถัดไปเริ่มนับใหม่ที่ 1 วินาที ส่วน `stop.set()` ยังทำให้ loop จบได้ภายในระยะรอปัจจุบัน

- **AC-17** (thread ตายด้วย exception -> chip error สีแดง + tooltip เหตุผล)
  Given `SyncThread` ที่ `run()` จบด้วย exception ข้อความ M (เช่น `SqliteRepository` หรือ `watch` raise)
  When `MainWindow._status()` ทำงานหลัง thread จบ
  Then `sync_chip` แสดงข้อความ `t("sync.error")` ด้วยสีของสถานะ error (`color:#A3260F; background:#FDE7E3`) และ tooltip มีข้อความ M, ข้อผิดพลาดถูกบันทึกลง file log และไม่มีการเริ่ม SyncThread ใหม่อัตโนมัติ

- **AC-18** (thread จบโดยไม่ได้สั่งหยุด)
  Given `SyncThread` ที่ไม่ได้ถูก `stop()` แต่ไม่ทำงานแล้ว (`isRunning()` เป็น False หลังเคย start) โดยไม่มี exception
  When `_status()`
  Then chip ไม่แสดง `sync.synced`

- **AC-19** (ไม่ถดถอย)
  Given sync thread ทำงานปกติ หรือ `sync_thread is None`
  When `_status()`
  Then chip แสดงเหมือนเดิม (synced / pending / paused / blocked / error / off)

### B4 — HeaderError ระหว่างเขียน และ backup หนึ่งไฟล์ต่อ episode

นิยาม **error episode**: ช่วงของการลองเขียนที่ล้มเหลวติดกัน (ทุกสาเหตุที่เข้า `_retry`) นับจากครั้งแรกที่ล้มเหลวจนถึงการเขียนที่สำเร็จครั้งถัดไป การเขียนที่สำเร็จเป็นจุดจบของ episode

- **AC-20** (ชีตหาย -> retry)
  Given fake opener ที่ `sheet(name)` raise `HeaderError` (จำลอง com_error จาก `Worksheets(name)`) และมีรายการถึงคิว
  When `flush(force=True)`
  Then ไม่มี exception หลุดออกจาก `flush`, ผลเป็น `retry`, ทุกรายการในคิวได้ `attempts=1`, `next_attempt_at` ตามตาราง `retry_minutes` และ `last_error` มีข้อความของ `HeaderError`

- **AC-21** (หัวคอลัมน์หาย -> retry)
  Given workbook ที่หัวคอลัมน์ที่ต้องใช้หายไป (`map_headers` raise `HeaderError` ระหว่าง `apply_writes`)
  When `flush(force=True)`
  Then ผลเหมือน AC-20

- **AC-22** (backup ไม่เกิน 1 ไฟล์ต่อ episode)
  Given สถานการณ์ AC-20 ที่ HeaderError เกิดทุกครั้ง
  When เรียก `flush()` ซ้ำหลายครั้ง ทั้งก่อนถึง `next_attempt_at` และเลื่อนนาฬิกาปลอมผ่านทุกช่วงของตาราง `retry_minutes` จนเกินตาราง
  Then ตลอด episode จำนวนไฟล์ใน `backup_dir` และจำนวนแถว backup ใน DB เพิ่มขึ้นไม่เกิน 1

- **AC-23** (การเขียนที่สำเร็จปิด episode โดยไม่สร้าง backup ที่สอง)
  Given episode ที่มี backup แล้ว 1 ไฟล์ จากนั้นสาเหตุของ error หายไป
  When flush ครั้งถัดไปเขียนสำเร็จ
  Then จำนวน backup ของ episode นั้นยังไม่เกิน 1 และ flush ที่ล้มเหลวครั้งต่อไปหลังจากนั้นเป็น episode ใหม่ ซึ่งสร้าง backup ได้อีก 1 ไฟล์

- **AC-24** (ใช้กับทุกสาเหตุที่เข้า retry)
  Given episode ที่ล้มเหลวด้วย `WorkbookLocked` / `WorkbookBusy` / `RowsMoved` / `WriterError` ซ้ำหลายครั้ง
  When flush ซ้ำผ่านตาราง retry
  Then backup ไม่เกิน 1 ไฟล์ต่อ episode เช่นเดียวกับ AC-22

- **AC-25** (ครบรอบ retry -> error + alert ครั้งเดียว)
  Given HeaderError เกิดทุกครั้งจนครบตาราง `retry_minutes`
  When flush ครั้งที่เกินตาราง
  Then ผลเป็น `error` และส่ง alert ถึง PMO หนึ่งครั้งต่อ episode เหมือน error ประเภทอื่น

- **AC-26** (ไม่เคยบันทึก workbook โดยไม่มี backup)
  Given การเขียนที่สำเร็จ ทั้งแบบไม่มี error มาก่อน และแบบที่ปิด episode
  When flush
  Then มี backup ของ episode/รอบนั้นที่ถูกสร้าง **ก่อน** `book.save()` ถูกเรียกเสมอ (ตรวจด้วยลำดับการเรียกใน fake opener) และการเขียนสำเร็จที่ไม่มี error มาก่อนยังสร้าง backup 1 ไฟล์เหมือนเดิม

### B5 — QThread ไม่ถูกทำลายขณะยังทำงาน และการปิดแอป

- **AC-27** (stop timeout -> เก็บ reference ไว้)
  Given `SyncThread` (หรือ thread ปลอมที่ block จนกว่าจะปล่อย) ที่ยังไม่จบหลัง `stop()` ครบ timeout
  When `AppController._close_current()` / `open_project()` (สลับโปรเจกต์) / `restart_sync()`
  Then object ของ thread นั้นยังถูกอ้างอิงอยู่ใน controller (เช่น retiring list) ตราบที่ `isRunning()` เป็น True และไม่มี qFatal / crash

- **AC-28** (thread จบ -> ปล่อย reference)
  Given thread ใน retiring list
  When thread นั้นจบ (`finished`)
  Then ถูกนำออกจาก retiring list และถูก `deleteLater()` (signal `finished` ต่อกับ `deleteLater`)

- **AC-29** (ปิดแอปตอนไม่มี sync ทำงาน -> ปิดทันที)
  Given ไม่มี thread ที่ยังทำงานอยู่ (ทั้งตัวปัจจุบันและใน retiring list)
  When `AppController.quit()` หรือปิด `MainWindow`
  Then `QApplication.quit()` ถูกเรียกทันทีและไม่มีหน้าต่าง "กรุณารอ"

- **AC-30** (ปิดแอปตอน sync ยังทำงาน -> หน้าต่าง "กรุณารอ")
  Given มี thread ทำงานอยู่ (ตัวปัจจุบันหรือใน retiring list)
  When `AppController.quit()` หรือปิด `MainWindow`
  Then แสดงหน้าต่าง "กรุณารอ" ที่บอกว่ากำลังรอ sync จบ, `QApplication.quit()` **ยังไม่ถูกเรียก** จนกว่าทุก thread จะจบ, เมื่อทุก thread จบหน้าต่างปิดเองและ `QApplication.quit()` ถูกเรียก และระหว่างรอ UI ยังตอบสนอง (ไม่ใช้ `wait()` แบบ block บน UI thread)

- **AC-31** (หลัง N วินาทีมีปุ่ม "Force close" พร้อมคำเตือน)
  Given หน้าต่าง "กรุณารอ" ของ AC-30 และค่าคงที่ที่ตั้งชื่อไว้ในโค้ด (เช่น `QUIT_FORCE_AFTER_S`) มีค่าเริ่มต้น 15 วินาที
  When ยังไม่ครบ N วินาที / ครบ N วินาทีแล้ว (ใน test ใช้ timer ปลอมหรือ monkeypatch ค่าคงที่ให้สั้น)
  Then ก่อนครบ N ปุ่ม "Force close" ไม่แสดง และหลังครบ N ปุ่มแสดงพร้อมข้อความเตือนว่า EXCEL.EXE ที่ซ่อนอยู่อาจยังถือไฟล์ Excel ค้างไว้ ข้อความทั้งสองมีทั้งภาษาไทยและอังกฤษใน i18n

- **AC-32** (กด "Force close")
  Given ปุ่ม "Force close" แสดงอยู่และ thread ยังไม่จบ
  When ผู้ใช้กดปุ่ม
  Then แอปปิดทันทีโดยไม่รอ thread (ผ่านฟังก์ชันออกจากโปรแกรมที่ monkeypatch ได้ใน test) และมี warning ลง file log ว่าบังคับปิดขณะ sync ยังทำงาน

- **AC-33** (stop event ส่งเข้า `com_call`)
  Given `com_call` ที่ fn raise busy error (`RPC_E_CALL_REJECTED`) ทุกครั้ง และ stop event ของ thread นั้นถูก set แล้ว (หรือถูก set ระหว่างรอ)
  When `com_call` ทำงาน
  Then จบด้วย exception ภายในการรอไม่เกิน 1 ช่วง delay (ตรวจด้วย `_sleep` ปลอมว่าไม่ถูกเรียกต่อหลัง stop) แทนการรอจนหมด budget 30 วินาที

- **AC-34** (ยกเลิกกลางคันแล้ว workbook ถูกปิด และคิวไม่หาย)
  Given flush ถูกยกเลิกกลางคันด้วยกลไกของ AC-33
  When `write_workbook` จบ
  Then `book.close()` ถูกเรียก และรายการในคิวยังอยู่ (สถานะ pending หรือ retry ไม่ใช่ failed) เพื่อเขียนต่อเมื่อเปิดโปรเจกต์อีกครั้ง

- **AC-35** (ไม่มีจุดที่ทิ้ง reference)
  Given ทุกเส้นทางที่หยุด sync (`_close_current`, `restart_sync`, `quit`, `MainWindow.closeEvent` กรณี `_owns_sync`, และการ restart ของ B2)
  When thread ยังไม่จบหลัง stop
  Then ไม่มีเส้นทางใดตั้ง reference เป็น `None` โดยไม่ย้ายไปเก็บที่อื่นก่อน

### ทั่วไป
- **AC-36** `pytest -q` ผ่านทั้งหมด: test เดิม 548 ข้อ และ test ใหม่ของ AC-1 ถึง AC-35

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PySide6, SQLite, Excel COM (pywin32) โค้ดตาม PEP 8 และใช้ type hints
- test ห้ามใช้ Excel จริง ใช้ fake opener / fake COM / fake repo ได้ (Observer ของ watchdog ต้อง monkeypatch เพราะยังไม่มี test ของ `watch()` เลย)
- `created_at` ใน `pending_writeback` มีความละเอียดระดับวินาที (`timespec="seconds"`) ดังนั้น version guard ของ B1 **ห้ามพึ่ง `created_at` อย่างเดียว** ต้องจับการแก้ภายในวินาทีเดียวกันได้ (เช่น เทียบ `created_at` + `value` + `excel_value` หรือใช้ตัวนับเวอร์ชัน) กรณีผู้ใช้แก้กลับเป็นค่าเดิมเป๊ะภายในวินาทีเดียวกัน ถือว่าไม่เป็นปัญหา เพราะค่าที่เขียนคือค่าที่ต้องการอยู่แล้ว
- B2 / Excel path: ช่อง Excel path ใน Settings มีเฉพาะโหมด single-file (`settings.py:67`) และ override ถูกใช้เฉพาะเมื่อ `project_id is None` (`config.py:228`) ในโหมดนี้ sync thread อาจเป็นของ `MainWindow` (`_owns_sync`) ไม่ใช่ของ `AppController` กลไกที่เลือกต้องครอบทั้งสองแบบ ข้อความ `set.restart` ("มีผลหลังเปิดแอปใหม่") จะไม่ตรงกับพฤติกรรมใหม่ ให้ปรับหรือเอาออกได้เพราะเป็นส่วนหนึ่งของการแก้นี้
- การเลือกแนวทางทางเทคนิค (เช่น B2 ใช้ restart sync หรือให้ `SyncService` สร้าง cfg/path ใหม่ทุกรอบ, B4 เก็บสถานะ episode ไว้ที่ใด) เป็นหน้าที่ของ architect ตราบที่ผ่าน AC
- ถ้า B2 เลือกแนวทาง restart sync จะเรียก `stop()` ซึ่งมีความเสี่ยงแบบ B5 จนกว่า B5 จะเสร็จ ยอมรับได้ตามลำดับที่กำหนด แต่หลัง B5 เสร็จ เส้นทางนี้ต้องผ่าน AC-27 และ AC-35 ด้วย
- B4: กติกา "backup ไม่เกิน 1 ไฟล์ต่อ episode" ใช้กับทุกสาเหตุที่เข้า retry ไม่ใช่เฉพาะ `HeaderError` ถ้ามี test เดิมที่นับจำนวน backup แล้วขัดกับกติกานี้ ห้ามแก้ test เงียบ ๆ ให้รายงานหัวหน้า/ผู้ใช้ก่อน
- B5: "Force close" เป็นทางเลือกของผู้ใช้ที่ยอมรับความเสี่ยงเอง (EXCEL.EXE ค้าง) ส่วนค่า N = 15 วินาทีปรับได้ที่ค่าคงที่ในโค้ดเท่านั้น (ไม่ต้องมีช่องใน Settings)
- นโยบายเดิมยังคงอยู่: backup ไม่ถูกลบ, ตาราง retry 1/2/5/10/15/30 นาที, email แจ้ง PMO หนึ่งครั้งต่อ episode, lock file กันการเขียนพร้อมกัน

## การตัดสินใจของผู้ใช้ (2026-11-24)
- Q1 (B3) backoff แบบ exponential 1 -> 2 -> 4 ... วินาที สูงสุด 60 วินาที reset หลังรอบที่สำเร็จ -> AC-15, AC-16
- Q2 (B3) thread ตายด้วย exception -> chip สถานะ error สีแดงพร้อม tooltip บอกเหตุผล ไม่ restart อัตโนมัติ -> AC-17
- Q3 (B4) workbook backup ไม่เกิน 1 ไฟล์ต่อ error episode -> AC-22, AC-23, AC-24, AC-26
- Q4 (B5) ปิดแอปขณะ sync ทำงาน -> หน้าต่าง "กรุณารอ" หลัง N = 15 วินาที (ค่าคงที่) มีปุ่ม "Force close" พร้อมคำเตือนเรื่อง EXCEL.EXE -> AC-29 ถึง AC-32
- Q5 (B2) เปลี่ยน Excel path ใน Settings ต้องมีผลกับ sync ด้วย (อยู่ในขอบเขต) -> AC-10, AC-11, AC-12
- Q6 (B4) `init_ids` กับ `HeaderError` -> นอกขอบเขต

## คำถามที่ยังไม่มีคำตอบ
- ไม่มี

---

# 2026-11-25 — หน้าตาใหม่ของเมล Weekly Report และชื่อสถานะ "มีความเสี่ยงล่าช้า"

> แบบที่ผู้ใช้อนุมัติ: Design canvas "Planning Progress – Weekly UAT Report Email" (https://claude.ai/artifact/XxxvEeuHWCk4xKhGRCF4EF) กรอบ `Main` = เมลจริงจากข้อมูล DEMO UAT วันที่ 25-Nov-2026, กรอบ `Appendix` = หน้าตาของแต่ละส่วนตอนที่มีรายการ (ข้อมูลสมมติ)

## เป้าหมาย
เมล Weekly Report ปัจจุบัน (`services/weekly_report.py` `render`) มีตัวหนังสือมาก ทุกจุดเขียนสองภาษา "ไทย / English" ข้อมูลบางอย่างแสดงซ้ำ และมีเรื่องภายในของ PMO ปนอยู่ ทำให้ทีมและผู้บริหารอ่านยาก รอบนี้เปลี่ยนหน้าตาเมลให้สะอาดตา อ่านสถานะได้ในไม่กี่วินาที โดยข้อมูลยังครบ และเปลี่ยนชื่อสถานะ Amber ภาษาไทยเป็น "มีความเสี่ยงล่าช้า" ทั้งในเมลและหน้าจอโปรแกรม

ผู้ได้ประโยชน์: ผู้บริหารและทีมที่ได้รับเมลทุกสัปดาห์ และ PMO ที่ต้องส่งรายงาน

## ขอบเขต (In scope)

### ส่วนที่ 1: ชื่อสถานะ
- **R1** `LABEL_TH[AMBER]` ใน `services/traffic_light.py` เปลี่ยนจาก "มีความเสี่ยง" เป็น "มีความเสี่ยงล่าช้า" และ `LABEL_EN[AMBER]` เปลี่ยนจาก "At risk" เป็น "At risk of delay" ทุกที่ที่อ่านค่านี้จะเปลี่ยนตาม (หน้าจอ `ui/i18n.py` `tag.Amber`, `tp.amber`, เมลแจ้งเตือน `alerts/templates.py` `COLOR_TH`, เมล Weekly Report)
- **R1a Excel** คอลัมน์ Traffic Light ที่ `daily_job._queue_traffic_lights` เขียนจะได้ "At risk of delay" แทน "At risk" ไฟล์ที่ยังมี "At risk" ถูกเขียนทับอัตโนมัติด้วยกลไกเดิม (เทียบค่ากับ `label()`) ใน `resources/project_template.json` แก้ 3 จุด: dropdown `"On track,At risk of delay,Delayed"`, conditional format ที่เทียบ `"At risk"` เป็น `"At risk of delay"` (สีเดิม) และค่าตัวอย่างในแถวข้อมูล
- **R1b เอกสาร** README.md ส่วนที่อธิบายสถานะ (คำอังกฤษและไทย) และ docstring/คอมเมนต์ที่อ้าง "At risk" / "มีความเสี่ยง"

### ส่วนที่ 2: เมล Weekly Report (`services/weekly_report.py`, `services/weekly_data.py`)
- **R2 ภาษา** เนื้อหาเป็นภาษาไทย ภาษาอังกฤษมีเฉพาะชื่อหัวข้อ เป็นบรรทัดเล็กสีเทาใต้หัวข้อไทย ตามตารางนี้
  | หัวข้อไทย | บรรทัดอังกฤษ |
  |---|---|
  | รายงาน UAT ประจำสัปดาห์ · {project} | Weekly UAT Report |
  | สถานะแอป {n} แอป | App status (อยู่บรรทัดเดียวกัน คั่นด้วย ·) |
  | แอปที่ต้องติดตาม | Apps to watch |
  | งาน UAT Plan ที่เลยกำหนด | Overdue UAT Plan tasks |
  | Defect | (ไม่มี เพราะเป็นคำอังกฤษอยู่แล้ว) |
  | เลยวันเป้าหมาย / ไม่มีวันเป้าหมาย | Past fix target / No fix target (อยู่บรรทัดเดียวกัน คั่นด้วย ·) |
  | ครบกำหนดใน 1 สัปดาห์ | Due within 1 week |
  | การเลื่อนวัน {from} ถึง {to} | Reschedules |
  | อื่น ๆ | Other |
  คำที่ทีมใช้อยู่แล้วคงเป็นภาษาอังกฤษได้: Pass, Fail, Defect, Total TC, Planned Finish, UAT Plan, Test Progress, ชื่อแอป, ชื่องาน, สถานะ Defect
- **R3 หัวเมล** `[Planning Progress] รายงาน UAT ประจำสัปดาห์ {project} · {as_of}`
- **R4 ส่วนหัว** "Planning Progress" (เล็ก), ชื่อรายงาน, บรรทัด "Weekly UAT Report", "ข้อมูล ณ {as_of}"
- **R5 บรรทัดสรุป** ในกล่องพื้นเทาอ่อน: "ล่าช้า {n} แอป · มีความเสี่ยงล่าช้า {n} แอป · ข้อมูลไม่ครบ {n} แอป" (สีแดง / ส้ม / เทา) คำนวณจากข้อมูลเดียวกับแถบสถานะ ไม่ใช้ AI
- **R6 ตัวเลขหลัก** 4 ช่อง: ทดสอบแล้ว {pct} พร้อม "{executed} จาก {total} เคส" และแถบ %, Pass, Fail, Defect ที่เปิดอยู่
- **R7 แถบสถานะแอป** แถบสีแบ่งตามสัดส่วน เสร็จ / ล่าช้า / มีความเสี่ยงล่าช้า / ตามแผน / ข้อมูลไม่ครบ พร้อมคำอธิบายสีและจำนวน สถานะที่เป็น 0 ไม่มีช่องในแถบ
- **R8 แอปที่ต้องติดตาม** แสดงแอปสถานะล่าช้า, มีความเสี่ยงล่าช้า และ**ข้อมูลไม่ครบ (ใหม่)** เรียงตามลำดับนั้น แต่ละแอป: จุดสี, ชื่อแอป, ป้ายสถานะ, เหตุผลภาษาไทย 1 บรรทัด, ด้านขวา "{executed}/{total}" (ข้อมูลไม่ครบแสดง "-") และหมายเหตุท้ายส่วน "ตัวเลขด้านขวาคือเคสที่ทดสอบแล้ว / ทั้งหมด" เหตุผลภาษาไทยตามกรณี:
  - เลยวันจบตามแผน: "เลยวันจบตามแผน ({planned_finish}) มา {days_late} วัน และยังไม่เสร็จ"
  - Fail เกินเกณฑ์: "Fail {pct_fail} เกินเกณฑ์ {threshold}"
  - ช้ากว่าเวลา: "ทดสอบได้ {pct_exec} แต่เวลาผ่านไปแล้ว {pct_time}"
  - มี Fail แต่ไม่เกินเกณฑ์: "มี Fail {n} เคส ({pct_fail}) แต่ยังไม่เกินเกณฑ์ {threshold}"
  - ช้ากว่าเวลาและมี Fail ไม่เกินเกณฑ์พร้อมกัน: "ทดสอบได้ {pct_exec} แต่เวลาผ่านไปแล้ว {pct_time} · มี Fail {n} เคส ({pct_fail}) แต่ยังไม่เกินเกณฑ์ {threshold}"
  - ข้อมูลไม่ครบ: "ยังไม่ได้กรอก {fields}" โดย fields คือช่องที่ขาด (Total TC, Planned Start, Planned Finish) คั่นด้วย ", "
- **R9 งาน UAT Plan ที่เลยกำหนด** แสดงเฉพาะงานจาก UAT Plan (งานใน Test Progress ที่เลยกำหนดแสดงใน R8 แล้ว) แต่ละแถว: ID, ชื่องาน, "กำหนด {date}", ด้านขวา "เลยมา {n} วัน" สีแดง ไม่มีรายการแสดง "ไม่มี"
- **R10 Defect** บรรทัดเดียว "เปิดอยู่ {n} · เลยวันเป้าหมาย {n} · ไม่มีวันเป้าหมาย {n}" ถ้ามีรายการ แสดงรายการย่อยใต้หัวเล็ก "เลยวันเป้าหมาย" และ "ไม่มีวันเป้าหมาย" แต่ละแถว: #ID, System, รายละเอียด, บรรทัดเล็ก "{status} · เป้าหมาย {date}" และด้านขวา "เลยมา {n} วัน" (เฉพาะเลยวันเป้าหมาย)
- **R11 ครบกำหนดใน 1 สัปดาห์** ช่วงเปลี่ยนจาก 14 วันเป็น 7 วัน (`days_ahead=7` ของ `build_data`) หัวข้อมีจำนวนงาน จัดกลุ่มตามวันที่ แต่ละงาน: ID, ชื่อ, ป้ายหน้า (UAT Plan / Test Progress) แอปใน Test Progress ที่อยู่ใน R8 มีจุดสีตามสถานะหน้าชื่อ และหมายเหตุท้ายส่วน "จุดสีหน้าชื่อคือแอปที่อยู่ในรายการต้องติดตาม"
- **R12 อื่น ๆ** การเลื่อนวัน {from} ถึง {to} (เช่น "การเลื่อนวัน 18-Nov-2026 ถึง 24-Nov-2026"): ไม่มีแสดง "ไม่มี" ถ้ามี แต่ละแถว: ชื่อ, "{field} {from} → {to}", บรรทัดเล็ก "{date} · {page} · เหตุผล: {reason}" หรือ "แก้ใน Excel ไม่ได้ระบุเหตุผล" และบรรทัด "ข้อขัดแย้งที่ยังเปิด: {n}"
- **R13 ตัดออกจากเมล** ข้อความ "ไม่มีสรุปจาก AI ...", "คิวตรวจของ PMO", "ไม่มีผู้รับใน Report By Email / CC Email ..." และ "ข้ามอีเมลที่ไม่ถูกต้อง ..." ไม่อยู่ในเมลที่ส่ง PMO ได้รับแจ้งแยก: เรื่อง AI และไม่มีผู้รับใช้ `alert_pmo` เดิมในรอบอัตโนมัติ, อีเมลไม่ถูกต้องเพิ่ม `alert_pmo` ใหม่ในรอบอัตโนมัติ (บอกจำนวนและรายการ แบบเดียวกับข้อความเดิม) และในหน้า preview ยังเห็นทั้งสามเรื่อง
- **R14 ท้ายเมล** บรรทัดเดียว "ตัวเลขทั้งหมดคำนวณโดยระบบ Planning Progress ของ PMO ({project}) และส่งอัตโนมัติ" ถ้ามีสรุปจาก AI เพิ่ม "ส่วนสรุปร่างโดย AI (Claude)"
- **R16 สรุปจาก AI** เมื่อ AI ทำงานสำเร็จ วางส่วนสรุปใต้บรรทัดสรุป (R5) ก่อนตัวเลขหลัก (R6) ใช้เฉพาะข้อความภาษาไทยที่ AI เขียน (`summary_th`, `risks` `title_th`/`why_th`, `follow_ups` `action_th`/`why_th`) หัวข้อ "สรุปสำหรับผู้บริหาร (ร่างโดย AI)" / Executive summary, "ความเสี่ยงหลัก" / Top risks, "สิ่งที่ควรติดตาม" / Suggested follow-ups ตามกติกา R2 ข้อความภาษาอังกฤษของ AI ไม่แสดงในเมล เมื่อ AI ไม่สำเร็จ ไม่มีส่วนนี้เลย (R13)
- **R15 HTML สำหรับเมล** ใช้ table + inline style เท่านั้น (ไม่มี flex, grid, `<style>` ภายนอก) เพื่อให้แสดงใน Outlook ได้ ความกว้างเนื้อหา 640px สีตามแบบ: ล่าช้า #DC2626, มีความเสี่ยงล่าช้า #F59E0B (ตัวอักษร #B45309), ตามแผน #16A34A, เสร็จ #2563EB, ข้อมูลไม่ครบ #9CA3AF

## นอกขอบเขต (Out of scope)
- หน้าจอ Dashboard ของโปรแกรม (`services/dashboard.py` `days_ahead=14` ยังเหมือนเดิม) และหน้าจออื่นนอกจากการเปลี่ยนชื่อสถานะตาม R1
- ข้อความ `Light.reason` ภาษาอังกฤษใน `traffic_light.py` ที่บันทึกลงประวัติและ audit ห้ามเปลี่ยน เหตุผลภาษาไทยใน R8 สร้างเฉพาะตอนทำเมล
- `LABEL_EN` ของสถานะอื่น (Delayed / On track / Complete / Missing data) ไม่เปลี่ยน
- การเทียบกับสัปดาห์ก่อน (เช่น % ทดสอบเพิ่มขึ้น) ยังไม่ทำ
- ตาราง/กฎการคำนวณ Traffic Light, ผู้รับเมล, กำหนดการส่ง, เนื้อหาที่ส่งให้ AI (`weekly_ai`)
- เนื้อหาและ prompt ที่ AI ใช้เขียนสรุป

## User stories
- **US-1** ในฐานะผู้บริหาร ฉันต้องการเห็นสถานะรวมของ UAT ในไม่กี่วินาทีที่เปิดเมล เพื่อรู้ว่าโปรเจกต์มีปัญหาหรือไม่
- **US-2** ในฐานะผู้บริหารหรือทีม ฉันต้องการเห็นว่าแอปไหนต้องติดตามและเพราะอะไรเป็นภาษาที่อ่านเข้าใจทันที เพื่อสั่งการหรือแก้ไขได้ตรงจุด
- **US-3** ในฐานะทีม ฉันต้องการรู้งานที่ครบกำหนดในสัปดาห์หน้าและงานไหนมีความเสี่ยงอยู่แล้ว เพื่อวางแผนงานสัปดาห์นี้
- **US-4** ในฐานะ PMO ฉันต้องการให้เรื่องภายใน (AI, คิวตรวจ) ไม่ไปอยู่ในเมลผู้บริหาร แต่ฉันยังได้รับแจ้ง
- **US-5** ในฐานะผู้ใช้โปรแกรม ฉันต้องการให้ชื่อสถานะในหน้าจอกับในเมลตรงกัน คือ "มีความเสี่ยงล่าช้า"

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest โดยเรียก `render` / `build_data` / `generate` กับ repo ทดสอบตามแนวของ `tests/test_weekly.py` และ `tests/test_status_labels.py` ไม่ต้องส่งเมลจริง

### ชื่อสถานะ (R1)
- **AC-1** Given `LABEL_TH` When อ่าน `LABEL_TH[AMBER]` Then ได้ "มีความเสี่ยงล่าช้า" และ `LABEL_EN[AMBER]` ได้ "At risk of delay"
- **AC-2** Given ภาษา UI ไทย When `i18n.t("tag.Amber")` และ `i18n.t("tp.amber")` Then ได้ "มีความเสี่ยงล่าช้า" Given ภาษา UI อังกฤษ Then ได้ "At risk of delay"
- **AC-3a** (Excel) Given แอปสี Amber และค่าใน Excel เป็น "At risk" When `_queue_traffic_lights` Then มีการเขียน "At risk of delay" ลงคอลัมน์ Traffic Light Given ค่าใน Excel เป็น "At risk of delay" อยู่แล้ว Then ไม่เขียนซ้ำ
- **AC-3b** (template) Given `project_template.json` Then dropdown ของ Traffic Light เป็น "On track,At risk of delay,Delayed", conditional format เทียบ "At risk of delay" และไม่มีคำว่า "At risk" ที่ไม่ตามด้วย " of delay" เหลืออยู่
- **AC-3** Given เมลแจ้งเตือนสี Amber When สร้างด้วย `alerts/templates.py` Then มี "มีความเสี่ยงล่าช้า (At risk of delay)"

### เมล Weekly Report
- **AC-4** (หัวเมล) Given project "DEMO UAT" as_of 25-Nov-2026 When `render` Then subject = "[Planning Progress] รายงาน UAT ประจำสัปดาห์ DEMO UAT · 25-Nov-2026"
- **AC-5** (ภาษา) Given ข้อมูลใด ๆ When `render` Then HTML มีบรรทัดอังกฤษตามตาราง R2 และไม่มีข้อความคู่ภาษาเดิม เช่น "Executed", "Overview", "Data as of", "ทดสอบแล้ว / Executed", "Delayed / At risk apps"
- **AC-6** (บรรทัดสรุป) Given ล่าช้า 2, มีความเสี่ยงล่าช้า 3, ข้อมูลไม่ครบ 1 When `render` Then มี "ล่าช้า 2 แอป", "มีความเสี่ยงล่าช้า 3 แอป", "ข้อมูลไม่ครบ 1 แอป"
- **AC-7** (ตัวเลขหลัก) Given executed 260, total 370, pass 255, fail 5, defect เปิด 5 When `render` Then มี "70.3%", "260 จาก 370 เคส", 255, 5 และ "Defect ที่เปิดอยู่"
- **AC-8** (แถบสถานะ) Given จำนวนแต่ละสถานะ When `render` Then คำอธิบายสีมีทั้ง 5 สถานะพร้อมจำนวน และความกว้างของแต่ละช่องในแถบเป็นสัดส่วนของจำนวนแอป สถานะที่เป็น 0 ไม่มีช่อง
- **AC-9** (เหตุผลภาษาไทย) Given แอปแต่ละกรณีของ R8 When `render` Then เหตุผลตรงกับข้อความใน R8 ทุกกรณี (test แยกกรณีละ 1 ข้อ รวม 6 ข้อ)
- **AC-10** (ข้อมูลไม่ครบ) Given แอปที่ไม่มี Total TC When `build_data` และ `render` Then แอปนั้นอยู่ในแอปที่ต้องติดตาม ป้าย "ข้อมูลไม่ครบ" เหตุผล "ยังไม่ได้กรอก Total TC" ด้านขวา "-" และอยู่หลังแอปล่าช้าและมีความเสี่ยงล่าช้า
- **AC-11** (ไม่ซ้ำ) Given แอปใน Test Progress เลย Planned Finish และยังไม่เสร็จ When `render` Then แอปนั้นอยู่ในแอปที่ต้องติดตามพร้อม "มา {n} วัน" และไม่อยู่ในส่วนงาน UAT Plan ที่เลยกำหนด
- **AC-12** (UAT Plan เลยกำหนด) Given งาน UAT Plan ที่เลยกำหนด 1 งาน When `render` Then แสดง ID ชื่อ วันกำหนด และ "เลยมา {n} วัน" Given ไม่มี Then แสดง "ไม่มี"
- **AC-13** (Defect) Given defect เปิด 5 ไม่มีรายการเลยเป้าหมายหรือไม่มีเป้าหมาย When `render` Then มีบรรทัดสรุปและไม่มีรายการย่อย Given มีรายการ Then แสดงรายการใต้หัว "เลยวันเป้าหมาย" / "ไม่มีวันเป้าหมาย" ตาม R10
- **AC-14** (7 วัน) Given งานครบกำหนดวันที่ as_of+7 และ as_of+8 When `build_data` Then มีงาน as_of+7 และไม่มีงาน as_of+8
- **AC-15** (จัดกลุ่มและจุดสี) Given 2 งานวันเดียวกัน และ 1 งานเป็นแอปมีความเสี่ยงล่าช้า When `render` Then วันที่แสดงครั้งเดียวต่อกลุ่ม หัวข้อมีจำนวนงานถูกต้อง และเฉพาะงานของแอปที่อยู่ใน R8 มีจุดสี
- **AC-16** (การเลื่อนวัน) Given ไม่มีการเลื่อนวัน Then แสดง "การเลื่อนวัน {from} ถึง {to}: ไม่มี" (ไม่ใช่ "{from}-{to}") Given มี 1 รายการที่แก้ใน Excel และ 1 รายการที่แก้ในแอปพร้อมเหตุผล Then แสดงตาม R12 ทั้งสองแบบ
- **AC-17** (ตัดเรื่องภายใน) Given ไม่มี Claude API key, คิวตรวจ 1 รายการ, ไม่มีผู้รับ และอีเมลไม่ถูกต้อง 1 รายการ When `generate` Then HTML ที่เก็บไว้ไม่มี "No AI summary", "ไม่มีสรุปจาก AI", "คิวตรวจ" / "review queue", "ไม่มีผู้รับ" และ "ข้ามอีเมลที่ไม่ถูกต้อง"
- **AC-21** (แจ้ง PMO แยก) Given เงื่อนไขเดียวกับ AC-17 When `run_weekly` แบบอัตโนมัติ Then PMO ได้ `alert_pmo` 3 เรื่อง: "Weekly report sent without the AI summary" (เดิม), "Weekly report: no recipients" (เดิม) และเรื่องอีเมลไม่ถูกต้องที่มีจำนวนและรายการ (ใหม่)
- **AC-22** (สรุป AI) Given AI ทำงานสำเร็จ When `render` Then ส่วนสรุปอยู่หลังบรรทัดสรุปและก่อนตัวเลขหลัก มีข้อความ `summary_th`, `title_th`, `action_th` และไม่มี `summary_en`, `title_en`, `action_en` Given AI ไม่สำเร็จ Then ไม่มีหัวข้อ "สรุปสำหรับผู้บริหาร"
- **AC-23** (ท้ายเมล) Given AI สำเร็จ Then ท้ายเมลมี "ส่วนสรุปร่างโดย AI (Claude)" Given ไม่สำเร็จ Then ไม่มี
- **AC-18** (HTML สำหรับเมล) Given HTML จาก `render` Then ไม่มี `display:flex`, `display:grid` และ `<style` และไม่มีเครื่องหมาย — หรือ –
- **AC-19** (ข้อมูลไม่เปลี่ยน) Given ข้อมูลชุดเดียวกัน When เทียบตัวเลขในเมลใหม่กับ `build_data` Then ทุกตัวเลขตรงกัน (ไม่มีการคำนวณใหม่ใน `render`)
- **AC-20** `pytest -q` ผ่านทั้งหมด test ใน `tests/test_status_labels.py` และ `tests/test_weekly.py` ที่ตรวจข้อความเดิม (เช่น "มีความเสี่ยง", "At risk", "แอปที่ล่าช้า / มีความเสี่ยง", "No AI summary") ต้องแก้ให้ตรงกับ spec นี้ ห้ามลบ test ทิ้ง

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PEP 8, type hints, pytest
- `weekly_data.build_data` เป็นที่เดียวที่คำนวณตัวเลข `render` แค่จัดหน้า (หลักการเดิมของ Part 6)
- เปลี่ยนชื่อ key `due_next_2_weeks` เป็นชื่อที่ตรงกับ 7 วันได้ แต่ข้อมูลนี้ถูกส่งให้ AI ด้วย ถ้าเปลี่ยนชื่อ key ต้องตรวจว่า `weekly_ai` ยังทำงานและ test ของ AI ผ่าน
- รายงานเก่าที่เก็บใน `weekly_report` (HTML เดิม) ไม่ต้องแปลงใหม่
- **ผลกับไฟล์ Excel ที่มีอยู่แล้ว** (ผู้ใช้รับทราบ 25-Nov-2026): template ใหม่มีผลเฉพาะโปรเจกต์ที่สร้างใหม่ ไฟล์ Excel เดิมยังมี dropdown และ conditional format ของคำ "At risk" เมื่อโปรแกรมเขียน "At risk of delay" ลงไป cell นั้นจะไม่มีสีส้มตาม conditional format เดิม และไม่ตรงกับ dropdown เดิม (การเขียนผ่าน COM ไม่ถูก validation บล็อก) ผู้ใช้ต้องแก้ dropdown และ conditional format ในไฟล์เดิมเอง การแก้ไฟล์ Excel เดิมอัตโนมัติอยู่นอกขอบเขต
- การเลือกวิธีสร้างเหตุผลภาษาไทย (ใน `weekly_data` หรือ `weekly_report`) เป็นหน้าที่ architect ตราบที่ AC-9 ผ่านและไม่แก้ `Light.reason`

## การตัดสินใจของผู้ใช้ (2026-11-25)
- เมลต้องสะอาดตา ตัวหนังสือน้อย แต่ข้อมูลครบ
- ครบกำหนดแสดง 1 สัปดาห์ -> R11, AC-14
- ทำข้อเสนอ 1-8 (บรรทัดสรุป, ไม่แสดงซ้ำ, เหตุผล Mobile App, ข้อมูลไม่ครบ, ตัดเรื่องภายใน, แบบตอนมีรายการ, จุดสี, หัวเมลสั้น) -> R5, R8-R13, R3
- "มีความเสี่ยง" เปลี่ยนเป็น "มีความเสี่ยงล่าช้า" ทั้งหน้าจอและเมล -> R1
- ไม่ตัดภาษาอังกฤษ ใส่เฉพาะใต้หัวข้อ -> R2
- Q1 สรุปจาก AI วางบนสุด ใช้ภาษาไทย -> R16, AC-22, AC-23
- Q2 ข้อความเรื่องผู้รับตัดออกจากเมล แจ้ง PMO แยก -> R13, AC-17, AC-21
- Q3 ช้ากว่าเวลาและมี Fail เขียนเหตุผลทั้งสองท่อน -> R8, AC-9
- Q4 "At risk" เปลี่ยนเป็น "At risk of delay" -> R1, AC-1 ถึง AC-3
- Q4 ยืนยันอีกครั้งหลังแจ้งว่ากระทบ Excel: เปลี่ยนทั้งหมดรวม Excel และ template -> R1a, R1b, AC-3a, AC-3b
- ช่วงวันที่ของการเลื่อนวันใช้ "ถึง" คั่นแทน "-" เพราะวันที่มีขีดอยู่แล้ว อ่านยาก: "การเลื่อนวัน {from} ถึง {to}" เช่น "การเลื่อนวัน 18-Nov-2026 ถึง 24-Nov-2026" -> R2, R12, AC-16

## คำถามที่ยังไม่มีคำตอบ
- ไม่มี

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

# 2026-11-25 — เลือกโฟลเดอร์เก็บไฟล์ผลทดสอบแยกตามโปรเจกต์ (Per-project attachment folder)

> requirement ผู้ใช้: ต้องเลือกได้ว่าไฟล์ผลทดสอบที่อัปโหลดจะเก็บที่ไหน ผู้ใช้เลือกแบบ **ตั้งค่าแยกต่อโปรเจกต์** แต่ละโปรเจกต์มีโฟลเดอร์ปลายทางของตัวเองได้ (เช่น โฟลเดอร์ OneDrive / SharePoint ที่ sync ลงเครื่อง) ไฟล์ทุกไฟล์ที่อัปโหลดในโปรเจกต์นั้นไปที่โฟลเดอร์นั้น ถ้าโปรเจกต์ไม่ได้ตั้งไว้ ให้ทำงานเหมือนเดิม (`<data_dir>/attachments` = `%LOCALAPPDATA%\PlanningProgress\projects\<id>\attachments`)
> ข้อที่ PM ตั้งเป็นสมมติฐานไว้ทำเครื่องหมาย **(สมมติฐาน — รอยืนยัน)** และสรุปไว้ท้าย section (B1 ถึง B9)

## เป้าหมาย
ตอนนี้ `services/attachments.py` `upload()` copy ไฟล์ไปที่ `cfg.attachment_dir` (`config.py`: `data_dir / "attachments"`) เสมอ ซึ่งอยู่ใน `%LOCALAPPDATA%` ของเครื่องที่อัปโหลด คนอื่นในทีมจึงเปิดไฟล์ผลทดสอบไม่ได้ และไฟล์ไม่ได้ถูก backup ไปกับ OneDrive / SharePoint ของทีม รอบนี้ให้แต่ละโปรเจกต์ตั้งโฟลเดอร์ปลายทางของไฟล์แนบเองได้ ถ้าไม่ตั้ง ใช้ที่เดิม

ผู้ได้ประโยชน์: Admin / PMO ที่ต้องการให้ไฟล์ผลทดสอบอยู่ในที่เก็บกลางของทีม และ QA / User BU/PM ที่อัปโหลดไฟล์ (ไม่ต้องทำอะไรเพิ่ม ไฟล์ไปที่ที่ถูกต้องเอง)

## ขอบเขต (In scope)
- **F1 การเก็บค่า** เพิ่มค่า "โฟลเดอร์ไฟล์แนบ" ต่อโปรเจกต์ เก็บเป็น column ใหม่ที่ว่างได้ (เช่น `attachment_dir TEXT`, NULL = ค่าเริ่มต้น) ในตาราง `project` ของ `app.db` ผ่าน migration ใหม่ `storage/migrations_app/003_*.sql` (ห้ามแก้ `001_app.sql`, `002_project_delete.sql`) และเพิ่มใน `PROJECT_COLS` ของ `storage/app_db.py` ให้ `update_project` ใช้ได้ **(สมมติฐาน — รอยืนยัน: เก็บใน `app.db` แบบเดียวกับ `window_start` / `window_end` ไม่ใช่ใน settings ของ tracker.db)**
- **F2 การใช้ค่า** `projects.project_config()` ส่งค่านี้เข้า `Config` ทำให้ `cfg.attachment_dir` คืน
  - path ที่ตั้งไว้ ถ้าโปรเจกต์มีค่า
  - `data_dir / "attachments"` ถ้าค่าเป็น NULL หรือว่าง (พฤติกรรมเดิมทุกประการ)
  - โหมด single-file (ไม่มี project, `cfg.project_id is None`) ใช้ `data_dir / "attachments"` เหมือนเดิม
  ทุกทางที่อัปโหลด (หน้า Test Progress และ CLI `cli_alerts.py` ที่เรียก `upload()`) ได้ผลเดียวกันเพราะใช้ `cfg` ของโปรเจกต์
- **F3 ผู้ที่ตั้ง / เปลี่ยนได้** เฉพาะ Admin หรือ PMO **ของโปรเจกต์นั้น** (ตรวจด้วย `role_in(base, project, email)` อยู่ใน `MANAGER_ROLES`) role อื่น (QA, User BU/PM) และผู้ที่ไม่ได้เป็นสมาชิกโปรเจกต์นั้น ทำไม่ได้ **(สมมติฐาน — รอยืนยัน: ต่างจาก Relink / Archive ที่ใช้ `require_manager` คือ Admin/PMO ของโปรเจกต์ใดก็ได้)**
- **F4 service** ฟังก์ชันใหม่ใน `services/projects.py` (เช่น `set_attachment_dir(base, appdb, person, project_id, folder: Path | None)`, ชื่อจริง architect เลือก) ที่ทำตามลำดับ: ตรวจว่ามีโปรเจกต์ -> ตรวจสิทธิ์ (F3) -> ตรวจโฟลเดอร์ (F5) -> บันทึกค่าและ event (F8) ใน transaction เดียวของ `app.db` `folder=None` (หรือ string ว่าง) = กลับไปใช้ค่าเริ่มต้น
- **F5 การตรวจตอนตั้งค่า** (ไม่ผ่านข้อใด -> raise `ProjectError` ที่บอกเหตุผล และไม่บันทึกอะไร ไม่มี event)
  1. ตัดช่องว่างหน้า/หลังและเครื่องหมาย `"` ที่ครอบ path ออกก่อนตรวจ
  2. ต้องเป็น absolute path (รวม UNC เช่น `\\server\share\...`) path แบบ relative ไม่รับ
  3. ต้องมีอยู่จริงและเป็นโฟลเดอร์ (`is_dir()`) ระบบไม่สร้างโฟลเดอร์ปลายทางให้เอง
  4. ต้องเขียนได้: ทดลองสร้างไฟล์ชั่วคราวในโฟลเดอร์นั้นแล้วลบทิ้ง (สร้างหรือลบไม่ได้ = ไม่ผ่าน) หลังตรวจต้องไม่มีไฟล์ทดสอบเหลือในโฟลเดอร์
  5. ห้ามอยู่ภายใต้ `<root>/projects/` (โฟลเดอร์ข้อมูลของโปรเจกต์ใดก็ได้ในเครื่อง) เพราะ Delete project / Clear project data ลบโฟลเดอร์ในนั้นได้ ถ้าต้องการใช้ที่เดิมให้กด "ใช้ค่าเริ่มต้น" แทน **(สมมติฐาน — รอยืนยัน)**
  6. ตั้งค่าเป็นค่าเดิม (path เดียวกันหลัง normalize) -> ไม่บันทึกและไม่มี event ใหม่ (ไม่ใช่ error)
  การกลับไปใช้ค่าเริ่มต้นไม่ต้องตรวจข้อ 2 ถึง 5
- **F6 การตรวจตอนอัปโหลด** (โฟลเดอร์ที่ตั้งไว้อาจหายหรือใช้ไม่ได้ภายหลัง เช่น OneDrive ยังไม่ sync / ยังไม่ login, ไดรฟ์เครือข่ายหลุด, โฟลเดอร์ถูกลบหรือเปลี่ยนชื่อ, สิทธิ์ถูกถอน)
  1. ก่อน copy ถ้าโฟลเดอร์ที่ตั้งไว้ไม่มีอยู่หรือไม่ใช่โฟลเดอร์ -> raise error เฉพาะ (เช่น subclass ของ `UploadError` ชื่อ `AttachmentFolderUnavailable` ที่มี path อยู่ในตัว, architect เลือกชื่อ) ระบบ**ไม่สร้าง**โฟลเดอร์ที่ตั้งไว้ใหม่เอง (กันการสร้างโฟลเดอร์ปลอมนอก OneDrive ตอนไดรฟ์ยังไม่ mount) แต่ยังสร้างโฟลเดอร์ย่อยของ item (F7) ภายในโฟลเดอร์ที่มีอยู่ได้เหมือนเดิม
  2. ถ้าสร้างโฟลเดอร์ย่อย / copy / อ่านไฟล์ปลายทางเพื่อตรวจ hash แล้วเกิด `OSError` (เช่น `PermissionError`, ดิสก์เต็ม, ไดรฟ์หลุดกลางทาง) -> raise error เดียวกับข้อ 1 และลบไฟล์ปลายทางที่ copy ไปได้ไม่ครบ (ถ้าลบได้)
  3. ทั้งข้อ 1 และ 2: ไม่มีแถว attachment ใหม่, ไม่มี audit, TC/Result Complete ไม่เปลี่ยน, ไม่มี pending write-back (เหมือนกรณี error อื่นของ `upload()` ในปัจจุบัน)
  4. **ไม่ fallback** ไปเก็บที่ `<data_dir>/attachments` แบบเงียบ ๆ เพราะผู้ใช้ตั้งใจให้ไฟล์อยู่ในที่เก็บกลาง **(สมมติฐาน — รอยืนยัน)**
  5. บันทึก warning ลง file log (`<root>/logs/`) ที่มี project id, item id และ path ของโฟลเดอร์
  6. หน้า Test Progress แสดงข้อความแปลแล้ว (F10 key `tp.folder_unavailable`) ที่มี path ของโฟลเดอร์ และแนะนำให้ตรวจว่า OneDrive / ไดรฟ์ sync อยู่ แล้วลองใหม่ หรือให้ Admin/PMO เปลี่ยนโฟลเดอร์
  7. ไม่ตรวจสถานะการ sync ของ OneDrive โดยตรง (ไม่มี API ที่เชื่อถือได้) ถ้าโฟลเดอร์มีอยู่และเขียนได้ ถือว่าใช้ได้
- **F7 โครงสร้างโฟลเดอร์ย่อย** ภายในโฟลเดอร์ที่เลือกใช้โครงสร้างเดียวกับปัจจุบัน: `<โฟลเดอร์ที่เลือก>/<item_id ที่ sanitize แล้ว>/<stamp>_<ชื่อไฟล์เดิม>` (กติกา sanitize, stamp และการเติม `_2`, `_3` เมื่อชื่อซ้ำ คงเดิม ไฟล์เดิมไม่ถูกเขียนทับไม่ว่ากรณีใด) **(สมมติฐาน — รอยืนยัน: ไม่เพิ่มชั้นชื่อโปรเจกต์ ดูคำถาม Q2)**
- **F8 audit / event**
  - ทุกครั้งที่ค่าเปลี่ยน (ตั้งใหม่, เปลี่ยน, กลับเป็นค่าเริ่มต้น) เพิ่มแถว `project_event` ใน `app.db`: `action = "attachment_dir"`, `project_id`, `editor = person.editor`, `detail = "<ค่าเดิม> -> <ค่าใหม่>"` โดยค่าว่างแสดงเป็น `(default)` (แบบเดียวกับ action `"window"` ของ `set_window`)
  - การอัปโหลดยังบันทึก audit ใน tracker.db เหมือนเดิม (field `attachment` และ `tc_result_complete`) และแถว attachment มี `stored_path` เป็น path เต็มของไฟล์ในโฟลเดอร์ที่ใช้จริง ณ ตอนอัปโหลด
- **F9 ไฟล์เดิมไม่ย้าย** เมื่อเปลี่ยนโฟลเดอร์หรือกลับเป็นค่าเริ่มต้น ไฟล์ที่อัปโหลดไปแล้วอยู่ที่เดิม ไม่ถูก copy / move / ลบ และ `stored_path` ของแถว attachment เดิมไม่ถูกแก้ เฉพาะการอัปโหลดหลังเปลี่ยนเท่านั้นที่ไปโฟลเดอร์ใหม่ สถานะ "อัปโหลดแล้ว" ของ item (`views.py`, `daily_job.py` ที่ดูจาก `repo.attachments()`) ไม่เปลี่ยน
- **F10 UI (หน้า Settings, การ์ดโปรเจกต์ `_project_card` ใน `ui/screens/settings.py`)** เพิ่มแถว "โฟลเดอร์เก็บไฟล์ผลทดสอบ" ใต้แถว Excel file
  - แสดงค่าปัจจุบัน: path ที่ตั้งไว้ หรือข้อความ "ค่าเริ่มต้น (เครื่องนี้)" พร้อม path `<data_dir>/attachments`
  - ปุ่ม "เลือกโฟลเดอร์…" (เปิด `QFileDialog.getExistingDirectory`) และปุ่ม "ใช้ค่าเริ่มต้น" (แสดง/enable เฉพาะเมื่อมีค่าที่ตั้งไว้) แสดงเฉพาะผู้ที่มีสิทธิ์ตาม F3 ผู้อื่นเห็นค่าปัจจุบันแบบอ่านอย่างเดียว
  - หมายเหตุสีจาง: ไฟล์ที่อัปโหลดแล้วไม่ย้ายตาม (F9) และค่านี้ตั้งบนเครื่องนี้เท่านั้น
  - เลือกโฟลเดอร์ / กดใช้ค่าเริ่มต้นแล้วบันทึกทันที (แบบ Relink ไม่ผูกกับปุ่ม Save ของหน้า) โดยถามยืนยันก่อน สำเร็จ -> แสดงข้อความสำเร็จ, reload `cfg` ของโปรเจกต์ปัจจุบันให้การอัปโหลดถัดไปใช้ค่าใหม่ทันทีโดยไม่ต้อง restart และ refresh การ์ด ไม่สำเร็จ -> แสดง error ผ่าน `error()` และค่าไม่เปลี่ยน
  - ยกเลิก dialog เลือกโฟลเดอร์ หรือตอบ "ไม่" ตอนยืนยัน -> ไม่เรียก service
- **F11 i18n** ข้อความใหม่ทุกข้อความอยู่ใน `ui/i18n.py` มีทั้ง EN และ TH (ข้อความจริงปรับได้โดย architect/developer ตราบที่ความหมายตรง) ข้อเสนอ:

  | key | EN | TH |
  |---|---|---|
  | `proj.att_dir` | Result files folder | โฟลเดอร์เก็บไฟล์ผลทดสอบ |
  | `proj.att_default` | Default (this PC): {p} | ค่าเริ่มต้น (เครื่องนี้): {p} |
  | `proj.att_choose` | Choose folder… | เลือกโฟลเดอร์… |
  | `proj.att_reset` | Use default | ใช้ค่าเริ่มต้น |
  | `proj.att_note` | New uploads of this project go here. Files uploaded earlier stay where they are. This setting is for this PC only. | ไฟล์ที่อัปโหลดใหม่ของโปรเจกต์นี้จะเก็บที่นี่ ไฟล์ที่อัปโหลดไปแล้วอยู่ที่เดิม ค่านี้ใช้กับเครื่องนี้เท่านั้น |
  | `proj.att_q` | Save uploaded result files of '{n}' in:\n{p}? | เก็บไฟล์ผลทดสอบที่อัปโหลดของ '{n}' ที่:\n{p} ใช่หรือไม่ |
  | `proj.att_reset_q` | Use the default folder on this PC for '{n}'? | ให้ '{n}' กลับไปใช้โฟลเดอร์ค่าเริ่มต้นบนเครื่องนี้ใช่หรือไม่ |
  | `proj.att_saved` | Result files folder saved. | บันทึกโฟลเดอร์เก็บไฟล์ผลทดสอบแล้ว |
  | `proj.att_not_found` | Folder not found: {p} | ไม่พบโฟลเดอร์: {p} |
  | `proj.att_not_writable` | The app can't write to this folder: {p} | แอปเขียนไฟล์ลงโฟลเดอร์นี้ไม่ได้: {p} |
  | `proj.att_not_absolute` | Choose a full folder path | กรุณาเลือกโฟลเดอร์แบบ path เต็ม |
  | `proj.att_inside_data` | This folder is inside the app's project data and may be deleted with a project. Choose another folder. | โฟลเดอร์นี้อยู่ในข้อมูลโปรเจกต์ของแอปและอาจถูกลบไปพร้อมโปรเจกต์ กรุณาเลือกโฟลเดอร์อื่น |
  | `tp.folder_unavailable` | Can't save to the result files folder:\n{p}\nCheck that OneDrive / the network drive is connected and synced, then try again, or ask an Admin/PMO to change the folder. Nothing was saved. | บันทึกลงโฟลเดอร์เก็บไฟล์ผลทดสอบไม่ได้:\n{p}\nกรุณาตรวจว่า OneDrive / ไดรฟ์เครือข่ายเชื่อมต่อและ sync อยู่ แล้วลองใหม่ หรือแจ้ง Admin/PMO ให้เปลี่ยนโฟลเดอร์ ยังไม่มีการบันทึกใด ๆ |

  error จาก service (`ProjectError`) ปัจจุบันเป็นภาษาอังกฤษ ให้ UI แสดงข้อความแปลจาก key ข้างบนสำหรับกรณี F5 ข้อ 2 ถึง 5 (architect เลือกวิธี map เช่น error code ใน exception)
- **F12 ความเข้ากันกับ Clear project data และ Delete project** ไฟล์ในโฟลเดอร์ที่ผู้ใช้เลือก (นอก `<root>/projects/<id>/`) **ไม่ถูกลบ ไม่ถูก zip และไม่ถูกเขียนทับ** โดย Clear project data, การ restore ของ Clear project data และ Delete project ทั้งสามฟีเจอร์ทำงานกับ `<data_dir>/attachments` ของโปรเจกต์เหมือนเดิมเท่านั้น (ปัจจุบัน `clear_project._backup` และ `restore_backup` อ้าง `cfg.attachment_dir` ต้องเปลี่ยนให้อ้างโฟลเดอร์ local `<data_dir>/attachments` ไม่ใช่โฟลเดอร์ที่ตั้งไว้) เพราะโฟลเดอร์ที่เลือกอาจเป็นที่เก็บกลางที่ใช้ร่วมกับโปรเจกต์อื่นหรือคนอื่น **(สมมติฐาน — รอยืนยัน)**
- **F13 เอกสาร** แก้ docstring บรรทัดแรกของ `services/attachments.py` ("copied under <data_dir>/attachments/...") ให้ตรงกับพฤติกรรมใหม่ และ README ส่วนไฟล์แนบ (ถ้ามี)

## นอกขอบเขต (Out of scope)
- การย้าย / copy ไฟล์ที่อัปโหลดไปแล้วไปโฟลเดอร์ใหม่ และการแก้ `stored_path` เดิม (F9)
- การตั้งค่าโฟลเดอร์รวมสำหรับทุกโปรเจกต์ (global) หรือแยกตาม user
- การ sync ค่านี้ข้ามเครื่อง (`app.db` อยู่ในเครื่อง แต่ละเครื่องต้องตั้งเอง)
- การตรวจสถานะ sync ของ OneDrive / SharePoint, การเรียก SharePoint / Graph API โดยตรง
- การ fallback ไปเก็บ local แล้ว sync ขึ้นภายหลัง (คิวอัปโหลดค้าง)
- การสร้างโฟลเดอร์ปลายทางให้อัตโนมัติ
- หน้าจอเปิด / ดาวน์โหลด / ลบไฟล์แนบ
- คำสั่ง CLI สำหรับตั้งโฟลเดอร์ (ดูคำถาม Q5)
- การเปลี่ยนชนิดไฟล์ที่รับ, ขนาดสูงสุด, หรือกติกาการตรวจ SHA-256
- การเปลี่ยนสิทธิ์การอัปโหลด (`auth.UPLOAD`)

## User stories
- **US-1** ในฐานะ Admin หรือ PMO ของโปรเจกต์ ฉันต้องการตั้งโฟลเดอร์เก็บไฟล์ผลทดสอบของโปรเจกต์เป็นโฟลเดอร์ OneDrive / SharePoint ของทีม เพื่อให้ทีมเปิดไฟล์ได้และไฟล์ถูก backup
- **US-2** ในฐานะ Admin หรือ PMO ฉันต้องการเปลี่ยนโฟลเดอร์หรือกลับไปใช้ค่าเริ่มต้นได้ โดยไฟล์เดิมไม่หายหรือย้าย เพื่อไม่ให้ลิงก์ไฟล์เดิมเสีย
- **US-3** ในฐานะ QA / User BU/PM ที่อัปโหลดไฟล์ ฉันต้องการให้ไฟล์ไปอยู่ในโฟลเดอร์ของโปรเจกต์เองโดยไม่ต้องเลือก และถ้าโฟลเดอร์ใช้ไม่ได้ ฉันต้องรู้ทันทีพร้อมวิธีแก้ เพื่อไม่ให้คิดว่าอัปโหลดสำเร็จทั้งที่ไม่สำเร็จ
- **US-4** ในฐานะ PMO ฉันต้องการเห็นประวัติว่าใครเปลี่ยนโฟลเดอร์เมื่อไร จากไหนไปไหน เพื่อตรวจสอบย้อนหลัง
- **US-5** ในฐานะผู้ใช้โปรเจกต์ที่ไม่ได้ตั้งโฟลเดอร์ ฉันต้องการให้ทุกอย่างทำงานเหมือนเดิม

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest โดยใช้ `tmp_path` เป็น root และเป็นโฟลเดอร์ปลายทาง (จำลองโฟลเดอร์ OneDrive ด้วยโฟลเดอร์ธรรมดา), `AppDb` จริง และโปรเจกต์ที่สร้างด้วย helper ใน `tests/test_projects.py` / `tests/test_attachments*.py` ไม่ต้องใช้ Excel จริงหรือ COM ส่วน UI ใช้ `QApplication` แบบ offscreen ตามแนว `tests/test_ui.py` โดย monkeypatch `QFileDialog.getExistingDirectory`, `confirm`, `info`, `error` ส่วนกรณีโฟลเดอร์เขียนไม่ได้ / ไดรฟ์หลุดจำลองด้วย monkeypatch ให้ raise `PermissionError` / `OSError` (ไม่พึ่ง ACL ของ Windows)

### การเก็บค่าและ config (F1, F2)
- **AC-1** (migration) Given `app.db` เวอร์ชันก่อนหน้า (มีโปรเจกต์อยู่ 2 โปรเจกต์) When เปิดด้วย `AppDb` Then `user_version` เพิ่มขึ้น, ตาราง `project` มี column ใหม่ ค่าเป็น NULL ทุกแถว และข้อมูลเดิมทุก column อยู่ครบ
- **AC-2** (ค่าเริ่มต้น) Given โปรเจกต์ที่ไม่ได้ตั้งโฟลเดอร์ (NULL และกรณีเป็น string ว่าง) When `project_config(base, project)` Then `cfg.attachment_dir == <root>/projects/<id>/attachments`
- **AC-3** (ตั้งไว้) Given โปรเจกต์ที่ตั้งโฟลเดอร์ `X` When `project_config(base, project)` Then `cfg.attachment_dir == Path(X)` และ `cfg.data_dir` ยังเป็น `<root>/projects/<id>` (ค่าอื่นไม่เปลี่ยน)
- **AC-4** (single-file) Given `Config` ที่ `project_id is None` Then `cfg.attachment_dir == data_dir / "attachments"`
- **AC-5** (แยกต่อโปรเจกต์) Given โปรเจกต์ A ตั้งโฟลเดอร์ `X` และโปรเจกต์ B ไม่ได้ตั้ง When อัปโหลดไฟล์ในแต่ละโปรเจกต์ Then ไฟล์ของ A อยู่ใต้ `X` ไฟล์ของ B อยู่ใต้ `<root>/projects/<B.id>/attachments`

### การตั้งค่าและสิทธิ์ (F3, F4, F5)
- **AC-6** (สำเร็จ) Given ผู้ใช้เป็น Admin ของโปรเจกต์ P (ทดสอบซ้ำด้วย PMO) และโฟลเดอร์ `X` ที่มีอยู่และเขียนได้ When เรียก service ตั้งโฟลเดอร์ของ P เป็น `X` Then `appdb.get_project(P.id)` มีค่า `X` และ `project_config` ของ P ให้ `attachment_dir == X`
- **AC-7** (ไม่มีสิทธิ์) Given ผู้ใช้เป็น QA หรือ User BU/PM ของ P หรือไม่ได้เป็นสมาชิก P (แม้จะเป็น Admin ของโปรเจกต์อื่น Q) When ตั้งโฟลเดอร์ของ P Then raise `ProjectError` ที่บอกว่าไม่มีสิทธิ์, ค่าไม่เปลี่ยน และไม่มี event ใหม่
- **AC-8** (ไม่มีโฟลเดอร์ / ไม่ใช่โฟลเดอร์) Given path ที่ไม่มีอยู่ หรือเป็น path ของไฟล์ When ตั้งค่า Then raise `ProjectError`, ค่าไม่เปลี่ยน, ไม่มี event และ path นั้นยังไม่ถูกสร้าง
- **AC-9** (เขียนไม่ได้) Given โฟลเดอร์ที่มีอยู่แต่การสร้างไฟล์ทดสอบ raise `PermissionError` (monkeypatch) When ตั้งค่า Then raise `ProjectError` ที่บอกว่าเขียนไม่ได้, ค่าไม่เปลี่ยน, ไม่มี event
- **AC-10** (ไม่ทิ้งไฟล์ทดสอบ) Given ตั้งค่าสำเร็จ (AC-6) Then ในโฟลเดอร์ `X` ไม่มีไฟล์ใหม่เหลืออยู่ (รายชื่อไฟล์ก่อน/หลังเท่ากัน)
- **AC-11** (relative path) Given path แบบ relative (เช่น `"attachments"`) When ตั้งค่า Then raise `ProjectError` และค่าไม่เปลี่ยน
- **AC-12** (อยู่ในข้อมูลโปรเจกต์) Given path ที่อยู่ใต้ `<root>/projects/` (ทั้งของ P เอง และของโปรเจกต์อื่น) When ตั้งค่า Then raise `ProjectError` และค่าไม่เปลี่ยน
- **AC-13** (ตัดช่องว่าง / quote) Given path `'  "X"  '` (มีช่องว่างและ `"` ครอบ) When ตั้งค่า Then ค่าที่บันทึกคือ `X`
- **AC-14** (กลับค่าเริ่มต้น) Given P ตั้งโฟลเดอร์ `X` ไว้ When เรียก service ด้วย `None` (และด้วย `""`) Then ค่าใน `app.db` เป็น NULL/ว่าง และ `project_config` ของ P ให้ `<root>/projects/<P.id>/attachments` แม้ `X` จะถูกลบไปแล้วก็กลับค่าเริ่มต้นได้
- **AC-15** (ค่าเดิม) Given P ตั้ง `X` ไว้แล้ว When ตั้ง `X` อีกครั้ง Then ไม่ error และจำนวน event `"attachment_dir"` ของ P ไม่เพิ่ม
- **AC-16** (ไม่มีโปรเจกต์) Given id ที่ไม่มีใน `app.db` When ตั้งค่า Then raise `ProjectError` "Unknown project"

### Event (F8)
- **AC-17** Given P ไม่ได้ตั้งค่า When ตั้งเป็น `X` แล้วเปลี่ยนเป็น `Y` แล้วกลับค่าเริ่มต้น Then `appdb.events(P.id)` มี event action `"attachment_dir"` 3 แถว, `editor` = ผู้ตั้ง, detail ตามลำดับคือ `"(default) -> X"`, `"X -> Y"`, `"Y -> (default)"`

### อัปโหลดไปโฟลเดอร์ที่ตั้ง (F2, F7)
- **AC-18** (ตำแหน่งไฟล์) Given P ตั้งโฟลเดอร์ `X` และ item `TP-1` ที่ active When `upload()` ไฟล์ `result.pdf` Then ไฟล์อยู่ที่ `X/<sanitized TP-1>/<stamp>_result.pdf`, `UploadResult.stored_path` และ `stored_path` ในแถว attachment เป็น path นั้น, SHA-256 ตรงกับต้นฉบับ, TC/Result Complete = Complete, มี audit `attachment` และมี pending write-back (เหมือนพฤติกรรมเดิม)
- **AC-19** (ไม่มีไฟล์ใน local) Given AC-18 Then ไม่มีไฟล์ใหม่ใต้ `<root>/projects/<P.id>/attachments`
- **AC-20** (ชื่อซ้ำ) Given อัปโหลดไฟล์ชื่อเดียวกันใน item เดียวกันด้วย `now` เดียวกัน 2 ครั้ง ไปที่ `X` Then ได้ 2 ไฟล์ (ไฟล์ที่สองมี `_2_`) และไฟล์แรกไม่ถูกเขียนทับ
- **AC-21** (ไม่ตั้งค่า = เดิม) Given P ไม่ได้ตั้งโฟลเดอร์ When `upload()` Then ไฟล์อยู่ที่ `<root>/projects/<P.id>/attachments/<item>/<stamp>_<name>` เหมือนก่อนฟีเจอร์นี้ (test เดิมของ attachments ผ่านโดยไม่ต้องแก้)

### โฟลเดอร์ใช้ไม่ได้ตอนอัปโหลด (F6)
- **AC-22** (โฟลเดอร์หาย) Given P ตั้งโฟลเดอร์ `X` แล้ว `X` ถูกลบ (จำลอง OneDrive ไม่ได้ mount) When `upload()` Then raise error ชนิดเฉพาะ (subclass ของ `UploadError`) ที่มี path `X`, `X` ยังไม่มีอยู่ (ระบบไม่สร้าง), ไม่มีแถว attachment ใหม่, ไม่มี audit ใหม่, TC/Result Complete ไม่เปลี่ยน, ไม่มี pending write-back และไม่มีไฟล์ใหม่ใต้ `<root>/projects/<P.id>/attachments` (ไม่ fallback)
- **AC-23** (copy ล้มเหลว) Given `X` มีอยู่แต่ `shutil.copy2` raise `OSError` (monkeypatch) When `upload()` Then raise error ชนิดเดียวกับ AC-22, ไม่มีแถว attachment / audit ใหม่ และไม่มีไฟล์ที่ copy ไม่ครบเหลืออยู่ใต้ `X`
- **AC-24** (สร้างโฟลเดอร์ย่อยไม่ได้) Given `X` มีอยู่แต่ `mkdir` ของโฟลเดอร์ item raise `PermissionError` When `upload()` Then raise error ชนิดเดียวกับ AC-22 และไม่มีอะไรถูกบันทึก
- **AC-25** (log) Given AC-22 Then มี log ระดับ WARNING ที่มี project id, item id และ path `X` (ตรวจด้วย `caplog`)
- **AC-26** (กลับมาใช้ได้) Given AC-22 แล้วสร้าง `X` กลับมา When `upload()` อีกครั้ง Then สำเร็จตาม AC-18

### ไฟล์เดิมไม่ย้าย (F9)
- **AC-27** Given P ไม่ได้ตั้งค่า อัปโหลดไฟล์ A แล้ว (อยู่ใน local) จากนั้นตั้งโฟลเดอร์ `X` และอัปโหลดไฟล์ B จากนั้นเปลี่ยนเป็น `Y` และอัปโหลดไฟล์ C Then ไฟล์ A อยู่ใน local, B อยู่ใต้ `X`, C อยู่ใต้ `Y`, ทั้งสามไฟล์ยังอยู่และ hash ตรงเดิม และ `stored_path` ของแถว A และ B ไม่เปลี่ยนจากตอนอัปโหลด
- **AC-28** Given AC-27 When กลับไปใช้ค่าเริ่มต้น Then ไฟล์ใน `X` และ `Y` ไม่ถูกย้ายหรือลบ และ `repo.attachments(TEST_PROGRESS)` ยังคืนครบ 3 แถว (item ยังนับว่าอัปโหลดแล้ว)

### Clear project data / Delete project (F12)
- **AC-29** (Clear ไม่แตะโฟลเดอร์ที่เลือก) Given P (เปิด `enable_clear_project`) ตั้งโฟลเดอร์ `X` ที่มีไฟล์ที่อัปโหลดแล้ว และมีไฟล์อื่นที่ไม่เกี่ยวกับแอปใน `X` When `clear_project` Then ไฟล์ทุกไฟล์ใน `X` ยังอยู่ครบ และ backup zip ไม่มีไฟล์จาก `X` (มีเฉพาะไฟล์จาก `<data_dir>/attachments`)
- **AC-30** (Restore ไม่เขียนลงโฟลเดอร์ที่เลือก) Given backup zip ของ Clear project data ที่มี entry `attachments/...` และ P ตั้งโฟลเดอร์ `X` When `restore_backup` Then ไฟล์ถูกเขียนกลับใต้ `<data_dir>/attachments` และไม่มีไฟล์ใหม่ใน `X`
- **AC-31** (Delete ไม่แตะโฟลเดอร์ที่เลือก) Given P (Archive แล้ว) ตั้งโฟลเดอร์ `X` ที่มีไฟล์ When ลบ P ด้วย Delete project Then ไฟล์ใน `X` ยังอยู่ครบ

### UI (F10)
- **AC-32** (ผู้มีสิทธิ์เห็นปุ่ม) Given ผู้ใช้เป็น Admin/PMO ของโปรเจกต์ปัจจุบัน When เปิดหน้า Settings Then การ์ดโปรเจกต์มีป้าย `t("proj.att_dir")`, ค่าปัจจุบัน และปุ่ม `t("proj.att_choose")` Given โปรเจกต์ไม่ได้ตั้งค่า Then แสดงข้อความ `t("proj.att_default", p=...)` ที่มี path `<data_dir>/attachments` และไม่มีปุ่ม (หรือปุ่ม disabled) `t("proj.att_reset")`
- **AC-33** (ผู้ไม่มีสิทธิ์) Given ผู้ใช้เป็น QA ของโปรเจกต์ปัจจุบัน When เปิดหน้า Settings Then เห็นค่าปัจจุบัน แต่ไม่มีปุ่มเลือกโฟลเดอร์ / ใช้ค่าเริ่มต้น (หรือ disabled)
- **AC-34** (เลือกสำเร็จ) Given Admin, `getExistingDirectory` คืน `X` ที่ถูกต้อง และ `confirm` ตอบ yes When กดปุ่มเลือกโฟลเดอร์ Then service ถูกเรียกด้วย `X`, แสดง `t("proj.att_saved")`, การ์ดแสดง `X` และ `self.ctx.cfg.attachment_dir == X` (การอัปโหลดถัดไปจากหน้า Test Progress ไปที่ `X` โดยไม่ต้องเปิดโปรเจกต์ใหม่)
- **AC-35** (ยกเลิก) Given `getExistingDirectory` คืน `""` หรือ `confirm` ตอบ no When กดปุ่ม Then service ไม่ถูกเรียกและค่าไม่เปลี่ยน
- **AC-36** (ไม่ผ่านการตรวจ) Given service raise `ProjectError` (เช่น โฟลเดอร์เขียนไม่ได้) When กดปุ่ม Then `error()` ถูกเรียกด้วยข้อความ (จาก `t()` ตามภาษาปัจจุบัน) และค่าบนการ์ดไม่เปลี่ยน
- **AC-37** (ใช้ค่าเริ่มต้น) Given โปรเจกต์ตั้งโฟลเดอร์ไว้ และ `confirm` ตอบ yes When กด `t("proj.att_reset")` Then service ถูกเรียกด้วย `None` และการ์ดแสดงข้อความค่าเริ่มต้น
- **AC-38** (อัปโหลดล้มเพราะโฟลเดอร์) Given หน้า Test Progress และ `upload()` raise error ชนิดของ AC-22 When กดอัปโหลด Then `error()` ถูกเรียกด้วยข้อความจาก `t("tp.folder_unavailable", p=X)` (มี path `X`) และไม่เรียก `info(t("tp.uploaded"))`

### i18n (F11)
- **AC-39** Given ทุก key ใหม่ในตาราง F11 (และ key อื่นที่เพิ่มในฟีเจอร์นี้) When ตรวจ `ui/i18n.py` Then มีทั้ง EN และ TH ที่ไม่ว่าง และ placeholder (`{p}`, `{n}`) ตรงกันทั้งสองภาษา
- **AC-40** Given ภาษา TH When render ข้อความ AC-32, AC-36, AC-38 Then เป็นข้อความ TH (ไม่ใช่ EN)

### ทั่วไป
- **AC-41** `pytest -q` ผ่านทั้งหมด test เดิมของ attachments, projects, clear_project และ delete_project ผ่านโดยไม่ต้องแก้ ยกเว้นจุดที่ต้องปรับเพราะ migration ใหม่ (เช่น ค่าที่คาดของ `user_version`) ต้องรายงานหัวหน้าว่าแก้ test ใด ห้ามลบ test ทิ้ง

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PySide6, SQLite, PEP 8, type hints, pytest
- `app.db` อยู่บนเครื่องแต่ละเครื่อง (`%LOCALAPPDATA%\PlanningProgress\app.db`) ค่าโฟลเดอร์จึงเป็นของเครื่องนั้น ถ้าทีมใช้แอปหลายเครื่อง แต่ละเครื่องต้องตั้งเอง และ path ของ OneDrive อาจต่างกันในแต่ละเครื่อง (มีชื่อ user อยู่ใน path) ดูคำถาม Q1
- `stored_path` ที่บันทึกเป็น path เต็มของเครื่องที่อัปโหลด เครื่องอื่นอาจเปิด path นั้นไม่ได้ถ้า OneDrive ของเขาอยู่คนละ path (ไม่แก้ในรอบนี้)
- OneDrive Files On-Demand: ไฟล์ที่เพิ่ง copy อาจยังไม่ขึ้น cloud ตอนที่แอปแจ้งสำเร็จ แอปรับประกันแค่ว่าไฟล์ถูกเขียนลงโฟลเดอร์ local ที่ sync และ hash ตรง
- ถ้าหลายโปรเจกต์ตั้งโฟลเดอร์เดียวกัน ไฟล์จะอยู่ในโครงสร้างเดียวกัน (`<item_id>/...`) ชื่อไฟล์ไม่ทับกันเพราะมี stamp และเลขต่อท้าย แต่ item id ของต่างโปรเจกต์อาจเป็นโฟลเดอร์เดียวกัน (ดู Q2)
- การตรวจ "เขียนได้" ทำตอนตั้งค่าเท่านั้น ตอนอัปโหลดตรวจแค่ว่ามีโฟลเดอร์ แล้วอาศัย error จริงจากการ copy (F6)
- รายละเอียดทางเทคนิค (ชื่อ column, ชื่อฟังก์ชัน, ชื่อ exception, วิธีให้ `Config` รู้ค่าใหม่ เช่น field ใหม่ใน `Config` ที่ `attachment_dir` property ใช้, วิธี map error เป็นข้อความแปล) เป็นหน้าที่ architect ตราบที่ผ่าน AC

### สรุปสมมติฐานที่รอผู้ใช้ยืนยัน
- **B1** เก็บค่าเป็น column ใหม่ในตาราง `project` ของ `app.db` (F1)
- **B2** ผู้ตั้งได้คือ Admin/PMO **ของโปรเจกต์นั้น** เท่านั้น (F3)
- **B3** ไม่ยอมรับโฟลเดอร์ใต้ `<root>/projects/` (F5 ข้อ 5)
- **B4** ระบบไม่สร้างโฟลเดอร์ปลายทางให้เอง ทั้งตอนตั้งและตอนอัปโหลด (F5 ข้อ 3, F6 ข้อ 1)
- **B5** โฟลเดอร์ใช้ไม่ได้ตอนอัปโหลด -> แจ้ง error และไม่บันทึกอะไร ไม่ fallback ไป local (F6 ข้อ 4)
- **B6** โครงสร้างโฟลเดอร์ย่อยเหมือนเดิม `<folder>/<item_id>/<stamp>_<name>` ไม่มีชั้นชื่อโปรเจกต์ (F7)
- **B7** ไฟล์เดิมไม่ย้าย `stored_path` เดิมไม่แก้ (F9, ตามที่หัวหน้าแนะนำ)
- **B8** Clear project data / restore / Delete project ไม่แตะโฟลเดอร์ที่ผู้ใช้เลือก (F12)
- **B9** บันทึกค่าทันทีเมื่อเลือกโฟลเดอร์ (ไม่ผูกกับปุ่ม Save) และ audit เป็น `project_event` ใน `app.db` เท่านั้น (F8, F10)

## คำถามที่ยังไม่มีคำตอบ
- **Q1** แอปใช้หลายเครื่องกับโปรเจกต์เดียวกันหรือไม่ ถ้าใช่ ยอมรับได้ไหมที่แต่ละเครื่องต้องตั้งโฟลเดอร์เอง (ค่าอยู่ใน `app.db` ของเครื่อง) หรือต้องการให้รองรับตัวแปรอย่าง `%OneDrive%` / `%OneDriveCommercial%` ใน path เพื่อให้ใช้ค่าเดียวกันได้ทุกเครื่อง (ถ้าต้องการ = เพิ่ม scope)
- **Q2** ต้องการให้มีโฟลเดอร์ย่อยชื่อโปรเจกต์ (เช่น `<folder>/<ชื่อโปรเจกต์>/<item_id>/...`) หรือไม่ กรณีหลายโปรเจกต์ใช้โฟลเดอร์ทีมเดียวกัน และต้องการให้โฟลเดอร์ย่อยระดับ item ใช้ชื่อแอป (Application name) แทน item id เพื่อให้คนในทีมหาไฟล์ง่ายขึ้นหรือไม่
- **Q3** สิทธิ์: ให้เป็น Admin/PMO ของโปรเจกต์นั้นเท่านั้น (ข้อเสนอ) หรือใช้กติกาเดียวกับ Relink / Archive (Admin/PMO ของโปรเจกต์ใดก็ได้) หรือรวม User BU/PM ด้วยแบบ `set_window`
- **Q4** เมื่อโฟลเดอร์ใช้ไม่ได้ตอนอัปโหลด ยืนยันว่าให้ block (ข้อเสนอ) ไม่ใช่ fallback เก็บ local ชั่วคราว
- **Q5** ต้องการคำสั่ง CLI (เช่น `project attachment-dir <project> <folder>`) ด้วยหรือไม่ (ตอนนี้ไม่อยู่ใน scope)
- **Q6** ต้องการให้ข้อความสำเร็จหลังอัปโหลด (`tp.uploaded`) บอกตำแหน่งที่เก็บไฟล์ด้วยหรือไม่ และต้องการให้ audit ของการอัปโหลดใน tracker.db ระบุโฟลเดอร์ปลายทางเพิ่มหรือไม่ (ตอนนี้มีใน `stored_path` ของแถว attachment อยู่แล้ว)
- **Q7** การเปลี่ยนโฟลเดอร์ควรบันทึก audit ใน tracker.db ของโปรเจกต์ด้วยหรือไม่ (ข้อเสนอ: `project_event` ใน `app.db` อย่างเดียว เหมือน Relink / Date window)

## การเปลี่ยนแปลงตามคำขอผู้ใช้ (2026-11-25, ภายหลัง) — แทน F7, AC-18, AC-20, AC-21, AC-38 ในส่วนที่ขัดกัน
- **โฟลเดอร์ย่อยใช้ชื่อแอป** โครงสร้างใหม่ `<โฟลเดอร์ไฟล์แนบ>/<App name>/<ชื่อไฟล์เดิม>` ทั้งโฟลเดอร์ที่เลือกและ `<data_dir>/attachments` (App name = บรรทัดแรกของคอลัมน์ App ใน Test Progress) ทำให้ปลอดภัยบน Windows: แทน `<>:"/\|?*` และ control character ด้วย `_`, ตัดช่องว่างนำหน้าและจุด/ช่องว่างท้าย, ยาวไม่เกิน 100 ตัวอักษร, ชื่อสงวน (CON, PRN, AUX, NUL, COM1-9, LPT1-9) เติม `_` ท้าย, คงภาษาไทยและช่องว่าง ถ้า App name ว่างใช้ item id แทน
- **ชื่อไฟล์เดิม** ไม่มี stamp นำหน้า ถ้าชื่อซ้ำในโฟลเดอร์เดียวกันบันทึกเป็น `name (2).ext`, `name (3).ext` ... ไม่เขียนทับไฟล์เดิมไม่ว่ากรณีใด (จองชื่อด้วยการสร้างไฟล์แบบ exclusive)
- **อัปโหลดหลายไฟล์พร้อมกัน** ปุ่มด้านบนและปุ่ม Upload ของแถวใช้ `QFileDialog.getOpenFileNames` แต่ละไฟล์ตรวจ (ชนิด, ขนาด, ไฟล์ว่าง, hash) และบันทึกแยกกันผ่าน `upload_many()` แต่ละไฟล์มีแถว attachment และ audit ของตัวเอง TC/Result Complete ถูกตั้งครั้งเดียวโดยไฟล์แรกที่สำเร็จ ไฟล์ที่ล้มไม่หยุดไฟล์อื่น จบแล้วแสดงข้อความสรุปเดียว: ไฟล์ที่สำเร็จ (และชื่อที่บันทึกจริงถ้าถูกเปลี่ยน), ไฟล์ที่ไม่สำเร็จพร้อมเหตุผล และโฟลเดอร์ปลายทาง (ถ้าโฟลเดอร์ที่เลือกใช้ไม่ได้ แสดงข้อความ `tp.folder_unavailable` แทน) สำเร็จอย่างน้อย 1 ไฟล์ = `info()`, ไม่สำเร็จทั้งหมด = `error()` i18n ใหม่: `tp.up_ok`, `tp.up_failed`, `tp.up_saved_as`, `tp.up_folder_short`, `tp.up_dest`, `tp.up_complete`
- **วางลิงก์ SharePoint (ผู้ใช้อนุมัติ 2026-11-25)** แถว "โฟลเดอร์เก็บไฟล์ผลทดสอบ" มีปุ่ม "วางลิงก์ SharePoint…" เพิ่ม (สิทธิ์เดียวกับ เลือกโฟลเดอร์…) แอปแปลงลิงก์เป็นโฟลเดอร์ในเครื่องที่ OneDrive client sync อยู่ (อ่าน registry `HKCU\Software\SyncEngines\Providers\OneDrive\<id>`: `UrlNamespace`, `MountPoint`; library ที่ `UrlNamespace` เป็น prefix ยาวที่สุดชนะ) แล้ว copy ไฟล์ไปที่นั่นเหมือนเดิม OneDrive อัปโหลดขึ้น SharePoint เอง ไม่ใช้ Graph / MSAL / login ไม่มี dependency ใหม่ รับลิงก์แบบ path ตรง, แบบ address bar (`?id=` หรือ `RootFolder=`) และ `/:f:/r/<path>` ลิงก์แชร์แบบ opaque (`/:f:/s/...`) ไม่รับ แจ้งให้ copy URL จาก address bar แทน ถ้าไม่มี library ที่ sync ตรงกับลิงก์ แจ้งวิธีแก้ (กด Sync หรือ "Add shortcut to My files" ใน SharePoint รอ sync เสร็จ แล้วลองใหม่ กรณี shortcut ให้ใช้ เลือกโฟลเดอร์…) โฟลเดอร์ที่ได้ต้องผ่านการตรวจ F5 เดิม เก็บลิงก์ใน column ใหม่ `project.attachment_url` (migration `004_attachment_url.sql`) คู่กับ `attachment_dir` (path ในเครื่อง ที่การอัปโหลดใช้) "เลือกโฟลเดอร์…" และ "ใช้ค่าเริ่มต้น" ล้างลิงก์ event `attachment_dir` มีลิงก์ใน detail การ์ดแสดงลิงก์และ path ในเครื่อง ข้อความสรุปการอัปโหลดบอกลิงก์ SharePoint ด้วย (`tp.up_dest_sp`) i18n ใหม่: `proj.att_link*`

---

# 2026-11-25 — ดาวน์โหลดฟอร์ม Excel Progress เปล่า (Download blank form)

> requirement ผู้ใช้: "อยากให้สามารถ ดาวน์โหลด form excel progress" ผู้ใช้ตอบคำถามเพิ่มแล้วว่า
> (1) ต้องการ **ฟอร์มเปล่า (template)** มีแค่ header + formatting ไม่มีข้อมูล เพื่อส่งให้คนอื่นกรอก
> (2) ครบ **3 sheet** (UAT Plan, Test Progress, Defect List) ในไฟล์ .xlsx เดียว
> (3) **ทุก role** ดาวน์โหลดได้
> ข้อที่ PM เสนอค่าเริ่มต้นไว้ทำเครื่องหมาย **(ข้อเสนอ — รอยืนยัน)** และสรุปไว้ท้าย section (C1 ถึง C5)

## เป้าหมาย
ตอนนี้ฟอร์มเปล่าถูกสร้างได้เฉพาะตอนสร้างโปรเจกต์ใหม่ (`services/projects.py` เรียก `services/project_template.py` `create_workbook(path)`) ผู้ใช้ไม่มีทางเอาฟอร์มเปล่าไปให้คนอื่นกรอก นอกจาก copy ไฟล์ของโปรเจกต์แล้วลบข้อมูลเอง (เสี่ยงข้อมูลหลุดและ format เพี้ยน) รอบนี้เพิ่มปุ่มดาวน์โหลดฟอร์มเปล่าที่หน้าตาเหมือนไฟล์โปรเจกต์ใหม่ทุกประการ

ผู้ได้ประโยชน์: ผู้ใช้ทุก role (Admin, PMO, QA, User BU/PM) ที่ต้องส่งฟอร์มให้ทีม / vendor / BU กรอกข้อมูล

## ขอบเขต (In scope)
- **D1 เนื้อหาไฟล์** ไฟล์ที่ได้มีเนื้อหาเหมือนไฟล์ที่ `create_workbook()` สร้างทุกประการ (ใช้ `resources/project_template.json` ชุดเดียวกัน ห้ามสร้าง template แยก): 3 sheet ตามลำดับ `SHEET_ORDER`, header row, style, column width / hidden column (รวม App ID ที่ซ่อนอยู่), freeze header, drop-down (data validation), conditional formatting, legend ของ Test Progress, คอลัมน์ Report By Email / CC Email **ไม่มีข้อมูลจากโปรเจกต์ใด ๆ** (ไม่มีแถวข้อมูล ไม่มีชื่อโปรเจกต์ ไม่มี email ผู้ใช้)
- **D2 service** ฟังก์ชันใหม่ (เช่น `export_blank_form(dest: Path, protected: Iterable[Path]) -> Path` ชื่อและที่อยู่จริง architect เลือก) ที่ reuse ตรรกะการสร้าง workbook ของ `create_workbook()` (เช่นแยกส่วนสร้าง `Workbook` ออกเป็นฟังก์ชันภายใน) โดย**พฤติกรรมของ `create_workbook()` เดิมต้องไม่เปลี่ยน** (ยัง raise `FileExistsError` ถ้ามีไฟล์อยู่แล้ว)
- **D3 เขียนทับไฟล์ที่ผู้ใช้เลือก** ถ้าไฟล์ปลายทางมีอยู่แล้ว (ผู้ใช้ยืนยันการเขียนทับใน save dialog แล้ว) ให้เขียนทับได้ ไม่ raise `FileExistsError` วิธีเขียน: save ลงไฟล์ชั่วคราวในโฟลเดอร์เดียวกัน แล้ว `replace` ไปที่ปลายทาง ถ้าล้มเหลว ณ จุดใด ไฟล์ปลายทางเดิม (ถ้ามี) ต้องไม่เสีย และไม่มีไฟล์ชั่วคราวเหลือ
- **D4 ห้ามแตะไฟล์ Excel ของโปรเจกต์** ถ้า path ที่เลือก (หลัง normalize: `resolve()` + เทียบแบบไม่สนตัวพิมพ์บน Windows) ตรงกับ `cfg.excel_path` ของโปรเจกต์ปัจจุบัน -> ปฏิเสธ (raise error เฉพาะ) ไม่เขียนอะไรเลย ไฟล์เดิมไม่เปลี่ยนแม้แต่ byte เดียว **(ข้อเสนอ — รอยืนยัน: ป้องกันเฉพาะไฟล์ของโปรเจกต์ปัจจุบัน ดู Q2)**
- **D5 ไม่แตะฐานข้อมูล** การดาวน์โหลดไม่เขียน tracker.db / app.db, ไม่มี audit, ไม่มี pending write-back, ไม่เปิด Excel ผ่าน COM
- **D6 สิทธิ์** ทุก role ใช้ได้ (ไม่ตรวจ `auth`) และใช้ได้แม้ผู้ใช้ไม่มี role ในโปรเจกต์ (ฟอร์มไม่มีข้อมูล)
- **D7 UI** หน้า Test Progress (`ui/screens/test_progress.py`) เพิ่มปุ่ม "ดาวน์โหลดฟอร์มเปล่า / Download blank form" ใน top bar (ก่อนปุ่ม Upload) แสดงทุก role **(ข้อเสนอ — รอยืนยัน: ตำแหน่งปุ่ม)**
  - กดแล้วเปิด `QFileDialog.getSaveFileName` ชื่อเริ่มต้น `Planning Progress Form.xlsx` filter `Excel (*.xlsx)` (แบบเดียวกับ Export ของหน้า History) **(ข้อเสนอ — รอยืนยัน: ชื่อไฟล์)**
  - ยกเลิก dialog (path ว่าง) -> ไม่ทำอะไร
  - ถ้าผู้ใช้พิมพ์ชื่อไม่มีนามสกุล `.xlsx` ให้เติม `.xlsx` ให้
  - สำเร็จ -> `info()` ข้อความแปลที่มี path เต็มของไฟล์ที่บันทึก
  - ล้มเหลว -> `error()` ข้อความแปล: กรณีเป็นไฟล์ Excel ของโปรเจกต์ (D4) และกรณีบันทึกไม่ได้ (`OSError` เช่น `PermissionError` เพราะไฟล์เปิดอยู่ใน Excel / ไม่มีสิทธิ์เขียนโฟลเดอร์) ข้อความกรณีหลังแนะนำให้ปิดไฟล์ใน Excel หรือเลือกที่อื่น แล้วลองใหม่
  - งานสร้างไฟล์ใช้เวลาไม่นาน (< 1–2 วินาที) ไม่ต้องใช้ worker thread **(สมมติฐาน)**
- **D8 i18n** ข้อความใหม่อยู่ใน `ui/i18n.py` เป็น tuple (EN, TH) ข้อเสนอ (ปรับถ้อยคำได้ตราบที่ความหมายตรง):

  | key | EN | TH |
  |---|---|---|
  | `tp.form` | Download blank form | ดาวน์โหลดฟอร์มเปล่า |
  | `tp.form_saved` | Blank form saved:\n{p} | บันทึกฟอร์มเปล่าแล้ว:\n{p} |
  | `tp.form_is_project` | This is the project's Excel file. Choose another file name. | ไฟล์นี้คือไฟล์ Excel ของโปรเจกต์ กรุณาเลือกชื่อไฟล์อื่น |
  | `tp.form_failed` | Can't save the form:\n{p}\nClose the file if it is open in Excel, or choose another folder, then try again. | บันทึกฟอร์มไม่ได้:\n{p}\nกรุณาปิดไฟล์ถ้าเปิดอยู่ใน Excel หรือเลือกโฟลเดอร์อื่น แล้วลองใหม่ |

## นอกขอบเขต (Out of scope)
- การ export ข้อมูลจริงของโปรเจกต์ (ทั้งหมดหรือบางส่วน)
- การเลือกเฉพาะบาง sheet หรือบางคอลัมน์
- ปุ่มดาวน์โหลดในหน้าอื่น (UAT Plan, Defect List, Settings ฯลฯ) และคำสั่ง CLI
- การแก้ template (`project_template.json`, `tools/build_template.py`) หรือหน้าตาฟอร์ม
- การนำเข้า (import) ฟอร์มที่คนอื่นกรอกกลับเข้าระบบ
- การใส่ชื่อโปรเจกต์ / วันที่ / drop-down รายชื่อแอปของโปรเจกต์ลงในฟอร์ม

## User stories
- **US-1** ในฐานะผู้ใช้ทุก role ฉันต้องการดาวน์โหลดฟอร์ม Excel Progress เปล่าที่มีครบ 3 sheet เพื่อส่งให้คนอื่นกรอกข้อมูลในรูปแบบเดียวกับไฟล์ของระบบ
- **US-2** ในฐานะผู้ใช้ ฉันต้องการเลือกที่เก็บและชื่อไฟล์เอง และรู้ว่าไฟล์ถูกบันทึกที่ไหน เพื่อหาไฟล์เจอ
- **US-3** ในฐานะ PMO ฉันต้องการมั่นใจว่าการดาวน์โหลดฟอร์มจะไม่เขียนทับไฟล์ Excel ของโปรเจกต์โดยไม่ตั้งใจ เพื่อไม่ให้ข้อมูลหาย

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest ใช้ `tmp_path`, ตรวจไฟล์ด้วย `openpyxl.load_workbook` ไม่ใช้ Excel / COM ส่วน UI ใช้ `QApplication` แบบ offscreen ตามแนว `tests/test_ui.py` โดย monkeypatch `QFileDialog.getSaveFileName`, `info`, `error` กรณีไฟล์เปิดอยู่ / ไม่มีสิทธิ์จำลองด้วย monkeypatch ให้ raise `PermissionError` (ไม่พึ่ง file lock ของ Windows)

### เนื้อหาไฟล์ (D1, D2)
- **AC-1** (ตรงกับ template) Given `dest` ที่ยังไม่มีไฟล์ When เรียก service Then ไฟล์ถูกสร้าง, `wb.sheetnames == list(SHEET_ORDER)`, และ header row ของแต่ละ sheet เท่ากับ `project_template.headers(sheet)`
- **AC-2** (เหมือน create_workbook) Given ไฟล์ A จาก service และไฟล์ B จาก `create_workbook()` When เปรียบเทียบทุก sheet Then ค่าในทุก cell, column width, column ที่ซ่อน (รวม App ID), `freeze_panes`, จำนวน/range ของ data validation และ conditional formatting, และ legend ของ Test Progress เหมือนกัน
- **AC-3** (ไม่มีข้อมูล) Given ไฟล์จาก AC-1 Then ทุก sheet ไม่มีค่าในแถวที่ 2 ขึ้นไปของคอลัมน์ข้อมูล (นับเฉพาะคอลัมน์ในตาราง ไม่รวม legend)
- **AC-4** (create_workbook เดิมไม่เปลี่ยน) Given ไฟล์ที่มีอยู่แล้ว When เรียก `create_workbook(path)` Then ยัง raise `FileExistsError` และไฟล์เดิมไม่เปลี่ยน (test เดิมของ project_template / projects ผ่านโดยไม่ต้องแก้)

### เขียนทับและความปลอดภัยของไฟล์ (D3, D4, D5)
- **AC-5** (เขียนทับ) Given `dest` มีไฟล์อื่นอยู่แล้ว (เช่น ไฟล์ข้อความ) When เรียก service Then ไม่ error, `dest` เป็นฟอร์มเปล่าที่ผ่าน AC-1 และไม่มีไฟล์ชั่วคราวเหลือในโฟลเดอร์
- **AC-6** (บันทึกล้มเหลว) Given `dest` มีไฟล์เดิมอยู่ และการ `replace` (หรือ save) raise `PermissionError` (monkeypatch) When เรียก service Then error ถูกส่งออก (เป็น `OSError` หรือ error เฉพาะที่ architect กำหนด), ไฟล์เดิมที่ `dest` มีเนื้อหาเหมือนก่อนเรียก และไม่มีไฟล์ชั่วคราวเหลือ
- **AC-7** (ไฟล์ของโปรเจกต์) Given `dest` เท่ากับ `cfg.excel_path` ของโปรเจกต์ (ทดสอบทั้ง path เดียวกันตรง ๆ, ต่างตัวพิมพ์ใหญ่เล็ก และแบบ relative / มี `..` ที่ชี้ไฟล์เดียวกัน) When เรียก service Then raise error เฉพาะ, bytes และ mtime ของไฟล์โปรเจกต์ไม่เปลี่ยน และไม่มีไฟล์ชั่วคราวเกิดขึ้น
- **AC-8** (ไม่แตะ DB) Given โปรเจกต์ที่มี tracker.db When ดาวน์โหลดฟอร์ม Then จำนวนแถว audit และ pending write-back ไม่เปลี่ยน

### UI (D6, D7)
- **AC-9** (ปุ่มแสดงทุก role) Given ผู้ใช้ role Admin, PMO, QA, User BU/PM (parametrize) When เปิดหน้า Test Progress Then ปุ่มข้อความ `t("tp.form")` มองเห็นได้และ enabled
- **AC-10** (dialog) Given กดปุ่ม When `getSaveFileName` ถูกเรียก Then ชื่อเริ่มต้นคือ `Planning Progress Form.xlsx` และ filter มี `*.xlsx`
- **AC-11** (สำเร็จ) Given `getSaveFileName` คืน `<tmp>/form.xlsx` When กดปุ่ม Then ไฟล์ถูกสร้างและผ่าน AC-1 และ `info()` ถูกเรียกด้วยข้อความ `t("tp.form_saved", p=...)` ที่มี path เต็ม
- **AC-12** (เติมนามสกุล) Given `getSaveFileName` คืน `<tmp>/form` (ไม่มีนามสกุล) When กดปุ่ม Then ไฟล์ที่ได้คือ `<tmp>/form.xlsx`
- **AC-13** (ยกเลิก) Given `getSaveFileName` คืน `""` When กดปุ่ม Then service ไม่ถูกเรียก และ `info()` / `error()` ไม่ถูกเรียก
- **AC-14** (ไฟล์ของโปรเจกต์) Given `getSaveFileName` คืน `cfg.excel_path` When กดปุ่ม Then `error()` ถูกเรียกด้วย `t("tp.form_is_project")`, `info()` ไม่ถูกเรียก และไฟล์โปรเจกต์ไม่เปลี่ยน
- **AC-15** (บันทึกไม่ได้) Given service raise `PermissionError` (monkeypatch) When กดปุ่ม Then `error()` ถูกเรียกด้วย `t("tp.form_failed", p=...)` ที่มี path และแอปไม่ crash

### i18n (D8)
- **AC-16** Given ทุก key ใหม่ในตาราง D8 When ตรวจ `ui/i18n.py` Then มีทั้ง EN และ TH ที่ไม่ว่าง และ placeholder (`{p}`) ตรงกันทั้งสองภาษา และเมื่อภาษาเป็น TH ข้อความปุ่ม / ข้อความใน AC-11, AC-14 เป็นภาษาไทย

### ทั่วไป
- **AC-17** `pytest -q` ผ่านทั้งหมด ห้ามลบหรือแก้ test เดิม (ถ้าจำเป็นต้องแก้ต้องรายงานหัวหน้า)

## ข้อจำกัด / สมมติฐาน
- Python 3.x, PySide6, openpyxl, PEP 8, type hints, pytest ไม่มี dependency ใหม่
- ฟอร์มสร้างจาก template ในโค้ด (`project_template.json`) ไม่ใช่จากไฟล์ Excel ของโปรเจกต์ ถ้าไฟล์ของโปรเจกต์เคยถูกปรับหน้าตาเอง ฟอร์มจะไม่ตามการปรับนั้น
- ฟอร์มเป็นแบบเดียวกันทุกโปรเจกต์ (ไม่มีข้อมูลเฉพาะโปรเจกต์)
- การยืนยันเขียนทับเป็นหน้าที่ของ `QFileDialog` (ค่าเริ่มต้นของ Qt ถามยืนยันอยู่แล้ว) service ไม่ถามซ้ำ
- ชื่อฟังก์ชัน, ที่อยู่ของฟังก์ชัน, ชื่อ exception, ชื่อไฟล์ชั่วคราว และวิธี normalize path เป็นหน้าที่ architect ตราบที่ผ่าน AC

### สรุปข้อเสนอที่รอผู้ใช้ยืนยัน
- **C1** ปุ่มอยู่ที่ top bar หน้า Test Progress ข้อความ "ดาวน์โหลดฟอร์มเปล่า / Download blank form" (D7)
- **C2** ชื่อไฟล์เริ่มต้น `Planning Progress Form.xlsx` (D7)
- **C3** เขียนทับไฟล์ที่ผู้ใช้เลือกได้ (หลังยืนยันใน dialog) แบบปลอดภัยผ่านไฟล์ชั่วคราว (D3)
- **C4** ปฏิเสธถ้าเลือก path เดียวกับไฟล์ Excel ของโปรเจกต์ปัจจุบัน (D4)
- **C5** หลังบันทึกแสดงข้อความพร้อม path (ไม่เปิดไฟล์หรือเปิดโฟลเดอร์ให้อัตโนมัติ) (D7)

## คำถามที่ยังไม่มีคำตอบ
- **Q1** ตำแหน่งปุ่ม: top bar หน้า Test Progress (ข้อเสนอ) พอไหม หรือต้องการที่อื่น (เช่น หน้า Settings หรือเมนูหลัก)
- **Q2** ต้องป้องกันการเขียนทับไฟล์ Excel ของ**ทุกโปรเจกต์**ในเครื่อง (รวมโปรเจกต์ที่ไม่ได้เปิดอยู่ / Archive) ด้วยหรือไม่ หรือเฉพาะโปรเจกต์ปัจจุบัน (ข้อเสนอ)
- **Q3** ชื่อไฟล์เริ่มต้นใช้ `Planning Progress Form.xlsx` (ข้อเสนอ) หรือต้องการใส่ชื่อโปรเจกต์ / วันที่ในชื่อ
- **Q4** หลังบันทึกสำเร็จต้องการให้เปิดไฟล์หรือเปิดโฟลเดอร์ให้อัตโนมัติหรือไม่ (ข้อเสนอ: ไม่ แสดงแค่ข้อความพร้อม path)
- **Q5** ในฟอร์มเปล่า คอลัมน์ App ID ที่ซ่อนอยู่ และคอลัมน์ Report By Email / CC Email ควรคงไว้เหมือนไฟล์โปรเจกต์ (ข้อเสนอ ตามที่ `create_workbook()` สร้าง) หรือควรตัดออกเพราะคนกรอกภายนอกไม่ต้องใช้

## การตัดสินใจของผู้ใช้ (25-Nov-2026)
ผู้ใช้อนุมัติ spec และเลือกข้อเสนอทั้งหมด: Q1 ปุ่มที่ top bar หน้า Test Progress / Q2 กันเฉพาะไฟล์ Excel ของโปรเจกต์ปัจจุบัน / Q3 ชื่อเริ่มต้น `Planning Progress Form.xlsx` / Q4 ไม่เปิดไฟล์หรือโฟลเดอร์ แสดงแค่ข้อความพร้อม path / Q5 คง App ID (ซ่อน) และ Report By Email / CC Email ไว้
รอบนี้ไม่เขียน test ใหม่ (ผู้ใช้สั่ง "ไม่ต้องเทส")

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

# 2026-12-04 — Change request: ลิงก์ SharePoint ของอีกองค์กร (cross-tenant) -> error `link_other_org`

> ต่อยอด E-6 (ลิงก์ไฟล์ Excel: import / relink) และ "วางลิงก์ SharePoint" ของโฟลเดอร์ผลทดสอบ (section 2026-11-25 ภายหลัง) ผู้ใช้อนุมัติ requirement แล้ว
> ตัวอย่างปัญหา: วางลิงก์ไฟล์จาก tenant ของลูกค้า (`https://northwind-my.sharepoint.com/:x:/r/personal/...`) แต่เครื่อง sync แค่ OneDrive ของ tenant เรา (`https://fabrikam-my.sharepoint.com/personal/.../Documents/`) แอปแสดง `link_not_synced` ที่แนะนำให้กด Sync / "Add shortcut to My files" ซึ่งทำข้ามองค์กรไม่ได้

## เป้าหมาย
เมื่อลิงก์อยู่คนละองค์กร (tenant) กับทุก library ที่ OneDrive sync บนเครื่อง ให้บอกตรง ๆ ว่า sync ข้ามองค์กรไม่ได้ พร้อมวิธีแก้ที่ทำได้จริง แทนคำแนะนำเดิมที่ทำไม่ได้ ผู้ได้ประโยชน์: Admin / PMO ที่ได้ลิงก์ไฟล์ / โฟลเดอร์จากลูกค้าหรือพาร์ทเนอร์ต่างองค์กร

## ขอบเขต (In scope)
- **X-1 tenant ของ host** = label แรกของ hostname ตัด suffix `-my` ท้าย label ออก เปรียบเทียบแบบ case-insensitive เช่น `northwind-my.sharepoint.com` และ `northwind.sharepoint.com` -> `northwind`; host ของ library ได้จาก `UrlNamespace`
- **X-2 กติกาเลือก error** ใช้กับทั้ง `resolve_link` (โฟลเดอร์ผลทดสอบ) และ `resolve_file_link` (ไฟล์ Excel: import / relink) ณ จุดที่เดิม raise `link_not_synced` เท่านั้น
  - ไม่มี library ใด match **และ** มี library sync อยู่อย่างน้อย 1 อัน **และ** ไม่มี library ใดมี tenant เดียวกับลิงก์ -> error code ใหม่ `link_other_org`
  - มี library ของ tenant เดียวกันแต่ path / host ไม่ match หรือไม่มี library sync เลย -> `link_not_synced` ข้อความเดิม (ไม่เปลี่ยน)
- **X-3 ข้อมูลใน error** error `link_other_org` มี `code`, `path` (ลิงก์ที่ clean แล้ว เหมือน code อื่น) และข้อมูล org สำหรับข้อความ: `org` = tenant ของลิงก์, `orgs` = tenant ของ library ที่ sync อยู่ (ไม่ซ้ำ, เรียงตามตัวอักษร, คั่นด้วย `, `) ชื่อ attribute จริง architect เลือก
- **X-4 UI** ทุกจุดที่แสดง error ของลิงก์อยู่แล้ว (import จากลิงก์, relink จากลิงก์ ใน Settings, วางลิงก์ SharePoint ของโฟลเดอร์ผลทดสอบ) แสดงข้อความ `proj.xl_link_other_org` / `proj.att_link_other_org` ตามลำดับ ผ่าน `error()` แอปไม่ crash
- **X-5 i18n** key ใหม่ 2 key ใน `ui/i18n.py` มีทั้ง EN และ TH placeholder `{p}` (ลิงก์), `{org}`, `{orgs}` เนื้อหา (ถ้อยคำปรับได้ตราบความหมายตรง):
  - บอกว่าลิงก์อยู่ใน SharePoint/OneDrive ของอีกองค์กร (`{org}`) ส่วน OneDrive บนเครื่องนี้ sync ได้เฉพาะของ `{orgs}` ไม่สามารถ sync ข้ามองค์กรได้ (Sync / Add shortcut ใช้ไม่ได้)
  - วิธีแก้: (1) ดาวน์โหลด / Save a copy ไฟล์ (หรือไฟล์ในโฟลเดอร์) มาไว้ใน OneDrive ขององค์กรคุณ แล้วใช้ "นำเข้าไฟล์ Excel" / "เลือกไฟล์ใหม่ (Relink)…" (`proj.xl_link_other_org`) หรือ "เลือกโฟลเดอร์…" (`proj.att_link_other_org`) และแชร์ไฟล์นั้นให้ทีมอีกฝั่งแก้ไข (2) ขอให้เจ้าของย้ายไฟล์ไปไว้ที่ที่องค์กรคุณ sync ได้ (3) ถ้ามีบัญชีขององค์กรนั้น ให้เพิ่มบัญชีใน OneDrive (Settings > Account > Add an account) แล้ว Sync

## นอกขอบเขต (Out of scope)
- การเปลี่ยนพฤติกรรมอื่นของ resolver (ลำดับตรวจ `link_invalid` / `link_sharing` / `link_not_xlsx` / `link_not_found` / `link_unreadable`, การจับคู่ library) และข้อความ `link_not_synced` เดิม
- network call ใด ๆ (ไม่ตรวจกับ server ว่า tenant จริงคืออะไร), การ sync / ดาวน์โหลดข้ามองค์กรให้อัตโนมัติ, dependency ใหม่
- โดเมน custom / vanity domain ที่ไม่ใช่รูปแบบ `<tenant>[-my].sharepoint.com` (ใช้กติกา X-1 ตรงตัว ดู Q1)

## User stories
- **US-1** ในฐานะ Admin / PMO ที่วางลิงก์ไฟล์ Excel หรือโฟลเดอร์จากอีกองค์กร ฉันต้องการเห็นข้อความที่บอกว่าเป็นของอีกองค์กรและ sync ข้ามไม่ได้ พร้อมวิธีแก้ที่ทำได้ เพื่อไม่เสียเวลาลอง Sync / Add shortcut ที่ใช้ไม่ได้

## Acceptance criteria
ทดสอบด้วย pytest โดย inject รายการ `SyncedLibrary` ปลอมเข้า `resolve_link` / `resolve_file_link` (ไม่อ่าน registry) ใช้ `tmp_path` เป็น `MountPoint` ในตัวอย่าง: `A` = `SyncedLibrary("https://fabrikam-my.sharepoint.com/personal/u_fabrikam_com/Documents", <tmp>/A)`, ลิงก์ไฟล์ `XL` = `https://northwind-my.sharepoint.com/:x:/r/personal/v_northwind_com/Documents/UAT/Planning%20Progress%20Demo.xlsx?d=w1&csf=1&web=1`, ลิงก์โฟลเดอร์ `FD` = `https://northwind.sharepoint.com/sites/Team/Shared%20Documents/UAT`

### tenant และการเลือก error (X-1, X-2, X-3)
- **AC-X1** (tenant) Given host `northwind-my.sharepoint.com`, `Northwind.SharePoint.com`, `northwind.sharepoint.com` (parametrize) When คำนวณ tenant Then ได้ `northwind` ทุกกรณี และ `fabrikam-my.sharepoint.com` ได้ `fabrikam`
- **AC-X2** (ไฟล์ ข้ามองค์กร) Given libraries = `[A]` When `resolve_file_link(XL, [A])` Then raise error code `link_other_org`, `path` = ลิงก์ที่ clean แล้ว, org = `northwind`, orgs = `fabrikam`
- **AC-X3** (โฟลเดอร์ ข้ามองค์กร) Given libraries = `[A]` When `resolve_link(FD, [A])` Then raise `AttachmentDirError` code `link_other_org` ที่มี org = `northwind`, orgs = `fabrikam`
- **AC-X4** (หลายองค์กรที่ sync) Given libraries = `[A, B]` ที่ B เป็น library ของ `contoso.sharepoint.com` (และอีกตัวของ `fabrikam.sharepoint.com` เพื่อทดสอบไม่ซ้ำ) When resolve `XL` และ `FD` Then code `link_other_org` และ orgs = `contoso, fabrikam`
- **AC-X5** (tenant เดียวกันแต่ไม่ match -> เดิม) Given libraries = `[S]` ที่ S เป็น library ของ `northwind.sharepoint.com/sites/Other/Shared Documents` (tenant เดียวกับลิงก์ แต่ต่าง host / path) When resolve `XL` และ `FD` Then code `link_not_synced` (ไม่ใช่ `link_other_org`)
- **AC-X6** (ไม่มี library เลย -> เดิม) Given libraries = `[]` When resolve `XL` และ `FD` Then code `link_not_synced`
- **AC-X7** (match ได้ -> ไม่กระทบ) Given library ของ `northwind-my.sharepoint.com/personal/v_northwind_com/Documents` ที่ `MountPoint` มีไฟล์ / โฟลเดอร์ตามลิงก์ (รวมกับ `A` ใน list) When resolve `XL` / ลิงก์โฟลเดอร์ใน tenant นั้น Then ได้ path ในเครื่องเหมือนเดิม ไม่มี error
- **AC-X8** (ลำดับตรวจเดิม) Given libraries = `[A]` และลิงก์ northwind ที่ไม่ใช่ `.xlsx` (เช่น `.../UAT/Report.csv`) หรือเป็น opaque `/:x:/s/...` When `resolve_file_link` Then ได้ `link_not_xlsx` / `link_sharing` ตามเดิม (ไม่ใช่ `link_other_org`)

### Service และ UI (X-4)
- **AC-X9** (service ไม่บันทึกอะไร) Given libraries = `[A]` (monkeypatch `synced_libraries`) When เรียก service import จากลิงก์ / relink จากลิงก์ ด้วย `XL` และ `set_attachment_link` (หรือ `resolve_attachment_link`) ด้วย `FD` Then raise error code `link_other_org` และจำนวนโปรเจกต์ / event, `excel_path`, `attachment_dir`, `attachment_url` ไม่เปลี่ยน
- **AC-X10** (UI แสดงข้อความใหม่) Given resolver raise `link_other_org` (monkeypatch) When ผู้ใช้วางลิงก์ใน flow import จากลิงก์, relink จากลิงก์ และวางลิงก์โฟลเดอร์ใน Settings Then `error()` ถูกเรียกด้วยข้อความ `proj.xl_link_other_org` (สองกรณีแรก) / `proj.att_link_other_org` (กรณีโฟลเดอร์) ที่มีลิงก์, `northwind` และ `fabrikam` อยู่ในข้อความ, `confirm` ไม่ถูกเรียก และแอปไม่ crash

### i18n (X-5)
- **AC-X11** Given key `proj.xl_link_other_org` และ `proj.att_link_other_org` When ตรวจ `ui/i18n.py` Then มีทั้ง EN และ TH ไม่ว่าง placeholder `{p}`, `{org}`, `{orgs}` ครบและตรงกันทั้งสองภาษา และ render ด้วย `t(..., p=..., org=..., orgs=...)` ได้โดยไม่ error
- **AC-X12** Given ข้อความทั้ง 2 key ทั้ง 2 ภาษา Then มีคำว่า `Add an account` (วิธีแก้ข้อ 3), ข้อความ xl มีชื่อปุ่ม "นำเข้าไฟล์ Excel" และ "Relink" (ตามภาษา) และข้อความ att มีชื่อปุ่ม "เลือกโฟลเดอร์…" (ตามภาษา)
- **AC-X13** (ไม่ถดถอย) Given key เดิม `proj.xl_link_not_synced`, `proj.att_link_not_synced` When ตรวจ Then ข้อความไม่เปลี่ยน และ `pytest -q` ผ่านทั้งหมดโดยไม่แก้ test เดิม (AC-9 / AC-12 ของ section 2026-11-26 ยังผ่าน: libraries ว่างหรือ host อื่น**ใน tenant เดียวกัน** -> `link_not_synced`; ถ้า test เดิมใดใช้ library ต่าง tenant แล้วคาด `link_not_synced` ต้องรายงานหัวหน้าก่อนแก้)

### X-6 OneDrive ส่วนตัว (consumer) ไม่ใช่ tenant (เพิ่ม 2026-12-04 จาก code review 🟡1 ผู้ใช้อนุมัติแล้ว)
กติกา: host ที่ลงท้ายด้วย `docs.live.net` (เทียบ case-insensitive เช่น `d.docs.live.net`) ไม่ถือเป็น tenant
- library ที่ host ของ `UrlNamespace` เป็นแบบนี้ ไม่นับในรายการ tenant ของเครื่อง (ไม่อยู่ใน `orgs` และไม่ทำให้ "มี library sync อยู่อย่างน้อย 1 อัน" ของ X-2 เป็นจริง)
- ถ้าลิงก์เองมี host แบบนี้ -> ไม่ตัดสินเป็น `link_other_org` (คง `link_not_synced`)
- การ match path เดิม (ลิงก์ `docs.live.net` ที่ library sync อยู่) ไม่เปลี่ยน

ในตัวอย่าง: `P` = `SyncedLibrary("https://d.docs.live.net/abc123", <tmp>/P)`, ลิงก์ส่วนตัว `PXL` = `https://d.docs.live.net/abc123/UAT/Planning%20Progress%20Demo.xlsx`, `PFD` = `https://d.docs.live.net/abc123/UAT`
- **AC-X14** (มีแค่ OneDrive ส่วนตัว) Given libraries = `[P]` When resolve `XL` และ `FD` Then code `link_not_synced` (ไม่ใช่ `link_other_org`)
- **AC-X15** (ส่วนตัวไม่อยู่ใน orgs) Given libraries = `[A, P]` When resolve `XL` และ `FD` Then code `link_other_org`, org = `northwind`, orgs = `fabrikam` (ไม่มี `d` หรือ `docs.live.net` ปน)
- **AC-X16** (ลิงก์ส่วนตัวที่ไม่ sync) Given libraries = `[A]` When resolve `PXL` (`resolve_file_link`) และ `PFD` (`resolve_link`) Then code `link_not_synced`; และ host ตัวพิมพ์ใหญ่ `https://D.Docs.Live.Net/...` ให้ผลเดียวกัน
- **AC-X17** (match เดิมไม่เปลี่ยน) Given libraries = `[A, P]` ที่ `<tmp>/P/UAT/Planning Progress Demo.xlsx` และโฟลเดอร์ `<tmp>/P/UAT` มีอยู่จริง When resolve `PXL` / `PFD` Then ได้ path ในเครื่องตามเดิม ไม่มี error

## ข้อจำกัด / สมมติฐาน
- ไม่มี network call; tenant อนุมานจาก hostname อย่างเดียว (X-1)
- ข้อความต้องส่ง `org` / `orgs` เพิ่มจาก `p` เดิม วิธีส่ง (attribute ใน exception, ปรับ `link_error_text` / จุดแสดง error ใน Settings) เป็นหน้าที่ architect
- ข้อความ `link_other_org` ใช้ทั้งกรณีไฟล์และโฟลเดอร์ แต่แยก key `xl` / `att` ตามแนวเดิมของ E-15

## คำถามที่ยังไม่มีคำตอบ
- **Q1** host ที่ไม่ใช่ `*.sharepoint.com` (เช่น vanity domain หรือ `*.sharepoint.us`) ให้ใช้กติกา X-1 ตรงตัว (label แรก) ไปเลย หรือให้ถือว่า "ไม่รู้ tenant" แล้วคง `link_not_synced` (สเปกนี้ถือตาม X-1 ตรงตัว จนกว่าผู้ใช้จะตัดสินใจ)

---

# 2026-12-04 — Change request: [source] excel_path ใน config.toml ไม่บังคับ

> ผู้ใช้อนุมัติ requirement แล้ว ตั้งแต่ multi-project (10-Nov-2026) ไฟล์ Excel ของแต่ละโปรเจกต์อยู่ใน `app.db` (`project.excel_path` ตั้งผ่าน "นำเข้าไฟล์ Excel" / Relink) แต่ `load_config` ยังบังคับ `[source] excel_path` (`config.py:204-205` raise `ValueError`)

## เป้าหมาย
ให้ `config.toml` ไม่ต้องมี `[source] excel_path` แอปเปิดได้ปกติ และเลิกทำให้ผู้ใช้งงว่าต้องใส่ไฟล์ไหน ผู้ได้ประโยชน์: ผู้ใช้ที่ได้ zip ไปติดตั้งเครื่องใหม่ และ PMO ที่ดูแล config

## สถานะปัจจุบัน (สำรวจแล้ว)
- **ค่า `cfg.excel_path` ของโปรเจกต์มาจาก `app.db` เสมอ**: `projects.project_config` (`services/projects.py:112`) แทนค่าด้วย `project["excel_path"]` ทุกครั้งที่เปิดโปรเจกต์ (UI `AppController.open_project`, CLI `open_project`) ค่าจาก config.toml จึงไม่มีผลหลังเลือกโปรเจกต์แล้ว
- **จุดที่ยังอ่านค่าจาก config (ก่อน / ไม่มีโปรเจกต์)**:
  - `services/migrate_multi.py:94` `plan()` ใช้ `base.excel_path` เป็น fallback เมื่อ `tracker.db` เก่าไม่มี `settings.excel_path`
  - `config.py:242` `apply_overrides` single-file mode (`project_id is None`) ใช้ `settings.excel_path` จาก DB แทน (ใช้ใน tests / ก่อน migrate)
  - `ui/screens/settings.py:68/378/398` ช่อง "Excel file" แสดงเฉพาะ single-file mode (`cfg.project_id` เป็น None) ซึ่งแอปจริงไม่เข้าโหมดนี้แล้ว (AppController เปิดผ่าน `project_config` เสมอ) เหลือใช้ใน tests
  - `services/importer.py:112`, `services/sync.py:85`, `ui/main_window.py:229`, `ui/screens/test_progress.py:238`, `services/weekly_data.py:132` ใช้ `cfg.excel_path` ของ cfg ที่ได้รับ ในแอปจริงเป็น cfg ของโปรเจกต์เสมอ; `main_window.py:318` ตรวจเฉพาะเมื่อมี `project_id`
- **เครื่องใหม่ที่ไม่มีโปรเจกต์ (พฤติกรรมตอนนี้)**: `load_config` ผ่านเพราะ config.example.toml มี path placeholder `<Company>` (ไฟล์ไม่มีจริง แต่ไม่ถูกเปิด) -> UI: ฟอร์ม profile (แสดงข้อความ `proj.first_admin` เพราะ `app.db` ยังไม่มีโปรเจกต์) -> `NoProjectWindow` ให้สร้าง / นำเข้าโปรเจกต์; CLI คำสั่งที่ต้องใช้โปรเจกต์พิมพ์ "No project yet: ..." แล้วคืน 2 ค่า placeholder ไม่ถูกใช้ที่ใดเลย ถ้าลบบรรทัด `excel_path` ออก แอปและ CLI เปิดไม่ได้ (`ValueError`)

## ขอบเขต (In scope)
- **S-1 optional** `[source] excel_path` ไม่มีบรรทัดนี้ หรือไม่มี section `[source]` เลย -> `load_config` สำเร็จ และ `cfg.excel_path` เป็น `None` (ไม่ใช่ `Path("")` / `Path(".")`)
- **S-2 backward compatible** มีค่า -> พฤติกรรมเดิมทุกจุด (`_expand` env var เหมือนเดิม, fallback ของ migrate, single-file mode)
- **S-3 พฤติกรรมเมื่อไม่มีค่า** (เฉพาะกรณี `cfg.excel_path is None`)
  - `migrate_multi.plan()`: `tracker.db` เก่าไม่มี `settings.excel_path` (หรือว่าง) และ config ไม่มีค่า -> raise `ProjectError` ข้อความบอกชัดว่าไม่รู้ตำแหน่งไฟล์ Excel ของข้อมูลเก่า และให้ใส่ `[source] excel_path` ใน config.toml ก่อน migrate (ข้อความมีคำว่า `excel_path`) ไม่สร้าง backup / ไม่เปลี่ยนอะไร; CLI `project migrate` จบด้วย error ตามแบบ `ProjectError` เดิม ไม่มี traceback
  - `apply_overrides` single-file mode: มี `settings.excel_path` ใน DB -> ใช้ค่านั้น (เดิม); ไม่มี -> คง `None`
  - `run_import` ที่ไม่ส่ง `source` และ `SyncService(cfg, ...)`: raise error ที่บอกว่าไม่มีไฟล์ Excel (ข้อความมีคำว่า `Excel`) ไม่ใช่ `TypeError` / `AttributeError` และไม่เขียนอะไรลง DB (ไม่มี import run ใหม่)
  - `weekly_data` (ชื่อโปรเจกต์ในรายงาน): `project_name` ว่างและ `excel_path` เป็น `None` -> ใช้สตริงว่าง ไม่ crash
  - UI single-file mode (`main_window` ป้ายชื่อไฟล์, Settings ช่อง Excel / Browse / Save): แสดงช่องว่าง ไม่ใช่ข้อความ `"None"`; กด Save โดยไม่กรอกช่อง -> ไม่บันทึก `settings.excel_path`; Browse เปิด dialog ได้ไม่ crash
  - `test_progress` ดาวน์โหลดฟอร์มเปล่า: service รับ `None` ได้อยู่แล้ว (design เดิม) คงเดิม
- **S-4 config.example.toml** บรรทัด `excel_path` เป็นคอมเมนต์ (ไม่ active) พร้อมคำอธิบายภาษาอังกฤษ ความหมาย: ไม่ต้องใส่ — เลือกไฟล์ของแต่ละโปรเจกต์ในแอปด้วย Import Excel file / Relink; ใช้เฉพาะตอนย้ายข้อมูลเก่าแบบไฟล์เดียว (`project migrate`) คอมเมนต์ `# Copy this file...` และ section อื่นไม่เปลี่ยน ตัวอย่าง path ใช้ placeholder สมมติเท่านั้น
- **S-5 เอกสาร**
  - `packaging/อ่านก่อนใช้งาน.txt`: ขั้นตอนที่ 2 ไม่บอกให้แก้ `[source] excel_path` อีก (เหลือ `pmo_email`) และเพิ่มว่าไฟล์ Excel ของโปรเจกต์เลือกในแอป ("นำเข้าไฟล์ Excel" / Relink) บรรทัด `config.toml ... ต้องแก้ก่อนใช้งานครั้งแรก` ปรับให้สอดคล้อง
  - `README.md:21`: เลิกระบุ "workbook path" เป็นสิ่งที่ต้องแก้ใน config.toml และบอกว่าไฟล์ของโปรเจกต์เลือกในแอป (`[source] excel_path` ใช้เฉพาะ migrate)

## นอกขอบเขต (Out of scope)
- `config.toml` ของผู้ใช้ (untracked) และ `config.demo.toml` / `run-demo.cmd` — ไม่แก้ (ค่าที่มีอยู่ยังใช้ได้ตาม S-2)
- ลบช่อง Excel ของ single-file mode ใน Settings, ลบ `settings.excel_path`, เปลี่ยน schema `app.db` / `tracker.db`, เปลี่ยน flow migrate อื่น ๆ
- ตัวเลือก CLI `import --source` (คงเดิม)
- คำเตือนในแอปเมื่อ config ยังมี `excel_path` (ไม่ได้ขอ)

## User stories
- **US-1** ในฐานะผู้ใช้ที่ได้ zip ไปติดตั้งเครื่องใหม่ ฉันต้องการเปิดแอปได้โดยไม่ต้องแก้ path ไฟล์ Excel ใน config.toml เพื่อไปเลือกไฟล์ของโปรเจกต์ในแอปได้ทันที
- **US-2** ในฐานะ PMO ที่ดูแล config ฉันต้องการให้ config.example.toml และไฟล์อ่านก่อนใช้งานบอกชัดว่า `excel_path` ไม่ต้องใส่ เพื่อไม่งงว่าเป็นไฟล์ไหน
- **US-3** ในฐานะผู้ใช้เดิมที่ config มี `excel_path` อยู่แล้ว ฉันต้องการให้ทุกอย่างทำงานเหมือนเดิม

## Acceptance criteria
ทดสอบด้วย pytest เขียน config ลง `tmp_path` (ใช้ `utf-8`) path ตัวอย่างสมมติ เช่น `%USERPROFILE%/OneDrive - Contoso/Planning Progress Demo.xlsx`

### Config (S-1, S-2)
- **AC-C1** Given config.toml ที่มี `[source]` แต่ไม่มี `excel_path` และ config ที่ไม่มี section `[source]` เลย (parametrize) When `load_config` Then ไม่ raise และ `cfg.excel_path is None`
- **AC-C2** Given config ที่มี `excel_path = "%USERPROFILE%/x/Demo.xlsx"` When `load_config` Then `cfg.excel_path == Path(os.path.expandvars(...))` เหมือนเดิม (env var ถูกแทน)
- **AC-C3** Given `cfg.excel_path is None` และ project dict ที่ `excel_path = str(F)` When `projects.project_config(cfg, project)` Then `cfg2.excel_path == Path(F)`
- **AC-C4** Given `cfg.excel_path is None`, `project_id is None` และ repo ที่มี `settings.excel_path = str(F)` When `apply_overrides` Then `excel_path == Path(F)`; repo ที่ไม่มี key นี้ -> `excel_path is None`
- **AC-C5** Given `config.example.toml` ของ repo When `load_config` Then สำเร็จ, `cfg.excel_path is None`; และ `tomllib` ของไฟล์ไม่มี key `excel_path` ที่ active (ใน `source` ถ้ามี) แต่ข้อความไฟล์ยังมีบรรทัดคอมเมนต์ที่มี `excel_path` และคำว่า `Relink` และ `migrat`

### เมื่อไม่มีค่า (S-3)
- **AC-C6** (migrate ไม่มีทั้งสองที่) Given โฟลเดอร์เก่าที่มี `tracker.db` ไม่มี `settings.excel_path` และ base cfg ที่ `excel_path is None` When `migrate_multi.plan(base, old_dir)` และ `migrate(..., confirm=True)` Then raise `ProjectError` ที่ข้อความมี `excel_path` และไม่มีโฟลเดอร์ `migration-backup` / โปรเจกต์ใหม่ใน `app.db`
- **AC-C7** (migrate fallback เดิม) Given `tracker.db` เก่าไม่มี `settings.excel_path` และ base cfg มี `excel_path = F` When `plan()` Then `rep.old_excel == F`; Given `tracker.db` เก่ามี `settings.excel_path = G` และ config ไม่มีค่า When `plan()` Then `rep.old_excel == G`
- **AC-C8** (CLI migrate) Given config ไม่มี `excel_path` และกรณีเดียวกับ AC-C6 When `cli.main(["--config", cfg, "project", "migrate", "--old-dir", old])` Then คืนค่า exit code ไม่ใช่ 0 ไม่มี exception หลุดออกมา และ stderr / stdout มีข้อความของ `ProjectError`
- **AC-C9** (import / sync ไม่มีไฟล์) Given cfg ที่ `excel_path is None` และ repo เปล่า When `run_import(cfg, repo)` (ไม่ส่ง `source`) และสร้าง `SyncService(cfg, repo)` Then raise exception ที่ไม่ใช่ `TypeError` / `AttributeError` ข้อความมีคำว่า `Excel` และ repo ไม่มี import run ใหม่
- **AC-C10** (weekly data) Given cfg ที่ `excel_path is None` และ `project_name == ""` When สร้างข้อมูล weekly report Then ไม่ crash และค่า `"project"` เป็น `""`; Given `project_name = "Demo"` Then `"project" == "Demo"`
- **AC-C11** (UI single-file mode) Given Ctx ที่ cfg `excel_path is None`, `project_id is None` When สร้าง `MainWindow` และหน้า Settings (offscreen Qt) Then ป้ายชื่อไฟล์และช่อง Excel ไม่มีข้อความ `None`; กด Save โดยช่อง Excel ว่าง -> `repo.get_setting("settings.excel_path")` เป็น `None`; เรียก `_browse` (monkeypatch `QFileDialog.getOpenFileName` คืน `("", "")`) ไม่ crash

### เครื่องใหม่ / เอกสาร (S-4, S-5)
- **AC-C12** (เครื่องใหม่ไม่มีโปรเจกต์) Given config ไม่มี `[source]` และ `app.db` ว่าง (root ใน `tmp_path`) When `cli.main(["--config", cfg, "summary"])` Then คืน 2 และ stderr มี `No project yet` (ไม่ใช่ `ValueError` ของ config); และ `cli.main([... "project", "list"])` คืน 0 พิมพ์ `0 project(s)`
- **AC-C13** (read-me) Given `packaging/อ่านก่อนใช้งาน.txt` Then ไม่มีข้อความ `[source] excel_path` ในขั้นตอนที่ต้องแก้ (ทั้งไฟล์ไม่มี `excel_path` หรือถ้ามีต้องอยู่ในประโยคที่บอกว่าไม่ต้องใส่) ยังมี `pmo_email` และมีคำว่า `นำเข้าไฟล์ Excel` และ `Relink`
- **AC-C14** (README) Given `README.md` Then ไม่มีประโยค "workbook path" ในขั้นตอนแก้ config.toml
- **AC-C15** (ไม่มีข้อมูลจริง) Given `config.example.toml`, `packaging/อ่านก่อนใช้งาน.txt` Then ไม่มีชื่อองค์กร / ชื่อคน / อีเมลจริง (ใช้ placeholder เช่น `<Company>`, `Contoso`)
- **AC-C16** (ไม่ถดถอย) `pytest -q` ผ่านทั้งหมด test เดิมที่สร้าง `Config(excel_path=..., data_dir=...)` ยังผ่านโดยไม่ต้องแก้ (ถ้าต้องแก้ test เดิมเพราะเปลี่ยนลำดับ field ให้รายงานหัวหน้าก่อน)

## ข้อจำกัด / สมมติฐาน
- `Config.excel_path` เปลี่ยนเป็น `Path | None`; dataclass ต้องคงการสร้างแบบ keyword เดิม (`Config(excel_path=..., data_dir=...)`) วิธีจัดลำดับ field / default เป็นหน้าที่ architect
- ชนิด exception ของ AC-C9 architect เลือก (เช่น `ValueError` หรือ error เฉพาะ) ขอแค่ข้อความชัดและไม่ใช่ `TypeError` / `AttributeError`
- ข้อความ error ทั้งหมดเป็นภาษาอังกฤษตามแนว `ProjectError` เดิม ไม่เพิ่ม i18n key
- build.ps1 `-Package` copy `config.example.toml` เป็น `config.toml` อยู่แล้ว zip ใหม่จึงได้ config ที่ไม่มี `excel_path` อัตโนมัติ ไม่ต้องแก้ build.ps1

## คำถามที่ยังไม่มีคำตอบ
- **Q1** ใน config.example.toml ให้คงหัว `[source]` ไว้ (ใต้มีแค่คอมเมนต์) หรือคอมเมนต์ทั้ง section **ข้อแนะนำ: คงหัว `[source]` ไว้** ใครต้อง migrate แค่เอา `#` หน้า `excel_path` ออกบรรทัดเดียว (TOML table ว่างใช้ได้ และ AC-C1 ครอบทั้งสองแบบ)
- **Q2** ช่อง "Excel file" ของ single-file mode ใน Settings และ `settings.excel_path` ไม่ถูกใช้ในแอปจริงแล้ว ควรลบในงานถัดไปหรือไม่ **ข้อแนะนำ: ไม่ลบในงานนี้** (นอกขอบเขต ยังใช้ใน tests และ migrate อ่าน `settings.excel_path` จาก DB เก่า) ถ้าต้องการค่อยเปิด change request แยก

---

# 2026-12-04 — Change request: config.toml สั้นลง เหลือแค่ค่าที่ต้องแก้

> ผู้ใช้อนุมัติ requirement แล้ว (เลือกตัวเลือกนี้เอง) ต่อยอดจาก section "[source] excel_path ไม่บังคับ" (T42/T43) — ไม่แก้ section นั้น และงานนี้ต้องไม่ทำให้ AC-C1..AC-C16 ถดถอย

## เป้าหมาย
`config.example.toml` (ที่ `build.ps1 -Package` copy เป็น `config.toml` ใน zip) ยาว ~67 บรรทัด มีค่าเทคนิคที่ผู้ใช้ทั่วไปไม่ต้องแตะ ให้เหลือแค่ค่าที่ต้องแก้ ค่าอื่นใช้ default ในโค้ด ส่วนรายการค่าขั้นสูงทั้งหมดย้ายไปไฟล์อ้างอิง ผู้ได้ประโยชน์: ผู้ใช้ที่ได้ zip ไปติดตั้ง และ PMO / Admin ที่อยากปรับค่าขั้นสูง

## สถานะปัจจุบัน (สำรวจแล้ว)
- หลัง T42 `load_config` **ไม่มี key ใดบังคับแล้ว** ทุก key มี default ในโค้ด และ default ตรงกับค่าใน `config.example.toml` ปัจจุบันทุกตัว: `backend="sqlite"`, `data_dir="%LOCALAPPDATA%/PlanningProgress"`, window `2026-08-01..2027-03-31`, `fail_threshold=0.05`, `dry_run=true`, `pmo_email=""`, `send_account=""`, `run_deadline=09:30`, `bot_url` / `bot_api_key=""` / `bot_key_header="Authorization"`, `attachment_max_mb=25`, `attachment_types` (11 ชนิด), `[sync]` 5 / 60 / 10 / `[1,2,5,10,15,30]` / `backup_dir` ไม่ตั้ง, `[weekly_ai]` `claude-opus-5-5` / `server_fallback=true` / prices `[4.0, 20.0]`, `[features] enable_clear_project=false`, `[headers]` ว่าง
- date window ของโปรเจกต์เก็บใน `app.db` (`project.window_start/end`, ตั้งใน Settings) ค่าใน config เป็นแค่ fallback เมื่อโปรเจกต์ยังไม่ได้ตั้ง (`projects.project_config`)
- `pmo_email`, `dry_run`, `fail_threshold` ถูก override ได้จาก Settings ในแอป (`apply_overrides`); `send_account` ตั้งได้เฉพาะใน config
- test ที่อ่าน `config.example.toml` อยู่แล้ว: `test_optional_excel_path.py` (AC-C5: บรรทัดแรกขึ้นต้น `# Copy this file`, มีหัว `[source]` ที่ไม่มี `excel_path` active, มีคอมเมนต์ `excel_path` + `Relink` + `migrat`; AC-C15) และ `test_projects.py:356` (`enable_clear_project is False`)
- `build.ps1` ใส่ใน zip แค่ exe, `config.toml` (จาก `config.example.toml`) และ `.txt` ไฟล์แรกใน `packaging/`

## ขอบเขต (In scope)
- **K-1 config.example.toml แบบสั้น** มีเฉพาะ: คอมเมนต์หัวไฟล์ (ขึ้นต้น `# Copy this file` และบอกว่าค่าที่ไม่อยู่ในไฟล์ใช้ default / ดูทั้งหมดได้ที่ `config.full.example.toml`), `[alerts]` `pmo_email = ""`, `dry_run = true`, `send_account = ""` (คอมเมนต์สั้นบอกความหมาย โดยเฉพาะ dry_run = โหมดทดสอบ) และบล็อก `[source]` + คอมเมนต์ `excel_path` ตาม S-4 เดิม (เพื่อให้ AC-C5 ยังผ่าน ดู Q1) เป้าหมายรวมไม่เกิน 15 บรรทัด ตัวอย่าง (ถ้อยคำปรับได้):
  ```toml
  # Copy this file to config.toml and adjust. Only the settings most people change are here;
  # anything not listed uses the built-in default (all settings: config.full.example.toml).

  [alerts]
  pmo_email = ""      # PMO address: dry-run copies and warnings go here
  dry_run = true      # test mode: every email goes to pmo_email only. false ONLY when the PMO says go live
  send_account = ""   # Outlook account to send from; blank = Outlook default

  [source]
  # Not needed: choose each project's Excel file in the app (Import Excel / Relink).
  # Only for the one-time project migrate of old single-file data:
  # excel_path = "%USERPROFILE%/OneDrive - <Company>/<file>.xlsx"
  ```
- **K-2 พฤติกรรมไม่เปลี่ยน** `load_config` ของไฟล์สั้น ได้ `Config` เท่ากับของไฟล์ยาวเดิมทุก field; ไม่มี key ใดบังคับ (ไฟล์ว่างก็โหลดได้ด้วยค่า default) default ในโค้ดต้องเท่ากับค่าในไฟล์ยาวเดิม (ตามสถานะปัจจุบัน ไม่ต้องเปลี่ยนค่า; ถ้า architect รวม literal ซ้ำใน `load_config` เป็นค่าคงที่ ค่าต้องเท่าเดิม)
- **K-3 เอกสารอ้างอิงค่าขั้นสูง: ไฟล์ `config.full.example.toml` ที่ root ของ repo** = เนื้อหา `config.example.toml` แบบยาวเดิม (ทุก section, คอมเมนต์อธิบายเดิม, ค่า active เท่ากับ default ในโค้ด, `excel_path` / `backup_dir` / `[headers]` เป็นคอมเมนต์) หัวไฟล์บอกว่าเป็นรายการอ้างอิง ทุกค่าเป็น default ไม่ต้อง copy ทั้งไฟล์ ให้ copy เฉพาะบรรทัดที่จะเปลี่ยนไปใส่ใน config.toml
  - เหตุผลที่เลือกแบบนี้แทนหัวข้อใน README: (1) เป็น TOML จริง copy บรรทัดไปวางได้ทันที ไม่ต้องแปลงจากตาราง (2) ตรวจด้วย pytest ได้ว่าโหลดได้และค่าเท่ากับ default ในโค้ด เอกสารจึงไม่เพี้ยนจากโค้ด (3) เป็นของเดิมเกือบทั้งหมด คอมเมนต์อธิบายเดิมไม่หาย (4) README มีแค่ประโยคชี้ไปไฟล์นี้ ไม่ต้องดูแลสองที่
- **K-4 backward compatible** `config.toml` แบบยาวที่ผู้ใช้มีอยู่ โหลดได้และได้ค่าเหมือนเดิม; ค่าที่ผู้ใช้ตั้งต่างจาก default ยังมีผล
- **K-5 เอกสาร**
  - `packaging/อ่านก่อนใช้งาน.txt`: บอกว่า config.toml มีแค่ค่าที่ต้องแก้ (`pmo_email`; `send_account` ถ้า Outlook มีหลายบัญชี; `dry_run` ตามข้อควรรู้เดิม) ค่าอื่นใช้ค่าเริ่มต้นของโปรแกรม ถ้าต้องปรับค่าขั้นสูงให้ติดต่อผู้ดูแลระบบ (ดู Q2) ข้อความเดิมที่ AC-C13 ตรวจ (`pmo_email`, `นำเข้าไฟล์ Excel`, `Relink`) ต้องยังอยู่
  - `README.md`: บรรทัด 21 เลิกบอกให้แก้ "data folder and date window" -> บอกว่า config.toml มีแค่ `pmo_email` / `dry_run` / `send_account` ค่าอื่นเป็น default ดู/คัดลอกจาก `config.full.example.toml`; ตารางลบฟีเจอร์ Clear project (บรรทัด 329) เปลี่ยนเป็น `config.full.example.toml` the `[features]` section
- ใช้ชื่อ / path / อีเมลสมมติเท่านั้น (`<Company>`, `Contoso`, `pmo@example.com`)

## นอกขอบเขต (Out of scope)
- `config.toml` ของผู้ใช้ (ไม่แตะ), `config.demo.toml` / `run-demo.cmd`, section T42/T43
- เปลี่ยนค่า default ใด ๆ ในโค้ด, เพิ่ม / ลบ key, ย้ายค่าไปตั้งใน Settings ของแอป, คำเตือนเมื่อ config มี key ที่ไม่รู้จัก
- `build.ps1` (เว้นแต่ผู้ใช้ตอบ Q2 ให้ใส่ไฟล์ full ใน zip), ข้อความ error ใน `services/edits.py:98` ที่บอกว่า "change the window in config.toml" (ไม่ได้ขอ)

## User stories
- **US-1** ในฐานะผู้ใช้ที่ได้ zip ไป ฉันต้องการเปิด config.toml แล้วเห็นแค่ค่าที่ต้องแก้ เพื่อไม่ต้องเดาว่าค่าเทคนิคตัวไหนต้องแตะ
- **US-2** ในฐานะ PMO / Admin ฉันต้องการไฟล์อ้างอิงที่บอกค่าขั้นสูงทั้งหมดพร้อมคำอธิบายและค่า default เพื่อปรับเฉพาะค่าที่ต้องการ
- **US-3** ในฐานะผู้ใช้เดิมที่มี config.toml แบบยาว ฉันต้องการให้ทุกอย่างทำงานเหมือนเดิม

## Acceptance criteria
ทดสอบด้วย pytest อ่านไฟล์จาก root ของ repo; "ไฟล์ยาวเดิม" = เนื้อหา `config.example.toml` ก่อนงานนี้ (67 บรรทัด, หลัง T42) ฝังเป็น string / fixture ใน test เขียนลง `tmp_path` ด้วย `utf-8`

### ไฟล์สั้น (K-1, K-2)
- **AC-K1** Given `config.example.toml` Then จำนวนบรรทัดทั้งหมด <= 15; `tomllib` ได้ top-level key เฉพาะ `{"alerts", "source"}` (หรือ `{"alerts"}` ถ้า Q1 ตอบให้ตัด `[source]`), `alerts` มี key เท่ากับ `{"pmo_email", "dry_run", "send_account"}` พอดี และ `dry_run is True`, `pmo_email == ""`, `send_account == ""`
- **AC-K2** Given `config.example.toml` Then บรรทัดแรกขึ้นต้น `# Copy this file` และส่วนคอมเมนต์มีคำว่า `config.full.example.toml`
- **AC-K3** (ค่าเท่าเดิม) Given ไฟล์ยาวเดิม และ `config.example.toml` ใหม่ When `load_config` ทั้งสองไฟล์ Then `Config` ที่ได้เท่ากันทุก field (`==` ของ dataclass) และ `bot_api_key` เทียบภายใต้ `monkeypatch.delenv("UAT_BOT_API_KEY", raising=False)`
- **AC-K4** (ไม่มี key บังคับ) Given config.toml ว่าง (0 byte) และไฟล์ที่มีแค่ `[alerts]\npmo_email = "pmo@example.com"\n` When `load_config` Then ไม่ raise; ไฟล์ว่างได้ `Config` เท่ากับ AC-K3 และไฟล์ที่สองต่างจากไฟล์ว่างเฉพาะ `alerts.pmo_email`
- **AC-K5** (default ตรงค่าเดิม) Given config.toml ว่าง When `load_config` Then ค่าเท่ากับรายการใน "สถานะปัจจุบัน" ทุกตัว (`data_dir == Path(os.path.expandvars("%LOCALAPPDATA%/PlanningProgress"))`, `window_start == date(2026, 8, 1)`, `window_end == date(2027, 3, 31)`, `alerts.fail_threshold == 0.05`, `alerts.dry_run is True`, `alerts.run_deadline == time(9, 30)`, `alerts.attachment_max_mb == 25`, `sync.retry_minutes == (1, 2, 5, 10, 15, 30)`, `weekly_ai.model == "claude-opus-5-5"`, `enable_clear_project is False` ฯลฯ)

### ไฟล์อ้างอิง (K-3)
- **AC-K6** Given `config.full.example.toml` When `load_config` Then สำเร็จ และ `Config` เท่ากับของไฟล์ว่าง (ทุกค่า active = default ในโค้ด) และ `excel_path is None`
- **AC-K7** Given `config.full.example.toml` Then `tomllib` มี section `storage`, `rules`, `alerts`, `sync`, `weekly_ai`, `features` และใน `alerts` มีครบทุก key ของ `AlertsConfig` (`fail_threshold`, `dry_run`, `pmo_email`, `send_account`, `run_deadline`, `bot_url`, `bot_api_key`, `bot_key_header`, `attachment_max_mb`, `attachment_types`); ใน `sync` มี `debounce_s`, `poll_s`, `batch_quiet_s`, `retry_minutes`; ข้อความไฟล์มี `excel_path`, `backup_dir`, `[headers.` ในบรรทัดคอมเมนต์
- **AC-K8** (ปรับค่าเดียวได้) Given config.toml สั้น + บรรทัด `[sync]\npoll_s = 30\n` copy จากไฟล์อ้างอิง When `load_config` Then `sync.poll_s == 30.0` และ field อื่นเท่ากับ AC-K3

### Backward compatible (K-4)
- **AC-K9** Given ไฟล์ยาวเดิมที่แก้ `fail_threshold = 0.1`, `dry_run = false`, `pmo_email = "pmo@example.com"`, `date_window_start = 2026-09-01`, `poll_s = 30`, `enable_clear_project = true` When `load_config` Then ค่าเหล่านี้มีผลตามที่ตั้ง (เหมือนก่อนงานนี้)

### เอกสาร (K-5) และไม่ถดถอย
- **AC-K10** Given `packaging/อ่านก่อนใช้งาน.txt` Then มี `pmo_email`, `send_account`, `dry_run`, `นำเข้าไฟล์ Excel`, `Relink` และมีข้อความบอกว่าค่าอื่นใช้ค่าเริ่มต้น (คำว่า `ค่าเริ่มต้น`)
- **AC-K11** Given `README.md` Then มี `config.full.example.toml`, ไม่มีวลี `data folder and date window`, และแถวตาราง `[features]` อ้าง `config.full.example.toml`
- **AC-K12** (ไม่มีข้อมูลจริง) Given `config.example.toml`, `config.full.example.toml`, `packaging/อ่านก่อนใช้งาน.txt` Then อีเมลทั้งหมดเป็น placeholder (`example.com` / ว่าง) และชื่อหลัง `OneDrive - ` เป็น `<Company>` หรือ `Contoso` เท่านั้น
- **AC-K13** `pytest -q` ผ่านทั้งหมด รวม AC-C5, AC-C13, AC-C15 ของ section T42/T43 และ `test_projects.py::test_clear_project_is_off_by_default` โดยไม่แก้ test เดิม (ถ้าต้องแก้ให้รายงานหัวหน้าก่อน)

## ข้อจำกัด / สมมติฐาน
- ไม่ต้องแก้ `config.py` เพื่อให้ฟีเจอร์ทำงาน (ทุก key มี default แล้ว) การ refactor literal ซ้ำเป็นทางเลือกของ architect
- ไฟล์สั้นคง `dry_run = true` ไว้ชัด ๆ แม้เป็น default แล้ว เพราะเป็นสวิตช์ความปลอดภัยที่ผู้ใช้ต้องรู้ว่ามี
- `build.ps1` ไม่เปลี่ยน: zip ได้ไฟล์สั้นอัตโนมัติ
- ข้อความใน config ทั้งสองไฟล์เป็นภาษาอังกฤษตามแนวเดิม; read-me เป็นภาษาไทย

## คำถามที่ยังไม่มีคำตอบ
- **Q1** ไฟล์สั้นให้คงบล็อก `[source]` + คอมเมนต์ `excel_path` (4 บรรทัด) หรือย้ายไปไว้ในไฟล์อ้างอิงอย่างเดียว **ข้อแนะนำ: คงไว้** test AC-C5 ของงาน T42/T43 (กำลัง QA) บังคับให้มีบล็อกนี้ใน `config.example.toml` ถ้าตัดต้องแก้ test / spec ของงานนั้น และคนที่ต้อง migrate ข้อมูลเก่ายังเห็นทางแก้ในไฟล์ที่ได้จาก zip ไฟล์ยังสั้น (~12 บรรทัด)
- **Q2** ใส่ `config.full.example.toml` ใน zip ด้วยหรือไม่ **ข้อแนะนำ: ไม่ใส่ในรอบนี้** ผู้ใช้ zip ส่วนใหญ่ไม่ต้องปรับค่าขั้นสูง และไม่ต้องแก้ `build.ps1`; read-me บอกให้ติดต่อผู้ดูแลระบบ ถ้าอยากใส่ บอกได้ (เพิ่ม 1 บรรทัดใน build.ps1 + read-me ชี้ไปไฟล์นั้นแทน)
- **Q3** date window default ตายตัว `2026-08-01..2027-03-31` ในโค้ด จะหมดอายุเมื่อเริ่มโปรเจกต์รอบหลัง **ข้อแนะนำ: คงค่าเดิมในงานนี้** (พฤติกรรมไม่เปลี่ยน และแต่ละโปรเจกต์ตั้ง window เองใน Settings ได้อยู่แล้ว ค่า config เป็นแค่ fallback) ไม่ใส่ไว้ในไฟล์สั้น ถ้าต้องการ default แบบอื่น (เช่น ตามปีปัจจุบัน หรือบังคับตั้งตอนสร้างโปรเจกต์) ให้เปิด change request แยก
- **Q4** `bot_api_key` (คีย์ API วันหยุดของ ธปท.) ต้องอยู่ในไฟล์สั้นไหม **ข้อแนะนำ: ไม่ใส่** เป็นค่าที่ Admin ตั้งครั้งเดียว ตั้งได้ทาง env `UAT_BOT_API_KEY` หรือ copy บรรทัดจากไฟล์อ้างอิง

---

# 2026-12-04 — Change request: dropdown Status ในไฟล์ Excel (3 ชีต)

> ผู้ใช้อนุมัติ requirement แล้ว งานนี้ต้องไม่ทำให้หลักเดิมของ Part 3 (write-back ผ่าน COM, backup ก่อนเขียน, retry) ถดถอย

## เป้าหมาย
คนที่กรอก Excel ตรง ๆ พิมพ์ Status ผิด (เช่น "Done", "Comlete") ทำให้รายการไปค้างใน PMO review (`unknown_status`) ให้คอลัมน์ Status ของ 3 ชีตเป็น dropdown (Data Validation แบบ List, Error style = Stop) ที่แอปใส่ / ซ่อมให้เองทุกโปรเจกต์ ผู้ได้ประโยชน์: ผู้กรอก Excel (เลือกจากลิสต์), PMO (review queue ลดลง)

## สถานะปัจจุบัน (สำรวจแล้ว)
- ค่ามาตรฐานอยู่ที่ `parsing/status.py`: `TASK_STATUSES` (UAT Plan, Test Progress) และ `DEFECT_STATUSES` (Defect List) ค่าว่าง = "No status" (ถูกต้อง ไม่ใช่ error)
- คอลัมน์หาโดยชื่อ header (`excel/sheets.py` `SHEETS` + `with_overrides` + `parsing/headers.map_headers`) ไม่ใช่ตัวอักษรคอลัมน์ตายตัว
- Import (`services/importer.run_import`, เรียกจาก `SyncService.pull`) อ่านจาก snapshot copy ด้วย openpyxl read-only เท่านั้น **ไม่เคยเขียนไฟล์จริง**
- การเขียนไฟล์จริงมีทางเดียว: `SyncService._flush` / `init_ids` -> `self.backup(...)` -> `write_workbook(opener, ...)` -> `ComWorkbook` (เขียนผ่าน Excel เอง เก็บรูป / สูตร / format, เขียนเข้า Excel ที่เปิดอยู่ถ้า Saved หรือ AutoSave on, `com_call` retry เมื่อ Excel busy, `WorkbookLocked` / `WorkbookBusy` -> คิว retry ตาม `retry_minutes`) และมี file lock กันเขียนพร้อมกัน; หยุดเขียนเมื่อ `S_BLOCKED` (conflict copy) หรือ `S_PAUSED`
- Relink (`projects._relink_file`) แค่ตรวจ App ID แล้วเปลี่ยน `excel_path` ไม่เปิดไฟล์เขียน การอ่านครั้งถัดไปคือ pull ปกติ
- Template โปรเจกต์ใหม่ (`project_template._build_workbook`, openpyxl, ไฟล์ใหม่ไม่มีรูป) มี DV เฉพาะ Traffic Light ของ Test Progress (`F2:F1048576` แบบทั้งคอลัมน์) และ test เดิม `test_projects.py:120`, `test_t15_template_docs.py:68` ตรวจว่า Test Progress มี DV แค่ตัวนั้น
- DRY RUN (`alerts.dry_run`) มีผลกับอีเมลเท่านั้น; "demo mode" คือ `config.demo.toml` / `run-demo.cmd` ที่ชี้ไฟล์ demo และ data folder แยก ไม่มีโค้ดพิเศษ

## ขอบเขต (In scope)
- **V-1 กฎ dropdown** ต่อชีต: List validation, รายการ = `",".join(TASK_STATUSES)` (UAT Plan, Test Progress) / `",".join(DEFECT_STATUSES)` (Defect List) **import จาก `parsing/status.py` ห้ามเขียนค่าซ้ำ**; Error style = Stop, แสดง error เมื่อพิมพ์ค่านอกลิสต์ (title + message สั้น ภาษาอังกฤษ ดู Q2), มีลูกศร dropdown, อนุญาตค่าว่าง (ignore blank)
- **V-2 ช่วงแถว** คอลัมน์ Status (หาจาก header ตามกลไกเดิม รวม header override) แถว 2 ถึง 1048576 ("ทั้งคอลัมน์ใต้ header" แบบเดียวกับ Traffic Light ใน template) แถวที่เพิ่มใหม่ ไม่ว่าแอปหรือคนเพิ่ม ได้ dropdown ทันทีโดยไม่ต้องรันซ้ำ (ดู Q1)
- **V-3 จุดตรวจ (อ่านอย่างเดียว)** ทุกครั้งที่ import (pull ทุกแบบ: Import from Excel, auto sync, ครั้งแรกหลัง import โปรเจกต์ / Relink) ตรวจจาก **snapshot** ว่า Status ของแต่ละชีต "ครบ" หรือไม่ (มี DV ตาม V-1 ครอบช่วง V-2 ทั้งหมด) การ import เองยังห้ามเขียนไฟล์จริง
- **V-4 จุดเขียน (ทางเดียวกับ write-back เดิม)** การใส่ / ซ่อม dropdown เขียนผ่าน `SyncService` -> file lock -> backup -> `write_workbook` / `ComWorkbook` เท่านั้น:
  - (a) ถ้า V-3 พบว่าไม่ครบ: สั่งงานซ่อม (validation-only write) หลัง import เสร็จ ไม่ต้องรอให้มีคิว write-back
  - (b) ทุก write-back ปกติ (`_flush`, `init_ids`) ทำ "ensure Status dropdown" ในรอบเปิดไฟล์เดียวกันก่อน save
  - ถ้าครบอยู่แล้ว: ไม่แก้, ไม่ save เพิ่ม, (a) ไม่สร้าง backup และไม่เปิด Excel
  - งานซ่อมแบบ validation-only ไม่ขึ้นกับตำแหน่งแถว (ไม่ fail ด้วย `RowsMoved`)
- **V-5 ไม่ทำลายของเดิม** แก้เฉพาะ validation ของเซลล์ในคอลัมน์ Status ช่วง V-2: validation ของคอลัมน์อื่นอยู่ครบ (รวม DV ที่ครอบหลายคอลัมน์รวม Status: ส่วนที่อยู่นอกคอลัมน์ Status ต้องเหลือเหมือนเดิม), ค่าเซลล์ / สูตร / format / conditional formatting / รูป / ชีตอื่น / คอลัมน์ App ID ไม่เปลี่ยน, header row (แถว 1) ไม่มี DV
- **V-6 ค่าเดิมนอกลิสต์** ค่า Status ที่มีอยู่แล้ว (เช่น "Done", "open ", สูตร) **ไม่ถูกเปลี่ยนหรือลบ** โดยงานนี้ (Excel ไม่ตรวจค่าเดิมจนกว่าจะมีคนแก้เซลล์นั้น) importer ยัง normalize / ส่ง `unknown_status` เข้า review ตามเดิม
- **V-7 ล็อก / ข้อผิดพลาด** ไฟล์ล็อก / read-only / Excel busy / unsaved (AutoSave off) -> ใช้ retry เดิม (`WorkbookLocked` / `WorkbookBusy` -> `retry_minutes`, ครบแล้ว status error + PMO email หนึ่งครั้งตามเดิม); `S_BLOCKED` / `S_PAUSED` -> ไม่เขียน validation ด้วย; ชีตที่ protect -> ดู Q4; บันทึก sync log หนึ่งบรรทัดเมื่อใส่ / ซ่อม เช่น `Status drop-down set on: UAT Plan, Defect List`
- **V-8 ทุกโปรเจกต์** ทำงานต่อโปรเจกต์ตาม `excel_path` ของโปรเจกต์นั้น (หลัง Relink = ไฟล์ใหม่)
- **V-9 Template** ไฟล์โปรเจกต์ใหม่ (`create_workbook`) และ blank form (`export_blank_form`) มี Status dropdown ตาม V-1/V-2 ตั้งแต่สร้าง (ขึ้นกับ Q5)
- **DRY RUN / demo mode: ไม่เกี่ยว** `dry_run` คุมอีเมลเท่านั้น validation ถูกเขียนเหมือนกันทั้ง dry run และ live; demo mode ทำงานเหมือนเดิมกับไฟล์ demo ไม่มีกรณีพิเศษ

## นอกขอบเขต (Out of scope)
- dropdown คอลัมน์อื่น (Severity, Responsible ฯลฯ), เปลี่ยนรายการ status / alias / การ normalize, แก้ค่า Status เดิมในไฟล์ให้เป็นค่ามาตรฐาน
- ปุ่ม / CLI ใหม่สำหรับสั่งใส่ dropdown เอง, UI แจ้งเตือนเรื่อง dropdown, ไฮไลต์เซลล์ที่ค่านอกลิสต์
- เขียนไฟล์จริงด้วย openpyxl (ห้ามตามหลักเดิม; openpyxl ใช้ได้เฉพาะ template ไฟล์ใหม่และใน test)

## User stories
- **US-1** ในฐานะผู้กรอก Excel ฉันต้องการเลือก Status จาก dropdown และถูกห้ามพิมพ์ค่าอื่น เพื่อไม่ต้องจำตัวสะกด
- **US-2** ในฐานะ PMO ฉันต้องการให้แอปใส่ / ซ่อม dropdown ให้ทุกโปรเจกต์เอง รวมแถวที่เพิ่มใหม่ เพื่อไม่ต้องตั้งเองในแต่ละไฟล์
- **US-3** ในฐานะ PMO ฉันต้องการให้รูป สูตร format validation อื่น และค่าที่มีอยู่ไม่ถูกแตะ และมี backup ก่อนแก้ทุกครั้ง เพื่อไว้ใจให้แอปแก้ไฟล์ได้

## Acceptance criteria
Test ใช้ `OpenpyxlWorkbook` (tests only) + ตรวจผลด้วย `openpyxl.load_workbook(...).worksheets[i].data_validations`, และ fake COM ws ตาม pattern `FakeComWs` / `QaComWs` ใน `tests/test_bugfixes.py`, `SyncService(..., opener=fake)` สำหรับ flow; ข้อมูลสมมติเท่านั้น (เช่น Application `App-A`, ผู้รับผิดชอบ `Tester One`, `pmo@example.com`)

### กฎและช่วง (V-1, V-2)
- **AC-V1** Given ค่าคงที่ใน `status.py` Then รายการของ UAT Plan / Test Progress = `"Not Start,In progress,Blocked,Complete"` และ Defect List = `"Open,Assigned,Fixed,Retest,Close,Rejected"`; และเมื่อ `monkeypatch` `TASK_STATUSES` เป็นค่าอื่น รายการที่สร้างได้เปลี่ยนตาม (แหล่งเดียว)
- **AC-V2** Given workbook 3 ชีต (header ครบ, มีแถวข้อมูล, ไม่มี DV) When ensure ผ่าน `OpenpyxlWorkbook` แล้ว save Then แต่ละชีตมี DV ที่ครอบคอลัมน์ Status เป็น `<col>2:<col>1048576` พอดี: `type == "list"`, `formula1` ตาม AC-V1 (มีเครื่องหมายคำพูด), `errorStyle == "stop"`, `showErrorMessage is True`, `allow_blank is True`, `error` และ `errorTitle` ไม่ว่าง; ไม่มี DV ใดครอบแถว 1
- **AC-V3** Given ชีตที่คอลัมน์สลับลำดับ และกรณี Status header เป็นชื่อจาก `[headers]` override When ensure Then DV อยู่ที่คอลัมน์ Status จริงตาม header

### ไม่ทำลายของเดิม (V-5, V-6)
- **AC-V4** Given Test Progress มี Traffic Light DV, ชีตหนึ่งมี DV แบบ whole-number ที่คอลัมน์อื่น, และ DV list เดิมที่ครอบ 2 คอลัมน์ (Status + Remark) When ensure Then DV ของคอลัมน์อื่นเหมือนเดิมทุก attribute, DV เดิมที่ครอบ 2 คอลัมน์ยังครอบ Remark แต่ไม่ครอบ Status แล้ว, และคอลัมน์ Status มี DV ตาม AC-V2 เพียงตัวเดียว
- **AC-V5** Given Status มีค่า `"Done"`, `"open "`, ค่าว่าง, สูตร `=A2`, ค่าถูกต้อง และมีชีตอื่น `Notes` When ensure + save Then ค่าทุกเซลล์ทุกชีต (รวม `Notes`, App ID) เท่าเดิม และ conditional formatting เท่าเดิม
- **AC-V6** (idempotent) Given ไฟล์ที่ Status DV ครบแล้ว When `write_workbook` โดยไม่มี writes Then `book.save()` ไม่ถูกเรียก; When ensure ซ้ำ 2 ครั้ง Then มี DV ของ Status ชีตละ 1 ตัว (ไม่ซ้อน)

### ตรวจตอน import (V-3) และซ่อมอัตโนมัติ (V-4a)
- **AC-V7** Given snapshot แต่ละแบบ: ไม่มี DV / รายการผิด / `errorStyle == "warning"` / ช่วงไม่ครบ (`H2:H100`) / ครบ When ฟังก์ชันตรวจ Then คืนชื่อชีตที่ต้องซ่อม 4 กรณีแรก และว่างเมื่อครบ; การตรวจเปิดเฉพาะ snapshot (ไม่เรียก opener กับไฟล์จริง)
- **AC-V8** Given โปรเจกต์ที่ไฟล์ไม่มี Status DV และไม่มีคิว write-back When `SyncService.pull()` Then มีการเขียน 1 ครั้ง: backup ถูกสร้าง (มีแถวใน backups) **ก่อน** opener ถูกเรียก, ไฟล์หลังเขียนผ่าน AC-V2, sync log มีบรรทัดที่บอกชีตที่ตั้ง; Given ไฟล์ที่ครบแล้ว When pull Then opener ไม่ถูกเรียกและไม่มี backup ใหม่
- **AC-V9** (Relink) Given โปรเจกต์ที่ Relink ไปไฟล์ใหม่ที่ไม่มี DV When pull ครั้งถัดไป Then ไฟล์ใหม่ได้ DV และไฟล์เดิมไม่ถูกแตะ (mtime / hash เท่าเดิม)
- **AC-V10** (หลายโปรเจกต์) Given 2 โปรเจกต์ ไฟล์คนละไฟล์ ทั้งคู่ไม่มี DV When pull แต่ละโปรเจกต์ Then ทั้งสองไฟล์ได้ DV และ backup อยู่ใน backup dir ของโปรเจกต์ตัวเอง

### Write-back (V-4b)
- **AC-V11** Given คิวเปลี่ยน Status ของ item เดิม + สร้าง row ใหม่ (UAT Plan และ Defect List) When `flush(force=True)` Then ค่าเขียนตามเดิม และหลังเขียน DV ของ Status ยังครอบ `2:1048576` รวมแถวใหม่ (ไม่มีการเลื่อน / ตัดช่วงจาก insert row)
- **AC-V12** Given ไฟล์ที่ไม่มี DV When `init_ids()` Then ได้ทั้ง App ID และ Status DV ใน save เดียว และ backup ถูกสร้างก่อน

### COM (V-4, V-7)
- **AC-V13** Given fake COM ws When `ComSheet` ตั้ง Status DV Then เรียกบน range คอลัมน์ Status แถว 2..1048576 เท่านั้น: `Validation.Delete()` แล้ว `Validation.Add(Type=3 xlValidateList, AlertStyle=1 xlValidAlertStop, Operator=1, Formula1=<รายการ AC-V1 ไม่มีเครื่องหมายคำพูด>)`, `IgnoreBlank=True`, `InCellDropdown=True`, `ShowError=True`, `ErrorTitle` / `ErrorMessage` ไม่ว่าง; ไม่มีการเรียก Validation บน range คอลัมน์อื่น
- **AC-V14** Given fake ws ที่ตอบ `RPC_E_CALL_REJECTED` 2 ครั้งแล้วสำเร็จ When ตั้ง DV Then สำเร็จ (ผ่าน `com_call` retry); Given opener raise `WorkbookLocked` / `WorkbookBusy` ระหว่างงานซ่อม V-4a Then ไม่มี exception หลุดจาก `pull()`, ไฟล์ไม่ถูกแก้ และงานซ่อมถูกลองใหม่ตามรอบ retry เดิม (pull / flush ครั้งถัดไปที่ถึงกำหนดเรียก opener อีก)
- **AC-V15** Given `S_BLOCKED` หรือ `S_PAUSED` ถูกตั้ง When pull / flush / init_ids Then opener ไม่ถูกเรียกเพื่อเขียน DV

### Template และไม่ถดถอย (V-9)
- **AC-V16** (ถ้า Q5 = ใส่) Given `create_workbook` และ `export_blank_form` Then 3 ชีตมี Status DV ตาม AC-V2 และ Traffic Light DV ของ Test Progress ยังอยู่เหมือนเดิม; test `test_projects.py:120`, `test_t15_template_docs.py:68` ปรับให้ตรวจ Traffic Light DV ว่ายังอยู่แทนการตรวจว่ามีตัวเดียว (แจ้งหัวหน้าก่อนแก้)
- **AC-V17** DRY RUN: Given `alerts.dry_run = true` และ `false` When pull ไฟล์ที่ไม่มี DV Then ทั้งสองกรณีเขียน DV เหมือนกัน
- **AC-V18** `pytest -q` ผ่านทั้งหมด test เดิมของ writer / sync / importer ไม่ต้องแก้ (ยกเว้นข้อที่ระบุใน AC-V16)

## ข้อจำกัด / สมมติฐาน
- ไฟล์จริงเขียนผ่าน COM เท่านั้น (`OpenpyxlWorkbook` ใช้ใน test) การตรวจ V-3 ใช้ openpyxl อ่าน snapshot ซึ่งอ่าน data validation ได้
- รายการ status ไม่มี comma และยาวรวม < 255 ตัวอักษร (ขีดจำกัด Formula1) ส่ง Formula1 ผ่าน COM แบบคั่นด้วย comma; architect ตรวจกับ Excel จริงบนเครื่องที่ list separator ไม่ใช่ comma
- Excel ไม่ตรวจค่าที่มีอยู่แล้วตอนใส่ validation และการ paste ทับเซลล์อาจลบ validation ของเซลล์นั้นได้ (พฤติกรรมของ Excel) ซึ่งการซ่อม V-3/V-4 จะใส่กลับในรอบ import ถัดไป
- การซ่อมทำให้ไฟล์เปลี่ยน -> pull ถัดไปเห็นไฟล์ใหม่ ต้องไม่วนซ่อมซ้ำ (หลังซ่อมสำเร็จ การตรวจต้องผ่าน)
- ถ้า PMO ลบ dropdown เองใน Excel แอปจะใส่กลับใน import ถัดไป (ตาม requirement "ซ่อมให้อัตโนมัติ")

## คำถามที่ยังไม่มีคำตอบ
- **Q1 ช่วงแถว** ทั้งคอลัมน์ใต้ header (`2:1048576`) หรือ แถวสุดท้ายของข้อมูล + buffer **ข้อแนะนำ: ทั้งคอลัมน์** แถวที่คนเพิ่มเองใน Excel ได้ dropdown ทันทีโดยไม่ต้องรอแอป, ไม่ต้องขยายช่วงทุกครั้งที่เพิ่มแถว, ตรงกับ Traffic Light ใน template เดิม ขนาดไฟล์ไม่เพิ่ม (DV เป็นช่วงเดียว)
- **Q2 ข้อความ error** **ข้อแนะนำ (ภาษาอังกฤษตาม header ไฟล์):** title `Invalid Status`, message `Choose a Status from the list: <รายการของชีตนั้น>` (สร้างจากค่าคงที่เดียวกัน) ถ้าต้องการภาษาไทยหรือข้อความอื่นบอกได้
- **Q3 ตรวจ / ซ่อมทุก auto sync** หรือเฉพาะ Import from Excel / Relink / write-back **ข้อแนะนำ: ทุก import** การตรวจอ่านจาก snapshot อย่างเดียว (ถูก) เขียนจริงเฉพาะเมื่อไม่ครบ และครอบกรณีไฟล์ที่ไม่มีการแก้จากแอปเลย
- **Q4 ชีตที่ถูก protect** (Excel ไม่ยอมให้แก้ validation) **ข้อแนะนำ: ข้ามชีตนั้น + เขียน warning ใน sync log ไม่เข้าคิว retry** (retry ไม่ช่วย จนกว่าจะ unprotect) ชีตอื่นและ write-back ค่าเซลล์ทำต่อตามปกติ
- **Q5 Template / blank form** ใส่ Status dropdown ตั้งแต่สร้างไฟล์ใหม่หรือไม่ **ข้อแนะนำ: ใส่** ไฟล์ใหม่ได้ dropdown ทันทีไม่ต้องรอซ่อมผ่าน COM + backup; ต้องปรับ test เดิม 2 จุดที่ตรวจว่า Test Progress มี DV ตัวเดียว
- **Q6 ค่าว่าง** ยอมให้ Status ว่างได้ (ignore blank) **ข้อแนะนำ: ยอม** ปัจจุบันค่าว่าง = "No status" ถูกต้อง และแถวใหม่ / แถว pre-numbered ของ Defect List ยังไม่มี status

---

# 2026-12-09 — Change request: ช่วงวันที่ของโปรเจกต์ (date window) ไม่ผูกกับค่าตายตัวในโค้ด / config.toml

> ผู้ใช้อนุมัติให้เริ่มงานนี้ (2026-12-09) ต่อยอดจาก Q3 ของ section "config.toml สั้นลง" (ที่แนะนำให้เปิด change request แยก) และ B2 (AC-8..AC-12) ของ section "Sync bug fixes" — ไม่แก้ section เดิม และงานนี้ต้องไม่ทำให้ AC เดิมถดถอย (ยกเว้นที่ระบุไว้ชัดในข้อจำกัด)

## เป้าหมาย
แอปเป็น multi-project (1 โปรเจกต์ = 1 ไฟล์ Excel) และจะมีโปรเจกต์ที่ทำงานในปี 2027 ขึ้นไป แต่ค่าเริ่มต้นของ date window ตายตัว `2026-08-01..2027-03-31` ในโค้ด โปรเจกต์ใหม่ที่ไม่มีใครไปตั้ง window จะเห็นวันที่ส่วนใหญ่ "นอกช่วง" ข้อความ error ยังบอกให้ไปแก้ `config.toml` ซึ่งผู้ใช้ exe ไม่แก้ และไฟล์ config แบบสั้นก็ไม่มีค่านี้แล้ว
งานนี้ทำให้ทุกโปรเจกต์มี window ของตัวเองที่เก็บใน `app.db` ตั้งให้อัตโนมัติตอนสร้าง / นำเข้าโปรเจกต์ และแก้ได้ใน Settings โดยไม่ต้องแตะ `config.toml`
ผู้ได้ประโยชน์: PMO / Admin ที่สร้างโปรเจกต์รอบใหม่, ผู้ใช้ที่แก้วันที่ในแอป (ได้ข้อความที่ทำตามได้), และผู้ใช้ exe ที่ไม่แก้ config

## สถานะปัจจุบัน (สำรวจแล้ว)
**window ใช้ทำอะไร** (ทุกจุดใช้ `cfg.window_start` / `cfg.window_end` ของโปรเจกต์ที่เปิดอยู่)
1. **อ่าน Excel (import / sync)** — `services/importer.py:147` -> `normalize.py` -> `parsing/dates.py:_finish` วันที่ที่ parse ได้แต่อยู่นอก window เป็น token `out_of_window` ถ้าเป็นค่าล่าสุดของเซลล์ field นั้นใน DB เป็น `NULL` (ไม่ใช้ค่านั้น) และเข้าคิว review ของ PMO (Conflict Center, ป้าย "Out of window" / "นอกช่วงโครงการ") ใช้กับทุก date field ทั้ง 3 ชีต รวมวันที่ที่ Excel เก็บเป็น date จริงด้วย (`dates.py:165`) จุดประสงค์เดิม: จับวันที่พิมพ์ผิดปี เช่น `29/09/2027`, `1/4/1900` และวันที่ที่ Excel สลับวัน/เดือนแล้ว
2. **ตัดสิน ambiguous date** — การอ่านแบบ day/month vs month/day ใช้ window ช่วยเลือก (`review_suggest.py` แนะนำเฉพาะค่าที่อยู่ใน window และปีใกล้ window ±1)
3. **ตรวจตอนแก้ในแอป** — `services/edits.py:96-98` (แก้รายการ), `services/items.py:27-29` (+ Add task / item), `services/resolve.py:67-69` (แก้ review ด้วยวันที่ที่พิมพ์) ถ้าวันที่อยู่นอก window -> error ข้อความภาษาอังกฤษจาก service ตรง ๆ (ไม่ผ่าน i18n) และ `edits.py` / `resolve.py` บอกว่า `change the window in config.toml first`
4. **Weekly report / alerts** ไม่ได้ใช้ window โดยตรง แต่ได้รับผลทางอ้อม: วันที่ที่ถูกตัดเป็น `NULL` จะไม่ถูกนับใน alert (เช่น เลยกำหนด) และใน Weekly Report

**window โหลดจากไหน (ลำดับ)**
- `projects.project_config` (`services/projects.py:107-115`): ค่าใน `app.db` ตาราง `project` คอลัมน์ `window_start` / `window_end` ถ้ามี (ตั้งได้ใน Settings > การ์ด Project ผ่าน `projects.set_window`, สิทธิ์ Admin / PMO / User BU/PM ของโปรเจกต์นั้น, บันทึก `project_event` action `"window"`) — ถ้าเป็น `NULL` ใช้ค่าจาก `Config` ฐาน
- `Config` ฐาน (`config.py:64-65, 209-210`): `[rules] date_window_start / date_window_end` ใน `config.toml` ถ้ามี ไม่มีก็ใช้ค่าตายตัว `2026-08-01` / `2027-03-31`
- ตอนสร้าง (`create_project`) / นำเข้า (`import_project`, `import_project_link`) / migrate จาก single-file (`migrate_multi.py:190`) โปรเจกต์ใหม่ **ไม่ได้ตั้ง window** -> เป็น `NULL` -> ได้ค่า config / ค่าตายตัว
- `config.example.toml` (ไฟล์สั้นใน zip) ไม่มี `[rules]` แล้ว; `config.full.example.toml` และ `config.toml` ของเครื่อง dev ยังมี `2026-08-01..2027-03-31`; `config.demo.toml` (DEMO) ตั้ง `2026-08-01..2027-12-31`

**ผลกับโปรเจกต์ที่วันที่อยู่นอก window** (เช่น โปรเจกต์ใหม่ เม.ย. 2027 - มี.ค. 2028 ที่ไม่มีใครตั้ง window)
- import ครั้งแรก: วันที่หลัง 31-Mar-2027 ทุกตัวกลายเป็น `NULL` + review `out_of_window` จำนวนมาก Dashboard / alert / Weekly Report ไม่เห็นวันที่เหล่านั้น
- แก้วันที่ในแอปไม่ได้ ข้อความบอกให้แก้ `config.toml` (ผู้ใช้ exe ทำไม่ได้ และ config สั้นไม่มีค่านี้)
- ถ้า PMO ไปขยาย window ใน Settings: `set_window` บันทึกค่า แต่ sync อ่าน Excel ใหม่เฉพาะเมื่อไฟล์เปลี่ยน (`sync.py:146-155` เทียบ sha256) วันที่ที่ถูกตัดไปจึงยังเป็น `NULL` จนกว่าจะมีคนแก้ไฟล์ Excel หรือกด "Import from Excel"

## แนวทางที่เสนอ (เลือก a) และทางเลือกอื่น
**(a) แนะนำ — window ต่อโปรเจกต์ เก็บใน `app.db` เสมอ ตั้งค่าเริ่มต้นอัตโนมัติ แก้ได้ใน Settings** ต่อยอดของที่มีอยู่แล้ว (คอลัมน์ใน `app.db`, ช่องใน Settings, `set_window`) ไม่ต้องแก้ config ยังจับวันที่พิมพ์ผิดปีได้เหมือนเดิม
- (b) ไม่มี window ตายตัว เหลือแค่ sanity bound (เช่น 2000..2099) — ง่ายที่สุด แต่เสียความสามารถจับ `29/09/2027` (พิมพ์ผิดปี) ซึ่งเป็นเหตุผลเดิมของ window และ ambiguous date จะตัดสินด้วย window ไม่ได้ -> ไม่แนะนำ
- (c) คง config แค่แก้ข้อความ — ไม่แก้ปัญหาโปรเจกต์ 2027+ (ต้องแก้ config ทุกเครื่อง ค่าเดียวใช้กับทุกโปรเจกต์) และผู้ใช้ exe ไม่แก้ config -> ไม่แนะนำ

## ขอบเขต (In scope)
- **W-1 ทุกโปรเจกต์มี window ใน `app.db`** โปรเจกต์ที่สร้าง / นำเข้า / migrate หลังงานนี้ ถูกบันทึก `window_start` / `window_end` ทันทีตอนสร้าง (ใน transaction เดียวกับ `insert_project`) ไม่มีโปรเจกต์ใหม่ที่เป็น `NULL`
- **W-2 ค่าเริ่มต้นของโปรเจกต์ใหม่** (ดู Q1)
  - **สร้างใหม่จาก template (Create)** ไฟล์ยังไม่มีวันที่ -> อิงวันที่สร้าง: `วันที่ 1 ของเดือน (created − 6 เดือน)` .. `วันสุดท้ายของเดือน (created + 18 เดือน)` เช่น สร้าง 09-Dec-2026 -> `2026-06-01..2028-06-30`
  - **นำเข้าไฟล์ที่มีอยู่ (Import จาก path หรือ SharePoint link)** อิงวันที่ในไฟล์: อ่านทุก date field ของ 3 ชีต (ตาม `DATE_FIELDS`) parse ด้วยกติกาเดิมของ `parsing/dates.py` แต่ใช้ sanity range กว้าง `2000-01-01..2099-12-31` แทน window นับเฉพาะ token ที่ได้ค่าวันที่ชัดเจน (ไม่ใช่ bad / ambiguous) ถ้ามีอย่างน้อย 10 ค่า: เรียงแล้วหา P5 และ P95 แบบ nearest-rank (`rank = ceil(p × n)`) -> window = `วันที่ 1 ของเดือน (P5 − 3 เดือน)` .. `วันสุดท้ายของเดือน (P95 + 3 เดือน)`; ถ้าน้อยกว่า 10 ค่า -> ใช้สูตรของ Create
  - เหตุที่ใช้ P5/P95 แทน min/max: ค่าพิมพ์ผิดปีไม่กี่ค่า (เช่น `29/09/2028`) จะไม่ดึง window ให้กว้างจนจับไม่ได้
  - migrate จาก single-file (`migrate_multi`): ใช้ window ที่ข้อมูลเดิมใช้อยู่ (ค่าจาก config / ค่าตายตัว) เพื่อไม่ให้พฤติกรรมเปลี่ยน
- **W-3 Migration โปรเจกต์ที่มีอยู่ (RAMC UAT, DEMO และอื่น ๆ)** ขั้นตอนครั้งเดียวเมื่อแอป / CLI / scheduled job เปิด `app.db`: ทุกโปรเจกต์ (รวม archived) ที่ `window_start` หรือ `window_end` เป็น `NULL` -> บันทึกค่าที่โปรเจกต์ใช้อยู่จริงตอนนี้ (ค่า `[rules]` ใน config.toml ของเครื่องนั้นถ้ามี ไม่มีก็ `2026-08-01..2027-03-31`) ลง `app.db` และเพิ่ม `project_event` action `"window"`, editor `"system"`, detail `"<start> .. <end> (migrated)"` — ไม่คำนวณใหม่จากข้อมูล (พฤติกรรมของโปรเจกต์เดิมไม่เปลี่ยน) ทำซ้ำได้ (idempotent: รอบที่สองไม่มีอะไรเปลี่ยน ไม่มี event ใหม่) โปรเจกต์ที่ตั้งใน Settings แล้วไม่ถูกแตะ
  - คาดผล: RAMC UAT ถ้ายังไม่เคยตั้ง -> `2026-08-01..2027-03-31` (เท่ากับที่ใช้อยู่); DEMO (data dir `PlanningProgress_DEMO` + `config.demo.toml`) -> `2026-08-01..2027-12-31`
- **W-4 ลำดับความสำคัญ (precedence)** ค่าใน `app.db` ของโปรเจกต์ (= ค่าใน Settings) ชนะเสมอ แบบเดียวกับ "Settings wins" ของ `pmo_email` ค่า `[rules] date_window_*` ใน config.toml ยังโหลดได้ไม่ error (ตรวจ start <= end เหมือนเดิม) แต่ใช้แค่ (1) เป็นค่าที่ W-3 / migrate single-file บันทึกให้โปรเจกต์ที่ยังไม่มี window และ (2) โหมด single-file / CLI ที่ไม่มี project **ไม่ใช้เป็นค่าเริ่มต้นของโปรเจกต์ใหม่** (ดู Q2) ค่า default ใน dataclass `Config` (`2026-08-01..2027-03-31`) คงเดิม (AC-K5 ยังผ่าน)
- **W-5 ข้อความ error เมื่อวันที่นอก window ตอนแก้ในแอป** ทั้ง 3 จุด (`edits.py`, `items.py`, `resolve.py`) ใช้ข้อความเดียวกัน แปล EN/TH ตามภาษาที่ผู้ใช้เลือก บอกช่วงปัจจุบันเป็นรูปแบบ DD-Mon-YYYY และบอกให้แก้ที่ Settings > Project (โดย Admin / PMO / User BU/PM) ห้ามมีคำว่า `config.toml` (แนวทางแนะนำ: exception มี code + ค่า แล้ว UI แปลด้วย `t()` แบบเดียวกับ `AttachmentDirError`; `str(exc)` ภาษาอังกฤษสำหรับ CLI / log)
- **W-6 เปลี่ยน window แล้วอ่าน Excel ใหม่ทันที** เมื่อ Settings บันทึก window ที่ต่างจากเดิม แอปอ่าน Excel ของโปรเจกต์นั้นใหม่ (เทียบเท่า `pull(force=True)` แม้ไฟล์ไม่เปลี่ยน ใช้หน้าต่าง "please wait" แบบงาน background เดิม) วันที่ที่ตอนนี้อยู่ใน window ได้ค่ากลับมาและ review `out_of_window` ของเซลล์นั้นไม่ค้างเป็น open; วันที่ที่ตอนนี้อยู่นอก window เข้า review ตามกติกาเดิม ถ้าไม่ได้เปลี่ยน window ไม่มีการอ่านเพิ่ม (คง AC-12 เดิม)
- **W-7 ข้อความใน UI / เอกสาร**
  - Settings: ปรับ `proj.window_note` ให้บอกว่าตั้งให้อัตโนมัติตอนสร้าง / นำเข้าโปรเจกต์ แก้ได้ถ้าโปรเจกต์ยาวกว่านั้น
  - `config.full.example.toml`: คอมเมนต์ของ `[rules]` บอกว่า window ตั้งต่อโปรเจกต์ใน Settings > Project ค่าในไฟล์ใช้แค่กับโปรเจกต์เก่าที่ยังไม่มี window และโหมด single-file (ค่า active คงเดิม เพื่อ AC-K6 / AC-K7)
  - `README.md` แถว "Date window" (บรรทัด ~45): เปลี่ยนจาก `date_window_start..end` เป็น window ต่อโปรเจกต์ใน Settings ตั้งอัตโนมัติตอนสร้าง / นำเข้า
- **W-8 i18n (EN / TH)** ข้อความใหม่ / แก้ (ถ้อยคำปรับได้ แต่ต้องมีครบทั้ง 2 ภาษา)
  | key (เสนอ) | EN | TH |
  |---|---|---|
  | `proj.window_out` (ใหม่) | `{field}: {date} is outside this project's date window ({start} - {end}). An Admin, PMO or User BU/PM can change the window in Settings > Project.` | `{field}: {date} อยู่นอกช่วงวันที่ของโปรเจกต์นี้ ({start} - {end}) ให้ Admin, PMO หรือ User BU/PM แก้ช่วงวันที่ได้ที่ Settings > โปรเจกต์` |
  | `proj.window_note` (แก้) | `Set automatically when the project was created or imported. Dates outside this window go to the PMO review queue; widen it if the project runs longer.` | `ตั้งให้อัตโนมัติตอนสร้างหรือนำเข้าโปรเจกต์ วันที่นอกช่วงนี้จะถูกส่งเข้าคิวตรวจของ PMO ถ้าโปรเจกต์ยาวกว่านี้ให้ขยายช่วง` |
  | `proj.window_rereading` (ใหม่) | `Reading the Excel file again with the new date window…` | `กำลังอ่านไฟล์ Excel ใหม่ด้วยช่วงวันที่ใหม่…` |
- ชื่อ / path / อีเมลใน test และเอกสารเป็นค่าสมมติเท่านั้น (`<Company>`, `Contoso`, `pmo@example.com`)

## นอกขอบเขต (Out of scope)
- เปลี่ยนกติกา parse วันที่ (BE -> CE, ambiguous, หลายค่าในเซลล์) และ `review_suggest` (ใช้ window ของโปรเจกต์ตามเดิม)
- บังคับให้กรอก window ในฟอร์มสร้าง / นำเข้าโปรเจกต์, ปุ่ม "คำนวณใหม่จากข้อมูล" ใน Settings, ขยาย window อัตโนมัติระหว่าง sync, คำเตือนเมื่อมีวันที่นอก window จำนวนมาก
- เปลี่ยนสิทธิ์ของ `set_window` (คง Admin / PMO / User BU/PM ของโปรเจกต์นั้น) และหน้าตาช่อง date picker ใน Settings
- คำสั่ง CLI สำหรับตั้ง window, ลบ key `[rules]` ออกจาก config, แปลข้อความ error อื่นของ `EditError` / `ResolveError`
- งาน multi-PC shared DB (พักไว้)

## User stories
- **US-1** ในฐานะ PMO ที่นำเข้าไฟล์ Excel ของโปรเจกต์ปี 2027-2028 ฉันต้องการให้แอปตั้งช่วงวันที่ให้ตรงกับข้อมูลในไฟล์เอง เพื่อไม่ให้วันที่ส่วนใหญ่ตกไปอยู่ในคิว review
- **US-2** ในฐานะ Admin ที่สร้างโปรเจกต์ใหม่จาก template ฉันต้องการช่วงวันที่เริ่มต้นที่ครอบคลุมช่วงเวลาข้างหน้า เพื่อไม่ต้องไปตั้งก่อนใช้งาน
- **US-3** ในฐานะผู้ใช้ที่แก้วันที่ในแอปแล้วติดช่วงวันที่ ฉันต้องการข้อความภาษาของฉันที่บอกว่าใครแก้ได้และแก้ที่ไหนในแอป เพื่อไม่ต้องไปหา config.toml
- **US-4** ในฐานะ PMO ที่ขยายช่วงวันที่ใน Settings ฉันต้องการให้วันที่ที่เคยถูกตัดกลับมาทันที เพื่อไม่ต้องรอให้มีคนแก้ไฟล์ Excel
- **US-5** ในฐานะผู้ใช้โปรเจกต์เดิม (RAMC UAT, DEMO) ฉันต้องการให้ทุกอย่างทำงานเหมือนเดิมหลังอัปเดต

## Acceptance criteria
ทดสอบด้วย pytest ใช้ `tmp_path` สำหรับ `app.db` / โฟลเดอร์โปรเจกต์ และ monkeypatch "วันนี้" / `now_iso` ให้ได้ค่าคงที่; workbook สร้างใน test (conftest)

### ค่าเริ่มต้นของโปรเจกต์ใหม่ (W-1, W-2)
- **AC-W1** (Create) Given วันที่สร้าง = 2026-12-09 When `create_project` Then `app.db` ของโปรเจกต์ใหม่มี `window_start == "2026-06-01"`, `window_end == "2028-06-30"` และ `project_config` ได้ `window_start == date(2026, 6, 1)`, `window_end == date(2028, 6, 30)`
- **AC-W2** (Create ข้ามปี / สิ้นเดือน) Given วันที่สร้าง = 2027-08-31 When `create_project` Then window = `2027-02-01..2029-02-28`
- **AC-W3** (Import ตามข้อมูล, โปรเจกต์ 2027+) Given workbook ที่มีวันที่ชัดเจน >= 10 ค่า ทุกค่าอยู่ระหว่าง 2027-04-05 ถึง 2028-03-20 (ค่าน้อยสุด / มากสุด = P5 / P95) และ config.toml มี `[rules]` `2026-08-01..2027-03-31` When `import_project` Then window = `2027-01-01..2028-06-30` (config ไม่มีผล) และหลัง import ครั้งแรก ไม่มี review `out_of_window` และ date field ของรายการเหล่านั้นไม่เป็น `NULL`
- **AC-W4** (ค่าพิมพ์ผิดไม่ดึง window) Given workbook ที่มีวันที่ปกติ 20 ค่าระหว่าง 2026-08-03 ถึง 2027-03-15 (อย่างน้อย 2 ค่าอยู่ในเดือน Aug-2026 และค่ามากสุด = 2027-03-15) บวกค่าพิมพ์ผิด `29/09/2028` 1 ค่า และ `1/4/1900` 1 ค่า When `import_project` แล้ว import ครั้งแรก Then window = `2026-05-01..2027-06-30`; `29/09/2028` และ `1/4/1900` เข้า review `out_of_window` (หรือ `bad_date` ตามกติกาเดิม) และค่าปกติทั้ง 20 ค่าไม่เข้า review
- **AC-W5** (Import ไฟล์ที่มีวันที่น้อย) Given workbook ที่มีวันที่ชัดเจน < 10 ค่า (รวม 0 ค่า) และวันที่นำเข้า = 2026-12-09 When `import_project` Then window = `2026-06-01..2028-06-30` (สูตรเดียวกับ Create)
- **AC-W6** (Import จาก SharePoint link) Given workbook เดียวกับ AC-W3 ที่ resolve จาก link (ใช้ fake library แบบ test ของ section SharePoint) When `import_project_link` Then window เท่ากับ AC-W3
- **AC-W7** (ค่าที่นับ) Given workbook ที่มี ambiguous date (เช่น `10/8/2027`) และ bad date (`24/09/206`) ปนอยู่ When คำนวณ window Then ค่าเหล่านั้นไม่ถูกนับ (window เท่ากับกรณีที่ไม่มีค่าเหล่านั้น)
- **AC-W8** (migrate single-file) Given ข้อมูล single-file เดิม และ config.toml `[rules]` = `2026-08-01..2027-12-31` When migrate เป็น multi-project Then โปรเจกต์ที่ได้มี window `2026-08-01..2027-12-31` ใน `app.db`

### Migration และ precedence (W-3, W-4)
- **AC-W9** (เติมค่าโปรเจกต์เดิม) Given `app.db` มีโปรเจกต์ A (window `NULL`), B (archived, `NULL`), C (window `2026-09-01..2027-06-30` ตั้งใน Settings) และ config.toml ไม่มี `[rules]` When เปิด `app.db` ผ่านเส้นทางของแอป / CLI Then A และ B = `2026-08-01..2027-03-31`, C ไม่เปลี่ยน; `project_event` มี action `"window"` editor `"system"` detail ลงท้าย `(migrated)` สำหรับ A และ B เท่านั้น
- **AC-W10** (migration ใช้ค่า config) Given โปรเจกต์ window `NULL` และ config.toml `[rules]` = `2026-08-01..2027-12-31` (แบบ DEMO) When migration Then window = `2026-08-01..2027-12-31`
- **AC-W11** (idempotent) Given AC-W9 เสร็จแล้ว When เปิด `app.db` อีกครั้ง Then ไม่มี `project_event` ใหม่และค่าไม่เปลี่ยน
- **AC-W12** (Settings ชนะ) Given โปรเจกต์ที่ `app.db` window = W1 และ config.toml `[rules]` = W2 ≠ W1 When `project_config` Then ได้ W1
- **AC-W13** (single-file / ไม่ถดถอย) Given config.toml ว่าง When `load_config` Then `window_start == date(2026, 8, 1)`, `window_end == date(2027, 3, 31)` (AC-K5 เดิม) และ config ที่มี `date_window_start > date_window_end` ยัง raise `ValueError` เหมือนเดิม

### ข้อความ error (W-5)
- **AC-W14** (แก้รายการ) Given โปรเจกต์ window `2026-08-01..2027-03-31` When `edit_item` ตั้ง date field เป็น `2027-05-10` Then raise error ที่ `str(exc)` มีคำว่า `Settings` และไม่มี `config.toml`; error มีข้อมูลพอให้ UI แสดงข้อความ `proj.window_out` (field, วันที่, start, end) และค่าใน DB ไม่เปลี่ยน
- **AC-W15** (เพิ่มรายการ / แก้ review) Given window เดียวกับ AC-W14 When เพิ่มรายการผ่าน `services/items.py` และแก้ review ผ่าน `resolve_review` ด้วยวันที่ `2027-05-10` Then error แบบเดียวกับ AC-W14 (มี `Settings`, ไม่มี `config.toml`)
- **AC-W16** (แปลภาษา) Given ภาษา UI = TH และ EN When สร้างข้อความจาก error ของ AC-W14 ด้วย `t("proj.window_out", ...)` Then ภาษา TH มีคำว่า `Settings` และวันที่รูปแบบ `01-Aug-2026` / `31-Mar-2027` ภาษา EN มี `Settings > Project`; ทั้งสองภาษาไม่มี `config.toml`
- **AC-W17** (i18n ครบ) Given `ui/i18n.py` Then key `proj.window_out`, `proj.window_note`, `proj.window_rereading` มีทั้ง EN และ TH ไม่ว่าง และ placeholder ของสองภาษาตรงกัน; test ความครบของ i18n เดิมยังผ่าน

### อ่านใหม่หลังเปลี่ยน window (W-6)
- **AC-W18** (ขยาย window แล้วค่ากลับมา) Given โปรเจกต์ window `2026-08-01..2027-03-31`, รายการที่ Excel มี `10/05/2027` จึงเป็น `NULL` + review `out_of_window` เปิดอยู่ และไฟล์ Excel ไม่เปลี่ยนอีก When บันทึก window ใหม่ `2026-08-01..2027-12-31` ผ่านเส้นทางของ Settings Then หลังบันทึกเสร็จ date field = `2027-05-10` และ review นั้นไม่อยู่ในรายการ open review โดยไม่ต้องแก้ไฟล์ Excel
- **AC-W19** (หด window) Given รายการที่มีวันที่ `2027-03-15` ใน DB When บันทึก window ใหม่ `2026-08-01..2027-02-28` Then field นั้นเป็น `NULL` และมี review `out_of_window` (กติกา import เดิม)
- **AC-W20** (ไม่เปลี่ยน -> ไม่อ่านใหม่) Given บันทึก Settings โดย window เท่าเดิม When `_save` Then ไม่มีการเรียก import / pull เพิ่ม (คง AC-12 เดิม)

### เอกสารและไม่ถดถอย (W-7)
- **AC-W21** Given `config.full.example.toml` Then คอมเมนต์ใน section `[rules]` มีคำว่า `Settings`; AC-K6 และ AC-K7 เดิมยังผ่าน (ค่า active เท่า default ในโค้ด)
- **AC-W22** Given `README.md` Then แถว Date window ไม่บอกให้แก้ `date_window_start` ใน config และมีคำว่า `Settings`
- **AC-W23** Given source ใน `src/uat_tracker/services/` Then ไม่มีข้อความ `change the window in config.toml`
- **AC-W24** `pytest -q` ผ่านทั้งหมด รวม AC-8..AC-12 (B2) และ AC-K1..AC-K13 โดยไม่แก้ test เดิม (ถ้าต้องแก้ให้รายงานหัวหน้าก่อน)

## ข้อจำกัด / สมมติฐาน
- ใช้คอลัมน์ `window_start` / `window_end` เดิมใน `app.db` ไม่ต้องเพิ่ม migration SQL เพื่อเปลี่ยน schema; การเติมค่า W-3 ต้องอ่าน config จึงเป็นขั้นตอน Python ตอนเปิด `app.db` ไม่ใช่ไฟล์ SQL (architect เลือกจุดเรียกที่ครอบทั้ง UI, CLI และ scheduled job)
- การคำนวณ window ตอน Import อ่านไฟล์แบบ read-only บน copy (เหมือน `validate_workbook`) ไม่แตะไฟล์จริง
- W-6: ต้องตรวจว่า re-import ด้วยไฟล์เดิม (sha เดิม) ปิด review `out_of_window` ที่ค่ากลับมาใช้ได้แล้วจริง ถ้า importer ปัจจุบันไม่ทำ ต้องแก้ให้ทำ (architect ยืนยัน)
- เมื่อหลายเครื่องมี `app.db` ของตัวเอง (ปัจจุบัน) migration ทำแยกแต่ละเครื่องด้วย config ของเครื่องนั้น
- default ของ dataclass `Config` ยังเป็น `2026-08-01..2027-03-31` เพื่อไม่ทำให้ AC-K5 และ test ที่สร้าง `Config` โดยไม่ระบุ window ถดถอย ค่านี้มีผลแค่โหมด single-file และเป็นแหล่งค่าของ migration

## คำถามที่ยังไม่มีคำตอบ
- **Q1 สูตรค่าเริ่มต้นของโปรเจกต์ใหม่** **ข้อแนะนำ: ตาม W-2** — Import: P5 − 3 เดือน .. P95 + 3 เดือน (ต้องมี >= 10 วันที่), ไม่พอใช้สูตร Create; Create: เดือนที่สร้าง − 6 .. + 18 เดือน ทางเลือกที่ง่ายกว่า: ใช้สูตร Create กับทุกกรณี (ไม่อ่านวันที่จากไฟล์) แต่ไฟล์ที่นำเข้าซึ่งเริ่มนานกว่า 6 เดือนก่อนวันนำเข้าจะมีวันที่หลุดช่วง ถ้าต้องการ margin อื่น (เช่น +6 เดือนท้ายเผื่อเลื่อน แลกกับจับปีพิมพ์ผิดได้น้อยลง) บอกตัวเลขได้
- **Q2 `[rules] date_window_*` ใน config.toml หลังงานนี้** **ข้อแนะนำ: ใช้แค่เติมค่าให้โปรเจกต์เดิมที่ยังไม่มี window ครั้งเดียว + โหมด single-file ไม่ใช้กับโปรเจกต์ใหม่** (ถ้าใช้เป็นค่าเริ่มต้นของโปรเจกต์ใหม่ เครื่องที่มี config แบบยาวจะได้ช่วง 2026-08..2027-03 กลับมาอีก ซึ่งคือปัญหาเดิม) ทางเลือก: ถ้าใน config มี `[rules]` ให้ใช้กับโปรเจกต์ใหม่ด้วย
- **Q3 โปรเจกต์เดิมตอน migrate** **ข้อแนะนำ: คงค่าที่ใช้อยู่ (W-3)** ไม่คำนวณใหม่จากข้อมูล เพื่อไม่ให้วันที่ / review ของ RAMC UAT เปลี่ยนเองหลังอัปเดต ถ้าต้องการขยายให้ PMO แก้ใน Settings (W-6 จะอ่านไฟล์ใหม่ให้ทันที)

---

# 2026-12-09 — Change request: ใช้งานหลายเครื่อง (4 PCs) บนฐานข้อมูลกลาง PostgreSQL (Multi-PC shared DB)

> **❌ ยกเลิก (2026-12-09):** ผู้ใช้ตัดสินใจไม่ใช้ PostgreSQL — ใช้ไฟล์ Excel (OneDrive/SharePoint) เป็นข้อมูลกลางตามเดิม
> ไม่ต้องออกแบบหรือทำ task ใด ๆ จาก section นี้ เก็บไว้เป็นบันทึกการวิเคราะห์เท่านั้น

> พักไว้ตั้งแต่ 2026-11-26 ผู้ใช้อนุมัติให้เริ่มต่อ (2026-12-09) section นี้เป็นส่วนเพิ่ม ไม่แก้ section เดิม งานนี้ต้องไม่ทำให้ AC เดิมถดถอย (โหมด SQLite เครื่องเดียวยังทำงานเหมือนเดิม) และต้องไม่ขัดกับ section "ช่วงวันที่ของโปรเจกต์ (date window)" ด้านบน
> ในเอกสารนี้ชื่อเครื่อง / IP / อีเมล / บริษัทเป็น placeholder เท่านั้น: `<office-server>`, `<vpn-subnet>`, `<office-subnet>`, `<Company>`, `pmo@example.com`

## เป้าหมาย
ให้ทีม (4 เครื่อง บางเครื่องทำงานนอกออฟฟิศผ่าน VPN) ใช้แอป Planning Progress (.exe จาก PyInstaller) บนข้อมูลชุดเดียวกัน ทุกคนเห็นการแก้ของกันและกัน ไฟล์ Excel ของโปรเจกต์มีผู้อ่าน/เขียนเพียงเครื่องเดียว (office server) อีเมลอัตโนมัติส่งจากที่เดียว ไม่มีข้อมูลหายหรือเขียนครึ่ง ๆ กลาง ๆ เมื่อ VPN หลุด และยังใช้โหมดเครื่องเดียว (SQLite) ได้เหมือนเดิม
ผู้ได้ประโยชน์: PMO (เห็นภาพรวมเดียวกัน ไม่ต้องรวมข้อมูลจากหลายเครื่อง), QA / User BU/PM (แก้จากเครื่องตัวเองได้), Admin / IT (มีจุดเก็บข้อมูลและ backup จุดเดียว)

## การตัดสินใจของผู้ใช้ (แล้ว — 2026-11-26 และ 2026-12-09)
- **ทางเลือก A: PostgreSQL server** (ไม่เอา cloud DB และไม่เอา SQLite บน shared folder)
- PostgreSQL ติดตั้งบน **office server** (IT ติดตั้ง) และ office server เป็น **Excel sync master เพียงเครื่องเดียว**: เครื่องเดียวที่อ่าน/เขียนไฟล์ Excel และรัน scheduled jobs (daily alerts, weekly report)
- บางเครื่องทำงานนอกออฟฟิศผ่าน **VPN** -> ต้องรับมือ VPN หลุด / ช้า อย่างมีระเบียบ (ข้อความ offline ชัด ไม่เสียข้อมูล ไม่มี partial write)
- **ไฟล์ผลทดสอบ (attachments)** ใช้กลไกเดิม: โฟลเดอร์ SharePoint ที่ OneDrive sync ลงทุกเครื่อง (Settings > result files folder)
- แอปแจกเป็น .exe อยู่แล้ว (build.ps1 / packaging/)

## สถานะปัจจุบัน (สำรวจแล้ว)
**ข้อมูล**
- ทุกเครื่องมีข้อมูลของตัวเองใน `%LOCALAPPDATA%\PlanningProgress\`: `app.db` (รายการโปรเจกต์, project_event, holiday, holiday_fetch, settings ที่แชร์: `settings.pmo_email`, `ui.lang`, `settings.ai_model`) และ `projects\<id>\tracker.db` (31 ตารางจาก `storage/migrations/001..007`: items 3 ชีต, date_history, cell_baseline, audit_log (hash chain), review_queue, data_flag, settings, job_run, traffic_light_history, email_log, attachment, pending_writeback, conflict, backup, sync_event, contact, app_user, user_alias, weekly_report ฯลฯ) และโฟลเดอร์ snapshots / backups / previews / attachments
- `storage/__init__.open_repository` เลือก backend จาก `cfg.backend` (มีแค่ `"sqlite"`; `Config.backend` และ `[storage] backend` มีอยู่แล้ว) business logic ใช้ `Repository` protocol (`storage/repository.py`) — มีช่องให้สลับ backend อยู่แล้ว
- SQL เฉพาะ SQLite ที่ต้องแปลง: `PRAGMA user_version` (เวอร์ชัน schema), `PRAGMA journal_mode/busy_timeout/foreign_keys`, `PRAGMA table_info` (หา data columns), `ATTACH DATABASE ... AS shared` (prefix `shared.` สำหรับ holiday + shared settings), `BEGIN IMMEDIATE`, `executescript`, `cur.lastrowid`, `INSERT OR REPLACE` (`migrate_multi.py:193`), `COLLATE NOCASE` (`app_db.projects`), `SUM(active=1)` (`count_items`), `LIKE` ที่ไม่สนตัวพิมพ์ (`search_audit`), trigger `RAISE(ABORT, ...)` (audit_log ห้ามแก้/ลบ, app_user ห้ามลบ, project ลบได้เฉพาะ archived), `sqlite_master` และ SQLite backup API (`migrate_multi`, `delete_project`, `clear_project`) — มีการใช้ `.conn` ตรง ๆ นอก storage ใน `clear_project.py`, `migrate_multi.py`
- เขียน audit แบบ hash chain: `append_audit` อ่าน hash ล่าสุดแล้ว insert (ปลอดภัยเพราะ SQLite มี writer ทีละตัว)
- ID ของรายการใหม่ (`services/items._free_id`) คำนวณจากรายการที่โหลดมา; ID โปรเจกต์ (`next_project_id`) จาก max id

**Excel sync** (`services/sync.py`)
- UI รัน `SyncThread` ของโปรเจกต์ที่เปิดอยู่ (watchdog + poll 60 s): pull เมื่อ sha256 ไฟล์เปลี่ยน, flush คิว `pending_writeback` ผ่าน Excel COM (`ComWorkbook` = Excel desktop ต้องติดตั้งบนเครื่อง), backup ไฟล์ก่อนเขียน, lock ด้วย `sync.lock` ในโฟลเดอร์ข้อมูลของเครื่อง (`msvcrt.locking`) — กันได้แค่ภายในเครื่องเดียว
- ปิดโปรเจกต์ / สลับโปรเจกต์ -> flush ก่อน (`ui/app.py:_close_current`); Conflict Center / UAT Plan / Weekly เรียก `pull()` เอง
- OneDrive conflict copy ตรวจจาก `COMPUTERNAME`

**งานตั้งเวลาและอีเมล**
- `services/scheduler.py` สร้าง Windows Task Scheduler ต่อโปรเจกต์ (`/IT` = ต้องมีผู้ใช้ login อยู่ เพราะ Outlook อยู่ใน session นั้น) ปุ่ม Install schedule ใน Settings สร้าง task บนเครื่องที่กด
- `mail/sender.OutlookSender` ใช้ Outlook ที่เปิดอยู่บนเครื่องนั้น (`GetActiveObject`) — อีเมลออกจากเครื่องที่รัน job / กดส่ง (daily job, PMO alert จาก sync, Weekly "Send", test email ใน dialogs)
- Claude API key อยู่ใน Windows Credential Manager ต่อ Windows user (`weekly_ai.py`, `CRED_PERSIST_LOCAL_MACHINE`)

**ผู้ใช้ / สิทธิ์** — `profile.json` ต่อ Windows user ต่อเครื่อง (`services/profile.py`) เก็บอีเมลที่พิมพ์ (ไม่มี login จริง, known limit ที่ยอมรับใน Phase 1); role อยู่ใน `app_user` ของแต่ละโปรเจกต์

**โปรเจกต์ / attachments** — `project.excel_path` และ `project.attachment_dir` เป็น path เต็มของเครื่องนั้น (เช่น `C:\Users\<user>\OneDrive - <Company>\...`) `attachment_url` เก็บลิงก์ SharePoint ของโฟลเดอร์ผลทดสอบ; `attachment.stored_path` เป็น path เต็มบนเครื่องที่อัปโหลด

**ข้อมูลบนเครื่องนี้ที่ต้องย้าย**: root `%LOCALAPPDATA%\PlanningProgress` (โปรเจกต์ RAMC UAT และอื่น ๆ ถ้ามี) และ DEMO ซึ่งเป็น root แยก (`PlanningProgress_DEMO` + `config.demo.toml`)

### อะไรพังถ้าใช้ 4 เครื่องแบบปัจจุบัน
| เรื่อง | ปัจจุบัน | ปัญหาเมื่อ 4 เครื่อง |
|---|---|---|
| ข้อมูล | SQLite แยกทุกเครื่อง | แต่ละเครื่องเห็นข้อมูลคนละชุด audit / review / conflict / user ไม่ตรงกัน |
| Excel sync | ทุกเครื่องที่เปิดแอปเป็นทั้งผู้อ่านและผู้เขียน | 4 เครื่องเขียนไฟล์เดียวกันผ่าน OneDrive -> OneDrive conflict copy, write-back ทับกัน, `sync.lock` กันข้ามเครื่องไม่ได้ |
| scheduled jobs / อีเมล | task บนเครื่องที่กด Install | อีเมลซ้ำ (หลายเครื่องส่ง daily alert เดียวกัน) หรือไม่ส่งเลยถ้าเครื่องนั้นปิด; dedupe (`email_done`) ใช้ได้แค่ใน DB ของเครื่องตัวเอง |
| path | `excel_path`, `attachment_dir` เป็น path ของเครื่องนั้น | path ใน DB กลางใช้ไม่ได้กับเครื่องอื่น (ชื่อ Windows user ต่างกัน) |
| ภาษา UI | `ui.lang` อยู่ใน settings ที่แชร์ | คนหนึ่งเปลี่ยนภาษา ทุกเครื่องเปลี่ยนตาม |
| concurrency | SQLite writer ทีละตัว, เครื่องเดียว | สองคนแก้รายการเดียวกัน = ทับกันเงียบ ๆ; audit hash chain แตกกิ่งได้; ID รายการใหม่ชนกัน; resolve conflict ซ้ำ |
| เครือข่าย | ไฟล์ local ไม่มี offline | VPN หลุดกลางการบันทึก |

## สถาปัตยกรรมเป้าหมาย

### บทบาทของเครื่อง
| | **Server** (`<office-server>`, 1 เครื่อง) | **Client** (เครื่องผู้ใช้, รวมเครื่องที่ใช้ VPN) |
|---|---|---|
| ข้อมูล | PostgreSQL (database เดียว) | เชื่อมต่อ PostgreSQL ของ server ไม่มี DB local |
| Excel | เครื่องเดียวที่อ่าน/เขียน Excel ของทุกโปรเจกต์ (pull + flush คิว `pending_writeback`), Excel workbook backups / snapshots อยู่บน server | ไม่เปิด / ไม่อ่าน / ไม่เขียนไฟล์ Excel เลย การแก้ในแอปเขียนลง DB (รายการ + audit + `pending_writeback`) แล้ว server เขียนกลับ Excel ให้ |
| process | `serve` (ใหม่, headless): วน sync ทุกโปรเจกต์ที่ไม่ archived, heartbeat, จัดการคำขอจาก client, ตั้ง scheduled task ให้ตรงกับ DB; เริ่มเองตอน logon ของบัญชี service | แอป UI ตามเดิม |
| scheduled jobs / อีเมลอัตโนมัติ | daily alerts, weekly report, PMO alert จาก sync — ส่งจาก Outlook บน server เท่านั้น | ไม่รัน (job ที่สั่งบน client ถูกปฏิเสธ) |
| งานที่ทำได้เฉพาะ server ("server-only") | Create project, Import Excel (path / SharePoint link), Relink, Delete project, Clear project data (feature ชั่วคราว), Restore Excel backup, Install schedule, `db-upgrade`, `db-migrate`, `db-backup` | ปุ่มเหล่านี้ใช้ไม่ได้ พร้อมข้อความ "ทำได้บนเครื่อง server เท่านั้น" |
| ส่งเองด้วยมือ | — | Weekly "Send" และ test email ส่งจาก Outlook ของคนที่กด (เหมือนเดิม, ดู Q8) |

- Server ต้องมี Windows session ที่ login ค้างไว้ (บัญชี service) พร้อม Excel desktop, Outlook และ OneDrive ที่ sync library ของทุกโปรเจกต์ เพราะ writer ใช้ Excel COM และ sender ใช้ Outlook ที่เปิดอยู่ (ดู Q1)
- Admin ใช้แอป UI บน server ได้ (โหมด server = ฟีเจอร์ครบ) แต่ UI บน server ไม่รัน sync ซ้อนกับ `serve` (ใช้ lock ใน DB ดู C-6)

### โครงสร้างใน PostgreSQL
- database เดียว (เช่น `planning_progress`) — schema `shared` แทน `app.db` (ชื่อเดียวกับ prefix `shared.` ที่โค้ดใช้อยู่) และ **1 schema ต่อ 1 โปรเจกต์** ชื่อเท่ากับ project id (`p001`, `p002`, ...) แทน `tracker.db` ชื่อตาราง / คอลัมน์ เหมือน SQLite ทุกตัว
- เวลาเก็บเป็น ISO text แบบเดิม (ไม่เปลี่ยนเป็น `timestamptz`) เพื่อไม่ให้การเปรียบเทียบ / การแสดงผลเปลี่ยน
- เวอร์ชัน schema เก็บในตาราง version ของแต่ละ schema (แทน `PRAGMA user_version`) ไฟล์ migration ของ PostgreSQL แยกจากของ SQLite แต่ลำดับเลขตรงกัน
- กฎ immutability เดิม (audit_log แก้/ลบไม่ได้, app_user ลบไม่ได้, ลบ project ได้เฉพาะ archived) ต้องมีผลใน PostgreSQL ด้วย (trigger + สิทธิ์)

### การตั้งค่าการเชื่อมต่อ (ที่ไหนเก็บอะไร)
- **`config.toml` (ข้าง .exe)** เก็บเฉพาะค่าที่ไม่ลับ — IT / Admin เตรียมไฟล์เดียวแจกทุก client:
  ```toml
  [storage]
  backend = "postgres"      # "sqlite" (ค่าเริ่มต้น เครื่องเดียว) | "postgres"
  role = "client"           # "client" (ค่าเริ่มต้นเมื่อ postgres) | "server"

  [database]
  host = "<office-server>"
  port = 5432
  name = "planning_progress"
  sslmode = "require"       # ดู Q4
  connect_timeout_s = 5
  statement_timeout_s = 30
  ```
  ห้ามมี username / password ใน config.toml: ถ้าพบ key `password` แอปไม่เริ่มและบอกให้ใช้ Credential Manager
- **username + password ของ DB** เก็บใน **Windows Credential Manager** (ต่อ Windows user, แบบเดียวกับ Claude API key) target เช่น `PlanningProgress/db/<host>/<name>` ตั้งได้ 2 ทาง: (1) **first-run dialog** "เชื่อมต่อฐานข้อมูลกลาง" ที่ขึ้นเมื่อ backend = postgres แต่ยังไม่มี credential หรือ login ไม่ผ่าน (2) CLI `db-login` / `db-logout` — ไม่ใส่ใน Settings ของแอป (Settings อยู่ใน DB ซึ่งต้องเชื่อมต่อก่อน)
- password ไม่ปรากฏใน log, ข้อความ error, `config.toml`, DB, git (ไฟล์ตัวอย่างใน git ใช้ placeholder เท่านั้น)
- profile ผู้ใช้ (`profile.json` ต่อ Windows user) และ `ui.lang` (ดู M-1.7) อยู่บนแต่ละเครื่องตามเดิม

### Client แก้ข้อมูลแล้วเกิดอะไรขึ้น
1. client ตรวจสิทธิ์ (role จาก `app_user` ใน DB กลาง) และ optimistic check (C-1) แล้วเขียนในทรานแซกชันเดียว: ค่าใหม่ + audit + `pending_writeback` (เหมือน service ปัจจุบัน แค่ DB เป็น PostgreSQL)
2. `serve` บน server เห็นคิว (poll ทุก ~10 s) -> flush ผ่าน Excel COM ตามกติกาเดิม (batch, backup, retry, conflict copy) -> อ่านกลับ
3. การแก้ใน Excel โดยตรง -> `serve` pull ตามเดิม (สร้าง conflict เมื่อทั้งสองฝั่งแก้ cell เดียวกัน — กติกาเดิมไม่เปลี่ยน)
4. client ที่อยากให้อ่าน Excel ทันที (ปุ่ม Import from Excel, หลัง resolve conflict, หลังเปลี่ยน date window ตาม W-6) -> บันทึก **sync request** ลง DB แล้ว `serve` ทำให้ในรอบถัดไป
5. client เห็นสถานะ sync ของ server จาก **heartbeat** ใน DB (เวลาล่าสุดที่ `serve` ทำงาน, จำนวนคิวค้าง, error ล่าสุด) และ refresh หน้าจอเมื่อข้อมูลเปลี่ยน (poll "data version" ทุก ~30 s)

### Attachments
- `attachment_url` (ลิงก์ SharePoint ของโฟลเดอร์) เป็นค่ากลางของโปรเจกต์ใน DB; แต่ละเครื่อง resolve เป็นโฟลเดอร์ที่ OneDrive sync บนเครื่องตัวเองด้วย `services/sharepoint_link.py` (กลไกเดียวกับที่มีอยู่) ไม่ใช้ `attachment_dir` ของเครื่องอื่น
- ถ้าเครื่องนั้นยังไม่ได้ sync library นั้น -> อัปโหลดไม่ได้ ด้วยข้อความ `AttachmentFolderUnavailable` เดิม (ไม่มี fallback ไปโฟลเดอร์ local)
- `stored_path` ยังเก็บ path ที่เครื่องผู้อัปโหลดเห็น (ใช้เป็นข้อมูลอ้างอิง; ไม่มีฟีเจอร์เปิดไฟล์จาก path นี้ในปัจจุบัน)

## Concurrency (สองคนแก้รายการเดียวกัน)
**ข้อแนะนำ: optimistic check ระดับ field สำหรับการแก้รายการ + last-write-wins พร้อม audit สำหรับ settings**
- **C-1 Optimistic check** ทุก action ที่แก้รายการจาก UI (แก้ field, reschedule, upload ที่ตั้ง TC/Result Complete, resolve review ด้วยค่า) ส่ง "ค่าที่ผู้ใช้เห็นตอนเปิดฟอร์ม" (expected) ของ field ที่แก้ไปด้วย ในทรานแซกชัน lock แถว (`SELECT ... FOR UPDATE`) แล้วเทียบค่าปัจจุบัน ถ้าต่าง -> ปฏิเสธทั้งชุด (ไม่บันทึกอะไร) พร้อมบอก field, ค่าปัจจุบัน, ใครแก้, เมื่อไร (จาก audit ล่าสุดของ field นั้น) แล้ว UI โหลดข้อมูลใหม่ให้ผู้ใช้ตัดสินใจอีกครั้ง ไม่ทับเงียบ ๆ
  - คนละ field ของรายการเดียวกัน -> บันทึกได้ทั้งคู่; ค่าใหม่เท่ากับค่าปัจจุบันอยู่แล้ว -> ถือว่าสำเร็จ ไม่มี audit ซ้ำ
  - ไม่ต้องเพิ่มคอลัมน์ version (เทียบค่าด้วย `canon()` ที่มีอยู่) CLI / service ที่ไม่ส่ง expected -> last-write-wins + audit เหมือนเดิม
- **C-2 Settings, shared settings, date window, attachment folder** -> last-write-wins + audit / project_event ตามเดิม
- **C-3 สถานะที่ "ทำครั้งเดียว"** ใช้ conditional update: resolve conflict / review (`WHERE status='open'`), การส่ง weekly report (จอง status ก่อนส่ง), เปลี่ยน role / deactivate (ต้องเหลือ Admin อย่างน้อย 1 แม้มีสองคนทำพร้อมกัน), first Admin ของ DB — คนที่สองได้ข้อความ "X ทำไปแล้วเมื่อ ..."
- **C-4 Audit hash chain** การ append audit ต่อโปรเจกต์ต้องเรียงทีละรายการ (lock ระดับโปรเจกต์ภายในทรานแซกชัน) chain ต้องไม่แตกกิ่งและ `verify_audit_chain` ยังเป็น True
- **C-5 ID ใหม่** (TP-/DEF-/task, App ID) ชนกันจากสองเครื่อง -> unique violation -> ลอง ID ถัดไปอัตโนมัติ (จำกัดจำนวนครั้ง) ผู้ใช้ไม่เห็น error
- **C-6 Sync master เดียว** การ sync Excel ของแต่ละโปรเจกต์ถือ lock ใน DB (เช่น advisory lock ต่อโปรเจกต์) แทน/เสริม `sync.lock` ของเครื่อง ถ้ามีอีก process (UI บน server, `serve` ตัวที่สอง หรือเครื่องที่ตั้ง role ผิด) -> ไม่ sync และบอกว่า "sync master ทำงานอยู่ที่ <host>"
- ทางเลือกที่ไม่แนะนำ: last-write-wins ล้วน (ทับกันเงียบ ๆ แม้มี audit), pessimistic lock ตอนเปิดฟอร์ม (lock ค้างเมื่อ VPN หลุด)

## Offline / VPN
**ข้อแนะนำ: เมื่อเชื่อมต่อ DB ไม่ได้ ให้เป็น read-only ชั่วคราว ไม่มีคิวแก้แบบ offline** (ดู Q5)
- เหตุผล: คิว offline ต้องมี DB local + merge conflict ภายหลัง (ซับซ้อนและเสี่ยงข้อมูลทับกันมากกว่า) ขณะที่การใช้งานจริงคือการอัปเดตสถานะสั้น ๆ
- **O-1 เริ่มแอปแล้วต่อไม่ได้** -> dialog "เชื่อมต่อฐานข้อมูลกลางที่ `<host>` ไม่ได้ (ตรวจ VPN / เครือข่าย)" ปุ่ม ลองใหม่ / ปิด; **ไม่ fallback ไปใช้ SQLite local** (กัน split-brain) ไม่แสดง password
- **O-2 หลุดระหว่างใช้งาน** -> แถบสถานะสีแดง "ออฟไลน์ — บันทึกไม่ได้ กำลังเชื่อมต่อใหม่… (ข้อมูล ณ HH:MM)" หน้าจอยังแสดงข้อมูลที่โหลดไว้ (read-only), ปุ่มแก้ / เพิ่ม / อัปโหลด / resolve ใช้ไม่ได้, dialog ที่เปิดค้างเก็บค่าที่พิมพ์ไว้ กด Save อีกครั้งได้เมื่อกลับมาออนไลน์; เชื่อมต่อใหม่อัตโนมัติ (backoff เช่น 5, 10, 30, 60 s) ต่อได้แล้วโหลดข้อมูลใหม่
- **O-3 ไม่มี partial write** ทุก action ที่เขียน = 1 ทรานแซกชัน (ค่า + audit + pending) ถ้าหลุดก่อน COMMIT PostgreSQL rollback ทั้งหมด
- **O-4 COMMIT กำกวม** (หลุดตอน COMMIT ไม่รู้ว่าสำเร็จไหม) -> ทุก action ที่เขียนมี operation id ที่ client สร้าง บันทึกพร้อมข้อมูล เมื่อ retry ด้วย id เดิมและพบว่าบันทึกแล้ว -> แจ้ง "บันทึกแล้ว" ไม่สร้าง audit / attachment / รายการซ้ำ
- **O-5 ลิงก์ช้า** `connect_timeout_s` (5) และ `statement_timeout_s` (30) งาน DB ใน UI ทำใน background worker แบบหน้าต่าง "please wait" ที่มีอยู่ timeout = ล้มทั้งทรานแซกชัน + ข้อความเดียวกับ offline
- **O-6 Upload** ตรวจว่าต่อ DB ได้ก่อน copy ไฟล์; ถ้า copy แล้วแต่เขียน DB ไม่สำเร็จ -> ลบไฟล์ที่ copy ไป (best effort, log ถ้าลบไม่ได้) ข้อความ "ไม่ได้บันทึก"
- **O-7 DB ปกติ แต่ `serve` ไม่ทำงาน** (server ปิด / Excel ค้าง) -> client ยังแก้ได้ แถบสถานะสีเหลือง "Excel sync server ไม่ตอบสนองตั้งแต่ HH:MM — การแก้ของคุณบันทึกแล้ว จะเขียนลง Excel เมื่อ server กลับมา" (heartbeat เก่ากว่า 3 นาที)

## Security
- **TLS**: `sslmode=require` เป็นค่าเริ่มต้น (เข้ารหัสแม้ใน LAN; ผ่าน VPN ก็ยังเข้ารหัสซ้ำได้) `verify-full` เมื่อ IT มี internal CA (Q4)
- **Network**: `pg_hba.conf` / firewall เปิดพอร์ต PostgreSQL เฉพาะ `<office-subnet>` และ `<vpn-subnet>` ไม่เปิดสู่ internet
- **Least privilege (DB roles)**:
  - `pp_app` — client และ `serve` ใช้: SELECT / INSERT / UPDATE / DELETE บนตารางที่จำเป็น, ใช้ sequence ได้, ไม่มีสิทธิ์ DDL, ไม่มี UPDATE / DELETE บน `audit_log`, ไม่ใช่ superuser
  - `pp_owner` — เป็นเจ้าของ schema ใช้เฉพาะงาน server-only ที่ต้อง DDL (`db-upgrade`, `db-migrate`, Create / Import project = สร้าง schema, Delete project = ลบ schema) credential เก็บใน Credential Manager **ของ server เท่านั้น**
  - `pp_backup` — อ่านอย่างเดียวสำหรับ `pg_dump`
  - superuser `postgres` เป็นของ IT ไม่ใช้ในแอป
- password ทุกตัวอยู่ใน Windows Credential Manager (ไม่อยู่ใน config / git / log / command line ของ `pg_dump`)
- ข้อจำกัดที่ยังมี (เดิม): ตัวตนในแอปมาจาก `profile.json` ที่พิมพ์อีเมลเอง และใครมี password ของ `pp_app` ก็เข้าถึงข้อมูลได้โดยไม่ผ่านกติกา role ของแอป — ยอมรับสำหรับทีม 4 คนในรอบนี้ (ถ้าต้องการผูกกับ Windows login ให้เปิด change request แยก)

## Backups ของ PostgreSQL
- `db-backup` (ใหม่) รันบน server ผ่าน Task Scheduler ทุกคืน: `pg_dump` แบบ custom format ทั้ง database ไปที่โฟลเดอร์ backup ของ server ตรวจว่าไฟล์ไม่ว่างและ `pg_restore --list` อ่านได้ บันทึกผลเป็น job_run ล้มเหลว -> อีเมลแจ้ง PMO (จาก server)
- เก็บ 30 ชุดรายวัน + 12 ชุดรายเดือน (ข้อแนะนำ, Q7) IT copy โฟลเดอร์ backup ไปเก็บนอกเครื่อง server
- dump อัตโนมัติก่อน `db-upgrade` และก่อน `db-migrate` เสมอ
- backup ระดับแอปเดิมยังอยู่บน server: Excel workbook backup ก่อนเขียน, `delete-backups` (ในโหมด postgres เก็บข้อมูลโปรเจกต์ใน zip เป็นไฟล์ `tracker.db` แบบ SQLite ที่ export จาก schema — รูปแบบเดียวกับปัจจุบัน)
- มีขั้นตอน restore เป็นเอกสาร (README) และ `db-export` (PostgreSQL -> SQLite root: `app.db` + `projects\<id>\tracker.db`) ใช้เป็นทางถอยกลับโหมดเครื่องเดียวได้

## Migration ข้อมูล SQLite เดิม -> PostgreSQL
คำสั่ง `db-migrate` (server-only, ใช้ `pp_owner`) ย้ายทั้ง root (app.db + ทุก tracker.db รวมโปรเจกต์ archived) แบบเดียวกับแนวทาง `migrate_multi`:
1. **dry run เป็นค่าเริ่มต้น** — แสดงรายการโปรเจกต์ จำนวนแถวต่อตาราง และปัญหาที่พบ ต้องใส่ `--confirm` จึงเขียนจริง
2. **ตรวจก่อน**: ต่อ PostgreSQL ได้และ schema `shared` อยู่ในเวอร์ชันล่าสุด; database ปลายทาง **ยังไม่มีโปรเจกต์** (ข้อแนะนำ: ย้ายเข้า database ว่างเท่านั้น ไม่ merge); ไม่มี sync / แอปของ root ต้นทางทำงานอยู่ (lock ของทุกโปรเจกต์ว่าง); audit chain ของต้นทางถูกต้อง
3. **Backup**: zip ทั้ง root ต้นทาง (DB copy ด้วย SQLite backup API) ไว้ที่ `<root>\pg-migration-backup\` + dump ของ database ปลายทางก่อนเริ่ม
4. **นับก่อน**: จำนวนแถวทุกตาราง, checksum ต่อตาราง (แถวเรียงตาม primary key แปลงเป็นข้อความแบบเดียวกัน), Traffic Light ทุก application (วันที่คงที่), audit chain valid
5. **คัดลอก**: app.db -> `shared`, tracker.db แต่ละไฟล์ -> schema `<id>` คง id เดิมทุกแถว แล้วตั้ง sequence ให้ต่อจาก max id
6. **ตรวจหลัง ผ่าน code path ใหม่** (PostgreSQL repository): จำนวน, checksum, Traffic Light ต้องเท่าเดิม และ audit chain valid
7. **ล้มเหลว** -> ลบ schema ที่รอบนี้สร้าง (ปลายทางกลับเป็นว่าง) ไฟล์ต้นทางไม่ถูกแตะ รายงาน FAILED
8. **สำเร็จ** -> `app.db` ต้นทางได้ setting `storage.moved_to` = `<host>/<db> @ <เวลา>` + project_event `"moved_to_postgres"`; ไฟล์ tracker.db ไม่ถูกแก้ ไม่มีอะไรถูกลบ เปิด root นี้ในโหมด SQLite ภายหลัง -> read-only + แถบเตือน "ข้อมูลนี้ย้ายไปฐานข้อมูลกลางแล้ว" (กัน split-brain, Q6)
9. **หลังย้าย** แต่ละโปรเจกต์อยู่ในสถานะ "รอ server ยืนยันไฟล์ Excel" (path เดิมเป็นของเครื่องนี้) `serve` ยังไม่ sync โปรเจกต์นั้นจนกว่า Admin จะ Relink บน server (ด้วย path หรือ SharePoint link, ผ่านเช็ค App ID >= 80% เดิม) คิว `pending_writeback` ที่ค้างอยู่ถูกย้ายมาด้วยและเขียนหลัง relink; `attachment_url` ย้ายมาตามเดิม (แต่ละเครื่อง resolve เอง)
- RAMC UAT (และโปรเจกต์อื่นใน root หลัก) -> database หลัก; DEMO (root แยก) -> ดู Q6
- การเติม date window ของโปรเจกต์เดิม (W-3) ต้องทำเสร็จก่อนย้าย (ทำอัตโนมัติตอนเปิด app.db อยู่แล้ว) — `db-migrate` ตรวจว่าไม่มีโปรเจกต์ที่ window เป็น `NULL`

## Backward compatibility — โหมดเครื่องเดียว (ข้อแนะนำ: คงไว้)
- `[storage] backend` ค่าเริ่มต้น `"sqlite"`: ไม่มี section `[database]` = ทำงานเหมือนวันนี้ทุกอย่าง (Excel sync ใน UI, schedule บนเครื่อง, ไฟล์ใน `%LOCALAPPDATA%`)
- โหมด SQLite ไม่ import driver PostgreSQL (เริ่มแอปเร็วเท่าเดิม ไม่ต้องมี DLL เพิ่มถ้าไม่ใช้)
- test เดิมทั้งหมดผ่านโดยไม่แก้; test ใหม่ของ PostgreSQL ข้ามอัตโนมัติเมื่อไม่มี test database (`PP_TEST_PG_DSN`)
- ประโยชน์: ทดลอง / DEMO / ทำงานคนเดียวได้ต่อ และเป็นทางถอยกลับถ้า server มีปัญหา (`db-export`)

## ขอบเขต (In scope) — แบ่งเป็นเฟส (ส่งมอบทีละเฟสได้)
**Phase 0 — เตรียมโดย IT (ไม่ใช่งานโค้ด, checklist)**: ติดตั้ง PostgreSQL บน `<office-server>`, สร้าง database + roles ตามสคริปต์ที่ทีมเตรียมให้, เปิดพอร์ตเฉพาะ LAN/VPN, ใบรับรอง TLS, บัญชี service ที่ login ค้างไว้พร้อม Excel / Outlook / OneDrive (Q1), โฟลเดอร์ backup

**Phase 1 — Data layer PostgreSQL** (แอปเครื่องเดียวรันบน PostgreSQL ได้)
- M-1.1 `PostgresRepository` + `AppDb` แบบ PostgreSQL ทำงานตาม `Repository` protocol และ method ของ `AppDb` ทุกตัว ผลเหมือน SQLite (contract test ชุดเดียวรันทั้งสอง backend)
- M-1.2 schema migration ของ PostgreSQL (`shared` + schema ต่อโปรเจกต์), ตาราง version, คำสั่ง `db-upgrade` (owner) และการตรวจเวอร์ชันตอนเชื่อมต่อ
- M-1.3 แปลง SQL เฉพาะ SQLite (ตามรายการในสถานะปัจจุบัน) ให้ผลเท่ากัน รวมการค้นหาแบบไม่สนตัวพิมพ์และการเรียงชื่อโปรเจกต์; โค้ดนอก storage ที่ใช้ `.conn` ตรง ๆ ต้องผ่าน repository หรือแยกตาม backend
- M-1.4 config `[storage] role` + `[database]`, credential ใน Credential Manager, first-run dialog, `db-login` / `db-logout`, ตรวจไม่มี `password` ใน config
- M-1.5 immutability + สิทธิ์ `pp_app` / `pp_owner` / `pp_backup` (สคริปต์สร้าง roles สำหรับ IT)
- M-1.6 driver PostgreSQL (เสนอ psycopg 3) เพิ่มใน dependencies และ bundle ใน .exe (build.ps1)
- M-1.7 `ui.lang` เป็นค่าต่อเครื่อง (ต่อ Windows user) ในโหมด postgres; โหมด SQLite เหมือนเดิม

**Phase 2 — Migration + export**
- M-2.1 `db-migrate` ตามขั้นตอนข้างบน (dry run, checks, backup, counts + checksum + Traffic Light + audit chain, rollback, marker `storage.moved_to`, สถานะรอ relink)
- M-2.2 `db-export` PostgreSQL -> SQLite root (ทั้ง database หรือโปรเจกต์เดียว) ใช้กับ delete-backups และทางถอยกลับ
- M-2.3 root ที่ถูกย้ายแล้วเปิดในโหมด SQLite = read-only + แถบเตือน

**Phase 3 — Server / Client**
- M-3.1 role `client`: ไม่เริ่ม SyncThread, ไม่แตะไฟล์ Excel (รวม flush ตอนปิด / สลับโปรเจกต์ และเช็คไฟล์หาย), ไม่รัน daily / weekly job แบบ scheduled, ไม่สร้าง scheduled task
- M-3.2 คำสั่ง `serve` (role server): วน sync ทุกโปรเจกต์ที่ไม่ archived และไม่อยู่ในสถานะรอ relink, lock sync master ใน DB (C-6), heartbeat ต่อโปรเจกต์, ทำ sync request, ตั้ง/อัปเดต scheduled task ของแต่ละโปรเจกต์ให้ตรงกับ `settings.email_time` และรายการโปรเจกต์ใน DB, คำสั่งติดตั้งให้ `serve` เริ่มตอน logon ของบัญชี service
- M-3.3 sync request (Import from Excel, หลัง resolve conflict, หลังเปลี่ยน date window) จาก client
- M-3.4 สถานะ sync บน client จาก heartbeat (synced / pending N / error / server offline) แทนการอ่านไฟล์เอง
- M-3.5 server-only actions บน client ถูกปฏิเสธพร้อมข้อความ EN/TH
- M-3.6 attachment folder resolve ต่อเครื่องจาก `attachment_url`
- M-3.7 refresh หน้าจอเมื่อ data version เปลี่ยน (poll)

**Phase 4 — ความปลอดภัยเมื่อหลายคนใช้พร้อมกัน + offline/VPN** (ต้องเสร็จก่อนเปิดใช้ 4 เครื่องจริง)
- M-4.1 C-1..C-5
- M-4.2 O-1..O-7 (สถานะการเชื่อมต่อ, read-only, reconnect, operation id, timeout, upload)

**Phase 5 — Operations**
- M-5.1 `db-backup` + retention + แจ้งเตือนเมื่อล้มเหลว, dump ก่อน `db-upgrade` / `db-migrate`
- M-5.2 เอกสาร: README section "หลายเครื่อง (PostgreSQL)", `config.full.example.toml` มี `[storage] role` + `[database]` (placeholder), checklist ของ IT, ขั้นตอน restore, ขั้นตอน rollout (pilot บนเครื่องนี้ -> server -> client ทีละเครื่อง)
- M-5.3 i18n EN/TH ของข้อความใหม่ทั้งหมด (offline, server offline, server-only, stale edit, already resolved, moved_to, first-run dialog)

## นอกขอบเขต (Out of scope)
- Cloud DB, SQLite บน shared folder (ผู้ใช้ปฏิเสธแล้ว)
- คิวแก้ไขแบบ offline / DB local บน client / sync สองทางระหว่าง DB
- login จริง / ผูกตัวตนกับ Windows account / DB login ต่อผู้ใช้
- push แบบ real-time (LISTEN/NOTIFY), web หรือ mobile client
- high availability / replication / server สำรอง, การอัปเดต .exe อัตโนมัติบน client
- ย้ายไฟล์ผลทดสอบเข้า DB หรือเปลี่ยนกลไก attachments; ฟีเจอร์เปิดไฟล์แนบจาก path
- เปลี่ยนกติกา Excel sync (conflict, retry, backup), กติกาอีเมล, กติกา Traffic Light
- merge root หลาย root เข้า database ที่มีโปรเจกต์อยู่แล้ว
- ทำให้ "Clear project data" (feature ชั่วคราว) ใช้ได้ในโหมด postgres

## User stories
- **US-M1** ในฐานะ QA ที่ทำงานที่บ้านผ่าน VPN ฉันต้องการอัปเดตสถานะการทดสอบจากเครื่องตัวเองและให้ PMO เห็นทันที เพื่อไม่ต้องส่งไฟล์หรือข้อความแยก
- **US-M2** ในฐานะ PMO ฉันต้องการเห็นข้อมูลชุดเดียวกับทุกคนและได้อีเมลแจ้งเตือนชุดเดียว (ไม่ซ้ำ) เพื่อเชื่อถือ Dashboard และ Weekly Report ได้
- **US-M3** ในฐานะผู้ใช้ที่ VPN หลุดระหว่างบันทึก ฉันต้องการรู้ชัดว่าบันทึกหรือยัง และไม่เสียสิ่งที่พิมพ์ไว้ เพื่อกดบันทึกใหม่เมื่อต่อได้
- **US-M4** ในฐานะผู้ใช้ที่แก้รายการเดียวกับเพื่อนพร้อมกัน ฉันต้องการถูกเตือนแทนที่จะทับงานของเขาเงียบ ๆ
- **US-M5** ในฐานะ Admin ฉันต้องการย้ายข้อมูล RAMC UAT ที่มีอยู่เข้า server โดยมี backup และตัวเลขยืนยันว่าครบ เพื่อเริ่มใช้หลายเครื่องโดยไม่เสียประวัติ
- **US-M6** ในฐานะ IT ฉันต้องการให้แอปใช้ DB user สิทธิ์ต่ำ, password ไม่อยู่ในไฟล์ และมี backup ทุกคืน
- **US-M7** ในฐานะผู้ใช้ที่ทำงานคนเดียว / DEMO ฉันต้องการใช้โหมดเครื่องเดียวต่อได้โดยไม่ต้องมี server

## Acceptance criteria
ทดสอบด้วย pytest; test ที่ต้องใช้ PostgreSQL ใช้ database ทดสอบจาก env `PP_TEST_PG_DSN` (สร้าง schema ชั่วคราวต่อ test แล้วลบทิ้ง) และ **skip** เมื่อไม่มี env นี้; Excel / Outlook / Credential Manager / scheduler / pg_dump ใช้ fake ตามแบบ test เดิม; เวลา "วันนี้" ถูก monkeypatch; ชื่อ / อีเมล / host เป็นค่าสมมติ

### Phase 1 — Data layer
- **AC-M1** (ค่าเริ่มต้น = SQLite) Given config.toml ที่ไม่มี `[storage]` / `[database]` When `load_config` + `open_repository` Then `cfg.backend == "sqlite"` ได้ `SqliteRepository` และ module ของ driver PostgreSQL ไม่อยู่ใน `sys.modules`
- **AC-M2** (config postgres) Given `[storage] backend="postgres"` + `[database] host="<office-server>" name="planning_progress"` When `load_config` Then ได้ค่า host / port (ค่าเริ่มต้น 5432) / name / sslmode (ค่าเริ่มต้น `require`) / `connect_timeout_s` (5) / `statement_timeout_s` (30) / role (ค่าเริ่มต้น `client`); ไม่มี `host` -> `ValueError` ที่บอกชื่อ key; role อื่นที่ไม่ใช่ `client` / `server` -> `ValueError`
- **AC-M3** (ห้าม password ใน config) Given `[database]` มี key `password` When `load_config` Then `ValueError` ที่มีคำว่า `Credential Manager` และข้อความไม่มีค่า password นั้น
- **AC-M4** (credential) Given credential store แบบ fake When `db-login` บันทึก user/password แล้วเปิด connection Then ค่าที่ใช้เชื่อมต่อมาจาก store (target มี host และ name); `db-logout` ลบแล้ว การเปิดครั้งถัดไป raise error ประเภท "ต้อง login"; ข้อความ error การเชื่อมต่อทุกแบบและ log (caplog) ไม่มี password
- **AC-M5** (contract test) Given ชุด test พฤติกรรมของ `Repository` และ `AppDb` ครอบทุก method (items + history, baseline, audit, review, flags, settings + shared settings, holidays, job_run, lights, email_log + dedupe, attachment, pending_writeback, conflict, backup, sync_event, contact, users + aliases, weekly_report, projects + events) When รันกับ SQLite และ PostgreSQL Then ผลลัพธ์เท่ากันทุก test (ฝั่ง SQLite รันเสมอ)
- **AC-M6** (schema) Given database ว่าง When `db-upgrade` แล้วสร้างโปรเจกต์ `p001` Then มี schema `shared` และ `p001`, ตาราง/คอลัมน์ตรงกับ SQLite หลัง migration ล่าสุด (`data_columns(sheet)` เท่ากันทั้ง 3 ชีต) และเวอร์ชัน schema เท่ากับเลขไฟล์ migration ล่าสุด; เรียก `db-upgrade` ซ้ำไม่มีอะไรเปลี่ยน
- **AC-M7** (immutability) Given PostgreSQL When UPDATE หรือ DELETE `audit_log`, DELETE `app_user`, DELETE project ที่ไม่ archived Then raise error และข้อมูลไม่เปลี่ยน (เหมือน SQLite)
- **AC-M8** (สิทธิ์ `pp_app`) Given เชื่อมต่อด้วย role แบบ `pp_app` When `CREATE TABLE`, `DROP SCHEMA`, `UPDATE audit_log` Then ถูกปฏิเสธ; SELECT / INSERT / UPDATE บนตารางรายการทำได้ (skip ถ้า test database ไม่มี role นี้)
- **AC-M9** (เวอร์ชันไม่ตรง) Given schema ใน DB ใหม่กว่าแอป When client เชื่อมต่อ Then raise error ที่บอกให้อัปเดตแอป และไม่เขียนอะไร; Given schema เก่ากว่าแอป และ role `client` Then error บอกให้ Admin รัน `db-upgrade` บน server (client ไม่รัน DDL เอง)
- **AC-M10** (SQL ที่ต่างกัน) Given audit ที่มี `ABC` และโปรเจกต์ชื่อ `beta`, `Alpha` When `search_audit(text="abc")` และ `projects()` บนทั้งสอง backend Then พบรายการเดียวกัน และลำดับ `Alpha`, `beta` เหมือนกัน; `count_items` ได้ค่าเท่ากัน
- **AC-M11** (id ใหม่) Given PostgreSQL When `append_audit`, `insert_review`, `insert_weekly` Then คืน id ที่เพิ่มขึ้นและอ่านกลับได้ด้วย id นั้น
- **AC-M12** (`ui.lang` ต่อเครื่อง) Given โหมด postgres และสอง client (local settings คนละ path) When client A ตั้งภาษา TH Then client B ยังเป็นค่าเดิม และค่า `ui.lang` ใน schema `shared` ไม่ถูกเขียน; โหมด SQLite ยังเก็บใน `app.db` ตามเดิม
- **AC-M13** `pytest -q` ผ่านทั้งหมดโดยไม่แก้ test เดิม (ถ้าต้องแก้ให้รายงานหัวหน้าก่อน)

### Phase 2 — Migration + export
- **AC-M14** (dry run) Given root SQLite ที่มี 2 โปรเจกต์ (1 archived) When `db-migrate` ไม่มี `--confirm` Then database ปลายทางไม่มี schema โปรเจกต์ใหม่ ไฟล์ต้นทาง sha256 ไม่เปลี่ยน และรายงานมีจำนวนแถวต่อตารางของทุกโปรเจกต์
- **AC-M15** (checks) Given (a) ปลายทางมีโปรเจกต์อยู่แล้ว (b) lock sync ของโปรเจกต์ต้นทางถูกถืออยู่ (c) ต่อปลายทางไม่ได้ (d) มีโปรเจกต์ที่ window เป็น `NULL` (e) audit chain ต้นทางเสีย When `db-migrate --confirm` Then หยุดก่อนเขียน แจ้งปัญหาทุกข้อ ปลายทางไม่เปลี่ยน
- **AC-M16** (สำเร็จ) Given root ที่มีรายการ 3 ชีต, date_history, audit, review, conflict, attachment, pending_writeback, email_log, users, weekly_report, holidays และ shared settings When `db-migrate --confirm` Then จำนวนแถวและ checksum ต่อตารางเท่ากันทุกตาราง, Traffic Light (วันที่คงที่) เท่ากัน, `verify_audit_chain` เป็น True บน PostgreSQL, มี zip backup ใน `pg-migration-backup` ที่มี `app.db` และ tracker.db ทุกโปรเจกต์, และแต่ละโปรเจกต์อยู่ในสถานะรอ relink
- **AC-M17** (sequence ต่อเนื่อง) Given migration ใน AC-M16 When `append_audit` ใหม่ Then id = max id เดิม + 1 และ chain ยัง valid
- **AC-M18** (ล้มกลางทาง) Given fault ที่ inject ระหว่างคัดลอกโปรเจกต์ที่ 2 When `db-migrate --confirm` Then schema ที่รอบนี้สร้างถูกลบ (ปลายทางเหมือนก่อนเริ่ม), ไฟล์ต้นทาง sha256 ไม่เปลี่ยน, ไม่มี marker `storage.moved_to`, รายงานขึ้นต้น `FAILED`
- **AC-M19** (marker + read-only) Given migration สำเร็จ When เปิด root ต้นทางในโหมด SQLite แล้วเรียก `edit_item` Then raise error แบบ read-only ที่บอกปลายทาง (`<host>/<db>`) และ tracker.db ไม่เปลี่ยน; การอ่าน / Dashboard ยังทำได้
- **AC-M20** (รอ relink) Given โปรเจกต์ที่ migrate มาพร้อม `pending_writeback` 2 แถว When `serve` หนึ่งรอบ (fake opener) Then ไม่เปิดไฟล์ของโปรเจกต์นั้นและคิวยังอยู่; When Relink บน server ผ่านเช็ค App ID แล้ว `serve` อีกรอบ Then คิวถูกเขียนและเคลียร์
- **AC-M21** (export round trip) Given root ต้นทาง -> `db-migrate` -> `db-export` ไปโฟลเดอร์ใหม่ When เทียบ Then จำนวนแถวและ checksum ต่อตารางของ `app.db` และทุก tracker.db เท่ากับต้นทาง และเปิดด้วยแอปโหมด SQLite ได้

### Phase 3 — Server / Client
- **AC-M22** (client ไม่แตะ Excel) Given role `client` และโปรเจกต์ที่มี `excel_path` + คิว pending When เปิดโปรเจกต์, สลับโปรเจกต์, ปิดแอป (ผ่าน controller ของ UI ด้วย fake) Then ไม่สร้าง `SyncService` / ไม่เรียก opener / ไม่สร้าง `sync.lock` / ไม่ตรวจว่าไฟล์ Excel มีอยู่
- **AC-M23** (client แก้ -> server เขียน) Given client แก้ field ของ Test Progress When `serve` หนึ่งรอบ (fake writer) Then เซลล์ที่ถูกเขียนมีค่าใหม่, คิวว่าง, audit ของการแก้มี editor เป็นผู้ใช้ของ client
- **AC-M24** (serve ทุกโปรเจกต์) Given 3 โปรเจกต์ (1 archived, 1 รอ relink) When `serve` หนึ่งรอบ Then pull / flush เฉพาะโปรเจกต์ที่เหลือ 1 ตัว
- **AC-M25** (sync master เดียว) Given `serve` A ถือ lock ของ `p001` When `serve` B (หรือ UI บน server) พยายาม sync `p001` Then B ไม่เรียก opener และได้สถานะ busy ที่มีชื่อ host ของ A; เมื่อ A หยุด B sync ได้
- **AC-M26** (heartbeat) Given `serve` บันทึก heartbeat เวลา T When client อ่านสถานะที่เวลา T+2 นาที และ T+4 นาที Then ครั้งแรกได้สถานะ sync ตามปกติ (synced / pending N / error) ครั้งที่สองได้ `server_offline` พร้อมเวลา T และจำนวนคิวค้าง
- **AC-M27** (sync request) Given client กด Import from Excel / resolve conflict / บันทึก date window ใหม่ (W-6) When ทำ Then มี sync request แบบ force read ใน DB (ไม่มีการอ่านไฟล์บน client) และ `serve` รอบถัดไปทำ pull(force) แล้ว request เป็น done
- **AC-M28** (server-only) Given role `client` When Create project, Import (path / link), Relink, Delete project, Clear project data, Restore Excel backup, Install schedule Then raise error ประเภท server-only (มี code ให้ UI แปล EN/TH) และไม่มีอะไรเปลี่ยนใน DB หรือไฟล์; บน role `server` ทำงานตามเดิม
- **AC-M29** (job อัตโนมัติเฉพาะ server) Given role `client` When `run-daily --scheduled` / `run-weekly --scheduled` Then ไม่ส่งอีเมล ไม่บันทึก job_run แบบ ok และจบด้วยข้อความ "runs on the server"; บน role `server` ทำงานตามเดิม (fake sender)
- **AC-M30** (schedule ตาม DB) Given `settings.email_time` ของ `p001` ถูกเปลี่ยนเป็น `07:45` จาก client When `serve` รอบถัดไป (fake scheduler) Then เรียกติดตั้ง daily task ของ `p001` ด้วยเวลา `07:45` หนึ่งครั้ง รอบถัดไปไม่เรียกซ้ำ; โปรเจกต์ที่ถูก archive -> task ของมันถูกลบ
- **AC-M31** (attachments ต่อเครื่อง) Given โปรเจกต์มี `attachment_url` และ fake synced library ที่ map ลิงก์นั้นไปยังโฟลเดอร์ใน `tmp_path` ของ "เครื่อง B" When อัปโหลดบนเครื่อง B Then ไฟล์ไปอยู่ในโฟลเดอร์ของเครื่อง B; Given เครื่องที่ไม่ได้ sync library นั้น Then `AttachmentFolderUnavailable` และไม่มีไฟล์ / แถวใหม่
- **AC-M32** (data version) Given connection A และ B When B แก้รายการ Then `data_version` ที่ A อ่านเปลี่ยน; ไม่มีการแก้ -> ค่าเท่าเดิม

### Phase 4 — Concurrency + offline/VPN
- **AC-M33** (stale edit) Given A และ B เห็น `planned_finish = 2027-01-10` When A บันทึก `2027-01-15` แล้ว B บันทึก `2027-01-20` โดย expected `2027-01-10` Then B ได้ error ประเภท stale ที่มี field, ค่าปัจจุบัน `2027-01-15`, editor ของ A และเวลา; DB = `2027-01-15`, audit ของ field นั้นมี 1 รายการ, `pending_writeback` = `2027-01-15`
- **AC-M34** (คนละ field) Given A แก้ `status` และ B แก้ `planned_finish` ของรายการเดียวกันด้วย expected ที่ถูกต้อง When บันทึกทั้งคู่ Then ทั้งสองค่าถูกบันทึก
- **AC-M35** (ค่าเดียวกัน) Given A บันทึก `2027-01-15` แล้ว When B บันทึก `2027-01-15` ด้วย expected `2027-01-10` Then ไม่มี error และไม่มี audit เพิ่ม
- **AC-M36** (resolve ซ้ำ) Given conflict / review ที่ open When สอง connection resolve พร้อมกัน (thread) Then สำเร็จหนึ่งราย อีกรายได้ error "already resolved" ที่มีชื่อผู้ resolve และมี audit การ resolve เพียงรายการเดียว
- **AC-M37** (audit chain พร้อมกัน) Given 2 thread แต่ละตัวมี connection ของตัวเอง When append audit คนละ 50 รายการพร้อมกัน Then มี 100 แถวและ `verify_audit_chain` เป็น True
- **AC-M38** (ID ชน) Given สอง connection เพิ่ม Test Progress ใหม่พร้อมกันด้วยเลขเดียวกัน When บันทึก Then ได้ 2 รายการ ID ไม่ซ้ำ ไม่มี error ถึงผู้ใช้
- **AC-M39** (Admin คนสุดท้าย) Given โปรเจกต์มี Admin 2 คน When สอง connection เปลี่ยน role ของ Admin คนละคนเป็น QA พร้อมกัน Then เหลือ Admin อย่างน้อย 1 คน และอีกรายได้ error เดิมเรื่อง Admin คนสุดท้าย
- **AC-M40** (weekly ส่งซ้ำ) Given weekly report draft When สอง connection กด Send พร้อมกัน (fake sender) Then ส่งออก 1 ครั้ง อีกรายได้ข้อความว่ากำลังส่ง / ส่งแล้วโดยใคร
- **AC-M41** (หลุดก่อน COMMIT) Given fault ที่ทำให้ connection หลุดหลังเขียน field แต่ก่อน COMMIT When `edit_item` Then raise error ประเภท offline (มี code), ค่า field / audit / pending ใน DB ไม่เปลี่ยน
- **AC-M42** (COMMIT กำกวม) Given operation ที่ COMMIT สำเร็จแต่ client ได้ error การเชื่อมต่อ (inject) When retry ด้วย operation id เดิม Then ได้ผล "บันทึกแล้ว" และไม่มี audit / attachment / รายการซ้ำ
- **AC-M43** (เริ่มแอปต่อไม่ได้) Given host ที่ต่อไม่ได้ When เปิด repository ในโหมด postgres Then raise error ประเภท offline ภายใน `connect_timeout_s` + 2 วินาที ข้อความมี host และคำแนะนำเรื่อง VPN ไม่มี password และไม่มีไฟล์ SQLite ถูกสร้างใน data folder
- **AC-M44** (timeout) Given config `statement_timeout_s = 30` When เปิด connection Then ค่า statement timeout ของ session = 30 s; query ที่เกิน -> error ประเภท offline และทรานแซกชันถูก rollback
- **AC-M45** (reconnect + สถานะ) Given ตัวติดตามสถานะการเชื่อมต่อ When เกิด error offline Then สถานะ `offline` และ `can_write()` เป็น False; When การเชื่อมต่อครั้งถัดไปสำเร็จ Then สถานะ `online`, `can_write()` เป็น True และมีสัญญาณให้โหลดข้อมูลใหม่
- **AC-M46** (upload ขณะออฟไลน์) Given DB ต่อไม่ได้ When upload Then ไม่มีไฟล์ถูก copy; Given DB หลุดหลัง copy ไฟล์ When upload Then ไฟล์ที่ copy ถูกลบ, ไม่มีแถว attachment, error ประเภท offline

### Phase 5 — Operations
- **AC-M47** (`db-backup`) Given fake runner ของ `pg_dump` When `db-backup` Then เรียกด้วย custom format ไปยังไฟล์ชื่อมี timestamp ในโฟลเดอร์ backup, password ไม่อยู่ใน argument; ไฟล์ว่างหรือ `pg_restore --list` ล้มเหลว -> job_run `failed` + PMO alert (fake sender)
- **AC-M48** (retention) Given ไฟล์ backup ย้อนหลัง 60 วัน + 15 เดือนใน `tmp_path` When prune Then เหลือ 30 ล่าสุดรายวัน + 12 รายเดือน (ไฟล์แรกของแต่ละเดือน) ไม่ลบไฟล์อื่นที่ไม่ใช่ backup
- **AC-M49** (dump ก่อน upgrade) Given fake runner ที่ทำให้ dump ล้มเหลว When `db-upgrade` / `db-migrate --confirm` Then ไม่ทำต่อและ schema ไม่เปลี่ยน
- **AC-M50** (เอกสาร) Given `config.full.example.toml` และ `README.md` Then มี `[storage] role` และ `[database]` ที่ใช้ `<office-server>` เป็นค่าตัวอย่าง ไม่มี key `password`; README มี section หลายเครื่องที่อ้างถึง `db-login`, `db-migrate`, `db-backup`
- **AC-M51** (i18n) Given `ui/i18n.py` Then ข้อความใหม่ของ offline, server offline, server-only, stale edit, already resolved, moved_to, first-run dialog มีครบ EN/TH และ placeholder ตรงกัน; test ความครบของ i18n เดิมยังผ่าน
- **AC-M52** `pytest -q` ผ่านทั้งหมดทุกเฟส (test PostgreSQL skip ได้เมื่อไม่มี `PP_TEST_PG_DSN` แต่ต้องรันผ่านอย่างน้อยหนึ่งครั้งบนเครื่อง dev ก่อนส่งมอบแต่ละเฟส)

## ข้อจำกัด / สมมติฐาน
- Server เป็นเครื่อง Windows ที่บัญชี service login ค้างไว้ได้ และมี Excel desktop + Outlook + OneDrive (writer ใช้ Excel COM, sender ใช้ Outlook ที่เปิดอยู่, scheduled task ใช้ `/IT`) ถ้า server ของ IT ทำไม่ได้ ต้องแยก sync master ไปอยู่เครื่องอื่นที่เปิดตลอด (Q1) — ออกแบบให้ "เครื่อง DB" กับ "เครื่อง sync master" เป็นคนละเครื่องได้โดยแค่ตั้ง `host` ชี้ไป
- ทุกเครื่องใช้ time zone เดียวกันและนาฬิกา sync กับ domain (เวลาใน DB สร้างจากนาฬิกาของเครื่องที่เขียน); ลำดับ audit อ้างอิง id ไม่ใช่เวลา
- driver ที่เสนอคือ psycopg 3 (มี wheel สำหรับ Windows) ขนาด .exe จะใหญ่ขึ้น architect ยืนยันการ bundle กับ PyInstaller
- เครื่อง dev ต้องมี PostgreSQL เวอร์ชันเดียวกับ server สำหรับรัน test (ติดตั้ง local) — ถ้าไม่มี test PostgreSQL จะ skip ทำให้ CI ไม่ครอบคลุม
- client ใช้ข้อมูลผ่าน VPN: หน้าจอที่โหลดข้อมูลทั้งชีต (เช่น `load_items`) อาจช้าบนลิงก์ช้า architect ควรวัดเวลาจริงกับข้อมูล RAMC UAT ผ่าน VPN ในช่วง pilot
- Claude API key: weekly report แบบ scheduled ใช้ key บน server; การกด Generate บน client ใช้ key ของเครื่องนั้น (เหมือนเดิม)
- DEMO ไม่ปนกับข้อมูลจริงใน database เดียวกัน
- งานนี้พึ่ง section "date window": window ต้องอยู่ใน DB ก่อน migrate (W-3) และ W-6 ในโหมด client กลายเป็น sync request (AC-M27)
- ตัวตนผู้ใช้ยังเป็น `profile.json` (known limit เดิม) ความเสี่ยงสูงขึ้นเมื่อมีหลายเครื่อง แต่ไม่อยู่ใน scope

## คำถามที่ยังไม่มีคำตอบ (พร้อมข้อแนะนำ)
- **Q1 เครื่อง server ทำอะไรได้บ้าง** — server ของ IT เป็น Windows ที่ให้บัญชี service login ค้าง และติดตั้ง Excel + Outlook + OneDrive (license Microsoft 365 ที่ใช้บน server ได้) ได้ไหม? **ข้อแนะนำ:** ใช้ Windows VM / PC ที่เปิดตลอด บัญชี service เฉพาะ (มี mailbox และสิทธิ์ใน SharePoint library ของทุกโปรเจกต์) auto-logon + lock หน้าจอ ถ้า server หลักทำไม่ได้ ให้ PostgreSQL อยู่บน server และใช้ PC ในออฟฟิศที่เปิดตลอดเป็น sync master
- **Q2 อีเมลอัตโนมัติส่งจาก mailbox ไหน** — **ข้อแนะนำ:** mailbox กลางของ PMO (`pmo@example.com`) ผ่านบัญชี service (`send_account`) ไม่ขึ้นกับเครื่องหรือคนใดคนหนึ่ง
- **Q3 PostgreSQL เวอร์ชัน และใครเป็น admin** — **ข้อแนะนำ:** PostgreSQL 17 (64-bit Windows) IT ดูแลเครื่อง / patch / superuser / ที่เก็บ backup นอกเครื่อง; Admin ของแอปถือ `pp_owner` สำหรับ `db-upgrade` / `db-migrate`; เครื่อง dev ติดตั้ง PostgreSQL 17 สำหรับ test
- **Q4 TLS** — **ข้อแนะนำ:** `sslmode=require` ด้วย certificate ที่ IT ออกให้ server ตั้งแต่แรก เปลี่ยนเป็น `verify-full` ถ้า IT มี internal CA ที่ทุกเครื่องเชื่อถือ
- **Q5 พฤติกรรมเมื่อ offline** — **ข้อแนะนำ:** read-only + reconnect อัตโนมัติ ไม่มีคิวแก้ offline (O-1..O-7) ยืนยันว่ารับได้ที่ผู้ใช้ VPN แก้อะไรไม่ได้ระหว่างหลุด
- **Q6 DEMO และข้อมูลเดิมบนเครื่องนี้หลังย้าย** — **ข้อแนะนำ:** DEMO ย้ายเข้า database แยก (`planning_progress_demo`) บน server เดียวกัน หรือคงเป็น SQLite บนเครื่องนี้ถ้าใช้คนเดียว; root เดิมของ RAMC UAT เก็บไว้เป็น backup แบบ read-only (ไม่ลบ)
- **Q7 เก็บ backup นานแค่ไหน** — **ข้อแนะนำ:** 30 ชุดรายวัน + 12 ชุดรายเดือน และ IT copy ไปเก็บนอกเครื่อง
- **Q8 การส่งเมลด้วยมือจาก client** (Weekly "Send", test email) — **ข้อแนะนำ:** คงส่งจาก Outlook ของคนที่กด (เหมือนเดิม, มี C-3 กันส่งซ้ำ) ทางเลือก: ให้ client สร้างคำขอแล้ว server ส่งแทน (ต้องรอ server, งานเพิ่ม)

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

### Clarification 2026-12-09 — เรียก Database Connector จากฟังก์ชันใน Planning Progress

> **สถานะ: Discovery ต่อเนื่อง — ยืนยัน preference B เฉพาะ UX launch mode เพื่อใช้เป็นแนวทาง discovery; capability, รายละเอียด workflow และวิธีเชื่อมต่อยังเป็นคำถาม/blocker ไม่มี architecture หรือ implementation ที่อนุมัติ**

#### ความต้องการที่ได้รับการยืนยัน
ผู้ใช้ต้องการให้บางฟังก์ชันใน Planning Progress มีปุ่มอยู่หลังหรือภายในฟังก์ชันนั้น เมื่อกดให้ไปยังโปรแกรม Database Connector เพื่อทำงานกับฐานข้อมูลผ่านเมนู `SQL Script Group` ซึ่งมี SQL Script ที่เชื่อม/ผูกไว้แล้ว เป้าหมายของ workflow คือผลจากการทำงานใน Connector กลับมาใช้กับ workflow ใน Planning Progress แต่รูปแบบผลลัพธ์และวิธีกลับเข้าระบบยังไม่ชัดเจน

ยังไม่มีการระบุชื่อฟังก์ชัน จึงไม่กำหนดชื่อหรือจำนวนฟังก์ชันแทนผู้ใช้ และข้อความนี้ไม่ได้หมายความว่า Planning Progress จะรัน SQL เอง: การใช้ SQL Script และการรัน DB เป็นหน้าที่ของ Database Connector ตามความสามารถที่ตรวจสอบและยืนยันได้

#### User story
- **US-I4** ในฐานะผู้ใช้ Planning Progress ฉันต้องการเริ่ม workflow ของ Database Connector จากปุ่มในฟังก์ชันที่เกี่ยวข้อง โดยใช้ SQL Script ที่ผูกอยู่ใน SQL Script Group และนำผลที่ได้กลับมาใช้ใน Planning Progress เพื่อทำงานต่อได้โดยไม่ส่งต่องานด้วยวิธีที่ยังไม่ได้ตกลง

#### Flow ที่คาดหวัง
1. ผู้ใช้เปิดฟังก์ชันเฉพาะใน Planning Progress ที่จะระบุและยืนยันภายหลัง
2. ผู้ใช้กดปุ่มที่วางในหรือต่อจากฟังก์ชันนั้น
3. Planning Progress เปิดหรือเรียก Database Connector ด้วยวิธีที่ Connector รองรับจริง และขอให้เปิดพร้อม `SQL Script Group` / SQL Script ที่ผูกกับฟังก์ชันนั้น หากมีหลักฐานยืนยันว่ารองรับการ preselect
4. ผู้ใช้ตรวจสอบ Group/Script และรายละเอียดใน Database Connector แล้วกด Run เองก่อนรัน; การกดปุ่มใน Planning Progress ต้องไม่สั่งรัน SQL หรือเริ่ม automation
5. ผลจาก Connector กลับมาใช้ใน workflow ของ Planning Progress; รูปแบบผล วิธีส่งกลับ การยืนยันผล และการแสดงสถานะยังต้องตกลง

ข้อ 3-5 เป็นลำดับเป้าหมาย ไม่ใช่ข้อยืนยันว่า Connector เปิดจากภายนอกหรือ preselect Group/Script ได้ หรือมี API, CLI, deep link, UI automation หรือช่องทางรับผลใดอยู่แล้ว หากพิสูจน์ว่า preselect ไม่รองรับ วิธี fallback ยังต้องตกลง

#### การตัดสินใจของผู้ใช้ — UX launch mode (2026-12-09)
- หลังได้รับคำแนะนำข้อเสนอ B ผู้ใช้ตอบว่า “โอเค”: ยืนยัน preference ให้การกดปุ่มใน Planning Progress เปิด Database Connector พร้อมเลือก `SQL Script Group` / Script ที่ผูกไว้ให้ และให้ผู้ใช้ตรวจสอบก่อนกด Run เอง
- ขอบเขตการยืนยันนี้จำกัดเฉพาะ UX launch mode เพื่อใช้เป็นแนวทาง discovery: **ไม่ใช่**หลักฐานว่า Connector รองรับการเปิดแบบ preselected, **ไม่ใช่**การอนุมัติ architecture/implementation และ **ไม่ใช่**การอนุมัติ scope ทั้งหมดหรือการระบุฟังก์ชันและ mapping
- **B เป็น preference ที่เลือกสำหรับการตรวจสอบใน discovery เท่านั้น**; A และ C ยังคงเป็นทางเลือกที่ไม่ได้เลือกและต้องนำมาเปรียบเทียบตามหลักฐาน ก่อนมีข้อเสนอ architecture แยกต่างหาก

#### ขอบเขตและข้อจำกัดของ discovery นี้
- ระบุรายชื่อฟังก์ชันและตำแหน่งปุ่ม รวมถึง mapping ระหว่างฟังก์ชัน, `SQL Script Group` และ SQL Script ที่ผูกไว้ โดยใช้ข้อมูลที่ผู้ใช้/เจ้าของระบบยืนยันเท่านั้น
- ตรวจสอบวิธีเปิด Connector, วิธีเลือกหรือส่งต่อ Group/Script และวิธีสั่งรันที่รองรับจริงจากเจ้าของระบบหรือเอกสารของ Connector ก่อนเสนอรูปแบบเชื่อมต่อ
- เปรียบเทียบวิธีเริ่มงาน 3 ทาง โดยแยก preference ของผู้ใช้ออกจากสถานะ capability:
  - **A — เปิด Connector โดยไม่ preselect:** ผู้ใช้เลือก `SQL Script Group` / SQL Script เอง แล้วตรวจสอบและกด Run; ยังไม่ได้เลือก
  - **B — เปิด Connector พร้อมขอให้เลือก Group/Script ที่ผูกกับฟังก์ชันไว้:** ผู้ใช้ตรวจสอบใน Connector และกด Run เองก่อนรัน; เป็น preference ที่ยืนยันสำหรับ discovery เท่านั้น ความสามารถในการเปิดแบบ preselected ยังไม่ทราบ
  - **C — supported automation:** ให้ระบบสั่งรันโดยอัตโนมัติเมื่อ Connector รองรับและเจ้าของระบบอนุมัติ; ยังไม่ได้เลือก และยังไม่มีหลักฐานยืนยัน capability
- บันทึกวิธีรับหรือยืนยันผล, success, cancel และ error; สถานะที่ผู้ใช้ต้องเห็นใน Planning Progress; สิทธิ์, identity/credential และ audit ก่อนเลือกแนวทาง
- ห้ามให้ Planning Progress รัน SQL เอง หรือสมมติรูปแบบผลลัพธ์/การกลับเข้าระบบ
- คงหลักไม่ direct-write `tracker.db` จาก Database Connector หรือ integration นี้ การเปลี่ยนข้อมูลใน Planning Progress ต้องผ่านแนวทางที่เจ้าของระบบและผู้ใช้ตรวจสอบและอนุมัติภายหลัง; discovery นี้ยังไม่กำหนดวิธีเขียนกลับ
- ไม่มีการแก้ source code, schema, config หรือเอกสารอื่น และการบันทึก clarification นี้ไม่ใช่การอนุมัติ architecture หรือ implementation

#### Acceptance criteria — Discovery clarification
เกณฑ์ต่อไปนี้ตรวจได้จากบันทึก discovery และหลักฐาน/คำยืนยันจากผู้เกี่ยวข้อง ไม่ใช่ test การทำงานของ integration และการผ่านเกณฑ์ไม่อนุมัติให้เริ่มพัฒนา

- **AC-I13 (ขอบเขตฟังก์ชันและปุ่ม)** Given มีการทบทวน workflow กับผู้ใช้ When บันทึกฟังก์ชันที่ต้องการ Then ระบุแต่ละฟังก์ชันและตำแหน่งปุ่มที่ยืนยันแล้ว หรือทำเครื่องหมายเป็น blocker พร้อมผู้ที่ต้องตอบ; ห้ามตั้งชื่อฟังก์ชันเอง
- **AC-I14 (mapping Group และ Script)** Given มีฟังก์ชันที่ยืนยันแล้ว When ทำ mapping Then ระบุความสัมพันธ์ของแต่ละฟังก์ชันกับ `SQL Script Group` และ SQL Script ที่ผูกไว้ตามข้อมูลจากผู้ใช้/เจ้าของ Connector หรือทำเครื่องหมายว่ายังไม่ทราบ; ไม่แต่งชื่อหรือ mapping ขึ้นเอง
- **AC-I15 (วิธีเปิด, preselect และสั่งรัน)** Given preference B ที่ยืนยันสำหรับ discovery When ตรวจ capability ของ Connector Then ระบุจากหลักฐาน/เจ้าของระบบว่าเปิดจากภายนอกพร้อม preselect Group/Script ได้หรือไม่ และยืนยันว่า flow ที่ให้ผู้ใช้ตรวจสอบแล้วกด Run เองรองรับจริง; หากไม่มีหลักฐานให้บันทึกเป็น blocker โดยไม่กล่าวว่ามี capability และห้ามปุ่มใน Planning Progress สั่งรันเอง
- **AC-I16 (ผลลัพธ์และสถานะ)** Given Connector เริ่มหรือจบการทำงาน When ระบุการทำงานต่อใน Planning Progress Then บันทึกรูปแบบ/ช่องทางรับผลและหลักฐานยืนยันสำเร็จ รวมถึงการจัดการยกเลิกและผิดพลาด, สถานะที่แสดงใน Planning Progress และผู้รับผิดชอบเมื่อยังไม่ทราบ; ห้ามกำหนดชนิดผลลัพธ์หรือถือว่าสำเร็จโดยไม่มีหลักฐาน
- **AC-I17 (สิทธิ์, credential และ audit)** Given มีผู้ใช้หรือ automation เริ่มงาน When ทำ security discovery Then บันทึก identity, สิทธิ์ที่ต้องใช้, วิธีจัดการ credential ที่เจ้าของระบบ/IT อนุมัติ และ audit trail ที่ต้องมี หรือระบุคำถามและผู้ตอบ; ห้ามเลือกวิธีเก็บ credential แทนเจ้าของระบบ
- **AC-I18 (เปรียบเทียบ A/B/C)** Given ได้ข้อมูล capability ของ Connector When เปรียบเทียบทางเลือก Then เปรียบเทียบ A (เปิดโดยไม่ preselect), B (preselect และผู้ใช้กด Run เอง) และ C (supported automation) โดยระบุหลักฐาน, dependency, ความเสี่ยงและสิ่งที่ยังไม่ทราบ; บันทึก B เป็น preference UX สำหรับ discovery เท่านั้น, A/C เป็นทางเลือกที่ยังไม่ได้เลือก และห้ามอนุมัติ architecture หรือกล่าวว่ามี capability โดยไม่มีคำยืนยัน
- **AC-I19 (สถานะและขอบเขตการเปลี่ยนแปลง)** Given บันทึก clarification นี้ When ตรวจเอกสารและสถานะ Then ระบุคำตอบ “โอเค” ว่าเป็น preference เฉพาะ UX launch mode ไม่ใช่ capability confirmation, architecture/implementation approval หรือ scope approval, คงหลักไม่ direct-write `tracker.db` และเพิ่ม/ปรับเฉพาะบันทึกใน `docs/spec.md` โดยไม่เขียนทับประวัติ discovery หรือแก้ไฟล์อื่น

#### คำถาม / blockers ที่ยังต้องตอบ
- ฟังก์ชันใดบ้างต้องมีปุ่ม และปุ่มควรอยู่ในหรือต่อจากแต่ละฟังก์ชันอย่างไร?
- แต่ละฟังก์ชันใช้ `SQL Script Group` และ SQL Script ใด; ใครเป็นเจ้าของและผู้ยืนยัน mapping นี้?
- Database Connector รุ่นที่ใช้งานรองรับการเปิดจากโปรแกรมภายนอกพร้อม preselect Group/Script หรือไม่ และมีเอกสาร/เจ้าของระบบยืนยัน capability นี้หรือไม่?
- หากเปิดแบบ preselected ไม่รองรับ ควรใช้ fallback แบบใด โดยยังคงให้ผู้ใช้ตรวจสอบและกด Run เอง?
- ผลจาก Connector คืออะไร ส่งกลับหรือให้ Planning Progress รับรู้ได้อย่างไร และหลักฐานใดใช้ยืนยันว่า run สำเร็จ? ผู้ใช้จะยกเลิกได้อย่างไร?
- เมื่อกำลังทำงาน, สำเร็จ, ยกเลิก หรือผิดพลาด ต้องแสดงสถานะ/รายละเอียดใดใน Planning Progress และใครรับผิดชอบการแก้ไขหรือเริ่มใหม่?
- ใช้ identity และสิทธิ์ใดกับ DB; ใครจัดการ credential และ audit ต้องบันทึกผู้เริ่ม, Group/Script, เวลา, ผล และรายละเอียดใดบ้าง?
- ผลที่ได้จะถูกนำกลับมาใช้ใน Planning Progress อย่างไรโดยไม่ direct-write `tracker.db`? ข้อมูลใดต้องตรวจสอบหรือยืนยันก่อนเปลี่ยนแปลง?

### Clarification 2026-12-09 — เลือก Test Progress และข้อเสนอ workflow (Draft)

> **สถานะ: Discovery / draft — ผู้ใช้เลือก `Test Progress` เป็นฟังก์ชันแรกสำหรับสำรวจ และยืนยัน preference โหมด B ตาม clarification ก่อนหน้าเท่านั้น; ข้อเสนอด้าน UI, trigger scope, การส่งผลกลับ และ architecture ด้านล่างยังรอผู้ใช้พิจารณา/อนุมัติ ไม่มีการอนุมัติ implementation**

#### คำตอบที่ได้รับ
- ฟังก์ชันแรกที่เลือกสำหรับการสำรวจคือ `Test Progress` (คำตอบตัวเลือก Test Progress) ยังต้องยืนยันว่าหมายถึงหน้า/ฟังก์ชันใดในรายละเอียด และการทำงานครอบคลุมแอปที่เลือกหนึ่งรายการหรือทั้งชุด
- ชื่อ Group หรือ Script จริงยังไม่ได้ระบุ คำว่า `SQL Script` เป็นเพียง placeholder สำหรับบันทึกความต้องการชั่วคราวเท่านั้น ไม่ใช่ชื่อจริง และห้ามถือว่ามี Script ชื่อนี้ใน Database Connector หรือสร้างชื่อจริงแทนผู้ใช้
- ผู้ใช้ขอความเห็นเรื่อง Connector; ข้อเสนอใน section นี้เป็นคำแนะนำ PM/assistant แบบ draft ให้ผู้ใช้พิจารณา ไม่ใช่การตัดสินใจที่ผู้ใช้อนุมัติ

#### ข้อเสนอ workflow (รออนุมัติ)
1. **จุดเริ่มใน Planning Progress:** ในหน้า `Test Progress` ผู้ใช้เลือกแถว application แล้วกด action บน toolbar เช่น `Run DB query` โดยปุ่ม disabled หากยังไม่ได้เลือกแอป ข้อเสนอนี้ให้ context ของรายการชัดและใช้ UI เดิม แทนการเพิ่มปุ่มทุกแถว ทั้งตำแหน่ง/ชื่อปุ่มและการผูกกับ selected application ยังรอผู้ใช้อนุมัติ; trigger scope ที่เสนอคือ selected application ไม่ใช่ทั้งชุด
2. **เปิด Connector:** เมื่อกด action ให้เปิด Database Connector และขอเลือก `SQL Script Group` / Script ที่ map ไว้ให้ตามโหมด B ซึ่งเป็น preference ที่ผู้ใช้ตอบว่าโอเคก่อนหน้านี้ ผู้ใช้ต้องตรวจสอบรายละเอียดใน Connector และกด Run เองทุกครั้ง การ preselect ยังห้ามถือว่ารองรับจนกว่าจะมีหลักฐานจากคู่มือหรือเจ้าของ Connector หากไม่รองรับ ให้เปรียบเทียบ fallback ที่เปิด Connector ปกติแล้วผู้ใช้เลือก Group/Script เอง กับการเลื่อนการเชื่อมต่อจนกว่าจะมี supported interface; ห้ามใช้ brittle UI automation เพื่อจำลองการเลือกหรือกด Run
3. **ผลลัพธ์กลับเข้าแอป:** ข้อเสนอเบื้องต้นคือให้ Connector เป็นผู้ query/export ผลเป็นไฟล์ ณ ตำแหน่งที่ตกลง แล้ว Planning Progress นำเข้าโดยแสดง validation/preview ให้ผู้ใช้ตรวจและยืนยันก่อนแก้ข้อมูลในแอป ทั้งรูปแบบไฟล์ ตำแหน่ง export ความสามารถของ Connector ขั้นตอน import และข้อมูลที่จะเปลี่ยนยังไม่ทราบ จึงเป็น draft ที่ต้องปรับตามหลักฐานจริง
4. **ขอบเขตข้อมูลและความปลอดภัย:** ยังไม่มี output fields หรือ field mapping ที่ระบุ ห้ามสมมติว่าจะ import ผลลง field ใดใน Test Progress หรือให้ระบบเปลี่ยนข้อมูลโดยอัตโนมัติ ห้ามให้ Connector/integration direct-write `tracker.db` และห้ามเก็บ DB credential ใน Planning Progress หากยังไม่มี security design และการอนุมัติจากผู้รับผิดชอบ

#### Blockers ที่ต้องปิดก่อนสรุป architecture
- ยืนยันชื่อ/ขอบเขตของฟังก์ชันในหน้า `Test Progress` และ trigger scope ว่าทำกับ selected application หรือทั้งชุด (ข้อเสนอปัจจุบันคือ selected application)
- ระบุชื่อจริงของ `SQL Script Group` และ Script ที่เกี่ยวข้อง พร้อมผู้ยืนยัน mapping; `SQL Script` คงเป็น placeholder เท่านั้น
- ระบุ Database Connector executable และ version ที่ใช้งาน และหลักฐาน/เจ้าของระบบที่ยืนยันวิธี launch, preselect Group/Script และ export ที่รองรับ
- ระบุ output format และตำแหน่ง/ช่องทางรับผล พร้อม data fields, field mapping, validation และการยืนยันก่อนแก้ข้อมูล; ขณะนี้ยังไม่มีการกำหนดผลลัพธ์หรือ field ปลายทาง
- ให้เจ้าของระบบ/IT ยืนยัน identity, permissions, credential handling, audit และ security design; ห้ามเก็บ DB credential ใน Planning Progress ก่อนข้อกำหนดเหล่านี้ได้รับการออกแบบและอนุมัติ

#### Acceptance criteria — Discovery follow-up
เกณฑ์เหล่านี้ประเมินจากเอกสารและหลักฐาน/คำยืนยันจากผู้ใช้หรือเจ้าของระบบ ไม่ใช่ test การทำงานของ integration และการผ่านเกณฑ์ไม่อนุมัติ architecture หรือ implementation

- **AC-I20 (ฟังก์ชันและ trigger scope)** Given `Test Progress` เป็นฟังก์ชันแรกที่ผู้ใช้เลือก When ปรับปรุง discovery Then ระบุหน้าหรือฟังก์ชันที่แน่นอน, จุดวาง action และ trigger scope (selected application หรือทั้งชุด) ตามคำยืนยันของผู้ใช้; ข้อเสนอ selected application และ toolbar action ต้องติดป้าย draft จนกว่าจะได้รับอนุมัติ
- **AC-I21 (placeholder และ mapping)** Given ยังไม่มีชื่อ Group/Script จริง When บันทึก mapping Then ใช้ `SQL Script` เป็น placeholder เท่านั้นและระบุชัดว่าไม่ใช่ชื่อใน Connector; ไม่มีการสร้างชื่อหรือ mapping จริงจนกว่าผู้ใช้/เจ้าของ Connector จะยืนยัน
- **AC-I22 (Connector capability และ fallback)** Given ต้องการ UX แบบ B When ตรวจสอบ Connector Then บันทึก executable/version และหลักฐานหรือผู้ยืนยันความสามารถ launch, preselect และ export; หาก preselect ไม่รองรับ ให้บันทึก tradeoff ของการเปิด Connector ปกติให้ผู้ใช้เลือกเอง เทียบกับการเลื่อน integration จนมี supported interface และห้ามเสนอ brittle UI automation
- **AC-I23 (ผลลัพธ์และ field mapping)** Given ยังไม่มีผลลัพธ์หรือ field mapping ที่ระบุ When เสนอ workflow รับผล Then แสดง file export -> validation/preview -> user confirmation เป็นเพียง draft และระบุ output format, ตำแหน่ง, fields และ mapping เป็น blockers; ห้ามสมมติ field ปลายทางหรือให้การนำเข้าแก้ข้อมูลก่อนผู้ใช้ยืนยัน
- **AC-I24 (security และขอบเขตข้อมูล)** Given มีการพิจารณา query/export/import When บันทึก security design Then ระบุ identity, permissions, credential handling, audit และผู้อนุมัติ หรือแสดงเป็น blocker; ต้องคงข้อห้าม direct-write `tracker.db` และห้ามเก็บ DB credential ใน Planning Progress โดยไม่มี security design ที่อนุมัติ
- **AC-I25 (สถานะ draft และ approval)** Given ข้อเสนอ workflow นี้ When ตรวจบันทึก discovery Then แยกคำตอบที่ยืนยันแล้ว (`Test Progress`, preference B และ placeholder `SQL Script`) ออกจากข้อเสนอที่รออนุมัติอย่างชัดเจน และระบุว่ายังเป็น Discovery/draft โดยไม่มี architecture/implementation approval

### ผลตรวจเบื้องต้น T71 — Database Connector (2026-12-09)

> **สถานะ: ตรวจเบื้องต้นแล้ว แต่ capability gate ไม่ผ่าน / ยัง blocked — ไม่ใช่การอนุมัติ implementation** ผลนี้จำกัดเฉพาะ README และ source ใน repository/version ของ Database Connector ที่ผู้ใช้ให้มาตรวจ ไม่ได้สรุปว่า interface ดังกล่าวเป็นไปไม่ได้ในทุกเวอร์ชันหรือทุกวิธี

#### หลักฐานที่ตรวจ
- README อธิบายการเปิด Connector ด้วย `python database_connect_gui.py`; ไม่พบ documented CLI flags, external API หรือ deep link สำหรับสั่งเปิดพร้อม context
- README อธิบายการรัน Script Group ผ่าน GUI action `Run Group` และการ export group/results ผ่าน GUI เป็น Excel/CSV
- README ระบุว่าเปิดได้ครั้งละหนึ่งหน้าต่าง และการเปิดซ้ำจะนำหน้าต่างเดิมขึ้นมา
- targeted source search ใน `database_connect_gui.py` ไม่พบ `sys.argv`, `argparse`, command dispatch ใต้ `__main__` หรือ API ที่เปิดเผยเพื่อ preselect Group/Script
- หลักฐานที่ตรวจยังไม่กำหนด automation contract หรือ result contract สำหรับรับผล export กลับเข้า Planning Progress

สรุปอย่างระมัดระวัง: **ยังไม่พบ supported launch/preselection interface ในรุ่น/repository ที่ตรวจ**; การเปิด Connector ตาม README และการ export ผ่าน GUI มีอธิบายไว้ แต่ยังไม่พิสูจน์ว่า Planning Progress จะส่ง context, ควบคุมหน้าต่างเดิม, ระบุผลการทำงาน หรือรับผลกลับแบบอัตโนมัติได้ หลักฐานนี้มาจาก README และ source search เท่านั้น; ไม่มีการอ่านหรือบันทึกค่าจาก runtime/config และไม่มีการเปิดเผยข้อมูลดังกล่าว

#### ผลต่อ T71 และข้อเสนอให้ตัดสินใจ
- T71 ผ่านการตรวจเบื้องต้นแล้ว แต่ยัง blocked จนกว่าผู้ใช้จะเลือกแนวทางและยืนยันสิทธิ์/เจ้าของงานแก้ Database Connector; ไม่ถือว่า implementation ได้รับอนุมัติ และห้ามเริ่ม T72-T77
- **ทางเลือก 1 — รักษา UX B:** ขออนุมัติ scope และ architecture แยกเพื่อให้เจ้าของ Connector เพิ่ม supported inter-process launch contract ซึ่งเปิดหรือยกหน้าต่างเดิมขึ้นมาและเลือก Group/Script ที่กำหนดให้ผู้ใช้ตรวจ แล้วผู้ใช้กด Run เอง; ต้องกำหนด output contract/หลักฐานผลและปลายทางรับผลก่อนออกแบบ integration ต่อ
- **ทางเลือก 2 — fallback manual:** เปิด Connector ตามปกติ แล้วผู้ใช้เลือก Group/Script และกด Run เอง จากนั้น export CSV/XLSX ผ่าน GUI และนำไฟล์เข้า Planning Progress เพื่อ validate/preview ก่อนผู้ใช้ยืนยัน; วิธีนี้ยังเป็นข้อเสนอ รอผู้ใช้ยอมรับ และต้องกำหนดรูปแบบ/fields/ตำแหน่งไฟล์และหลักฐานผลก่อนออกแบบ import
- ไม่ว่าทางเลือกใด ห้ามใช้ UI automation, ห้าม direct-write `tracker.db` และห้ามเก็บ credential ใน Planning Progress; การแก้ Connector ต้องได้รับอนุมัติ scope/architecture และยืนยันสิทธิ์กับเจ้าของ Connector ก่อนเริ่ม code

#### คำถามที่ยังไม่มีคำตอบ
- ต้องการให้เพิ่ม supported IPC/launch contract ใน Database Connector เพื่อรักษา UX B หรือยอมรับ fallback manual ที่ผู้ใช้เลือก Group/Script และ export เอง?
- ต้องการผลลัพธ์รูปแบบใดและให้ Connector วาง/ส่งออกไว้ที่ใด? ต้องมี fields, หลักฐานผล และวิธีรับผลกลับเข้า Planning Progress แบบใด?
- ใครเป็นเจ้าของ Connector ที่ยืนยัน scope, architecture, สิทธิ์แก้ไข และ contract ที่จะเพิ่มหรือใช้?

### Round 21 — Clarification: รัน Script เดียวหลัง preselect (2026-12-09)

> **สถานะ: ผู้ใช้ยืนยันพฤติกรรมและการปรับ spec เท่านั้น ไม่ใช่การอนุมัติ implementation, architecture, หรือการแก้ Database Connector.** การเพิ่มการกระทำ `Run Script` และความสามารถรัน Script รายตัวต้องออกแบบและทดสอบก่อน; ห้ามสมมติว่า execution path ปัจจุบันรองรับการรัน Script รายตัวจาก Group.

#### ข้อกำหนดที่ผู้ใช้ยืนยัน
- ผู้ใช้เลือกแนวทาง “รัน Script เดียว (แนะนำ)” สำหรับพฤติกรรมหลัง preselect: handoff ต้อง preselect Script เดียวที่กำหนดไว้.
- ใน Database Connector ต้องมีการกระทำชัดเจนให้ผู้ใช้ตรวจ SQL ของ Script ที่เลือก แล้วกด `Run Script` เพื่อเริ่มรันเฉพาะ Script นั้น.
- ห้ามใช้ `Run Group` ใน flow นี้ เพราะจะรันทุก Script ใน Group; ต้องไม่มีการรัน Script อื่นใน Group โดยไม่ตั้งใจ.
- การ handoff หรือ preselect ไม่เริ่มรันเอง ผู้ใช้ต้องเป็นผู้กด `Run Script` หลังตรวจ SQL.
- ข้อกำหนดนี้เป็นการยืนยัน behavior/spec clarification เท่านั้น; ยังไม่อนุมัติการเพิ่มปุ่ม, launcher/IPC, API, implementation หรือขอบเขตแก้ไข repo ของ Connector.

#### Acceptance criteria — Round 21
เกณฑ์ต่อไปนี้เป็นข้อกำหนดสำหรับการออกแบบและ test ที่ต้องจัดทำก่อนอนุมัติ implementation; ไม่ใช่หลักฐานว่า capability เหล่านี้มีอยู่ใน Connector ปัจจุบัน.

- **AC-I26 (preselect Script เดียว)** Given Planning Progress handoff ที่มี mapping ที่ได้รับการยืนยัน When Database Connector เปิดขึ้น Then เลือก Script เดียวตาม mapping นั้นเป็น Script ที่กำลังตรวจสอบ; ห้าม preselect หรือส่งคำสั่งให้รันทั้ง Group.
- **AC-I27 (ผู้ใช้สั่งรันเอง)** Given handoff เปิด Connector หรือ preselect Script สำเร็จ When ยังไม่มีผู้ใช้กด `Run Script` Then ไม่มี SQL เริ่มทำงาน; การเปิดแอป, การเลือก Script, การโหลดรายละเอียด หรือการรับ IPC handoff ต้องไม่ auto-run.
- **AC-I28 (รันเฉพาะ Script ที่เลือก)** Given ผู้ใช้ตรวจ SQL และกด `Run Script` ของ Script ที่เลือก When เริ่ม execution Then รัน Script นั้นเพียงรายการเดียว; ไม่เรียก `Run Group` และไม่มี Script อื่นใน Group ถูกเริ่มหรือถูกรวมในการ execution.
- **AC-I29 (profile และ connection prerequisites)** Given Script ที่เลือกมี profile/connection prerequisites ตามกฎปัจจุบันของ Connector When prerequisite ขาด, ไม่ถูกต้อง, หรือยังไม่พร้อม Then ป้องกันการรันและแสดงข้อผิดพลาดที่เข้าใจได้; ห้ามสลับไปใช้ profile/connection อื่นโดยเงียบ ๆ. เมื่อ prerequisites ถูกต้อง ให้ใช้ profile/connection ที่ผู้ใช้เลือกตาม decision ที่ยังรอคำตอบ.
- **AC-I30 (busy/disabled state)** Given Script กำลังรัน When UI อยู่ในสถานะ busy Then การกระทำที่เริ่ม Script ซ้ำต้อง disabled หรือถูกป้องกัน และ UI ต้องไม่เริ่ม execution ซ้อน; เมื่อจบ, ล้มเหลว หรือยกเลิก ให้คืนสถานะตาม lifecycle ที่ออกแบบไว้โดยไม่รายงาน success เกินหลักฐาน.
- **AC-I31 (คำสั่งที่ไม่ใช่ SELECT)** Given SQL ของ Script ที่เลือกไม่ใช่ `SELECT` When ผู้ใช้กด `Run Script` Then ใช้ validation และ confirmation ตาม safety rules ปัจจุบันของ Database Connector ก่อน execution; หาก validation ไม่ผ่านหรือผู้ใช้ปฏิเสธ confirmation ต้องไม่มี execution. ห้ามลดระดับหรือข้าม safety check ที่มีอยู่.
- **AC-I32 (error และ cancel)** Given การตรวจ prerequisites, validation, confirmation, launch, execution หรือ handoff ล้มเหลว หรือผู้ใช้ยกเลิกก่อนเริ่ม When flow จบ Then แสดงผลเป็น error/cancel ที่แยกจาก success, ไม่เริ่มหรือทำซ้ำ execution โดยไม่ตั้งใจ และไม่มีการกล่าวว่าสำเร็จหากไม่มีหลักฐานจาก Connector. พฤติกรรมยกเลิกระหว่าง execution ให้กำหนดตาม capability ที่ตรวจสอบได้.
- **AC-I33 (การปกปิดข้อมูลใน log)** Given เกิด error หรือมีการบันทึกสถานะ execution When เขียน log Then ไม่บันทึก credential/secret และ redact SQL หรือข้อมูล query-sensitive ตาม security rules ที่ได้รับอนุมัติ; log ต้องไม่เปิดเผยข้อมูลดังกล่าวผ่านข้อความ error หรือ diagnostic payload.
- **AC-I34 (ขอบเขต IPC)** Given Planning Progress ส่ง handoff ไป Connector When สร้าง IPC payload Then ห้ามส่ง SQL text, DB credentials, tokens, หรือ secrets ผ่าน IPC; ส่งได้เฉพาะ context ที่จำเป็นและได้รับอนุมัติ โดยรายละเอียด payload ต้องผ่าน security acceptance ก่อนกำหนด.
- **AC-I35 (พิสูจน์ execution path รายตัว)** Given กำลังออกแบบปุ่ม `Run Script` When ตรวจ implementation ของ Connector Then ยืนยันด้วย code inspection และ tests ว่า execution เรียกเฉพาะ Script ที่เลือกและไม่ผ่าน `Run Group`; หากยังพิสูจน์ไม่ได้ ให้ถือเป็น blocker และออกแบบ/เพิ่ม supported individual-script execution path พร้อม tests ก่อนเริ่ม implementation ของ integration. ห้ามอนุมานความสามารถจากการมีปุ่มหรือ API ชื่อคล้ายกัน.
- **AC-I36 (การอนุมัติแยกจาก requirement)** Given บันทึก clarification นี้ When ตรวจสถานะงาน Then ระบุว่าผู้ใช้อนุมัติเฉพาะ behavior/spec clarification; การออกแบบ UI, การแก้ Connector, IPC/security contract และ implementation ต้องได้รับการอนุมัติแยกต่างหาก และบันทึกเพิ่มเฉพาะใน `docs/spec.md` โดยคงประวัติก่อนหน้า.

#### คำถาม / decisions ที่ยังต้องตอบ
- การรัน Script ใช้ connection ที่เลือกอยู่ในปัจจุบัน หรือให้ผู้ใช้เลือก profile/connection อย่างชัดเจนก่อน Run?
- Mapping ที่แน่นอนระหว่าง `Test Progress` application, Script Group, Script ID/Script name และ context ที่ส่งต่อคืออะไร; ใครยืนยัน mapping นี้?
- Launcher path ที่รองรับจริงคืออะไร (executable/version, invocation, handoff/preselect) และใคร/เอกสารใดยืนยัน?
- หลังผู้ใช้กด Run Script จะมี response/ACK ที่รองรับหรือไม่; มีสถานะอะไรบ้างและใช้หลักฐานใดแยก accepted, running, success, error และ cancel?
- ผู้ใช้/เจ้าของ Connector/IT ยอมรับ security design ใดสำหรับ IPC, SQL-sensitive data, logs, identity, permissions และการยืนยัน non-SELECT; safety rules ปัจจุบันที่ต้องคงไว้มีรายละเอียดใดบ้าง?
- UI และ execution layer ปัจจุบันรองรับการรัน Script รายตัวจริงหรือไม่; หากไม่รองรับ ใครอนุมัติ scope และการทดสอบการเพิ่ม individual-script execution path ใน Database Connector?

---

# 2026-12-09 — Round 22: ส่งต่อ (handoff) จาก Test Progress ไป Database Connector ผ่าน named pipe

> **สถานะ: requirement ที่ผู้ใช้ยืนยันแล้ว (2026-12-09) — spec นี้รอจุดอนุมัติที่ 1; ยังไม่อนุมัติ implementation**
> section นี้**นิยามใหม่**ความต้องการเรื่อง Connector handoff ฝั่ง Planning Progress โดยอิง contract ที่ตกลงกับ Database Connector (decision D1–D8 ใน `docs/design.md` ของ repo Connector, 2026-12-09). ข้อความใน section Discovery / Clarification / ผลตรวจ T71 / Round 21 ด้านบนคงไว้เป็นประวัติ; ส่วนที่ถูกแทนระบุไว้ในหัวข้อ "ข้อกำหนดเดิมที่ถูกแทน" ด้านล่าง

## เป้าหมาย
ผู้ใช้หน้า `Test Progress` ต้องการไปยัง Script ที่เกี่ยวข้องกับ application ที่เลือกใน Database Connector ได้ในคลิกเดียว โดยไม่ต้องหา Profile / Script Group / Script เอง และยังเป็นผู้ตรวจ SQL แล้วกด `▶ Run Script` เองใน Connector ทุกครั้ง
ผู้ได้ประโยชน์: ผู้ใช้ Test Progress ที่ต้องรัน SQL ตรวจผลของแต่ละ application (ลดเวลาค้นหาและลดโอกาสเลือก Script ผิด)

## สรุปพฤติกรรมที่ผู้ใช้ยืนยัน (2026-12-09)
1. ในหน้า `Test Progress` ผู้ใช้เลือก application row หนึ่งแถว แล้วกดปุ่ม (toolbar action) เพื่อเปิด Database Connector หรือยกหน้าต่าง Connector ที่เปิดอยู่แล้วขึ้นมาด้านหน้า
2. Connector preselect Script Group + Script ตาม mapping ของ application นั้น
3. ผู้ใช้ตรวจ SQL แล้วกด `▶ Run Script` ใน Connector เอง — รัน Script เดียวเท่านั้น; ไม่ใช้ `Run Group` และไม่มี auto-run ในทุกกรณี
4. การส่งต่อใช้ local named-pipe interface ที่ Connector รองรับ (Windows user เดียวกัน, เครื่องเดียวกัน — D5); ไม่ใช้ UI automation
5. Mapping ต่อ application = ชื่อ Profile + Group + Script แบบ exact (D4); ถ้า Group/Script ถูก rename ต้องแก้ mapping ฝั่ง Planning Progress. คำว่า `SQL Script` ที่เคยใช้เป็น placeholder เท่านั้น ไม่ใช่ชื่อจริง
6. Path ของ Connector launcher อ่านจาก key `connector_path` ใน `config.toml` ของ Planning Progress (ไฟล์ untracked — D6). ไม่ได้ตั้งหรือไม่พบไฟล์ → แจ้งผู้ใช้ให้เปิด Connector เอง; ถ้า Connector ไม่ได้เปิดอยู่และไม่มี path ที่ใช้ได้ จะไม่ launch อะไรเลย
7. Planning Progress แสดงผล ACK ทันทีให้ผู้ใช้: `ok` / `not_found` / `ambiguous` / `profile_mismatch` / `invalid` / `busy` (D7) เป็นข้อความ TH/EN ที่ชัดเจนตาม i18n เดิม; ไม่มีผล execution ส่งกลับมา

## ขอบเขต (In scope)
- ปุ่ม/toolbar action ในหน้า `Test Progress` ที่ทำงานกับ application row ที่เลือกหนึ่งแถว (enable/disable ตาม selection และ mapping)
- การอ่าน mapping ต่อ application (Profile + Group + Script name, exact) จากที่เก็บที่จะตัดสินภายหลัง (ดูคำถามค้าง Q-H1)
- การอ่าน `connector_path` จาก `config.toml` ของ Planning Progress (key ไม่บังคับ — ไม่ตั้งก็ใช้งานแอปส่วนอื่นได้ตามปกติ)
- Named-pipe client ฝั่ง Planning Progress ตาม contract ของ Connector: ลองต่อ pipe ก่อน → ถ้าไม่มี listener และมี `connector_path` ที่ใช้ได้ จึง launch หนึ่งครั้งแล้ว retry แบบ bounded → ตรวจ owner SID ของ pipe server ก่อนส่ง (D5) → ส่ง request ที่มีเฉพาะ `request_id`, `profile_name`, `group_name`, `script_name` (ตาม version/framing ที่ Connector กำหนด) → รอ ACK แบบ bounded
- ข้อความแจ้งผลต่อผู้ใช้ทุกกรณี (ACK ทั้ง 6 สถานะ, ต่อ Connector ไม่ได้, ไม่มี path, timeout, ACK ผิดรูปแบบ) ทั้ง TH และ EN ใน `src/uat_tracker/ui/i18n.py`
- pytest ด้วย fakes ทั้งหมด (fake pipe client/transport, fake launcher, fake clock) — ไม่ใช้ pipe, Connector หรือ DB จริง

## นอกขอบเขต (Out of scope)
- นำผลการรัน / ผล export จาก Connector กลับเข้า Planning Progress (import, preview, confirm) ในทุกรูปแบบ
- การเขียน `tracker.db` จาก Connector หรือจาก flow นี้ทุกกรณี; flow นี้ต้องไม่เปลี่ยนข้อมูล tracker ใด ๆ
- การเก็บ DB credentials, connection string หรือรายละเอียด connection ใน Planning Progress
- การส่ง SQL, credentials, connection details หรือคำสั่งรัน (`run`, `auto_run`, `execute`, `action` ฯลฯ) ผ่าน IPC
- การสั่งรัน Script / Group จาก Planning Progress, auto-run, `Run Group`, การสลับ Profile หรือ Connect แทนผู้ใช้ (D3: Profile ไม่ตรง → Connector ปฏิเสธ ผู้ใช้สลับเอง)
- UI automation (จำลองคลิก/พิมพ์, อ่านหน้าจอ), command-line payload, temp-file polling, loopback TCP
- การค้นหา Connector executable เอง (เดา path) เมื่อไม่ได้ตั้ง `connector_path`
- การแก้ Database Connector (งานฝั่ง Connector อยู่ใน repo ของ Connector)
- การเลือกหลาย application / ส่งทั้งชุดในครั้งเดียว
- หน้าจอแก้ไข mapping และ CBS Account Comparator — จนกว่าจะมีคำตอบ Q-H1 และ requirement แยก
- การ audit log ของ handoff ใน Planning Progress — ยังไม่ได้ขอ (ดู Q-H4)

## User stories
- **US-H1** ในฐานะผู้ใช้หน้า Test Progress ฉันต้องการเลือก application แล้วกดปุ่มเดียวเพื่อให้ Database Connector เปิด/ขึ้นมาด้านหน้าพร้อม Script ที่ถูกต้องถูกเลือกไว้ เพื่อไม่ต้องค้นหา Profile/Group/Script เอง
- **US-H2** ในฐานะผู้ใช้ ฉันต้องการเห็นทันทีว่า Connector รับคำขอและเลือก Script ได้หรือไม่ พร้อมเหตุผลและสิ่งที่ต้องทำต่อ เพื่อแก้ปัญหาเองได้ (เช่นสลับ Profile, แก้ mapping, รอ Connector ว่าง)
- **US-H3** ในฐานะผู้ดูแลระบบ/เจ้าของข้อมูล ฉันต้องการให้ flow นี้ไม่ส่ง SQL หรือ credential ผ่าน IPC ไม่เก็บ credential ใน Planning Progress และไม่แตะข้อมูล tracker เพื่อให้ขอบเขตความปลอดภัยเท่ากับที่ตกลงไว้ (D5)

## Acceptance criteria
ทุกข้อทดสอบด้วย pytest โดยใช้ fake pipe client/transport, fake launcher และ fake clock/timeout ที่ inject ได้; Qt tests ใช้ `QApplication` แบบ offscreen ตาม convention เดิม. "ส่ง request" หมายถึงการเรียก fake pipe client; "launch" หมายถึงการเรียก fake launcher

### ปุ่มและ selection
- **AC-H1 (ไม่มีแถวที่เลือก)** Given หน้า Test Progress ไม่มี application row ที่เลือก When แสดงหน้า Then ปุ่ม handoff disabled และไม่มีการส่ง request หรือ launch
- **AC-H2 (ไม่มี mapping)** Given เลือก application ที่ไม่มี mapping หรือ mapping ไม่ครบ (Profile, Group หรือ Script ว่าง) When ผู้ใช้ดูหรือพยายามใช้ปุ่ม Then ปุ่ม disabled พร้อม tooltip/ข้อความที่ระบุว่า application นี้ยังไม่มี mapping (หรือถ้า design เลือกให้กดได้ ต้องแสดงข้อความดังกล่าวเมื่อกด) และไม่มีการส่ง request หรือ launch
- **AC-H3 (มี mapping)** Given เลือก application หนึ่งแถวที่มี mapping ครบ When ผู้ใช้กดปุ่ม Then client ถูกเรียกหนึ่งครั้งด้วย `profile_name`, `group_name`, `script_name` ตรงกับ mapping ของแถวที่เลือกแบบ exact (ไม่ trim, ไม่เปลี่ยนตัวพิมพ์) และไม่ใช่ของแถวอื่น
- **AC-H4 (เปลี่ยน selection)** Given ผู้ใช้เปลี่ยนจากแถวที่มี mapping ไปแถวที่ไม่มี (หรือกลับกัน) When selection เปลี่ยน Then สถานะ enabled ของปุ่มเปลี่ยนตามแถวปัจจุบันทันที
- **AC-H5 (กดซ้ำระหว่างรอ)** Given กดปุ่มแล้วและยังรอผล (ต่อ pipe / launch / รอ ACK) When ผู้ใช้กดซ้ำ Then ไม่มี request ที่สองถูกส่งจนกว่าครั้งแรกจะจบ (สำเร็จ, error หรือ timeout); เมื่อจบแล้วปุ่มกลับมาใช้ได้ตาม AC-H1/H2

### Payload และขอบเขตความปลอดภัย
- **AC-H6 (payload allowlist)** Given กดปุ่มด้วย mapping ที่ครบ When สร้าง request Then request มีเฉพาะ field ตาม contract (`request_id`, `profile_name`, `group_name`, `script_name` และ version/framing ที่ Connector กำหนด) — ไม่มี field SQL (`sql`, `query`), คำสั่งรัน (`run`, `auto_run`, `execute`, `action`), credential หรือ connection details (host, port, user, password, dsn ฯลฯ)
- **AC-H7 (request_id)** Given กดปุ่มสองครั้งแยกกัน When สร้าง request Then `request_id` ของแต่ละครั้งไม่ซ้ำกัน และ ACK ที่ `request_id` ไม่ตรงกับ request ถูกถือเป็น ACK ผิดรูปแบบ (AC-H17)
- **AC-H8 (owner SID ไม่ตรง)** Given fake transport รายงานว่า owner SID ของ pipe server ไม่ใช่ Windows user ปัจจุบัน When จะส่ง request Then ไม่ส่ง request, ไม่ launch และแสดงข้อความ error ด้านความปลอดภัย/ต่อ Connector ไม่ได้ ที่ไม่ระบุว่าสำเร็จ
- **AC-H9 (ไม่มี credential ใน Planning Progress)** Given การอ่าน config และ mapping ของ flow นี้ When ตรวจ field ที่โหลด/เก็บ Then ไม่มี field credential หรือ connection details; ถ้าแหล่ง mapping มี field เกินจาก Profile/Group/Script (เช่น `password`) จะไม่ถูกนำไปใช้หรือส่งต่อ (พฤติกรรมเจาะจง — ปฏิเสธหรือเพิกเฉย — ให้ design กำหนด และ test ยืนยันว่าไม่หลุดเข้า request)
- **AC-H10 (ไม่แตะข้อมูล tracker)** Given ACK สถานะใดก็ได้ (รวมทั้ง error/timeout) When flow จบ Then ข้อมูล item/application ใน repository ไม่เปลี่ยน, ไม่มี pending write-back ใหม่ และไม่มีการเขียน Excel

### Launch และการต่อ Connector (D6)
- **AC-H11 (Connector เปิดอยู่)** Given fake pipe ต่อได้ในครั้งแรก When กดปุ่ม Then ส่ง request ทันทีและไม่เรียก launcher เลย (แม้ตั้ง `connector_path` ไว้)
- **AC-H12 (ไม่ได้ตั้ง path)** Given Connector ไม่ได้เปิด (ต่อ pipe ไม่ได้) และไม่มี key `connector_path` หรือค่าว่าง When กดปุ่ม Then ไม่ launch อะไร, ไม่ค้นหา executable เอง, และแสดงข้อความให้ผู้ใช้เปิด Database Connector เองแล้วลองใหม่
- **AC-H13 (path ไม่พบไฟล์)** Given Connector ไม่ได้เปิดและ `connector_path` ชี้ไปไฟล์ที่ไม่มีอยู่ When กดปุ่ม Then ไม่ launch และแสดงข้อความแบบเดียวกับ AC-H12 (อาจระบุว่า path ใน config ไม่พบ) โดยไม่ crash
- **AC-H14 (launch แล้วต่อได้)** Given Connector ไม่ได้เปิด และ `connector_path` ชี้ไฟล์ที่มีอยู่ When กดปุ่ม Then เรียก launcher หนึ่งครั้ง โดยไม่ส่ง payload ผ่าน command-line arguments, แล้ว retry ต่อ pipe จนต่อได้ภายใน deadline และส่ง request ตามปกติ
- **AC-H15 (launch แล้วต่อไม่ได้ทันเวลา)** Given launch แล้วแต่ fake pipe ไม่พร้อมจนเกิน startup deadline When ครบ deadline Then หยุด retry, ไม่ launch ซ้ำ, ไม่ส่ง request และแสดงข้อความว่าต่อ Connector ไม่ได้/หมดเวลา ให้ลองใหม่หรือเปิด Connector เอง
- **AC-H16 (launch ล้มเหลว)** Given launcher เกิด error (เช่น OSError / permission) When กดปุ่ม Then จับ error, ไม่ส่ง request, แสดงข้อความว่าเปิด Connector ไม่สำเร็จ และแอปยังทำงานต่อได้

### ACK (D7) และ timeout
- **AC-H17 (ACK ผิดรูปแบบ)** Given fake ตอบ ACK ที่ parse ไม่ได้, ไม่มี `status`, `status` ไม่อยู่ใน 6 ค่า หรือ `request_id` ไม่ตรง When รับ ACK Then แสดงข้อความ error ทั่วไป (ตอบกลับไม่ถูกต้อง) และไม่แสดงเป็นสำเร็จ
- **AC-H18 (ACK timeout)** Given ส่ง request แล้วแต่ไม่ได้ ACK ภายในเวลาที่กำหนด When ครบเวลา Then แสดงข้อความหมดเวลารอการตอบกลับ ไม่แสดงเป็นสำเร็จ และปุ่มกลับมาใช้ได้
- **AC-H19 (`ok`)** Given ACK `ok` When แสดงผล Then แสดงข้อความว่า Connector เลือก Script ไว้แล้ว ให้ตรวจ SQL และกด `▶ Run Script` ใน Connector เอง; ข้อความต้องไม่สื่อว่า Script ถูกรันแล้วหรือรันสำเร็จ
- **AC-H20 (`not_found`)** Given ACK `not_found` When แสดงผล Then ข้อความบอกว่าไม่พบ Group/Script ตาม mapping ใน Profile ปัจจุบันของ Connector และแนะนำให้ตรวจชื่อ/แก้ mapping (เช่นหลัง rename)
- **AC-H21 (`ambiguous`)** Given ACK `ambiguous` When แสดงผล Then ข้อความบอกว่าพบ Script ชื่อซ้ำมากกว่าหนึ่งรายการ Connector จึงไม่เลือกให้ และแนะนำให้ตั้งชื่อไม่ซ้ำแล้วแก้ mapping
- **AC-H22 (`profile_mismatch`)** Given ACK `profile_mismatch` When แสดงผล Then ข้อความบอกให้ผู้ใช้สลับ Profile ใน Connector เป็นชื่อตาม mapping และกด Connect เอง แล้วลองใหม่; Planning Progress ไม่ส่ง request ซ้ำอัตโนมัติ
- **AC-H23 (`invalid`)** Given ACK `invalid` When แสดงผล Then ข้อความบอกว่า Connector ปฏิเสธคำขอเพราะรูปแบบ/เวอร์ชันไม่ถูกต้อง และแนะนำให้ติดต่อผู้ดูแล (เช่นตรวจเวอร์ชันของทั้งสองโปรแกรม)
- **AC-H24 (`busy`)** Given ACK `busy` When แสดงผล Then ข้อความบอกว่า Connector กำลังทำงานหรือมีหน้าต่างค้างอยู่ ให้ลองใหม่ภายหลัง; Planning Progress ไม่ retry อัตโนมัติ
- **AC-H25 (ไม่มีผล execution)** Given ACK ใดก็ตาม When flow จบ Then Planning Progress ไม่รอ/ไม่ขอผล execution, ไม่แสดงสถานะ running/success ของ Script และไม่บันทึกผลใด ๆ ลงข้อมูลโปรเจกต์

### i18n และข้อความ
- **AC-H26 (TH/EN ครบ)** Given ข้อความทุกกรณีใน AC-H2, AC-H8, AC-H12–H24 When ตรวจ `i18n.py` Then มี key ทั้ง TH และ EN, แต่ละสถานะ ACK ใช้ข้อความต่างกัน และสลับภาษาแล้วแสดงตามภาษาที่เลือก
- **AC-H27 (ข้อความไม่รั่วข้อมูล)** Given เกิด error ใด ๆ When แสดงข้อความหรือเขียน log ของแอป Then ไม่มี SQL, credential หรือ payload ดิบ; ข้อมูลอ้างอิงที่แสดงได้คือชื่อ Profile/Group/Script และสถานะเท่านั้น

### Config และไม่ถดถอย
- **AC-H28 (config ไม่บังคับ)** Given `config.toml` ไม่มี `connector_path` When เริ่มแอปและใช้งานส่วนอื่น Then โหลด config สำเร็จและทุกฟีเจอร์เดิมทำงานตามปกติ; `config.toml` ที่ commit ใน repo/ตัวอย่างไม่มี path จริงของเครื่องผู้ใช้
- **AC-H29 (ไม่ถดถอย)** Given เพิ่ม flow นี้ When รัน `pytest -q` Then test เดิมผ่านทั้งหมด และ test ใหม่ทั้งหมดไม่เปิด pipe จริง ไม่ spawn process จริง และไม่ต่อ DB

## ข้อจำกัด / สมมติฐาน
- **Dependency ฝั่ง Connector:** ปุ่ม `▶ Run Script` (Round 21) implement แล้วใน branch ของ Connector; ส่วน pipe listener/handoff (Round 20 ของ Connector) ยังรอ Windows named-pipe security spike (T1) และ approval implementation แยก. Planning Progress พัฒนา/ทดสอบกับ fakes ได้ แต่ end-to-end จริงต้องรอ Connector ฝั่ง handoff เสร็จ
- ชื่อ pipe, framing, version field, payload limit และ timeout (ค่าเสนอฝั่ง Connector: connect 2 วินาที, startup deadline 10 วินาที, payload 64 KiB) เป็นของ contract Connector และอาจปรับหลัง T1 spike; spec นี้ไม่ตายตัวกับตัวเลข — implementation ต้องรับค่าเป็น constant/parameter ที่ test inject ได้
- Trust boundary = Windows user เดียวกัน + เครื่องเดียวกัน (D5); process อื่นใน account เดียวกันส่ง request ได้ ผลสูงสุดคือเปลี่ยน selection ใน Profile ปัจจุบันของ Connector — ผู้ใช้ยอมรับแล้ว
- Identity เปราะต่อ rename (D4) — ผู้ใช้ยอมรับ; ไม่มี stable-ID
- แอปทำงานบน Windows; client named pipe เป็นโค้ดเฉพาะ Windows แต่ต้องแยก interface ให้ test ด้วย fake ได้บนทุกสภาพแวดล้อม
- ตำแหน่ง key `connector_path` ใน `config.toml` (section ใด) และการขยาย path (env var / `~`) ให้ design กำหนดตามกติกา config เดิม; ตัวอย่างใน `config.full.example.toml` อาจเพิ่มเป็น comment ได้ตาม K-series แต่ไม่ใส่ path จริง
- ปุ่มนี้ไม่เปลี่ยนข้อมูลใด จึงสมมติว่าไม่ต้องใช้ role check แบบงานแก้ข้อมูล — **ยังไม่ยืนยัน** (Q-H2)

## ข้อกำหนดเดิมที่ถูกแทน (superseded — คงข้อความเดิมไว้เป็นประวัติ)
| ข้อเดิม | สถานะ |
|---|---|
| Clarification "เรียก Database Connector": Flow ข้อ 5 และ US-I4 ส่วน "นำผลกลับมาใช้ใน Planning Progress" | **แทนแล้ว** — การนำผลกลับอยู่นอกขอบเขต (Round 22) |
| Clarification "Test Progress": ข้อเสนอ workflow ข้อ 3 (export ไฟล์ → validation/preview → import) | **แทนแล้ว** — นอกขอบเขต |
| AC-I16, AC-I23 (ผลลัพธ์/field mapping/import) | **แทนแล้ว** โดย AC-H25 (ไม่มีผล execution กลับ) |
| AC-I13, AC-I20 (ฟังก์ชัน/ตำแหน่งปุ่ม/trigger scope เป็น draft) | **ตอบแล้ว** — Test Progress, toolbar action, selected application เดียว (AC-H1–H5) |
| AC-I14, AC-I21 (mapping) | **ตอบบางส่วน** — รูปแบบ = Profile + Group + Script exact (D4); `SQL Script` ยังเป็น placeholder; เจ้าของ/ที่เก็บ mapping ยังค้าง (Q-H1) |
| AC-I15, AC-I18, AC-I22 และ ผลตรวจ T71 ทางเลือก 1/2 | **ตัดสินแล้ว** — เลือกทางเลือก 1 (supported named-pipe contract ใน Connector, UX B); manual fallback (ทางเลือก 2) และ A/C ไม่ใช้ |
| AC-I29 (profile/connection "ตาม decision ที่ยังรอคำตอบ") | **ตอบแล้ว** — D3: ใช้ Profile ปัจจุบันของ Connector; ไม่ตรง → `profile_mismatch` ผู้ใช้สลับเอง |
| AC-I34 (payload ต้องผ่าน security acceptance) | **ตอบแล้ว** — payload = ชื่ออ้างอิง 3 ค่า + `request_id` (D5, AC-H6) |
| คำถาม Round 21 เรื่อง connection, mapping, launcher path, ACK | **ตอบแล้ว** ตาม D3, D4, D6, D7 ตามลำดับ |
| `docs/tasks.md` T74 (Import ผล export) และส่วน export/import ใน T75–T77 | **อยู่นอกขอบเขตตาม spec นี้** — ให้ architect ปรับ tasks ตาม Round 22 (PM ไม่แก้ tasks.md) |
| design.md "ไม่สร้าง config key" ของ draft เดิม | ถูกแทนโดย D6 — อนุญาต `connector_path` (ไม่เก็บ credential) |

AC-I26–I28, I30–I33, I35 (พฤติกรรม Run Script ฝั่ง Connector) ยังมีผลและเป็นความรับผิดชอบของ repo Connector; ไม่ต้อง test ใน Planning Progress

## คำถามที่ยังไม่มีคำตอบ
- **Q-H1 (mapping: เจ้าของและที่เก็บ)** ใครดูแล mapping application → Profile/Group/Script (PMO, Admin, ผู้ดูแล Connector) และเก็บที่ไหน — ฐานข้อมูลโปรเจกต์ (ต่อ application), ไฟล์ config แยก, หรือคอลัมน์ในไฟล์ Excel? ต้องมีหน้าจอแก้ mapping ในแอปหรือไม่?
- **Q-H2 (สิทธิ์ใช้ปุ่ม)** role ใดใช้ปุ่มได้ — ทุก role (Admin, PMO, QA, BU) หรือเฉพาะบาง role?
- **Q-H3 (launcher)** `connector_path` จะชี้ไปไฟล์ชนิดใด (`.exe`, `.bat`/`.cmd`, หรือ `.py` ที่ต้องเรียกผ่าน Python) — มีผลต่อวิธี launch
- **Q-H4 (บันทึก)** ต้องบันทึก handoff ใน audit log ของ Planning Progress หรือไม่ (เช่น ผู้กด, application, เวลา, สถานะ ACK)? ปัจจุบันถือว่าไม่ต้อง
- **Q-H5 (ไม่มี mapping)** เมื่อแถวไม่มี mapping ต้องการให้ปุ่ม disabled + tooltip หรือกดได้แล้วแสดงข้อความ? (spec ยอมรับทั้งสองแบบ — AC-H2)
- **Q-H6 (ตำแหน่ง/ชื่อปุ่ม)** ชื่อปุ่ม TH/EN และตำแหน่งบน toolbar ของ Test Progress
- **Q-H7 (mapping ระดับใด)** mapping ผูกกับ application ภายในโปรเจกต์เดียว หรือใช้ร่วมกันข้ามโปรเจกต์ (ชื่อ application เดียวกันในหลายโปรเจกต์)?
