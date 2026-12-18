# E2E Checklist — T85 + T98 (รันรวมรอบเดียว)

ผู้ทดสอบ: ______  วันที่: ______  exe ที่ใช้: ______

ใส่ผล: ✅ ผ่าน / ❌ ไม่ผ่าน (จด actual) / ➖ ข้าม — ใช้ข้อมูลทดสอบเท่านั้น ห้ามใช้ production และห้ามแคป/จด credential

## 0. เตรียมก่อนเริ่ม
- [ ] ปิด Connector ทุกตัวที่รันอยู่ (Task Manager ต้องไม่มี process เหลือ — single-instance)
- [ ] เตรียม exe Connector ใหม่ (build 2026-12-14) และรู้ path
- [ ] มี application ทดสอบ 3 แบบใน Planning Progress:
  - A = ยังไม่มี mapping
  - B = มี `[[connector.mapping]]` อย่างเดียว (แบบ Round 22)
  - C = มี group mapping แล้ว (หลังทำข้อ 2)
- [ ] มี profile ทดสอบอย่างน้อย 2 อัน (คนละ profile กับที่ Connector เปิดค้างไว้) และ group ที่มี script ≥ 2 ตัว
- [ ] ถ้ามีหลาย db_type ที่ใช้จริง จดรายการไว้สำหรับข้อ 7

## 1. จับคู่ group (T98-1) — application A
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 1.1 | กดปุ่ม Connector ที่ A | dialog แจ้งหา group ไม่เจอ | |
| 1.2 | กด Browse… เลือก exe ใหม่ | รายการ group ขึ้น, pre-select ถูกต้อง | |
| 1.3 | กด OK | บันทึก mapping ได้ ไม่ error | |

## 2. Handoff ด้วย group (T98-2, T85-1)
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 2.1 | (Connector ปิดอยู่) กดปุ่มที่ A | Connector เปิดขึ้น **ครั้งเดียว** | |
| 2.2 | ดู Connector | Script Groups เปิดที่ group นั้น, ไม่มี script ถูกเลือก, ไม่ connect, ไม่รันอะไร | |
| 2.3 | กรณี profile ต่างจากที่เปิดอยู่ | สลับ profile ให้ (สถานะ Not Connected) | |
| 2.4 | ดู Planning Progress | แสดง `conn.group.ok` | |
| 2.5 | Connector ขึ้นหน้าสุดจริง และ info box ของ Planning Progress ไม่ดึง focus กลับ | foreground ถูกต้อง (ถ้ารบกวน จดไว้ — review 🟢 พิจารณา non-modal) | |

## 3. กดซ้ำ / Change group (T98-3)
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 3.1 | กดปุ่มที่ A อีกครั้ง | ไม่ถามซ้ำ ส่งทันที | |
| 3.2 | ดูบรรทัดข้อมูล | แสดง group / profile | |
| 3.3 | Change group → เลือก group อื่น | Connector เปลี่ยนตาม | |

## 4. ใช้งานต่อใน Connector + busy (T98-4)
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 4.1 | Connect เอง → ▶ Run Group | รันตามปกติ | |
| 4.2 | เลือก script → ▶ Run Script | รันตามปกติ | |
| 4.3 | ระหว่าง Connector กำลังรัน กดปุ่มใน Planning Progress | ได้ `busy` และ profile **ไม่ถูกสลับ** | |

## 5. แบบ script mapping (T98-5, T85-1)
ใช้ application B
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 5.1 | Connector เปิดอยู่ → กดปุ่ม | Connector ขึ้นหน้า เลือก Script ตาม mapping | |
| 5.2 | รอดู | ไม่มีอะไรรันจนกด ▶ Run Script เอง; Planning Progress แสดง `conn.ok` | |
| 5.3 | profile ต่าง | สลับ profile ให้ | |

## 6. กรณี launch / error (T85-2..4)
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 6.1 | ปิด Connector + `connector_path` ถูก → กดปุ่ม | เปิด .exe ครั้งเดียว ได้ `ok` | |
| 6.2 | `connector_path` ไม่ตั้ง → กดปุ่ม | ข้อความให้เปิดเอง, ไม่มี process ใหม่ | |
| 6.3 | `connector_path` ผิด → กดปุ่ม | ข้อความให้เปิดเอง, ไม่มี process ใหม่ | |
| 6.4 | Script ไม่มีใน Connector | ข้อความตรงสถานะ | |
| 6.5 | ชื่อ Script ซ้ำ | ข้อความตรงสถานะ | |
| 6.6 | Connector busy | ข้อความตรงสถานะ (ซ้ำกับ 4.3 ได้) | |
| 6.7 | Profile ไม่ตรง | ความหมายเปลี่ยนตาม D23-6 — ตรวจให้ตรง design ไม่ใช่ตาม Round 22 | |

## 7. exe ใหม่ / ความปลอดภัย / ข้อมูล (T98-6,7, T85-6,7)
| # | ขั้นตอน | ผลที่คาดหวัง | ผล |
|---|---|---|---|
| 7.1 | เปิดและ connect ทุก db_type ที่ใช้จริง (จดรายการ): ______ | ได้ทุกชนิด (R4) | |
| 7.2 | เปิดไฟล์ app log | มีแค่ request_id + status ไม่มี credential / SQL | |
| 7.3 | เทียบข้อมูลโปรเจกต์ก่อน/หลัง (Excel/ไฟล์ข้อมูล) | ไม่เปลี่ยน | |
| 7.4 | ตรวจโฟลเดอร์ `dist/DatabaseConnector_2026-12-03/` | ยังอยู่เหมือนเดิม | |
| 7.5 | พิมพ์ SQL ค้างใน editor หลัก แล้วให้ปุ่มสลับ profile | SQL ถูกแทนด้วยของ profile ใหม่ (เหมือนสลับมือ ตรง README — พฤติกรรมที่เลือกคงไว้) | |

## สรุปผล
- ข้อที่ไม่ผ่าน / ข้อสังเกต: ______
- ปิด T98 ได้: ☐ ใช่ ☐ ไม่  |  ปิด T85 ได้ (blocker Connector T3/T4 ผ่านแล้ว?): ☐ ใช่ ☐ ไม่
