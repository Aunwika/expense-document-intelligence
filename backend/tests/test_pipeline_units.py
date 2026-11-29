"""Unit tests: Thai helpers, rule engine, duplicate detection, quality metrics."""
import numpy as np
import pytest

from app.pipeline import quality as q
from app.pipeline.duplicates import Fingerprint, find_duplicate
from app.pipeline.rules import (FAIL, NA, PASS, REVIEW, Company, DocInput, overall_status, r8_blocked_input_vat,
                                r1_document_type, r2_company_name, r3_tax_id, r4_mandatory_fields, r6_amount_extraction,
                                r7_amount_consistency)
from app.pipeline.thai import address_complete, digits_only, find_province, make_valid_tax_id, tax_id_checksum_ok
from conftest import sample

CO = Company(tax_id="0105560000018", name="บริษัท เอกสารอัจฉริยะ (ตัวอย่าง) จำกัด", province="กรุงเทพมหานคร")
GOOD = {
    "document_type": "tax_invoice_full", "invoice_number": "INV-1", "invoice_date": "2026-11-01",
    "seller_name": "ร้าน ก", "seller_tax_id": make_valid_tax_id("010555000001"),
    "seller_address": "1 ถนนสีลม แขวงสีลม เขตบางรัก กรุงเทพมหานคร 10500", "seller_phone": "02-000-0000",
    "buyer_name": CO.name, "buyer_tax_id": CO.tax_id, "buyer_address": "99/9 ถนนตัวอย่าง กรุงเทพมหานคร 10500",
    "subtotal": 100.0, "vat_amount": 7.0, "total_amount": 107.0, "items": [{"description": "สินค้า", "amount": 100.0}],
}


def doc(**over):
    v = GOOD | over
    return DocInput(v, {}, {k: 0.99 for k in v})


# ------------------------------------------------------------ thai helpers
def test_company_tax_id_checksum_valid():
    assert tax_id_checksum_ok("0105560000018")
    assert not tax_id_checksum_ok("0105560000017")
    assert not tax_id_checksum_ok("010556000001")


def test_thai_digits_and_address():
    assert digits_only("๐๑๐-๕๕๖ 000018") == "010556000018"
    ok, missing = address_complete("99/9 ถนนตัวอย่าง")
    assert not ok and "จังหวัด" in missing and "รหัสไปรษณีย์" in missing
    assert find_province("ต.สุเทพ อ.เมือง เชียงใหม่ 50200") == "เชียงใหม่"
    assert find_province("แขวงสีลม กทม.") == "กรุงเทพมหานคร"


# ------------------------------------------------------------ rules
def test_happy_path_all_pass():
    d = doc()
    for r in (r1_document_type(d), r2_company_name(d, CO), r3_tax_id(d, CO), r4_mandatory_fields(d),
              r6_amount_extraction(d), r7_amount_consistency(d), r8_blocked_input_vat("office", None)):
        assert r.status == PASS, (r.code, r.message)


@pytest.mark.parametrize("t,status", [("tax_invoice_abbreviated", FAIL), ("general_receipt", FAIL),
                                      ("unknown", REVIEW), ("tax_invoice_receipt", PASS)])
def test_r1_types(t, status):
    assert r1_document_type(doc(document_type=t)).status == status


@pytest.mark.parametrize("tax,status,word", [
    ("010556000018", FAIL, "ขาด 1"), ("01055600000188", FAIL, "เกิน 1"), ("0105560000019", FAIL, "ไม่ตรง"), (None, FAIL, "ไม่พบ"),
])
def test_r3_tax_id_cases(tax, status, word):
    r = r3_tax_id(doc(buyer_tax_id=tax), CO)
    assert r.status == status and word in r.message


def test_r3_low_confidence_is_review_not_fail():
    d = doc(buyer_tax_id="0105560000019")
    d.conf["buyer_tax_id"] = 0.5
    assert r3_tax_id(d, CO).status == REVIEW


def test_r3_unreadable_state_is_review():
    d = DocInput(GOOD | {"buyer_tax_id": None}, {"buyer_tax_id": "unreadable"}, {})
    assert r3_tax_id(d, CO).status == REVIEW


