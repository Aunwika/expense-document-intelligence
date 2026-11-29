"""REST API. Every endpoint enforces role + ownership on the server (never only in the UI)."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.db import (AICallLog, ApprovalRecord, AuditLog, Comment, CompanyMaster, ExpenseCategory, ExtractedData,
                       Receipt, User, get_db)
from ..core.security import (create_token, get_current_user, require_accountant, require_employee,
                             verify_password)
from ..pipeline.rules import CATEGORY_LABELS
from ..pipeline.thai import digits_only
from .. import services as svc
from .serializers import receipt_detail, receipt_summary, user_dict

router = APIRouter(prefix="/api")


# ================================================================== auth / system
@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == form.username.strip()))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        svc.audit(db, None, "login_failed", "user", None, None, {"username": form.username[:64]})
        db.commit()
        raise HTTPException(401, "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
    svc.audit(db, user, "login", "user", user.id)
    db.commit()
    return {"access_token": create_token(user), "token_type": "bearer", "user": user_dict(user)}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return user_dict(user)


@router.get("/system/info")
def system_info(user: User = Depends(get_current_user)):
    s = get_settings()
    return {"extractor": s.extractor, "is_mock": s.extractor == "mock",
            "model": {"ollama": s.ollama_model, "tesseract": "tesseract"}.get(s.extractor),
            "max_upload_mb": s.max_upload_mb}


# ================================================================== helpers
def get_receipt_for(db: Session, rid: int, user: User) -> Receipt:
    r = db.get(Receipt, rid)
    if r is None:
        raise HTTPException(404, "ไม่พบเอกสาร")
    if user.role == "employee" and r.owner_id != user.id:
        raise HTTPException(404, "ไม่พบเอกสาร")  # do not reveal other employees' documents exist
    return r


def apply_filters(stmt, user: User, status: Optional[str], employee_id: Optional[int], category: Optional[str],
                  date_from: Optional[date], date_to: Optional[date], q: Optional[str], ai_status: Optional[str] = None):
    if user.role == "employee":
        stmt = stmt.where(Receipt.owner_id == user.id)
    elif employee_id:
        stmt = stmt.where(Receipt.owner_id == employee_id)
    if user.role == "accountant":
        stmt = stmt.where(Receipt.status != "DRAFT")  # drafts are private until submitted
    if status:
        stmt = stmt.where(Receipt.status.in_(status.split(",")))
    if ai_status:
        stmt = stmt.where(Receipt.ai_status == ai_status)
    if category:
        stmt = stmt.where(Receipt.category == category)
    if date_from:
        stmt = stmt.where(Receipt.created_at >= datetime.combine(date_from, datetime.min.time(), timezone.utc))
    if date_to:
        stmt = stmt.where(Receipt.created_at < datetime.combine(date_to + timedelta(days=1), datetime.min.time(),
                                                                timezone.utc))
    if q and q.strip():
        like = f"%{q.strip()}%"
        # sub-selects keep the main query free of extra joins (sorting joins ExtractedData itself)
        stmt = stmt.where(or_(
            Receipt.id.in_(select(ExtractedData.receipt_id).where(
                or_(ExtractedData.invoice_number.ilike(like), ExtractedData.seller_name.ilike(like)))),
            Receipt.owner_id.in_(select(User.id).where(User.full_name.ilike(like)))))
    return stmt


# ================================================================== receipts
@router.post("/receipts")
async def upload_receipt(file: UploadFile = File(...), user: User = Depends(require_employee),
                         db: Session = Depends(get_db)):
    data = await file.read()
    r, res = svc.process_upload(db, user, file.filename or "upload", data)
    if r is None:
        return {"accepted": False, "quality": res.quality,
                "message": "ภาพยังไม่พร้อมสำหรับการอ่าน กรุณาแก้ไขตามคำแนะนำแล้วอัปโหลดใหม่"}
    return {"accepted": True, "receipt": receipt_detail(r), "warnings": res.output.warnings if res.output else [],
            "timings_ms": res.timings_ms}


@router.get("/receipts")
def list_receipts(status: Optional[str] = None, employee_id: Optional[int] = None, category: Optional[str] = None,
                  ai_status: Optional[str] = None, date_from: Optional[date] = None, date_to: Optional[date] = None,
                  q: Optional[str] = None,
                  sort: Literal["newest", "oldest", "amount_desc", "amount_asc", "submitted_desc", "submitted_asc",
                                "invoice_desc", "invoice_asc"] = "newest",
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    base = apply_filters(select(Receipt), user, status, employee_id, category, date_from, date_to, q, ai_status)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    stmt = base.outerjoin(ExtractedData, ExtractedData.receipt_id == Receipt.id)
    order = {
        "newest": [Receipt.created_at.desc()], "oldest": [Receipt.created_at.asc()],
        "amount_desc": [ExtractedData.total_amount.desc().nulls_last()], "amount_asc": [ExtractedData.total_amount.asc().nulls_last()],
        "submitted_desc": [Receipt.submitted_at.desc().nulls_last()], "submitted_asc": [Receipt.submitted_at.asc().nulls_last()],
        "invoice_desc": [ExtractedData.invoice_date.desc().nulls_last()], "invoice_asc": [ExtractedData.invoice_date.asc().nulls_last()],
    }
    stmt = stmt.order_by(*order[sort], Receipt.id.desc())
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "page_size": page_size, "items": [receipt_summary(r) for r in rows]}


@router.get("/receipts/{rid}")
def get_receipt(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    if user.role == "accountant" and r.status == "DRAFT":
        raise HTTPException(404, "ไม่พบเอกสาร")
    return receipt_detail(r)


@router.get("/receipts/{rid}/image")
def receipt_image(rid: int, original: bool = False, download: bool = False, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    if not r.images:
        raise HTTPException(404, "ไม่พบไฟล์")
    img = r.images[0]
    path = Path(img.stored_path if original else img.preview_path)
    if not path.exists():
        raise HTTPException(404, "ไม่พบไฟล์")
    name = f"receipt_{r.id}{path.suffix}"
    return FileResponse(path, media_type=img.mime_type if original else "image/jpeg",
                        filename=name if download else None)


@router.get("/receipts/{rid}/duplicate")
def duplicate_info(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Summary of the earlier record this one may duplicate (limited data across employees)."""
    r = get_receipt_for(db, rid, user)
    if not r.duplicate_of_id:
        return None
    o = db.get(Receipt, r.duplicate_of_id)
    if o is None:
        return None
    ed = o.extracted
    same_owner = o.owner_id == user.id or user.role == "accountant"
    return {"id": o.id if same_owner else None, "status_th": svc.STATUS_TH.get(o.status),
            "created_at": o.created_at.isoformat(), "owner": o.owner.full_name if same_owner else "พนักงานคนอื่น",
            "seller_name": ed.seller_name if ed else None, "invoice_number": ed.invoice_number if ed else None,
            "invoice_date": ed.invoice_date if ed else None, "total_amount": ed.total_amount if ed else None}


