"""Turn ORM objects into JSON-able dicts for the frontend."""
from __future__ import annotations

from typing import Any

from ..core.db import Receipt, User
from ..pipeline.learned import FINE_TH
from ..pipeline.expense import vat_status
from ..pipeline.rules import CATEGORY_LABELS, RuleResult
from ..pipeline.schema import KEY_FIELDS
from ..services import STATUS_TH

RULE_ORDER = {c: i for i, c in enumerate(["E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "S1",
                                         "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"])}
VAT_REMINDER = "ขอคืน VAT ได้ — ส่งต้นฉบับใบกำกับภาษีให้ฝ่ายบัญชีเก็บไว้"


def vat_status_of(r: Receipt) -> str | None:
    """Computed from the CURRENT validations (so edits and category changes are reflected)."""
    if not any(v.rule_code.startswith("R") for v in r.validations):
        return None
    return vat_status([RuleResult(v.rule_code, v.rule_name, v.status, v.message) for v in r.validations])


def iso(dt) -> str | None:
    return dt.isoformat() if dt else None


def user_dict(u: User | None) -> dict[str, Any] | None:
    if u is None:
        return None
    d = {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role}
    if u.employee:
        d |= {"employee_code": u.employee.employee_code, "department": u.employee.department}
    return d


def receipt_summary(r: Receipt) -> dict[str, Any]:
    ed = r.extracted
    return {
        "id": r.id, "status": r.status, "status_th": STATUS_TH.get(r.status, r.status), "ai_status": r.ai_status,
        "owner": {"id": r.owner.id, "full_name": r.owner.full_name},
        "reviewer": {"id": r.reviewer.id, "full_name": r.reviewer.full_name} if r.reviewer else None,
        "created_at": iso(r.created_at), "submitted_at": iso(r.submitted_at), "decided_at": iso(r.decided_at),
        "seller_name": ed.seller_name if ed else None, "invoice_number": ed.invoice_number if ed else None,
        "invoice_date": ed.invoice_date if ed else None, "total_amount": ed.total_amount if ed else None,
        "category": r.category, "category_label": CATEGORY_LABELS.get(r.category or "unknown"),
        "is_mock": r.is_mock,
        "fail_count": sum(1 for v in r.validations if v.status == "FAIL" and v.rule_code[:1] in "ES"),
        "review_count": sum(1 for v in r.validations if v.status == "REVIEW" and v.rule_code[:1] in "ES"),
        "vat_status": vat_status_of(r),
        "vat_claimable": vat_status_of(r) == "PASS",
        "fine_category": ((ed.ai_values or {}).get("fine_category") or {}).get("category") if ed else None,
        "fine_category_label": FINE_TH.get(((ed.ai_values or {}).get("fine_category") or {}).get("category") or "", None) if ed else None,
    }


def receipt_detail(r: Receipt) -> dict[str, Any]:
    ed = r.extracted
    img = r.images[0] if r.images else None
    fields = {}
    if ed:
        for k in KEY_FIELDS:
            fields[k] = {
                "value": getattr(ed, k), "state": (ed.field_status or {}).get(k),
                "confidence": (ed.confidence or {}).get(k), "ai_value": (ed.ai_values or {}).get(k),
                "edited_by": (ed.edited_fields or {}).get(k),
            }
    return receipt_summary(r) | {
        "fields": fields, "items": (ed.items if ed else []) or [], "raw_text": ed.raw_text if ed else None,
        "category_confidence": r.category_confidence, "category_reason": r.category_reason,
        "category_source": r.category_source,
        "vat_reminder": VAT_REMINDER if vat_status_of(r) == "PASS" else None,
        "client_name": r.client_name, "client_company": r.client_company, "note": r.note,
        "quality": r.quality or {}, "error": r.error,
        "provider": r.provider, "model": r.model, "latency_ms": r.latency_ms,
        "input_tokens": r.input_tokens, "output_tokens": r.output_tokens, "cost_usd": r.cost_usd,
        "duplicate_of_id": r.duplicate_of_id,
        "validations": [{"code": v.rule_code, "name": v.rule_name, "status": v.status, "message": v.message,
                         "details": v.details} for v in sorted(r.validations, key=lambda v: RULE_ORDER.get(v.rule_code, 99))],
        "image": {"id": img.id, "original_name": img.original_name, "mime_type": img.mime_type,
                  "size_bytes": img.size_bytes} if img else None,
        "history": [{"from": h.from_status, "to": h.to_status, "to_th": STATUS_TH.get(h.to_status, h.to_status),
                     "note": h.note, "at": iso(h.created_at),
                     "actor": h.actor.full_name if h.actor else "ระบบ"} for h in r.history],
        "comments": [{"id": c.id, "body": c.body, "at": iso(c.created_at), "author": c.author.full_name,
                      "role": c.author.role} for c in r.comments],
    }
