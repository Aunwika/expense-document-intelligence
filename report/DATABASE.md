# Database schema

SQLite สำหรับ prototype (SQLAlchemy 2) — ใช้ PostgreSQL ได้โดยเปลี่ยน `DATABASE_URL`

```mermaid
erDiagram
  users ||--o| employees : "profile"
  users ||--o{ receipts : "owns"
  receipts ||--|{ receipt_images : has
  receipts ||--o| extracted_data : has
  receipts ||--o{ validation_results : has
  receipts ||--o{ approval_records : has
  receipts ||--o{ comments : has
  receipts ||--o{ status_history : has
  receipts }o--o| expense_categories : category
  receipts }o--o| receipts : duplicate_of
  users ||--o{ audit_logs : actor
  receipts ||--o{ ai_call_logs : "AI calls"
  company_master {
    string name
    string tax_id
    string address
    string province
  }
```

| ตาราง | หน้าที่ |
|---|---|
| users / employees | บัญชีผู้ใช้ (bcrypt hash) · role = employee / accountant · รหัสพนักงาน |
| company_master | ชื่อ / เลขภาษี / ที่อยู่ / จังหวัด ที่ใช้ตรวจ R2 R3 C1 |
| expense_categories | 4 หมวด + GL Code (ฝ่ายบัญชีกำหนด ระบบไม่สร้างเอง) |
| receipts | สถานะ · ผล AI · หมวด · ข้อมูลลูกค้า · provider/model/tokens/cost/latency · duplicate_of |
| receipt_images | ไฟล์ต้นฉบับ + preview · sha256 · pHash |
| extracted_data | ค่าปัจจุบันทุกฟิลด์ · `ai_values` (ค่าที่ AI อ่านเดิม) · `field_status` · `confidence` · `edited_fields` · raw text |
| validation_results | ผล R1–R8 / C1 / S1 พร้อมเหตุผล |
| approval_records | การตัดสินของฝ่ายบัญชี + เหตุผล |
| comments | ความคิดเห็นสองฝ่าย |
| status_history | Timeline: จาก → ไป · ผู้ทำ · เวลา · หมายเหตุ |
| audit_logs | ทุกการกระทำ: login, upload, upload ที่ถูกปฏิเสธ, edit (old/new), status, export, ตั้งค่า |
| ai_call_logs | ทุกการเรียก AI → รายงานต้นทุน/latency |
