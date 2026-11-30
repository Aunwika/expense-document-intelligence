"""Demo data for presenting the dashboard (6 months of fictional expense claims).

    .venv/bin/python demo/seed_demo_data.py            # → storage/demo.db  (copy of storage/app.db + demo claims)
    cd backend && DATABASE_URL=sqlite:///../storage/demo.db RECEIPT_MAX_AGE_DAYS=730 ../.venv/bin/uvicorn app.main:app --port 8000

* Never touches storage/app.db: it copies it to storage/demo.db and adds claims there (--empty: no copy, demo claims only).
* Every demo claim is marked is_mock=True (the document page shows "ข้อมูลจำลอง"), sellers are fictional "(ตัวอย่าง)",
  and each image carries a "ข้อมูลตัวอย่าง" stamp. Re-run with --fresh to start over.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

SELLERS = {
    "mobility": [("บริษัท แท็กซี่สะดวก (ตัวอย่าง) จำกัด", 120, 650), ("การเดินรถด่วน (ตัวอย่าง)", 45, 160),
                 ("บริษัท น้ำมันไทยดี (ตัวอย่าง) จำกัด", 800, 2200), ("สายการบินสบาย (ตัวอย่าง)", 1500, 4200)],
    "client_entertainment": [("ร้านอาหาร บ้านสวนริมน้ำ (ตัวอย่าง)", 1200, 6500), ("ภัตตาคาร ทองคำ (ตัวอย่าง) จำกัด", 2500, 9800),
                             ("คาเฟ่ กาแฟดี (ตัวอย่าง)", 180, 900)],
    "accommodation": [("โรงแรม ริเวอร์วิว (ตัวอย่าง) จำกัด", 1800, 5600), ("โรงแรม ภูเขาเขียว (ตัวอย่าง)", 1200, 4200)],
    "office_comm": [("บริษัท เครื่องเขียนดี (ตัวอย่าง) จำกัด", 250, 3800), ("บริษัท ส่งด่วนทันใจ (ตัวอย่าง) จำกัด", 60, 480),
                    ("บริษัท มือถือเน็ตแรง (ตัวอย่าง) จำกัด", 499, 1290)],
}
ADDRESSES = ["88/8 ถนนสุขุมวิท แขวงคลองเตย เขตคลองเตย กรุงเทพมหานคร 10110", "12 ถนนนิมมานเหมินท์ ตำบลสุเทพ อำเภอเมือง เชียงใหม่ 50200",
             "45 ถนนมิตรภาพ ตำบลในเมือง อำเภอเมือง ขอนแก่น 40000", "199 ถนนพหลโยธิน แขวงจตุจักร เขตจตุจักร กรุงเทพมหานคร 10900"]
CAT_WEIGHT = {"mobility": 38, "client_entertainment": 24, "accommodation": 14, "office_comm": 24}
MONTH_VOLUME = [9, 11, 12, 14, 15, 17]  # Jun → Nov 2026: a growing adoption curve
TODAY = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)
# reasons an accountant could give for a document whose data checks out (policy, not data errors)
REASONS_CORRECTION = {"client_entertainment": "กรุณาแนบรายชื่อผู้เข้าร่วมเลี้ยงรับรองในหมายเหตุ",
                      "mobility": "กรุณาระบุจุดเริ่มต้น ปลายทาง และวัตถุประสงค์การเดินทางในหมายเหตุ",
                      "accommodation": "กรุณาระบุชื่องานหรือลูกค้าที่ไปพบในหมายเหตุ",
                      "office_comm": "กรุณาระบุว่าซื้อใช้สำหรับงานหรือโครงการใดในหมายเหตุ"}
REASONS_REJECT = ["เกินวงเงินที่บริษัทกำหนดสำหรับหมวดนี้", "เป็นค่าใช้จ่ายส่วนตัว ไม่เกี่ยวกับงานของบริษัท"]


def tax_id(rnd: random.Random) -> str:
    first = "0105" + "".join(str(rnd.randint(0, 9)) for _ in range(8))
    s = sum(int(first[i]) * (13 - i) for i in range(12))
    return first + str((11 - s % 11) % 10)


def render_images(jobs: list[tuple[Path, dict]]) -> None:
    """Fictional receipts rendered with a real browser so Thai text shapes correctly."""
    from playwright.sync_api import sync_playwright
    css = ("body{margin:0;background:#fff;font-family:'Sarabun','Thonburi',sans-serif;color:#222}"
           ".p{width:380px;padding:26px 24px;position:relative}.c{text-align:center}h1{font-size:19px;margin:0}"
           ".s{font-size:12.5px;line-height:1.55;color:#444}table{width:100%;border-collapse:collapse;font-size:13px;margin-top:10px}"
           "td{padding:4px 0;border-bottom:1px dotted #bbb}.n{text-align:right}.t td{font-weight:700;font-size:15px;border:none;padding-top:8px}"
           ".wm{position:absolute;inset:0;display:grid;place-items:center;color:rgba(11,127,96,.13);font:700 34px sans-serif;transform:rotate(-24deg)}"
           ".foot{margin-top:14px;font-size:11px;color:#0B7F60;text-align:center;border-top:1px dashed #ccc;padding-top:8px}")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(device_scale_factor=1.6)
        for path, d in jobs:
            rows = "".join(f"<tr><td>{it['description']}</td><td class='n'>{it['amount']:,.2f}</td></tr>" for it in d["items"])
            html = (f"<!doctype html><meta charset='utf-8'><style>{css}</style><div class='p'><div class='c'><h1>{d['seller']}</h1>"
                    f"<div class='s'>{d['addr'] + '<br>' if d['addr'] else ''}เลขประจำตัวผู้เสียภาษี {d['tax_id']}<br>ใบเสร็จรับเงิน / ใบกำกับภาษี</div></div>"
                    f"<div class='s' style='margin-top:10px'>เลขที่ {d['no']}<br>วันที่ {d['date_th']}</div><table>{rows}"
                    f"<tr><td>ยอดก่อนภาษี</td><td class='n'>{d['sub']:,.2f}</td></tr><tr><td>ภาษีมูลค่าเพิ่ม 7%</td><td class='n'>{d['vat']:,.2f}</td></tr>"
                    f"<tr class='t'><td>รวมทั้งสิ้น</td><td class='n'>{d['total']:,.2f}</td></tr></table>"
                    f"<div class='foot'>ข้อมูลตัวอย่างสำหรับสาธิตระบบ · ไม่ใช่ใบเสร็จจริง</div><div class='wm'>ข้อมูลตัวอย่าง</div></div>")
            pg.set_content(html)
            pg.locator(".p").screenshot(path=str(path))
        b.close()


TH_MONTH = ["", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "storage" / "demo.db"))
    ap.add_argument("--fresh", action="store_true", help="re-copy storage/app.db before adding demo claims")
    ap.add_argument("--empty", action="store_true", help="start from an empty database (only users, company and demo claims)")
    args = ap.parse_args()
    db_path = Path(args.db)
    if args.empty:
        db_path.unlink(missing_ok=True)
        shutil.rmtree(ROOT / "storage" / "uploads" / "demo" / db_path.stem, ignore_errors=True)
    elif args.fresh or not db_path.exists():
        shutil.copyfile(ROOT / "storage" / "app.db", db_path)
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    from sqlalchemy import select
    from app.core import config, db
    config.reset_settings_cache()
    db.reset_engine()
    db.init_db()
    from app.seed import seed
    seed()                                   # users, company and categories (no-op when already present)
    from app.core.db import ApprovalRecord, ExtractedData, Receipt, ReceiptImage, StatusHistory, User
    from app import services

    rnd = random.Random(2569)
    S = db._SessionLocal() if db._SessionLocal else None
    if S is None:
        db.get_engine()
        S = db._SessionLocal()
    if S.scalar(select(Receipt).where(Receipt.provider == "demo-seed")):
        print("demo claims already present — use --fresh to rebuild"); return
    emps = S.scalars(select(User).where(User.role == "employee")).all()
    acc = S.scalar(select(User).where(User.role == "accountant"))
    img_dir = ROOT / "storage" / "uploads" / "demo" / db_path.stem   # one folder per database, so two demo DBs never share files
    img_dir.mkdir(parents=True, exist_ok=True)
    jobs, made = [], 0
    for mi, volume in enumerate(MONTH_VOLUME):
        month = 6 + mi
        for k in range(volume):
            cat = rnd.choices(list(CAT_WEIGHT), weights=list(CAT_WEIGHT.values()))[0]
            seller, lo, hi = rnd.choice(SELLERS[cat])
            total = round(rnd.uniform(lo, hi) / 1.07, 2) * 1.07
            sub = round(total / 1.07, 2); vat = round(sub * 0.07, 2); total = round(sub + vat, 2)
            day = rnd.randint(1, 28 if month != 11 else 27)
            inv_date = datetime(2026, month, day, tzinfo=timezone.utc)
            created = inv_date + timedelta(days=rnd.randint(0, 4), hours=rnd.randint(1, 9))
            submitted = created + timedelta(hours=rnd.randint(1, 30))
            recent = month == 11 and day >= 18
            owner = rnd.choice(emps)
            no = f"RC{month:02d}{day:02d}-{rnd.randint(1000, 9999)}"
            items = [{"description": {"mobility": "ค่าบริการเดินทาง", "client_entertainment": "ค่าอาหารและเครื่องดื่ม",
                                      "accommodation": "ค่าห้องพัก", "office_comm": "สินค้าและบริการสำนักงาน"}[cat], "amount": sub}]
            tid = tax_id(rnd)
            addr = rnd.choice(ADDRESSES) if rnd.random() < 0.8 else None   # some small shops print no address → a genuine "review"
            present = {"document_type", "invoice_number", "invoice_date", "seller_name", "seller_tax_id", "subtotal", "vat_amount", "total_amount", "payment_status"}
            if addr:
                present.add("seller_address")
            keys = ["document_type", "invoice_number", "invoice_date", "seller_name", "seller_tax_id", "seller_address", "seller_phone",
                    "buyer_name", "buyer_tax_id", "buyer_address", "subtotal", "vat_amount", "total_amount", "payment_status"]
            r = Receipt(owner_id=owner.id, status="DRAFT", ai_status="PENDING", category=cat, category_source="employee",
                        category_confidence=0.9, provider="demo-seed", model=None, is_mock=True, latency_ms=None,
                        created_at=created, submitted_at=None,
                        client_name="คุณลูกค้า (ตัวอย่าง)" if cat == "client_entertainment" else None,
                        client_company="บริษัท ลูกค้าดี (ตัวอย่าง) จำกัด" if cat == "client_entertainment" else None)
            S.add(r); S.flush()
            r.extracted = ExtractedData(document_type="tax_invoice_receipt", invoice_number=no, invoice_date=inv_date.date().isoformat(),
                                        seller_name=seller, seller_tax_id=tid, seller_address=addr, subtotal=sub, vat_amount=vat, total_amount=total,
                                        payment_status="paid", items=items,
                                        field_status={k: ("present" if k in present else "absent") for k in keys},
                                        confidence={k: 0.97 for k in present}, ai_values={}, edited_fields={},
                                        raw_text=f"{seller}\n{addr or ''}\nเลขประจำตัวผู้เสียภาษี {tid}\nเลขที่ {no}\n"
                                                 f"{items[0]['description']} {sub:,.2f}\nภาษีมูลค่าเพิ่ม 7% {vat:,.2f}\nรวมทั้งสิ้น {total:,.2f}")
            img = img_dir / f"demo_{r.id}.png"
            S.add(ReceiptImage(receipt_id=r.id, stored_path=str(img), preview_path=str(img), original_name=f"demo_{r.id}.png",
                               mime_type="image/png", size_bytes=0, sha256=hashlib.sha256(str(img).encode()).hexdigest()))
            S.flush(); S.refresh(r)
            services.revalidate(S, r)                       # the real E1–E8 / R1–R8 rules decide, nothing is hand-written
            ai = r.ai_status
            if ai == "FAIL":                                # a failing document can never have been submitted
                status = "DRAFT"
            elif recent:
                status = rnd.choices(["SUBMITTED", "REVIEWING", "NEED_CORRECTION", "APPROVED"], [5, 3, 2, 2])[0]
            elif month >= 10:
                status = rnd.choices(["APPROVED", "REJECTED", "NEED_CORRECTION"], [16, 2, 1])[0]
            else:
                status = rnd.choices(["APPROVED", "REJECTED"], [17, 1])[0]
            r.status = status
            if status != "DRAFT":
                r.submitted_at = submitted
            hist = [(None, "DRAFT", owner.id, "อัปโหลดเอกสาร", created)]
            if status != "DRAFT":
                hist.append(("DRAFT", "SUBMITTED", owner.id, None, submitted))
            t = submitted
            if status not in ("SUBMITTED", "DRAFT"):
                t = submitted + timedelta(hours=rnd.randint(2, 40)); hist.append(("SUBMITTED", "REVIEWING", acc.id, None, t))
            if status in ("APPROVED", "REJECTED", "NEED_CORRECTION"):
                t = t + timedelta(hours=rnd.randint(1, 20))
                note = {"APPROVED": None, "REJECTED": rnd.choice(REASONS_REJECT), "NEED_CORRECTION": REASONS_CORRECTION[cat]}[status]
                if status == "APPROVED" and ai != "PASS":
                    note = "ตรวจกับเอกสารต้นฉบับแล้ว ถูกต้อง"
                hist.append(("REVIEWING", status, acc.id, note, t))
                S.add(ApprovalRecord(receipt_id=r.id, actor_id=acc.id, decision=status, reason=note, created_at=t))
                if status != "NEED_CORRECTION":
                    r.decided_at, r.reviewer_id = t, acc.id
            for f, to, actor, note, at in hist:
                S.add(StatusHistory(receipt_id=r.id, actor_id=actor, from_status=f, to_status=to, note=note, created_at=at))
            jobs.append((img, {"seller": seller, "tax_id": tid, "addr": addr, "no": no, "date_th": f"{day} {TH_MONTH[month]} 2569",
                               "items": items, "sub": sub, "vat": vat, "total": total}))
            made += 1
    S.commit()
    render_images(jobs)
    for img in S.scalars(select(ReceiptImage).where(ReceiptImage.original_name.like("demo_%"))).all():
        p = Path(img.stored_path)
        if p.exists():
            img.size_bytes = p.stat().st_size
    S.commit()
    print(f"added {made} demo claims → {db_path}")


if __name__ == "__main__":
    main()
