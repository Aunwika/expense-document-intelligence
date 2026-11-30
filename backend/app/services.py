"""Business logic shared by API routes: persisting pipeline results, re-validation, audit, status changes."""
from __future__ import annotations

import io
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from .core.config import get_settings
from .core.db import (AICallLog, AuditLog, CompanyMaster, ExtractedData, Receipt, ReceiptImage, StatusHistory, User,
                      ValidationResult)
from .pipeline import quality as q
from .pipeline.duplicates import Fingerprint, dedup_key
from .pipeline.extractors import build_extractor
from .pipeline.rules import Company, overall_status
from .pipeline.learned import COARSE, FINE_TH
from .pipeline.expense import ClaimContext
from .pipeline.run import PipelineResult, decision, evaluate, process_document
from .pipeline.schema import KEY_FIELDS

STATUS_TH = {
    "DRAFT": "ฉบับร่าง", "SUBMITTED": "รอตรวจสอบ", "REVIEWING": "กำลังตรวจสอบ",
    "NEED_CORRECTION": "ต้องแก้ไข", "APPROVED": "อนุมัติแล้ว", "REJECTED": "ไม่อนุมัติ",
}
EDITABLE_BY_EMPLOYEE = {"DRAFT", "NEED_CORRECTION"}
EDITABLE_BY_ACCOUNTANT = {"SUBMITTED", "REVIEWING"}
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
_extractor = None


def get_extractor():
    global _extractor
    if _extractor is None:
        s = get_settings()
        _extractor = build_extractor(s.extractor, s.ollama_model, s.ollama_url)
    return _extractor


def reset_extractor() -> None:
    global _extractor
    _extractor = None


def audit(db: Session, actor: Optional[User], action: str, entity: str, entity_id: Optional[int],
          old: Any = None, new: Any = None, note: Optional[str] = None) -> None:
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity=entity, entity_id=entity_id,
                    old_value=old, new_value=new, note=note))


def change_status(db: Session, r: Receipt, to: str, actor: Optional[User], note: Optional[str] = None) -> None:
    frm = r.status
    r.status = to
    db.add(StatusHistory(receipt_id=r.id, actor_id=actor.id if actor else None, from_status=frm, to_status=to,
                         note=note))
    audit(db, actor, "status_change", "receipt", r.id, {"status": frm}, {"status": to}, note)


def company_rules(db: Session) -> Company:
    c = db.scalar(select(CompanyMaster).limit(1))
    if c is None:
        s = get_settings()
        return Company(s.company_tax_id, s.company_name, s.company_address, s.company_province, s.company_name_en)
    return Company(c.tax_id, c.name, c.address, c.province, c.name_en or "")


def fingerprints(db: Session, exclude_id: Optional[int] = None) -> list[Fingerprint]:
    rows = db.execute(
        select(Receipt.id, ReceiptImage.sha256, ReceiptImage.phash, ExtractedData.seller_tax_id,
               ExtractedData.invoice_number, ExtractedData.invoice_date, ExtractedData.total_amount)
        .join(ReceiptImage, ReceiptImage.receipt_id == Receipt.id)
        .outerjoin(ExtractedData, ExtractedData.receipt_id == Receipt.id)
    ).all()
    return [Fingerprint(*row) for row in rows if row[0] != exclude_id]


# ------------------------------------------------------------------ upload
def validate_upload(filename: str, data: bytes) -> str:
    ext = Path(filename or "").suffix.lower()
    max_b = get_settings().max_upload_mb * 1024 * 1024
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, "รองรับเฉพาะไฟล์ JPG, PNG, WEBP หรือ PDF")
    if len(data) == 0:
        raise HTTPException(400, "ไฟล์ว่างเปล่า")
    if len(data) > max_b:
        raise HTTPException(413, f"ไฟล์ใหญ่เกิน {get_settings().max_upload_mb} MB")
    if ext == ".pdf":
        if not data.startswith(b"%PDF"):
            raise HTTPException(415, "ไฟล์ PDF ไม่ถูกต้อง")
        return "application/pdf"
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
            fmt = (im.format or "").upper()
    except Exception:
        raise HTTPException(415, "ไฟล์รูปภาพเสียหรือไม่ใช่รูปภาพ")
    if fmt not in ("JPEG", "PNG", "WEBP", "MPO"):
        raise HTTPException(415, "รูปแบบรูปภาพไม่รองรับ")
    return {"PNG": "image/png", "WEBP": "image/webp"}.get(fmt, "image/jpeg")