class ReceiptEdit(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    category: Optional[Literal["mobility", "client_entertainment", "accommodation", "office_comm", "not_reimbursable"]] = None
    client_name: Optional[str] = None
    client_company: Optional[str] = None
    note: Optional[str] = None


@router.patch("/receipts/{rid}")
def edit_receipt(rid: int, body: ReceiptEdit, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    allowed = svc.EDITABLE_BY_EMPLOYEE if user.role == "employee" else svc.EDITABLE_BY_ACCOUNTANT
    if r.status not in allowed:
        raise HTTPException(409, f"แก้ไขไม่ได้ในสถานะ \"{svc.STATUS_TH.get(r.status)}\"")
    meta = body.model_dump(exclude={"fields"}, exclude_unset=True)
    svc.apply_edits(db, r, user, body.fields, meta)
    db.commit()
    db.refresh(r)
    return receipt_detail(r)


@router.delete("/receipts/{rid}")
def delete_receipt(rid: int, user: User = Depends(require_employee), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    if r.status != "DRAFT":
        raise HTTPException(409, "ลบได้เฉพาะฉบับร่างที่ยังไม่ได้ส่ง")
    for img in r.images:
        for p in (img.stored_path, img.preview_path):
            Path(p).unlink(missing_ok=True)
    svc.audit(db, user, "delete_draft", "receipt", r.id, {"status": r.status}, None)
    for other in db.scalars(select(Receipt).where(Receipt.duplicate_of_id == r.id)):
        other.duplicate_of_id = None
    # keep AI cost/latency logs for the A6 report, but detach them from the deleted draft
    for log in db.scalars(select(AICallLog).where(AICallLog.receipt_id == r.id)):
        log.receipt_id = None
    for ap in db.scalars(select(ApprovalRecord).where(ApprovalRecord.receipt_id == r.id)):
        db.delete(ap)
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.post("/receipts/{rid}/submit")
def submit_receipt(rid: int, user: User = Depends(require_employee), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    if r.status not in svc.EDITABLE_BY_EMPLOYEE:  # idempotent guard against double submit
        raise HTTPException(409, "เอกสารนี้ถูกส่งไปแล้ว")
    svc.revalidate(db, r)  # never trust a stale result (another upload may have arrived)
    blockers = svc.submit_blockers(r)
    if blockers:
        db.commit()
        raise HTTPException(422, {"message": "ยังส่งไม่ได้ กรุณาแก้ไขรายการต่อไปนี้", "reasons": blockers})
    r.submitted_at = svc.now()
    svc.change_status(db, r, "SUBMITTED", user, "พนักงานยืนยันส่งเอกสาร")
    db.commit()
    db.refresh(r)
    return receipt_detail(r)


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.post("/receipts/{rid}/comments")
def add_comment(rid: int, body: CommentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    db.add(Comment(receipt_id=r.id, author_id=user.id, body=body.body.strip()))
    svc.audit(db, user, "comment", "receipt", r.id, None, {"body": body.body.strip()[:500]})
    db.commit()
    db.refresh(r)
    return receipt_detail(r)


@router.post("/receipts/{rid}/receive")
def receive_receipt(rid: int, user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    r = get_receipt_for(db, rid, user)
    if r.status != "SUBMITTED":
        raise HTTPException(409, "รับเรื่องได้เฉพาะเอกสารที่ส่งแล้ว")
    r.reviewer_id = user.id
    svc.change_status(db, r, "REVIEWING", user, "ฝ่ายบัญชีรับเรื่องแล้ว")
    db.commit()
    db.refresh(r)
    return receipt_detail(r)


class DecisionIn(BaseModel):
    decision: Literal["APPROVED", "REJECTED", "NEED_CORRECTION"]
    reason: Optional[str] = None


@router.post("/receipts/{rid}/decision")
def decide(rid: int, body: DecisionIn, user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    """Only a human accountant can approve — the AI never decides payment."""
    r = get_receipt_for(db, rid, user)
    if r.status not in ("SUBMITTED", "REVIEWING"):
        raise HTTPException(409, "ตัดสินได้เฉพาะเอกสารที่ส่งแล้วหรือกำลังตรวจสอบ")
    reason = (body.reason or "").strip()
    if body.decision in ("REJECTED", "NEED_CORRECTION") and not reason:
        raise HTTPException(422, "กรุณาระบุเหตุผล")
    if body.decision == "APPROVED" and r.ai_status != "PASS" and not reason:
        raise HTTPException(422, "ผลตรวจ AI ยังไม่ผ่านทุกข้อ — ต้องระบุเหตุผลประกอบการอนุมัติ")
    r.reviewer_id = user.id
    if body.decision != "NEED_CORRECTION":
        r.decided_at = svc.now()
    db.add(ApprovalRecord(receipt_id=r.id, actor_id=user.id, decision=body.decision, reason=reason or None))
    svc.change_status(db, r, body.decision, user, reason or None)
    db.commit()
    db.refresh(r)
    return receipt_detail(r)


@router.get("/receipts/{rid}/audit")
def receipt_audit(rid: int, user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    get_receipt_for(db, rid, user)
    logs = db.scalars(select(AuditLog).where(AuditLog.entity == "receipt", AuditLog.entity_id == rid)
                      .order_by(AuditLog.id)).all()
    return [{"id": a.id, "at": a.created_at.isoformat(), "actor": a.actor.full_name if a.actor else "ระบบ",
             "action": a.action, "old": a.old_value, "new": a.new_value, "note": a.note} for a in logs]


# ================================================================== dashboards
@router.get("/me/summary")
def my_summary(user: User = Depends(require_employee), db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Receipt.status, func.count()).where(Receipt.owner_id == user.id)
                             .group_by(Receipt.status)).all())
    recent = db.scalars(select(Receipt).where(Receipt.owner_id == user.id).order_by(Receipt.created_at.desc())
                        .limit(5)).all()
    approved_total = db.scalar(select(func.coalesce(func.sum(ExtractedData.total_amount), 0))
                               .join(Receipt, Receipt.id == ExtractedData.receipt_id)
                               .where(Receipt.owner_id == user.id, Receipt.status == "APPROVED"))
    return {"counts": {s: counts.get(s, 0) for s in svc.STATUS_TH}, "total": sum(counts.values()),
            "approved_amount": approved_total, "recent": [receipt_summary(r) for r in recent]}


@router.get("/dashboard")
def dashboard(employee_id: Optional[int] = None, category: Optional[str] = None, date_from: Optional[date] = None,
              date_to: Optional[date] = None, status: Optional[str] = None,
              user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    rows = db.scalars(apply_filters(select(Receipt), user, status, employee_id, category, date_from, date_to, None)).all()
    counts = Counter(r.status for r in rows)
    daily: dict[str, int] = defaultdict(int)
    monthly: dict[str, dict[str, float]] = defaultdict(lambda: {"count": 0, "amount": 0.0})
    by_cat: dict[str, dict[str, float]] = defaultdict(lambda: {"count": 0, "amount": 0.0})
    ai = Counter(r.ai_status for r in rows)
    for r in rows:
        when = r.submitted_at or r.created_at
        daily[when.date().isoformat()] += 1
        m = monthly[when.strftime("%Y-%m")]
        amt = (r.extracted.total_amount or 0.0) if r.extracted else 0.0
        m["count"] += 1
        m["amount"] += amt
        c = by_cat[r.category or "unknown"]
        c["count"] += 1
        c["amount"] += amt
    pending = sorted([r for r in rows if r.status in ("SUBMITTED", "REVIEWING")], key=lambda r: r.submitted_at or r.created_at)
    return {
        "counts": {s: counts.get(s, 0) for s in svc.STATUS_TH if s != "DRAFT"}, "total": len(rows),
        "ai_status": dict(ai),
        "daily": [{"date": k, "count": v} for k, v in sorted(daily.items())][-30:],
        "monthly": [{"month": k, **v} for k, v in sorted(monthly.items())],
        "by_category": [{"category": k, "label": CATEGORY_LABELS.get(k, k), **v} for k, v in by_cat.items()],
        "pending": [receipt_summary(r) for r in pending[:8]],
    }


@router.get("/metrics/ai")
def ai_metrics(user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    logs = db.scalars(select(AICallLog)).all()
    ok = [l for l in logs if l.ok]
    lat = sorted(l.latency_ms for l in ok)
    cost = [l.cost_usd for l in ok if l.cost_usd is not None]

    def pct(p):
        return round(lat[min(len(lat) - 1, int(round(p * (len(lat) - 1))))], 1) if lat else None
    return {"calls": len(logs), "ok": len(ok), "errors": len(logs) - len(ok),
            "providers": dict(Counter(f"{l.provider}:{l.model}" if l.model else l.provider for l in logs)),
            "latency_p50_ms": pct(0.5), "latency_p95_ms": pct(0.95),
            "avg_cost_usd": round(sum(cost) / len(cost), 5) if cost else None,
            "total_cost_usd": round(sum(cost), 4) if cost else 0.0,
            "median_input_tokens": median([l.input_tokens for l in ok if l.input_tokens]) if any(l.input_tokens for l in ok) else None}


@router.get("/employees")
def employees(user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    return [user_dict(u) for u in db.scalars(select(User).where(User.role == "employee").order_by(User.full_name))]


# ================================================================== master data
class CompanyIn(BaseModel):
    name: str = ""
    name_en: str = ""
    tax_id: str
    address: str = ""
    province: str = ""


@router.get("/company")
def get_company(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.scalar(select(CompanyMaster).limit(1))
    return {"name": c.name, "name_en": c.name_en or "", "tax_id": c.tax_id, "address": c.address,
            "province": c.province} if c else None


@router.put("/company")
def put_company(body: CompanyIn, user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    tax = digits_only(body.tax_id)
    if len(tax) != 13:
        raise HTTPException(422, "เลขผู้เสียภาษีต้องมี 13 หลัก")
    c = db.scalar(select(CompanyMaster).limit(1)) or CompanyMaster(tax_id=tax)
    old = {"name": c.name, "name_en": c.name_en, "tax_id": c.tax_id, "address": c.address, "province": c.province}
    c.name, c.tax_id, c.address, c.province = body.name.strip(), tax, body.address.strip(), body.province.strip()
    c.name_en = body.name_en.strip()
    db.add(c)
    svc.audit(db, user, "update_company", "company_master", c.id, old, body.model_dump() | {"tax_id": tax})
    db.commit()
    return get_company(user, db)


@router.get("/categories")
def categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"code": c.code, "name_th": c.name_th, "name_en": c.name_en, "gl_code": c.gl_code,
             "reimbursable": c.reimbursable, "requires_client": c.requires_client}
            for c in db.scalars(select(ExpenseCategory).order_by(ExpenseCategory.code))]


class GLIn(BaseModel):
    gl_code: Optional[str] = Field(None, max_length=40)


@router.put("/categories/{code}")
def set_gl(code: str, body: GLIn, user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    c = db.get(ExpenseCategory, code)
    if c is None:
        raise HTTPException(404, "ไม่พบหมวด")
    old = c.gl_code
    c.gl_code = (body.gl_code or "").strip() or None
    svc.audit(db, user, "update_gl_code", "expense_category", None, {"code": code, "gl_code": old},
              {"code": code, "gl_code": c.gl_code})
    db.commit()
    return categories(user, db)


@router.get("/audit-logs")
def audit_logs(limit: int = Query(100, le=500), user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return [{"id": a.id, "at": a.created_at.isoformat(), "actor": a.actor.full_name if a.actor else "ระบบ",
             "action": a.action, "entity": a.entity, "entity_id": a.entity_id, "old": a.old_value, "new": a.new_value,
             "note": a.note} for a in logs]


# ================================================================== exports
def export_rows(db: Session, user: User, status, employee_id, category, date_from, date_to) -> list[Receipt]:
    stmt = apply_filters(select(Receipt), user, status, employee_id, category, date_from, date_to, None)
    return db.scalars(stmt.order_by(Receipt.id)).all()


def _flat(r: Receipt, gl: dict[str, Optional[str]]) -> dict[str, Any]:
    ed = r.extracted
    g = lambda k: getattr(ed, k) if ed else None  # noqa: E731
    return {
        "document_id": r.id, "employee": r.owner.full_name,
        "employee_code": r.owner.employee.employee_code if r.owner.employee else None,
        "status": r.status, "ai_status": r.ai_status,
        "submitted_at": r.submitted_at.strftime("%Y-%m-%d %H:%M") if r.submitted_at else None,
        "invoice_date": g("invoice_date"), "invoice_number": g("invoice_number"), "document_type": g("document_type"),
        "seller_name": g("seller_name"), "seller_tax_id": g("seller_tax_id"), "seller_address": g("seller_address"),
        "buyer_tax_id": g("buyer_tax_id"), "category": r.category,
        "category_label": CATEGORY_LABELS.get(r.category or "unknown"),
        "gl_code": gl.get(r.category or "") or "ยังไม่กำหนด", "client_name": r.client_name,
        "client_company": r.client_company, "subtotal": g("subtotal"), "vat_amount": g("vat_amount"),
        "total_amount": g("total_amount"), "edited_fields": ", ".join(sorted((ed.edited_fields or {}).keys())) if ed else "",
        "is_mock": r.is_mock,
    }


def _filters(status: Optional[str] = "APPROVED", employee_id: Optional[int] = None, category: Optional[str] = None,
             date_from: Optional[date] = None, date_to: Optional[date] = None):
    return dict(status=status, employee_id=employee_id, category=category, date_from=date_from, date_to=date_to)


@router.get("/export/excel")
def export_excel(f: dict = Depends(_filters), user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    import pandas as pd
    gl = {c.code: c.gl_code for c in db.scalars(select(ExpenseCategory))}
    rows = [_flat(r, gl) for r in export_rows(db, user, **f)]
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        if df.empty:
            pd.DataFrame([{"หมายเหตุ": "ไม่มีข้อมูลตามเงื่อนไขที่เลือก"}]).to_excel(xw, sheet_name="ยอดจ่ายรายคน", index=False)
        else:
            s1 = (df.groupby(["employee_code", "employee"], dropna=False)
                  .agg(จำนวนรายการ=("document_id", "count"), ยอดก่อนVAT=("subtotal", "sum"), VAT=("vat_amount", "sum"),
                       ยอดรวมสุทธิ=("total_amount", "sum")).reset_index())
            s1.rename(columns={"employee_code": "รหัสพนักงาน", "employee": "ชื่อพนักงาน"}).to_excel(
                xw, sheet_name="ยอดจ่ายรายคน", index=False)
            s2 = df[["document_id", "employee", "invoice_date", "invoice_number", "seller_name", "category_label", "gl_code",
                     "client_name", "client_company", "total_amount", "status", "ai_status", "edited_fields"]]
            s2.rename(columns={"document_id": "เลขที่เอกสาร", "employee": "พนักงาน", "invoice_date": "วันที่ใบกำกับ",
                               "invoice_number": "เลขที่ใบกำกับ", "seller_name": "ผู้ขาย", "category_label": "หมวด",
                               "gl_code": "GL Code", "client_name": "ชื่อลูกค้า", "client_company": "บริษัทลูกค้า",
                               "total_amount": "ยอดรวมสุทธิ", "status": "สถานะ", "ai_status": "ผลการตรวจสอบ",
                               "edited_fields": "ฟิลด์ที่แก้ด้วยมือ"}).to_excel(xw, sheet_name="รายการและGL", index=False)
            s3 = df[["invoice_date", "invoice_number", "seller_name", "seller_tax_id", "seller_address", "subtotal",
                     "vat_amount", "total_amount", "document_type"]]
            s3.rename(columns={"invoice_date": "วันที่", "invoice_number": "เลขที่ใบกำกับภาษี", "seller_name": "ชื่อผู้ขาย",
                               "seller_tax_id": "เลขผู้เสียภาษีผู้ขาย", "seller_address": "ที่อยู่ผู้ขาย",
                               "subtotal": "มูลค่าสินค้า/บริการ", "vat_amount": "ภาษีซื้อ", "total_amount": "ยอดรวม",
                               "document_type": "ประเภทเอกสาร"}).to_excel(xw, sheet_name="ภาษีซื้อ", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(48, max(10, width + 2))
    svc.audit(db, user, "export_excel", "export", None, None, {"rows": len(rows), **{k: str(v) for k, v in f.items()}})
    db.commit()
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename=expense_export.xlsx"})


@router.get("/export/csv")
def export_csv(f: dict = Depends(_filters), user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    gl = {c.code: c.gl_code for c in db.scalars(select(ExpenseCategory))}
    rows = [_flat(r, gl) for r in export_rows(db, user, **f)]
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    svc.audit(db, user, "export_csv", "export", None, None, {"rows": len(rows)})
    db.commit()
    return Response(("﻿" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=expense_export.csv"})


@router.get("/export/json")
def export_json(f: dict = Depends(_filters), user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    gl = {c.code: c.gl_code for c in db.scalars(select(ExpenseCategory))}
    rows = [_flat(r, gl) for r in export_rows(db, user, **f)]
    svc.audit(db, user, "export_json", "export", None, None, {"rows": len(rows)})
    db.commit()
    return Response(json.dumps(rows, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": "attachment; filename=expense_export.json"})


@router.get("/export/images.zip")
def export_zip(f: dict = Depends(_filters), user: User = Depends(require_accountant), db: Session = Depends(get_db)):
    rows = export_rows(db, user, **f)
    buf = io.BytesIO()
    manifest = io.StringIO()
    w = csv.writer(manifest)
    w.writerow(["file_name", "document_id", "employee", "invoice_date", "invoice_number", "seller_name", "total_amount",
                "status", "original_name"])
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for r in rows:
            for img in r.images:
                p = Path(img.stored_path)
                if not p.exists():
                    continue
                ed = r.extracted
                emp = (r.owner.employee.employee_code if r.owner.employee else str(r.owner_id))
                name = f"{(ed.invoice_date if ed and ed.invoice_date else 'nodate')}_{emp}_DOC{r.id:05d}{p.suffix}"
                z.write(p, f"receipts/{name}")
                w.writerow([name, r.id, r.owner.full_name, ed.invoice_date if ed else "", ed.invoice_number if ed else "",
                            ed.seller_name if ed else "", ed.total_amount if ed else "", r.status, img.original_name])
        z.writestr("manifest.csv", "﻿" + manifest.getvalue())
    svc.audit(db, user, "export_zip", "export", None, None, {"rows": len(rows)})
    db.commit()
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": "attachment; filename=receipt_images.zip"})
