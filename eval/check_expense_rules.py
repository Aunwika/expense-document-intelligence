"""Rule check without the AI: feed each real receipt's hand-labelled truth to the rules as if it were read perfectly.
Shows whether the RULES agree with the labels (any disagreement here is a rule/label problem, not a reading problem).

    .venv/bin/python eval/check_expense_rules.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline.learned import COARSE  # noqa: E402
from app.pipeline.rules import Company  # noqa: E402
from app.pipeline.run import decision, evaluate  # noqa: E402
from app.pipeline.schema import KEY_FIELDS  # noqa: E402

co_json = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))
co = Company(tax_id=co_json["tax_id"], name=co_json["name"], address=co_json["address"], province=co_json["province"],
             name_en=co_json.get("name_en", ""))
rows = [json.loads(l) for l in (ROOT / "dataset/real/private/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
from app.pipeline import expense  # noqa: E402
from app.pipeline.expense import ClaimContext  # noqa: E402

EMPLOYEE = "สมหญิง ขายเก่ง"  # same claimant as in run_real_eval.py


def claim_context(g: dict) -> ClaimContext:
    """Evaluation assumption: the demo employee submits each receipt 7 days after its date."""
    ref = date.fromisoformat(g["invoice_date"]) + timedelta(days=7) if g.get("invoice_date") else None
    return ClaimContext(employee_name=EMPLOYEE, reference_date=ref, max_age_days=90)


ok, bad = 0, []
for r in rows:
    g = r["ground_truth"]
    # isolate the rules: give E7/R8 the true category (the category model is tested separately in train_category.py)
    expense.classify_text = lambda values, raw="", _c=g["category"]: {"category": _c, "confidence": 1.0, "scores": {}}
    v = {k: None for k in KEY_FIELDS}
    buyer = g.get("buyer_name") or ({"person": "นาย ทดสอบ ใจดี", "other_company": "บริษัท อื่นๆ จำกัด"}.get(g["buyer"]))
    v.update(document_type={"invoice_receipt": "general_receipt"}.get(g["document_type"], g["document_type"]),
             seller_name=g["seller_name"], seller_tax_id=g["seller_tax_id"], invoice_number=g["invoice_number"],
             invoice_date=g["invoice_date"], subtotal=g["subtotal"], vat_amount=g["vat_amount"], total_amount=g["total_amount"],
             seller_address=g.get("seller_address"), buyer_name=buyer, buyer_tax_id=g.get("buyer_tax_id"),
             payment_status=g.get("payment_status", "unknown"), items=[])
    st = {k: ("present" if v[k] not in (None, "", "unknown") else "absent") for k in KEY_FIELDS}
    for k, s in g["field_status"].items():
        if s == "unreadable":
            st[k] = "unreadable"
    conf = {k: 1.0 for k in KEY_FIELDS}
    rules, _, _ = evaluate(v, st, conf, co, "x" + r["base_id"], None, [], COARSE[g["category"]], 0.9,
                           currency="USD" if r["base_id"] == "B32" else ("PHP" if r["base_id"] == "B34" else "THB"),
                           ctx=claim_context(g))
    got = decision(rules)
    if got == r["expected_expense"]:
        ok += 1
    else:
        bad.append((r["base_id"], r["expected_expense"], got, [f"{x.code}:{x.status}:{x.message[:50]}" for x in rules
                                                                if x.code[0] in "ES" and x.status != "PASS" and x.status != "NOT_APPLICABLE"]))
print(f"rules agree with labels on {ok}/{len(rows)}")
for b in bad:
    print(b)