def store_upload(filename: str, data: bytes) -> tuple[Path, Path]:
    root = get_settings().storage_path
    (root / "uploads").mkdir(exist_ok=True)
    (root / "previews").mkdir(exist_ok=True)
    uid = uuid.uuid4().hex
    original = root / "uploads" / f"{uid}{Path(filename).suffix.lower()}"
    original.write_bytes(data)
    rgb, _ = q.load_document(original)
    pil = Image.fromarray(rgb)
    pil.thumbnail((2200, 2200))
    preview = root / "previews" / f"{uid}.jpg"
    pil.save(preview, format="JPEG", quality=88)
    return original, preview


def log_ai_call(db: Session, receipt_id: Optional[int], res: PipelineResult) -> None:
    out = res.output
    if out is None and res.stage != "extraction_failed":
        return
    db.add(AICallLog(receipt_id=receipt_id, provider=out.provider if out else get_settings().extractor,
                     model=out.model if out else get_settings().ollama_model, ok=out is not None,
                     latency_ms=res.timings_ms.get("ai", 0.0),
                     input_tokens=out.input_tokens if out else None, output_tokens=out.output_tokens if out else None,
                     cost_usd=out.cost_usd if out else None, error=res.error))


def save_result(db: Session, r: Receipt, res: PipelineResult) -> None:
    out = res.output
    r.quality = res.quality
    r.error = res.error
    if out is not None:
        r.provider, r.model, r.is_mock = out.provider, out.model, out.is_mock
        r.latency_ms, r.input_tokens, r.output_tokens, r.cost_usd = (
            res.timings_ms.get("total"), out.input_tokens, out.output_tokens, out.cost_usd)
        ex = out.extraction
        vals = res.values
        fine = res.fine_category
        if fine:  # learned 15-class model (trained on our data) decides the group; the AI's guess is kept for reference
            r.category = COARSE[fine["category"]]
            r.category_confidence = float(fine["confidence"])
            r.category_reason = f"{FINE_TH[fine['category']]} (โมเดลจัดหมวด) · AI: {ex.category}"
        else:
            r.category = ex.category if ex.category in ("mobility", "client_entertainment", "accommodation",
                                                         "not_reimbursable") else None
            r.category_confidence, r.category_reason = ex.category_confidence, ex.category_reason
        r.category_source = "ai"
        ed = r.extracted or ExtractedData(receipt_id=r.id)
        for k in KEY_FIELDS:
            setattr(ed, k, vals.get(k))
        ed.items = vals.get("items", [])
        ed.field_status, ed.confidence = res.states, res.confidence
        ed.ai_values = {k: vals.get(k) for k in KEY_FIELDS} | {"items": vals.get("items", []),
                                                               "suspicious_instructions": ex.suspicious_instructions,
                                                               "currency": getattr(ex, "currency", "THB"),
                                                               "fine_category": fine, "vat_claimable": res.vat_claimable}
        ed.edited_fields, ed.raw_text = {}, ex.raw_text
        if r.extracted is None:
            db.add(ed)
            r.extracted = ed
    else:
        r.provider = get_settings().extractor
    write_validations(db, r, res.rules, res.duplicate)
    r.ai_status = res.ai_status


def write_validations(db: Session, r: Receipt, rules, dup: dict) -> None:
    for v in list(r.validations):
        db.delete(v)
    r.validations.clear()
    for rr in rules:
        r.validations.append(ValidationResult(rule_code=rr.code, rule_name=rr.name, status=rr.status,
                                              message=rr.message, details=rr.details))
    r.duplicate_of_id = dup.get("match_receipt_id") if dup and dup.get("level") not in (None, "none") else None
    ed = r.extracted
    r.dedup_key = dedup_key(ed.seller_tax_id, ed.invoice_number, ed.invoice_date, ed.total_amount) if ed else None
    r.ai_status = decision(rules) if rules else "REVIEW"


def process_upload(db: Session, user: User, filename: str, data: bytes) -> tuple[Optional[Receipt], PipelineResult]:
    mime = validate_upload(filename, data)
    original, preview = store_upload(filename, data)
    ctx = ClaimContext(employee_name=user.full_name, reference_date=date.today(),
                       max_age_days=get_settings().receipt_max_age_days)
    res = process_document(original, company_rules(db), fingerprints(db), get_extractor(), ctx=ctx)
    if res.stage == "quality_failed":
        audit(db, user, "upload_rejected_quality", "upload", None, None,
              {"file": filename, "issues": [i["code"] for i in res.quality.get("issues", [])]})
        log_ai_call(db, None, res)
        db.commit()
        original.unlink(missing_ok=True)
        preview.unlink(missing_ok=True)
        return None, res
    r = Receipt(owner_id=user.id, status="DRAFT")
    db.add(r)
    db.flush()
    r.images.append(ReceiptImage(stored_path=str(original), preview_path=str(preview), original_name=filename[:300],
                                 mime_type=mime, size_bytes=len(data), sha256=res.sha256, phash=res.phash))
    save_result(db, r, res)
    db.add(StatusHistory(receipt_id=r.id, actor_id=user.id, from_status=None, to_status="DRAFT",
                         note="อัปโหลดและประมวลผลด้วย AI"))
    audit(db, user, "upload", "receipt", r.id, None, {"file": filename, "ai_status": r.ai_status,
                                                       "provider": r.provider, "is_mock": r.is_mock})
    log_ai_call(db, r.id, res)
    db.commit()
    db.refresh(r)
    return r, res


