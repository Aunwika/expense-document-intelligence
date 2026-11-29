"""Expense-reimbursement rules (E1–E8): "can the employee be paid back for this receipt?"

This is a different question from the tax rules R1–R7 ("can the company claim input VAT?"):
an abbreviated tax invoice or a plain receipt with complete data IS a valid proof of a business expense,
but only a full tax invoice in the company's own name lets the company claim the VAT back.
The AI only reads; these rules decide. Every rule returns PASS / FAIL / REVIEW / NOT_APPLICABLE + a Thai reason.
"""
from __future__ import annotations

from typing import Any, Optional

from .learned import COARSE, FINE_TH, predict_category
from .rules import FAIL, LOW_CONF, NA, PASS, REVIEW, Company, DocInput, RuleResult, overall_status
from .thai import digits_only, find_province, normalize_company, similarity

PROOF_TYPES = {"tax_invoice_full", "tax_invoice_receipt", "tax_invoice_abbreviated", "general_receipt"}
COMPANY_WORDS = ["บริษัท", "จำกัด", "หจก", "ห้างหุ้นส่วน", "co.", "co ", "ltd", "company", "inc", "corp", "บมจ"]
CAT_MIN_CONF = 0.45


def e1_proof_of_payment(d: DocInput) -> RuleResult:
    t = d.v("document_type") or "unknown"
    name = "E1 เป็นหลักฐานการจ่ายเงิน"
    if t in PROOF_TYPES:
        return RuleResult("E1", name, PASS, "เป็นใบเสร็จ/ใบกำกับภาษี", {"type": t})
    if t == "bill":
        return RuleResult("E1", name, FAIL, "เป็นใบแจ้งรายการ/ใบตรวจสอบก่อนชำระ ยังไม่ใช่หลักฐานว่าจ่ายเงินแล้ว — ขอใบเสร็จจากร้าน", {"type": t})
    if t == "other":
        return RuleResult("E1", name, FAIL, "ไม่ใช่ใบเสร็จ (เช่น เมนู ใบเสนอราคา สลิปโอนเงิน ใบยืนยันการจอง)", {"type": t})
    return RuleResult("E1", name, REVIEW, "ระบุประเภทเอกสารไม่ได้ — ให้ฝ่ายบัญชีดู", {"type": t})


def e2_seller(d: DocInput) -> RuleResult:
    name = "E2 ผู้ขายระบุตัวได้ (ชื่อ + เลขผู้เสียภาษี)"
    if d.state("seller_name") == "absent" or not d.v("seller_name"):
        if d.state("seller_name") == "unreadable":
            return RuleResult("E2", name, REVIEW, "อ่านชื่อร้านไม่ชัด")
        return RuleResult("E2", name, FAIL, "ไม่พบชื่อร้านค้า/ผู้ขาย")
    st, tax = d.state("seller_tax_id"), digits_only(d.v("seller_tax_id"))
    if st == "unreadable" or (tax and d.c("seller_tax_id") < LOW_CONF):
        return RuleResult("E2", name, REVIEW, "อ่านเลขผู้เสียภาษีผู้ขายไม่ชัด — โปรดตรวจ", {"tax_id": tax})
    if not tax:
        return RuleResult("E2", name, FAIL, "ไม่มีเลขประจำตัวผู้เสียภาษีของผู้ขาย", {})
    if len(tax) != 13:
        return RuleResult("E2", name, FAIL, f"เลขผู้เสียภาษีผู้ขายมี {len(tax)} หลัก (ต้อง 13)", {"tax_id": tax})
    return RuleResult("E2", name, PASS, f"{d.v('seller_name')} · {tax}", {"tax_id": tax})


