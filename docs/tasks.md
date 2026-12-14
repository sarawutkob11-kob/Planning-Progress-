# Tasks — งานที่ยังค้าง

สถานะ: `[ ]` ยังไม่เริ่ม, `[~]` กำลังทำ, `[x]` เสร็จและ test ผ่าน, `[!]` ติดปัญหา

> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/tasks.md`
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026) — T39–T70: `git show 15a97aa:docs/tasks.md`
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026, รอบ 2) — T20/T28/T38, Round 23 T86–T97, follow-ups T99–T101 (รวมคำสั่ง build exe ใน T97): `git show 977840f:docs/tasks.md`

## Database Connector handoff — งานที่ยังเปิด (Round 22, live contract ใน design "Live contract — Database Connector handoff")

> T71–T84 (discovery, draft ที่ถูกแทน และ implementation Round 22) เสร็จ / ปิดแล้ว ดูย้อนหลังได้จาก `git show 798bdcb:docs/tasks.md`

- [!] T85: End-to-end กับ Database Connector จริง (manual checklist โดยผู้ใช้)
  - ทำบนเครื่อง Windows ของผู้ใช้ด้วยข้อมูลทดสอบ (ไม่ใช้ production, ไม่แสดง credential) แล้วบันทึกผลที่นี่:
    1. Connector เปิดอยู่ → กดปุ่ม → Connector ขึ้นหน้า เลือก Script ตาม mapping, ไม่มีอะไรรันจนผู้ใช้กด `▶ Run Script`, Planning Progress แสดง `conn.ok`
    2. Connector ปิด + `connector_path` ถูก → เปิด .exe ครั้งเดียวแล้วได้ `ok`
    3. path ไม่ตั้ง / ผิด → ข้อความให้เปิดเอง ไม่มี process ใหม่
    4. Profile ไม่ตรง / Script ไม่มี / ชื่อซ้ำ / Connector busy → ข้อความตรงสถานะ
    5. หน้าต่าง Connector ขึ้นหน้าได้จริง (foreground) และ info box `conn.ok` ของ Planning Progress ไม่ดึง focus กลับ (review 🟢 ค้าง: ถ้ารบกวน พิจารณาแสดงแบบไม่ modal)
    6. app log มีแค่ request_id + status
    7. ข้อมูลโปรเจกต์ไม่เปลี่ยน
  - AC: AC-H11, AC-H14, AC-H19–AC-H25, AC-H27 (ข้อความ AC อยู่ใน `git show 798bdcb:docs/spec.md`)
  - Dependency/blocker: รอ Connector T3 (pipe listener) + T4 (ACK จาก main thread) ฝั่ง repo Connector
  - หมายเหตุ Round 23: ทำรวมกับ T98 ได้ (exe ใหม่มี handoff แล้ว) ข้อ 4 "Profile ไม่ตรง" เปลี่ยนความหมายตาม D23-6

## Round 23: Database Connector — จับคู่ application กับ Group (11-Dec-2026) — spec/design section "2026-12-11 — Round 23"

> AC ในหัวข้อนี้ = AC-G1..AC-G32 ของ spec Round 23. ลำดับงาน (ตาม preference ผู้ใช้): **developer ทำ T86–T94 ให้ครบก่อน** → QA รอบเดียว T95–T96 → T97 build + รัน test ทั้งชุดทั้งสอง repo → T98 ผู้ใช้ตรวจ E2E
> `<CONN>` = `%USERPROFILE%\OneDrive - <Company>\Desktop\OFSAA\automate\database_connect_gui\` (repo อื่น, ผู้ใช้อนุมัติให้แก้ — Q-G7; ห้าม commit / ลบไฟล์ใน repo นั้นโดยไม่ได้รับอนุมัติ; test ของ repo นั้นใช้ unittest: `python -m unittest discover -s tests -p "test_*.py"`)
> ระหว่าง developer phase: developer รัน test เดิมที่เกี่ยวข้องเพื่อตรวจว่าไม่พังเอง แต่ไม่ต้องเขียน test ใหม่ (QA ทำใน T95/T96); test เดิมที่ขัดกับ spec ใหม่ให้จดไว้ใน task ให้ QA ปรับ

- [ ] T98: E2E กับ exe ใหม่ (ผู้ใช้ตรวจเอง — manual checklist)
  - ปิด Connector ตัวเก่าทุกตัวก่อน (single-instance); ใช้ข้อมูลทดสอบ ไม่แสดง credential แล้วบันทึกผลที่นี่:
    1. Planning Progress: กดปุ่มที่ application ที่ยังไม่มี mapping -> dialog แจ้งหา group ไม่เจอ -> Browse… เลือก exe ใหม่ -> รายการ group ขึ้น + pre-select ถูก -> OK
    2. Connector เปิดขึ้น (launch ครั้งเดียว), สลับ profile ให้ถ้าต่าง (Not Connected), Script Groups เปิดที่ group นั้น, ไม่มี script ถูกเลือก, ไม่ connect / ไม่รัน; Planning Progress แสดง `conn.group.ok`
    3. กดปุ่มอีกครั้ง -> ไม่ถาม ส่งทันที; บรรทัดข้อมูลแสดง group/profile; Change group -> เลือก group อื่น -> Connector เปลี่ยนตาม
    4. Connect เองแล้วกด ▶ Run Group / เลือก script แล้ว ▶ Run Script ได้ตามปกติ; กดปุ่มใน Planning Progress ระหว่าง Connector กำลังรัน -> `busy` และ profile ไม่ถูกสลับ
    5. application ที่มีแค่ `[[connector.mapping]]` -> เลือก script แบบ Round 22 (สลับ profile ให้ถ้าต่าง)
    6. exe ใหม่เปิด / connect ได้ทุก db_type ที่ใช้งานจริง (ตรวจ R4)
    7. `dist/DatabaseConnector_2026-12-03/` ยังอยู่เหมือนเดิม
  - AC ที่ครอบคลุม: AC-G30 (E2E), รวม checklist T85 ที่ยังค้าง
  - ตรวจเพิ่ม (review 🟡2, ผู้ใช้เลือกให้คงพฤติกรรมเดิม 11-Dec): เมื่อปุ่มทำให้ Connector สลับ profile, SQL ที่พิมพ์ค้างใน editor หลักถูกแทนด้วย SQL ของ profile ใหม่ (เหมือนสลับด้วยมือ) — ตรงตาม README

## Follow-ups 14-Dec (ผู้ใช้อนุมัติ 14-Dec-2026 — จาก review "Code Review — 2026-12-11")

- [x] T102: B5 thread lifetime (review 🟡1) — ไม่ทิ้ง reference ของ SyncThread ที่ยังทำงาน (retiring list), ปิดแอประหว่าง sync -> หน้าต่าง "กรุณารอ" + "Force close" หลัง 15 วินาที, stop event เข้า `com_call` (spec B5 AC-27..AC-35: `git show 15a97aa:docs/spec.md`) — QA ผ่าน 14-Dec หลังแก้รอบ 1 (restart ซ้ำระหว่างรอ: start ครั้งเดียวหลัง thread เก่าทุกตัวจบ); full suite 2155 passed
- [x] T103: review 🟢 — `invalidateFilter` deprecated, `_send` อ่าน app.db นอก try, จับ `sqlite3.Error` ตอนเขียน app.db, label ชื่อ app/group เป็น PlainText, เทียบ Excel path แบบ normalise, เปลี่ยนชื่อ `ctx.restart_sync`
- [x] T104: scheduler tests ไม่ขึ้นกับความยาว path ของเครื่อง (`test_hardening.py` 2 ข้อ, `test_scheduler_no_window.py` 1 ข้อ)
- [x] T105: Connector — handoff สลับ profile ไม่สำเร็จกลางทาง -> โหลดค่าของ Profile เดิมกลับเข้าช่อง (Not Connected, log ให้กด Connect ใหม่) + เช็คสำเร็จจากค่าที่ `load_profile_data` คืน (review 🟢 T101) — design Round 23 หมายเหตุ T105 — QA ผ่าน 14-Dec (Connector 1897 tests OK)
- [x] T106: build exe 2026-12-14 (T105) — same options as T97