# ------------------------------------------------------------------ edits
def apply_edits(db: Session, r: Receipt, user: User, fields: dict[str, Any], meta: dict[str, Any]) -> None:
    ed = r.extracted
    if ed is None:
        ed = ExtractedData(receipt_id=r.id, ai_values={}, field_status={}, confidence={}, edited_fields={})
        db.add(ed)
        r.extracted = ed
    changes_old, changes_new = {}, {}
    edited = dict(ed.edited_fields or {})
    states, conf = dict(ed.field_status or {}), dict(ed.confidence or {})
    for k, v in fields.items():
        if k not in KEY_FIELDS:
            continue
        if k in ("seller_tax_id", "buyer_tax_id") and v:
            v = "".join(ch for ch in str(v) if ch.isdigit())
        if v == "":
            v = None
        if getattr(ed, k) != v:
            changes_old[k], changes_new[k] = getattr(ed, k), v
            setattr(ed, k, v)
            edited[k] = user.role
            # a human-confirmed value is "present" with full confidence; the AI's original stays in ai_values
            states[k] = "present" if v is not None else "absent"
            conf[k] = 1.0
    ed.edited_fields, ed.field_status, ed.confidence = edited, states, conf
    for k in ("category", "client_name", "client_company", "note"):
        if k in meta and getattr(r, k) != meta[k]:
            changes_old[k], changes_new[k] = getattr(r, k), meta[k]
            setattr(r, k, meta[k] or None)
            if k == "category":
                r.category_source = user.role
        elif k == "category" and meta.get(k) and r.category_source == "ai":
            # a person confirming the category the system suggested is still a human choice
            changes_old["category_source"], changes_new["category_source"] = "ai", user.role
            r.category_source = user.role
    if changes_new:
        audit(db, user, "edit_fields", "receipt", r.id, changes_old, changes_new)
    revalidate(db, r)


def revalidate(db: Session, r: Receipt) -> None:
    ed = r.extracted
    img = r.images[0] if r.images else None
    if ed is None or img is None:
        return
    values = {k: getattr(ed, k) for k in KEY_FIELDS} | {"items": ed.items or []}
    cat = r.category or "unknown"
    chosen = r.category if r.category_source in ("employee", "accountant") else None
    cat_conf = 1.0 if chosen else (r.category_confidence or 0.0)
    ref = r.created_at.date() if r.created_at else date.today()  # age is judged at the time of the claim
    ctx = ClaimContext(employee_name=r.owner.full_name if r.owner else None, chosen_category=chosen,
                       reference_date=ref, max_age_days=get_settings().receipt_max_age_days)
    rules, dup, _ = evaluate(values, ed.field_status or {}, ed.confidence or {}, company_rules(db), img.sha256,
                             img.phash, fingerprints(db, exclude_id=r.id), cat, cat_conf, r.id,
                             ed.raw_text or "", bool((ed.ai_values or {}).get("suspicious_instructions")),
                             (ed.ai_values or {}).get("currency") or "THB", ctx)
    write_validations(db, r, rules, dup)


def submit_blockers(r: Receipt) -> list[str]:
    # only the reimbursement rules block a claim; tax-invoice rules (R*) just say whether VAT can be claimed
    reasons = [f"{v.rule_name}: {v.message}" for v in r.validations if v.status == "FAIL" and v.rule_code[:1] in ("E", "S")]
    if not r.category:
        reasons.append("กรุณาเลือกหมวดค่าใช้จ่าย")
    if r.category == "client_entertainment" and not (r.client_name and r.client_company):
        reasons.append("ค่ารับรองลูกค้า ต้องกรอกชื่อลูกค้าและชื่อบริษัทลูกค้า")
    if r.extracted and r.extracted.document_type == "substitute_receipt" and not (r.note or "").strip():
        reasons.append("ใบรับรองแทนใบเสร็จ ต้องเขียนเหตุผลว่าทำไมไม่มีใบเสร็จ (ช่องหมายเหตุ)")
    return reasons


def now() -> datetime:
    return datetime.now(timezone.utc)