def test_r3_seller_buyer_swap_detected():
    d = doc(buyer_tax_id=None, seller_tax_id=CO.tax_id)
    r = r3_tax_id(d, CO)
    assert r.status == REVIEW and "ผู้ขาย" in r.message


def test_r2_skipped_without_company_name():
    assert r2_company_name(doc(), Company(tax_id=CO.tax_id)).status == NA


def test_r4_phone_is_warning_only():
    r = r4_mandatory_fields(doc(seller_phone=None))
    assert r.status == PASS and r.details["warnings"]


def test_r4_missing_invoice_number_fails():
    assert r4_mandatory_fields(doc(invoice_number=None)).status == FAIL


def test_r6_never_guesses_amount():
    d = DocInput(GOOD | {"total_amount": None}, {"total_amount": "unreadable"}, {})
    assert r6_amount_extraction(d).status == REVIEW


def test_r7_vat_mismatch():
    assert r7_amount_consistency(doc(vat_amount=30.0, total_amount=130.0)).status == FAIL
    assert r7_amount_consistency(doc(subtotal=None)).status == NA


def test_r4_missing_items_is_review():
    assert r4_mandatory_fields(doc(items=[])).status == REVIEW


def test_r8_blocked_input_vat():
    assert r8_blocked_input_vat("client_meal", None).status == FAIL
    assert r8_blocked_input_vat("cafe", "client_entertainment").status == FAIL
    assert r8_blocked_input_vat("fuel", "mobility").status == REVIEW
    assert r8_blocked_input_vat("cafe", None).status == REVIEW
    assert r8_blocked_input_vat("hotel", "accommodation").status == PASS


def test_overall_status_priority():
    from app.pipeline.rules import RuleResult
    mk = lambda s: RuleResult("X", "x", s, "")  # noqa: E731
    assert overall_status([mk(PASS), mk(REVIEW), mk(FAIL)]) == FAIL
    assert overall_status([mk(PASS), mk(REVIEW)]) == REVIEW
    assert overall_status([mk(PASS), mk(NA)]) == PASS


# ------------------------------------------------------------ duplicates
def fp(i, sha="a", ph=None, seller="0105550000013", inv="INV-1", date="2026-11-01", total=107.0):
    return Fingerprint(i, sha, ph, seller, inv, date, total)


def test_dup_exact_and_fields_and_near():
    assert find_duplicate(fp(2, sha="x"), [fp(1, sha="x")])["level"] == "exact_file"
    assert find_duplicate(fp(2, sha="y"), [fp(1)])["level"] == "same_fields"
    assert find_duplicate(fp(2, sha="y", inv="INV-7"), [fp(1)])["level"] == "near_fields"
    assert find_duplicate(fp(2, sha="y", inv="ZZZ-999", total=50.0), [fp(1)])["level"] == "none"


def test_dup_phash_requires_business_field():
    a = fp(1, ph="ffffffffffffffff", total=10.0, seller="1")
    b = fp(2, sha="z", ph="ffffffffffffffff", total=99.0, seller="2", inv="OTHER")
    assert find_duplicate(b, [a])["level"] == "none"       # same template look-alike is NOT a duplicate
    c = fp(3, sha="w", ph="ffffffffffffffff", total=10.0, seller="3", inv="OTHER")
    assert find_duplicate(c, [a])["level"] == "similar_image"


# ------------------------------------------------------------ quality
def test_quality_blocks_dark_and_blurry_dev_samples():
    rgb, dig = q.load_document(sample("D041_valid_dark"))
    assert any(i["code"] == "too_dark" for i in q.assess(rgb, dig).issues)
    rgb, dig = q.load_document(sample("D034_valid_blurry"))
    assert not q.assess(rgb, dig).passed


def test_quality_passes_clean_and_detects_low_res():
    rgb, dig = q.load_document(sample("D004_valid_clean_photo"))
    assert q.assess(rgb, dig).passed
    small = np.full((300, 200, 3), 255, np.uint8)
    assert any(i["code"] == "low_resolution" for i in q.assess(small, False).issues)


def test_pdf_is_digital():
    rgb, dig = q.load_document(sample("D019_valid_digital_pdf"))
    assert dig and q.assess(rgb, dig).passed
