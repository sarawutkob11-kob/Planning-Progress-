# Spec — uat_tracker

> หมายเหตุ: ไฟล์นี้สร้างครั้งแรกในรอบนี้ งานรอบก่อน (T1–T12) ใช้ "ต้องการ" ใน `docs/tasks.md` เป็นเกณฑ์ และผลตรวจอยู่ใน `docs/review.md` รอบถัดไปให้เพิ่ม section ใหม่ต่อท้าย ห้ามเขียนทับ section เดิม
> งานที่เสร็จแล้วถูกตัดออกเพื่อลด token — Connector handoff (Round 22 + discovery, T71–T84): `git show 798bdcb:docs/spec.md`
> งานที่เสร็จแล้ว/ยกเลิกถูกตัดออก (11-Dec-2026) — Sync B1–B5, Weekly Report mail, attachment folder, blank form, cross-tenant link, optional excel_path, short config, Status dropdown, date window, Multi-PC PostgreSQL (ยกเลิก): `git show 15a97aa:docs/spec.md`
> งานที่เสร็จแล้วถูกตัดออก (11-Dec-2026, รอบ 2) — ลบโปรเจกต์, นำเข้า Excel จาก SharePoint: `git show 977840f:docs/spec.md`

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
