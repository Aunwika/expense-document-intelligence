"""Seed demo users, company master and expense categories.

Demo credentials (TEST ONLY — change or disable before any real use):
    employee : somying / demo1234     employee : anan / demo1234     employee : pim / demo1234
    accountant: account / demo1234
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select

from .core.config import ROOT_DIR, get_settings
from .core.db import CompanyMaster, Employee, ExpenseCategory, User, init_db, session_scope
from .core.security import hash_password

DEMO_PASSWORD = "demo1234"
USERS = [
    ("somying", "สมหญิง ขายเก่ง", "employee", "EMP001", "Sales"),
    ("anan", "อนันต์ พบลูกค้า", "employee", "EMP002", "Business Development"),
    ("pim", "พิมพ์ชนก เดินทางบ่อย", "employee", "EMP003", "Sales"),
    ("account", "กานดา บัญชีดี", "accountant", None, "Accounting"),
]
CATEGORIES = [
    ("mobility", "ค่าเดินทาง", "Mobility", True, False),
    ("client_entertainment", "ค่ารับรองลูกค้า", "Client Entertainment", True, True),
    ("accommodation", "ค่าที่พักต่างจังหวัด", "Accommodation", True, False),
    ("office_comm", "ค่าสื่อสาร อุปกรณ์สำนักงาน และส่งพัสดุ", "Office, phone & courier", True, False),
    ("not_reimbursable", "ไม่อยู่ในหมวดที่เบิกได้", "Not reimbursable", False, False),
]


def seed(demo_company: bool = True) -> None:
    init_db()
    db = session_scope()
    try:
        for username, name, role, code, dept in USERS:
            if db.scalar(select(User).where(User.username == username)):
                continue
            u = User(username=username, password_hash=hash_password(DEMO_PASSWORD), role=role, full_name=name)
            db.add(u)
            db.flush()
            if code:
                db.add(Employee(user_id=u.id, employee_code=code, department=dept))
        for code, th, en, reimb, client in CATEGORIES:
            if db.get(ExpenseCategory, code) is None:
                # GL codes intentionally empty: set by the accountant in Settings (never invented)
                db.add(ExpenseCategory(code=code, name_th=th, name_en=en, gl_code=None, reimbursable=reimb,
                                       requires_client=client))
        demo = ROOT_DIR / "dataset" / "company.json"
        demo_data = json.loads(demo.read_text(encoding="utf-8")) if demo.exists() else {}
        existing = db.scalar(select(CompanyMaster).limit(1))
        if existing is None:
            s = get_settings()
            data = {"name": s.company_name, "tax_id": s.company_tax_id, "address": s.company_address,
                    "province": s.company_province, "name_en": s.company_name_en}
            if demo_company and not s.company_name and demo_data:  # fictional test company, clearly labelled
                data = {k: demo_data.get(k, "") for k in ("name", "tax_id", "address", "province", "name_en")}
            db.add(CompanyMaster(**data))
        elif not existing.name_en and demo_data and existing.name == demo_data.get("name"):
            existing.name_en = demo_data.get("name_en", "")  # older databases of the demo company
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    print("seeded")
