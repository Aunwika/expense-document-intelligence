"""Final rule set (report/RULES.md): the 14 real-life situations of section 5, plus the edge cases behind each change.

A = "can it be reimbursed?" (E1–E8, S1) · B = "can the company claim the input VAT?" (R1–R8)
"""
from datetime import date

import pytest

from app.pipeline import expense
from app.pipeline.duplicates import Fingerprint
from app.pipeline.expense import ClaimContext, vat_status
from app.pipeline.rules import Company
from app.pipeline.run import decision, evaluate
from app.pipeline.schema import KEY_FIELDS
from app.pipeline.thai import make_valid_tax_id

CO = Company(tax_id="0105560000018", name="บริษัท เอกสารอัจฉริยะ (ตัวอย่าง) จำกัด",
             address="99/9 ถนนตัวอย่าง แขวงสุริยวงศ์ เขตบางรัก กรุงเทพมหานคร 10500", province="กรุงเทพมหานคร",
             name_en="Document Intelligence (Sample) Co., Ltd.")
SELLER_TAX = make_valid_tax_id("010555801234")
TODAY = date(2026, 11, 29)
CTX = dict(employee_name="สมหญิง ขายเก่ง", reference_date=TODAY, max_age_days=90)

RECEIPT = dict(document_type="tax_invoice_abbreviated", invoice_number="RC-001", invoice_date="2026-11-25",
               seller_name="ร้านอาหาร ครัวตัวอย่าง", seller_tax_id=SELLER_TAX,
               seller_address="1 ถนนสุขุมวิท แขวงคลองเตย เขตคลองเตย กรุงเทพมหานคร 10110",
               subtotal=1000.0, vat_amount=70.0, total_amount=1070.0, payment_status="paid",
               items=[{"description": "อาหาร", "amount": 1000.0}])
FULL_TI = RECEIPT | dict(document_type="tax_invoice_full", buyer_name=CO.name, buyer_tax_id=CO.tax_id,
                         buyer_address=CO.address)


def check(values: dict, fine: str, chosen: str | None = None, existing=(), currency="THB", **ctx):
    """Run every rule exactly as the app does; the category model's answer is fixed to `fine`."""
    expense.classify_text = lambda v, raw="": {"category": fine, "confidence": 0.95, "scores": {}}
    v = {k: None for k in KEY_FIELDS} | values
    st = {k: "present" if v.get(k) not in (None, "", "unknown") else "absent" for k in KEY_FIELDS}
    rules, _, _ = evaluate(v, st, {k: 1.0 for k in KEY_FIELDS}, CO, "sha-" + str(id(values)), None, list(existing),
                           "unknown", 0.9, currency=currency, ctx=ClaimContext(chosen_category=chosen, **(CTX | ctx)))
    by = {r.code: r for r in rules}
    return decision(rules), vat_status(rules), by


@pytest.fixture(autouse=True)
def _restore_classifier():
    original = expense.classify_text
    yield
    expense.classify_text = original


# ---------------------------------------------------------------- section 5 — 14 real situations
def test_01_client_meal_abbreviated_with_service_charge():
    a, b, r = check(RECEIPT | dict(subtotal=1000.0, vat_amount=77.0, total_amount=1177.0), "client_meal",
                    chosen="client_entertainment")
    assert a == "PASS" and "ค่าบริการ" in r["E5"].message
    assert b == "FAIL" and r["R1"].status == "FAIL"


def test_02_client_meal_full_tax_invoice_vat_is_blocked():
    a, b, r = check(FULL_TI, "client_meal", chosen="client_entertainment")
    assert a == "PASS"
    assert b == "FAIL" and r["R8"].status == "FAIL" and "82/5(4)" in r["R8"].message


def test_03_fuel_full_tax_invoice_vat_needs_vehicle_type():
    a, b, r = check(FULL_TI | dict(seller_name="สถานีบริการน้ำมัน ตัวอย่าง"), "fuel", chosen="mobility")
    assert a == "PASS"
    assert b == "REVIEW" and r["R8"].status == "REVIEW" and "รถกระบะ" in r["R8"].message


def test_04_hotel_out_of_province_both_ok():
    hotel = FULL_TI | dict(document_type="tax_invoice_receipt", seller_name="โรงแรมตัวอย่าง เชียงใหม่",
                           seller_address="10 ถ.นิมมานเหมินท์ ต.สุเทพ อ.เมือง จ.เชียงใหม่ 50200")
    a, b, r = check(hotel, "hotel", chosen="accommodation")
    assert a == "PASS" and b == "PASS"


def test_05_hotel_in_company_province_needs_manager():
    a, _, r = check(RECEIPT | dict(seller_name="โรงแรมกรุงเทพ"), "hotel", chosen="accommodation")
    assert a == "REVIEW" and r["E7"].status == "REVIEW"


def test_06_taxi_without_receipt_uses_substitute_receipt():
    sub = dict(document_type="substitute_receipt", invoice_date="2026-11-25", total_amount=180.0,
               items=[{"description": "ค่าแท็กซี่ไปพบลูกค้า", "amount": 180.0}])
    a, b, r = check(sub, "taxi", chosen="mobility")
    assert a == "REVIEW" and r["E1"].status == "REVIEW" and r["E2"].status == "NOT_APPLICABLE"
    assert r["E3"].status == "PASS"                       # no invoice number is normal on this form
    assert b == "FAIL"


def test_07_small_cafe_without_tax_id():
    a, b, r = check(RECEIPT | dict(seller_tax_id=None, document_type="general_receipt", vat_amount=None,
                                   subtotal=None, total_amount=80.0), "cafe")
    assert a == "REVIEW" and r["E2"].status == "REVIEW" and "ไม่มีเลขผู้เสียภาษี" in r["E2"].message
    assert b == "FAIL"


