"""Reimbursement rules (E1–E8) and the two learned models."""
from conftest import sample

from app.pipeline import learned, quality as q
from app.pipeline.expense import run_expense_rules, vat_claimable
from app.pipeline.rules import Company, RuleResult
from app.pipeline.schema import KEY_FIELDS

CO = Company(tax_id="0105560000018", name="บริษัท เอกสารอัจฉริยะ (ตัวอย่าง) จำกัด", province="กรุงเทพมหานคร")


def run(**v):
    vals = {k: None for k in KEY_FIELDS} | {"items": []} | v
    st = {k: "present" if vals.get(k) not in (None, "") else "absent" for k in KEY_FIELDS}
    rules, _ = run_expense_rules(vals, st, {k: 1.0 for k in KEY_FIELDS}, CO, None, "mobility", currency=v.pop("currency", "THB"))
    return {r.code: r.status for r in rules}


BASE = dict(document_type="tax_invoice_abbreviated", seller_name="ปั๊มน้ำมันภูผา", seller_tax_id="0505567890123",
            invoice_number="FP-1", invoice_date="2025-01-15", subtotal=100.0, vat_amount=7.0, total_amount=107.0,
            items=[{"description": "แก๊สโซฮอล์ 95 ลิตร"}])


def test_complete_abbreviated_receipt_is_reimbursable():
    assert set(run(**BASE).values()) <= {"PASS", "NOT_APPLICABLE"}


def test_bill_missing_tax_wrong_vat_and_other_company_fail():
    assert run(**(BASE | {"document_type": "bill"}))["E1"] == "FAIL"
    assert run(**(BASE | {"seller_tax_id": None}))["E2"] == "FAIL"
    assert run(**(BASE | {"vat_amount": 12.0, "total_amount": 112.0}))["E5"] == "FAIL"
    assert run(**(BASE | {"buyer_name": "บริษัท อื่น จำกัด"}))["E6"] == "FAIL"
    assert run(**(BASE | {"buyer_name": "นาย สมชาย ใจดี"}))["E6"] == "PASS"


def test_vat_claim_needs_all_tax_rules():
    ok = [RuleResult(c, c, "PASS", "") for c in ("R1", "R2", "R3", "R4", "R7")]
    assert vat_claimable(ok) and not vat_claimable(ok[:-1] + [RuleResult("R7", "R7", "FAIL", "")])


def test_learned_category_model():
    p = learned.predict_category("ปั๊มน้ำมัน แก๊สโซฮอล์ 95 ลิตร")
    assert p and p["category"] == "fuel"
    assert learned.predict_category("ยาสีฟัน แชมพู ซูเปอร์มาร์เก็ต")["category"] == "not_business"


def test_learned_gate_blocks_dark_and_passes_original():
    rgb, dig = q.load_document(sample("B39_dark"))
    assert not q.assess(rgb, dig).passed
    rgb, dig = q.load_document(sample("B39_orig"))
    rep = q.assess(rgb, dig)
    assert rep.passed and "unusable_prob" in rep.metrics