def e3_number_date(d: DocInput) -> RuleResult:
    name = "E3 เลขที่และวันที่เอกสาร"
    missing, unclear = [], []
    for k, lab in (("invoice_number", "เลขที่ใบเสร็จ"), ("invoice_date", "วันที่")):
        st = d.state(k)
        if st == "unreadable" or (d.v(k) and d.c(k) < LOW_CONF):
            unclear.append(lab)
        elif not d.v(k):
            missing.append(lab)
    if missing:
        return RuleResult("E3", name, FAIL, "ไม่มี" + " และ ".join(missing))
    if unclear:
        return RuleResult("E3", name, REVIEW, "อ่านไม่ชัด: " + ", ".join(unclear))
    return RuleResult("E3", name, PASS, f"เลขที่ {d.v('invoice_number')} · วันที่ {d.v('invoice_date')}")


def e4_amount(d: DocInput, currency: str) -> RuleResult:
    name = "E4 ยอดเงิน (บาท)"
    tot, st = d.v("total_amount"), d.state("total_amount")
    if (currency or "THB").upper() not in ("THB", "BAHT", "บาท", "฿"):  # foreign receipt: decided before any reading issue
        return RuleResult("E4", name, FAIL, f"เป็นสกุลเงิน {currency} — เบิกเป็นเงินบาทตามใบเสร็จไทยเท่านั้น", {"currency": currency})
    if st == "unreadable" or (tot is not None and d.c("total_amount") < LOW_CONF):
        return RuleResult("E4", name, REVIEW, "อ่านยอดรวมไม่ได้ — ระบบไม่เดาตัวเลข")
    if tot is None:
        return RuleResult("E4", name, FAIL, "ไม่มียอดเงินรวม")
    if tot <= 0:
        return RuleResult("E4", name, FAIL, "ยอดเงินต้องมากกว่า 0 (ใบอาจถูกยกเลิก)")
    return RuleResult("E4", name, PASS, f"{tot:,.2f} บาท")


def e5_consistent(d: DocInput) -> RuleResult:
    name = "E5 ตัวเลขสอดคล้องกัน"
    sub, vat, tot = d.v("subtotal"), d.v("vat_amount"), d.v("total_amount")
    if sub is None or vat is None or tot is None:
        return RuleResult("E5", name, NA, "ไม่มีครบทั้งยอดก่อนภาษี VAT และยอดรวม — ข้ามการตรวจ")
    gap = tot - vat - sub
    # restaurants/hotels add a 10 % service charge between the food subtotal and the VAT base
    if abs(gap) > 1.0 and abs(gap - 0.10 * sub) <= 1.5 and abs(vat - 0.07 * (sub + gap)) <= 1.0:
        return RuleResult("E5", name, PASS, f"ยอด {sub:,.2f} + ค่าบริการ 10% {gap:,.2f} + VAT 7% = {tot:,.2f}",
                          {"service_charge": round(gap, 2)})
    probs = []
    if abs(gap) > 1.0:
        probs.append(f"{sub:,.2f} + {vat:,.2f} ≠ {tot:,.2f}")
    if abs(vat - sub * 0.07) > 1.0:
        probs.append(f"VAT {vat:,.2f} ไม่ใช่ 7% ของ {sub:,.2f}")
    if probs:
        return RuleResult("E5", name, FAIL, "; ".join(probs))
    return RuleResult("E5", name, PASS, "ยอดก่อนภาษี + VAT 7% = ยอดรวม")


def _is_company(name: str) -> bool:
    s = name.lower()
    return any(w in s for w in COMPANY_WORDS)


def e6_addressed_to(d: DocInput, co: Company) -> RuleResult:
    name = "E6 ออกในนามใคร"
    st, buyer = d.state("buyer_name"), d.v("buyer_name")
    if st == "unreadable":
        return RuleResult("E6", name, REVIEW, "อ่านชื่อผู้ซื้อไม่ชัด (อาจถูกปิดไว้)")
    if not buyer:
        return RuleResult("E6", name, PASS, "ไม่ระบุผู้ซื้อ (ใบเสร็จเงินสด)")
    if co.name and normalize_company(buyer) == normalize_company(co.name):
        return RuleResult("E6", name, PASS, "ออกในนามบริษัทของเรา")
    if co.name and similarity(normalize_company(buyer), normalize_company(co.name)) >= 0.85:
        return RuleResult("E6", name, REVIEW, f"ชื่อผู้ซื้อใกล้เคียงบริษัทเราแต่ไม่ตรง (\"{buyer}\")")
    if _is_company(buyer):
        return RuleResult("E6", name, FAIL, f"ออกในนามบริษัทอื่น (\"{buyer}\") — เบิกในนามบริษัทเราไม่ได้", {"buyer": buyer})
    return RuleResult("E6", name, PASS, f"ออกในนามบุคคล (\"{buyer}\") — ให้ตรงกับผู้เบิก", {"buyer": buyer})