def test_08_receipt_addressed_to_our_company_in_english():
    a, _, r = check(RECEIPT | dict(buyer_name="Document Intelligence (Sample) Co., Ltd."), "office", chosen="office_comm")
    assert a == "PASS" and r["E6"].status == "PASS"


def test_09_full_tax_invoice_on_credit_is_not_proof_of_payment():
    a, _, r = check(FULL_TI | dict(payment_status="unpaid"), "office")
    assert a == "FAIL" and r["E1"].status == "FAIL"
    _, _, r = check(FULL_TI | dict(payment_status="unknown"), "office")
    assert r["E1"].status == "REVIEW"                      # a tax invoice is not a receipt unless it says paid


def test_10_bill_and_card_slip_are_not_receipts():
    assert check(RECEIPT | dict(document_type="bill"), "client_meal")[0] == "FAIL"
    a, _, r = check(RECEIPT | dict(document_type="other"), "cafe")
    assert a == "FAIL" and "บัตรเครดิต" in r["E1"].message


def test_11_receipt_of_another_company():
    assert check(RECEIPT | dict(buyer_name="บริษัท อื่น จำกัด"), "office")[2]["E6"].status == "FAIL"
    assert check(RECEIPT | dict(buyer_name="SWU Co., Ltd."), "hotel")[2]["E6"].status == "FAIL"   # English name on file


def test_12_receipt_already_submitted_by_a_colleague():
    prev = Fingerprint(7, "other-file", None, SELLER_TAX, "RC-001", "2026-11-25", 1070.0)
    a, b, r = check(RECEIPT, "office", existing=[prev])
    assert a == "FAIL" and r["E8"].status == "FAIL" and r["R5"].status == "FAIL"


def test_13_personal_shopping():
    a, _, r = check(RECEIPT | dict(seller_name="ร้านขายของใช้"), "not_business")
    assert a == "REVIEW" and r["E7"].status == "REVIEW"        # the model alone never blocks
    a, b, r = check(RECEIPT | dict(seller_name="ร้านขายของใช้"), "not_business", chosen="not_reimbursable")
    assert a == "FAIL" and r["E7"].status == "FAIL" and r["R8"].status == "FAIL"


def test_14_receipt_older_than_policy():
    a, _, r = check(RECEIPT | dict(invoice_date="2026-06-25"), "office")
    assert a == "REVIEW" and "เกินกำหนดส่งเบิก" in r["E3"].message


# ---------------------------------------------------------------- edge cases behind each change
def test_invalid_checksum_only_warns_for_reimbursement_but_reviews_vat():
    a, b, r = check(FULL_TI | dict(seller_tax_id="0105567890123"), "office", chosen="office_comm")
    assert a == "PASS" and r["E2"].status == "PASS" and "หมายเหตุ" in r["E2"].message
    assert r["R4"].status == "REVIEW" and b == "REVIEW"


def test_wrong_length_tax_id_is_review_not_fail():
    assert check(RECEIPT | dict(seller_tax_id="010555801234"), "office")[2]["E2"].status == "REVIEW"


def test_seller_tax_id_equal_to_ours_is_a_swap():
    assert check(RECEIPT | dict(seller_tax_id=CO.tax_id), "office")[2]["E2"].status == "REVIEW"


def test_missing_shop_name_is_fail_missing_address_is_review():
    assert check(RECEIPT | dict(seller_name=None), "office")[2]["E2"].status == "FAIL"
    assert check(RECEIPT | dict(seller_address=None), "office")[2]["E2"].status == "REVIEW"


def test_numbers_that_do_not_add_up_go_to_a_person():
    a, _, r = check(RECEIPT | dict(total_amount=1100.0), "office")
    assert a == "REVIEW" and r["E5"].status == "REVIEW"


def test_shop_without_vat_is_fine_to_reimburse_but_has_no_vat():
    a, b, r = check(RECEIPT | dict(document_type="general_receipt", subtotal=500.0, vat_amount=0.0, total_amount=500.0), "cafe")
    assert r["E5"].status == "PASS" and r["R7"].status == "FAIL"


def test_receipt_in_someone_elses_name():
    assert check(RECEIPT | dict(buyer_name="นาย สมชาย ใจดี"), "office")[2]["E6"].status == "REVIEW"
    assert check(RECEIPT | dict(buyer_name="คุณสมหญิง ขายเก่ง"), "office")[2]["E6"].status == "PASS"


def test_buyer_tax_id_of_our_company_wins_over_name():
    assert check(RECEIPT | dict(buyer_name="DI Sample", buyer_tax_id=CO.tax_id), "office")[2]["E6"].status == "PASS"


def test_future_date_and_missing_date():
    assert "อนาคต" in check(RECEIPT | dict(invoice_date="2026-12-25"), "office")[2]["E3"].message
    assert check(RECEIPT | dict(invoice_date=None), "office")[2]["E3"].status == "FAIL"


def test_employee_choice_that_disagrees_with_the_model_is_reviewed():
    assert check(RECEIPT, "fuel", chosen="office_comm")[2]["E7"].status == "REVIEW"
    assert check(RECEIPT, "office", chosen="office_comm")[2]["E7"].status == "PASS"


def test_vat_needs_every_tax_rule_including_duplicates_and_r8():
    _, b, _ = check(FULL_TI, "office", chosen="office_comm")
    assert b == "PASS"
    prev = Fingerprint(9, "x", None, SELLER_TAX, "RC-001", "2026-11-25", 1070.0)
    assert check(FULL_TI, "office", chosen="office_comm", existing=[prev])[1] == "FAIL"
