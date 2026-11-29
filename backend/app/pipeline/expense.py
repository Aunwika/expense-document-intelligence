"""Expense-reimbursement rules (E1–E8): "can the employee be paid back for this receipt?"

This is a different question from the tax rules R1–R8 ("can the company claim input VAT?"):
an abbreviated tax invoice or a plain receipt with complete data IS a valid proof of a business expense,
but only a full tax invoice in the company's own name lets the company claim the VAT back.
The AI only reads; these rules decide. Every rule returns PASS / FAIL / REVIEW / NOT_APPLICABLE + a Thai reason.
FAIL = certainly not acceptable; REVIEW = may be a misread or needs judgement (see report/RULES.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Optional

from .learned import COARSE, FINE_TH, predict_category
from .rules import (FAIL, LOW_CONF, NA, PASS, REVIEW, Company, DocInput, RuleResult, amount_check, overall_status)
from .thai import digits_only, find_province, normalize_company, similarity, tax_id_checksum_ok

RECEIPT_TYPES = {"tax_invoice_receipt", "tax_invoice_abbreviated", "general_receipt"}
COMPANY_WORDS = ["บริษัท", "จำกัด", "หจก", "ห้างหุ้นส่วน", "บจก", "บมจ", "co.", "co,", "ltd", "company", "inc.", "corp",
                 "limited", "llc"]
PERSON_TITLES = ["นางสาว", "น.ส.", "นาง", "นาย", "คุณ", "ด.ช.", "ด.ญ.", "mrs.", "mrs", "mr.", "mr", "ms.", "ms", "miss",
                 "dr.", "dr"]
CAT_MIN_CONF = 0.45
THAI_CHARS = re.compile(r"[\u0E00-\u0E7F]")


@dataclass
class ClaimContext:
    """Who is claiming and when — things the picture alone cannot tell."""
    employee_name: Optional[str] = None      # full name of the person who uploads (None in offline evaluation)
    chosen_category: Optional[str] = None    # coarse category a person picked (None = only the model's guess)
    reference_date: Optional[date] = None    # when the claim was made (upload date); None = skip the age check
    max_age_days: int = 90                   # company policy: submit within N days


def _is_company(name: str) -> bool:
    s = name.lower()
    return any(w in s for w in COMPANY_WORDS)


def _person_key(name: str) -> str:
    s = name.lower().strip()
    for t in PERSON_TITLES:
        if s.startswith(t):
            s = s[len(t):]
    return re.sub(r"[\s\.\-]+", "", s)


def _iso(s: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


# ------------------------------------------------------------------ E1
def e1_proof_of_payment(d: DocInput) -> RuleResult:
    t = d.v("document_type") or "unknown"
    pay = d.v("payment_status") or "unknown"
    name = "E1 หลักฐานการจ่ายเงิน"
    det = {"type": t, "payment_status": pay}
    if pay == "unpaid" and t != "substitute_receipt":
        return RuleResult("E1", name, FAIL, "เอกสารระบุว่ายังไม่ชำระ/ขายเชื่อ — ยังไม่ใช่หลักฐานว่าจ่ายเงินแล้ว", det)
    if t in RECEIPT_TYPES:
        return RuleResult("E1", name, PASS, "เป็นใบเสร็จ/ใบกำกับภาษีที่ใช้เป็นหลักฐานการจ่ายเงินได้", det)
    if t == "tax_invoice_full":
        if pay == "paid":
            return RuleResult("E1", name, PASS, "ใบกำกับภาษีที่ระบุว่าชำระเงินแล้ว", det)
        return RuleResult("E1", name, REVIEW, "ใบกำกับภาษีไม่ใช่ใบเสร็จ และไม่ได้ระบุว่าชำระแล้ว — แนบหลักฐานการจ่าย (ใบเสร็จ/สลิป)", det)
    if t == "substitute_receipt":
        return RuleResult("E1", name, REVIEW, "ใบรับรองแทนใบเสร็จ — ใช้เมื่อไม่มีใบเสร็จจริง ต้องมีหัวหน้าอนุมัติ", det)
    if t == "bill":
        return RuleResult("E1", name, FAIL, "เป็นบิล/ใบแจ้งหนี้ ยังไม่ใช่หลักฐานว่าจ่ายเงินแล้ว — ขอใบเสร็จจากร้าน", det)
    if t == "other":
        return RuleResult("E1", name, FAIL, "ไม่ใช่ใบเสร็จ (เช่น เมนู ใบเสนอราคา ใบส่งของ สลิปโอนเงิน/บัตรเครดิตอย่างเดียว)", det)
    return RuleResult("E1", name, REVIEW, "ระบุประเภทเอกสารไม่ได้ — ให้ฝ่ายบัญชีดู", det)


# ------------------------------------------------------------------ E2
def e2_seller(d: DocInput, co: Company) -> RuleResult:
    """ม.65 ตรี (18): the payee must be identifiable — name and address; a valid tax ID is checked but a
    wrong checksum only warns (it matters for VAT, R4), because the payee is still identified by name + address."""
    name = "E2 ระบุตัวผู้รับเงินได้ (ชื่อ ที่อยู่ เลขผู้เสียภาษี)"
    if (d.v("document_type") or "") == "substitute_receipt":
        return RuleResult("E2", name, NA, "ใบรับรองแทนใบเสร็จ — ไม่มีร้านเป็นผู้ออกเอกสาร")
    st_name = d.state("seller_name")
    if not d.v("seller_name"):
        if st_name == "unreadable":
            return RuleResult("E2", name, REVIEW, "อ่านชื่อร้านไม่ชัด")
        return RuleResult("E2", name, FAIL, "ไม่พบชื่อร้านค้า/ผู้รับเงิน — พิสูจน์ไม่ได้ว่าจ่ายให้ใคร")
    review, notes = [], []
    st_tax, tax = d.state("seller_tax_id"), digits_only(d.v("seller_tax_id"))
    if st_tax == "unreadable" or (tax and d.c("seller_tax_id") < LOW_CONF):
        review.append("อ่านเลขผู้เสียภาษีไม่ชัด")
    elif not tax:
        review.append("ไม่มีเลขผู้เสียภาษี (ร้านเล็กที่ไม่จด VAT ได้ — ฝ่ายบัญชีอาจขอใบรับรองแทนใบเสร็จ)")
    elif tax == digits_only(co.tax_id):
        review.append("เลขผู้ขายเป็นเลขของบริษัทเรา — AI อาจสลับช่องผู้ขาย/ผู้ซื้อ")
    elif len(tax) != 13:
        review.append(f"เลขผู้เสียภาษีมี {len(tax)} หลัก (ต้อง 13) — น่าจะอ่านผิด")
    elif not tax_id_checksum_ok(tax):
        notes.append("เลขผู้เสียภาษีไม่ผ่านการตรวจหลักสุดท้าย (อาจอ่านผิด) — มีผลกับการขอคืน VAT")
    st_addr = d.state("seller_address")
    if not d.v("seller_address"):
        review.append("อ่านที่อยู่ร้านไม่ชัด" if st_addr == "unreadable" else "ไม่มีที่อยู่ร้าน")
    det = {"tax_id": tax or None, "notes": notes}
    if review:
        return RuleResult("E2", name, REVIEW, " · ".join(review + notes), det)
    return RuleResult("E2", name, PASS, f"{d.v('seller_name')} · {tax}" + (f" (หมายเหตุ: {notes[0]})" if notes else ""), det)


# ------------------------------------------------------------------ E3
def e3_number_date(d: DocInput, ctx: ClaimContext) -> RuleResult:
    name = "E3 เลขที่ วันที่ และอายุเอกสาร"
    review = []
    st_date, iso = d.state("invoice_date"), d.v("invoice_date")
    if not iso:
        if st_date == "unreadable":
            review.append("อ่านวันที่ไม่ชัด")
        else:
            return RuleResult("E3", name, FAIL, "ไม่มีวันที่ — พิสูจน์ไม่ได้ว่าจ่ายเมื่อใด")
    elif d.c("invoice_date") < LOW_CONF:
        review.append("อ่านวันที่ไม่ชัด")
    if (d.v("document_type") or "") != "substitute_receipt":
        if d.state("invoice_number") == "unreadable" or (d.v("invoice_number") and d.c("invoice_number") < LOW_CONF):
            review.append("อ่านเลขที่ใบไม่ชัด")
        elif not d.v("invoice_number"):
            review.append("ไม่มีเลขที่ใบ")
    det: dict[str, Any] = {"date": iso}
    dt = _iso(iso)
    if dt and ctx.reference_date:
        age = (ctx.reference_date - dt).days
        det["age_days"] = age
        if age < -1:
            review.append(f"วันที่ {iso} อยู่ในอนาคต — อาจอ่านผิด")
        elif age > ctx.max_age_days:
            review.append(f"เอกสารอายุ {age} วัน เกินกำหนดส่งเบิก {ctx.max_age_days} วัน — ต้องให้หัวหน้าอนุมัติ หรือวันที่อาจอ่านผิด")
    if review:
        return RuleResult("E3", name, REVIEW, " · ".join(review), det)
    return RuleResult("E3", name, PASS, f"เลขที่ {d.v('invoice_number') or '-'} · วันที่ {iso}", det)


# ------------------------------------------------------------------ E4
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


# ------------------------------------------------------------------ E5
def e5_consistent(d: DocInput) -> RuleResult:
    name = "E5 ตัวเลขสอดคล้องกัน"
    kind, msg, det = amount_check(d.v("subtotal"), d.v("vat_amount"), d.v("total_amount"))
    if kind == "na":
        return RuleResult("E5", name, NA, msg, det)
    if kind == "mismatch":  # cannot tell a misprint from a misread (or a discount line) → a person checks
        return RuleResult("E5", name, REVIEW, msg + " — ตรวจกับภาพ ถ้าใบพิมพ์ผิดจริงให้ขอใบใหม่", det)
    return RuleResult("E5", name, PASS, msg, det)


# ------------------------------------------------------------------ E6
def e6_addressed_to(d: DocInput, co: Company, ctx: ClaimContext) -> RuleResult:
    name = "E6 ออกในนามใคร"
    st, buyer = d.state("buyer_name"), d.v("buyer_name")
    btax = digits_only(d.v("buyer_tax_id"))
    ours = digits_only(co.tax_id)
    if btax and btax == ours:
        return RuleResult("E6", name, PASS, "ออกในนามบริษัทของเรา (เลขผู้เสียภาษีตรง)")
    if st == "unreadable":
        return RuleResult("E6", name, REVIEW, "อ่านชื่อผู้ซื้อไม่ชัด (อาจถูกปิดไว้)")
    if not buyer:
        return RuleResult("E6", name, PASS, "ไม่ระบุผู้ซื้อ (ใบเสร็จเงินสด)")
    nb = normalize_company(buyer)
    names = [n for n in (co.name, co.name_en) if n]
    if any(nb == normalize_company(n) for n in names):
        return RuleResult("E6", name, PASS, "ออกในนามบริษัทของเรา")
    sim = max((similarity(nb, normalize_company(n)) for n in names), default=0.0)
    if sim >= 0.85:
        return RuleResult("E6", name, REVIEW, f"ชื่อผู้ซื้อใกล้เคียงบริษัทเราแต่ไม่ตรง (\"{buyer}\")", {"buyer": buyer})
    if _is_company(buyer):
        # certain only when we can really compare: a different 13-digit buyer tax ID, a Thai name (we know our Thai
        # name), or an English name while our English name is on file
        if (btax and len(btax) == 13) or THAI_CHARS.search(buyer) or co.name_en:
            return RuleResult("E6", name, FAIL, f"ออกในนามบริษัทอื่น (\"{buyer}\") — เบิกในนามบริษัทเราไม่ได้", {"buyer": buyer})
        return RuleResult("E6", name, REVIEW, f"ชื่อบริษัทภาษาอังกฤษ (\"{buyer}\") เทียบไม่ได้ เพราะยังไม่ได้ตั้งชื่ออังกฤษของบริษัท — โปรดตรวจ", {"buyer": buyer})
    if ctx.employee_name:
        if similarity(_person_key(buyer), _person_key(ctx.employee_name)) >= 0.8:
            return RuleResult("E6", name, PASS, f"ออกในนามผู้เบิก (\"{buyer}\")", {"buyer": buyer})
        return RuleResult("E6", name, REVIEW, f"ออกในนามบุคคลอื่น (\"{buyer}\") ไม่ใช่ผู้เบิก — โปรดตรวจ", {"buyer": buyer})
    return RuleResult("E6", name, PASS, f"ออกในนามบุคคล (\"{buyer}\")", {"buyer": buyer})


# ------------------------------------------------------------------ E7
def e7_category(fine: Optional[dict[str, Any]], ai_cat: str, seller_address: Optional[str], co: Company,
                ctx: ClaimContext) -> RuleResult:
    name = "E7 เพื่อกิจการ (หมวดค่าใช้จ่าย)"
    chosen = ctx.chosen_category
    det: dict[str, Any] = {"ai": ai_cat, "chosen": chosen}
    cat, conf = None, 0.0
    if fine is not None:
        cat = fine["category"]
        # confidence of the GROUP: sharing probability between neighbouring fine classes is not real doubt
        conf = sum(p for c, p in (fine.get("scores") or {cat: fine["confidence"]}).items() if COARSE.get(c) == COARSE[cat])
        det.update(category=cat, confidence=round(conf, 3), fine_confidence=round(fine["confidence"], 3))
    if chosen == "not_reimbursable":
        return RuleResult("E7", name, FAIL, "ผู้เบิกระบุว่าไม่อยู่ในหมวดที่เบิกได้", det)
    hotel = (chosen == "accommodation") or (chosen is None and cat == "hotel")
    if hotel:
        prov = find_province(seller_address)
        det["province"] = prov
        if co.province and prov and prov == co.province:
            return RuleResult("E7", name, REVIEW, f"ที่พักอยู่จังหวัดเดียวกับบริษัท ({prov}) — ต้องมีหัวหน้าอนุมัติ", det)
    if chosen:
        if cat == "not_business" and conf >= CAT_MIN_CONF:
            return RuleResult("E7", name, REVIEW, "ผู้เบิกเลือกหมวดทำงาน แต่ระบบเห็นว่าเป็นของใช้ส่วนตัว — โปรดตรวจ", det)
        if cat and conf >= CAT_MIN_CONF and COARSE[cat] != chosen:
            return RuleResult("E7", name, REVIEW, f"ผู้เบิกเลือกหมวดต่างจากที่ระบบแนะนำ ({FINE_TH[cat]}) — โปรดตรวจ", det)
        return RuleResult("E7", name, PASS, "หมวดที่ผู้เบิกเลือก", det)
    if cat is None:
        return RuleResult("E7", name, REVIEW if ai_cat in ("unknown", "") else PASS, f"AI ระบุหมวด {ai_cat}", det)
    if cat == "not_business" and conf >= CAT_MIN_CONF:
        return RuleResult("E7", name, REVIEW, "ดูเป็นของใช้ส่วนตัว/ไม่ใช่ค่าใช้จ่ายทำงาน — ถ้าใช้งานจริงให้เลือกหมวดและเขียนเหตุผล", det)
    if conf < CAT_MIN_CONF:
        return RuleResult("E7", name, REVIEW, f"ไม่มั่นใจหมวด (น่าจะเป็น {FINE_TH[cat]}) — โปรดเลือกหมวดเอง", det)
    return RuleResult("E7", name, PASS, FINE_TH[cat], det)


def classify_text(values: dict[str, Any], raw_text: str = "") -> Optional[dict[str, Any]]:
    """Input for the learned category model: seller name + items (+ the reader's full text)."""
    parts = [values.get("seller_name") or ""] + [i.get("description", "") for i in values.get("items") or []]
    text = " ".join(p for p in parts if p) + " " + (raw_text or "")[:600]
    return predict_category(text)


def run_expense_rules(values: dict[str, Any], states: dict[str, str], conf: dict[str, float], co: Company,
                      dup_result: Optional[RuleResult], ai_cat: str, raw_text: str = "", currency: str = "THB",
                      ctx: Optional[ClaimContext] = None, fine: Optional[dict[str, Any]] = None
                      ) -> tuple[list[RuleResult], Optional[dict[str, Any]]]:
    ctx = ctx or ClaimContext()
    d = DocInput(values, states, conf)
    if fine is None:
        fine = classify_text(values, raw_text)
    out = [e1_proof_of_payment(d), e2_seller(d, co), e3_number_date(d, ctx), e4_amount(d, currency), e5_consistent(d),
           e6_addressed_to(d, co, ctx), e7_category(fine, ai_cat, values.get("seller_address"), co, ctx)]
    if dup_result is not None:
        out.append(RuleResult("E8", "E8 เอกสารซ้ำ", dup_result.status, dup_result.message, dup_result.details))
    return out, fine


TAX_RULES = ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8")


def vat_status(rules: list[RuleResult]) -> str:
    """Input VAT: PASS only when every tax rule R1–R8 passes."""
    got = {r.code: r.status for r in rules if r.code in TAX_RULES}
    if any(got.get(c) == FAIL for c in TAX_RULES):
        return FAIL
    return PASS if all(got.get(c) == PASS for c in TAX_RULES) else REVIEW


def vat_claimable(rules: list[RuleResult]) -> bool:
    return vat_status(rules) == PASS


__all__ = ["run_expense_rules", "vat_claimable", "vat_status", "overall_status", "ClaimContext", "COARSE", "FINE_TH"]