def e7_category(fine: Optional[dict[str, Any]], ai_cat: str, seller_address: Optional[str], co: Company) -> RuleResult:
    name = "E7 หมวดค่าใช้จ่าย"
    if fine is None:
        return RuleResult("E7", name, REVIEW if ai_cat in ("unknown", "") else PASS, f"AI ระบุหมวด {ai_cat}", {"ai": ai_cat})
    cat = fine["category"]
    # confidence of the GROUP (e.g. cafe / meal / client meal are all "entertainment"): sharing probability between
    # neighbouring fine classes is not real doubt about whether the expense is reimbursable
    conf = sum(p for c, p in (fine.get("scores") or {cat: fine["confidence"]}).items() if COARSE.get(c) == COARSE[cat])
    det = {"category": cat, "confidence": round(conf, 3), "fine_confidence": round(fine["confidence"], 3), "ai": ai_cat}
    if cat == "not_business" and conf >= CAT_MIN_CONF:
        return RuleResult("E7", name, FAIL, "ดูเป็นของใช้ส่วนตัว/ไม่ใช่ค่าใช้จ่ายทำงาน — ถ้าใช่งานจริงให้แนบเหตุผล", det)
    if conf < CAT_MIN_CONF:
        return RuleResult("E7", name, REVIEW, f"ไม่มั่นใจหมวด (น่าจะเป็น {FINE_TH[cat]}) — โปรดเลือกหมวดเอง", det)
    if cat == "hotel":
        prov = find_province(seller_address)
        det["province"] = prov
        if co.province and prov and prov == co.province:
            return RuleResult("E7", name, REVIEW, f"ที่พักอยู่จังหวัดเดียวกับบริษัท ({prov}) — ต้องมีหัวหน้าอนุมัติ", det)
    return RuleResult("E7", name, PASS, FINE_TH[cat], det)


def classify_text(values: dict[str, Any], raw_text: str = "") -> Optional[dict[str, Any]]:
    """Input for the learned category model: seller name + items (+ the reader's full text)."""
    parts = [values.get("seller_name") or ""] + [i.get("description", "") for i in values.get("items") or []]
    text = " ".join(p for p in parts if p) + " " + (raw_text or "")[:600]
    return predict_category(text)


def run_expense_rules(values: dict[str, Any], states: dict[str, str], conf: dict[str, float], co: Company,
                      dup_result: Optional[RuleResult], ai_cat: str, raw_text: str = "", currency: str = "THB"
                      ) -> tuple[list[RuleResult], Optional[dict[str, Any]]]:
    d = DocInput(values, states, conf)
    fine = classify_text(values, raw_text)
    out = [e1_proof_of_payment(d), e2_seller(d), e3_number_date(d), e4_amount(d, currency), e5_consistent(d),
           e6_addressed_to(d, co), e7_category(fine, ai_cat, values.get("seller_address"), co)]
    if dup_result is not None:
        out.append(RuleResult("E8", "E8 เอกสารซ้ำ", dup_result.status, dup_result.message, dup_result.details))
    return out, fine


def vat_claimable(tax_rules: list[RuleResult]) -> bool:
    """Input VAT can be claimed only when the tax-invoice rules R1–R4 and R7 all pass."""
    need = {"R1", "R2", "R3", "R4", "R7"}
    got = {r.code: r.status for r in tax_rules}
    return all(got.get(c) == PASS for c in need)


__all__ = ["run_expense_rules", "vat_claimable", "overall_status", "COARSE", "FINE_TH"]
