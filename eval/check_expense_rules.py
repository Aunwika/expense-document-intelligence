"""Rule check without the AI: feed each real receipt's hand-labelled truth to the rules as if it were read perfectly.
Shows whether the RULES agree with the labels (any disagreement here is a rule/label problem, not a reading problem).

    .venv/bin/python eval/check_expense_rules.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline.learned import COARSE  # noqa: E402
from app.pipeline.rules import Company  # noqa: E402
from app.pipeline.run import decision, evaluate  # noqa: E402
from app.pipeline.schema import KEY_FIELDS  # noqa: E402

co_json = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))
co = Company(tax_id=co_json["tax_id"], name=co_json["name"], address=co_json["address"], province=co_json["province"])
rows = [json.loads(l) for l in (ROOT / "dataset/real/private/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
from app.pipeline import expense  # noqa: E402

ok, bad = 0, []
for r in rows:
    g = r["ground_truth"]
    # isolate the rules: give E7 the true category (the category model is tested separately in train_category.py)
    expense.classify_text = lambda values, raw="", _c=g["category"]: {"category": _c, "confidence": 1.0, "scores": {}}
    v = {k: None for k in KEY_FIELDS}
    v.update(document_type={"invoice_receipt": "general_receipt"}.get(g["document_type"], g["document_type"]),
             seller_name=g["seller_name"], seller_tax_id=g["seller_tax_id"], invoice_number=g["invoice_number"],
             invoice_date=g["invoice_date"], subtotal=g["subtotal"], vat_amount=g["vat_amount"], total_amount=g["total_amount"],
             items=[], buyer_name={"person": "นาย ทดสอบ ใจดี", "other_company": "บริษัท อื่นๆ จำกัด"}.get(g["buyer"]))
    st = {k: ("present" if v[k] not in (None, "") else "absent") for k in KEY_FIELDS}
    for k, s in g["field_status"].items():
        if s == "unreadable":
            st[k] = "unreadable"
    if g["buyer"] == "redacted":
        st["buyer_name"] = "unreadable"
    if "Bangkok" in (g["seller_name"] or "") or r["base_id"] in ("B38", "B23"):
        v["seller_address"] = "Bangkok 10110"
    conf = {k: 1.0 for k in KEY_FIELDS}
    rules, _, _ = evaluate(v, st, conf, co, "x" + r["base_id"], None, [], COARSE[g["category"]], 0.9,
                           currency="USD" if r["base_id"] == "B32" else ("PHP" if r["base_id"] == "B34" else "THB"))
    got = decision(rules)
    if got == r["expected_expense"]:
        ok += 1
    else:
        bad.append((r["base_id"], r["expected_expense"], got, [f"{x.code}:{x.status}:{x.message[:40]}" for x in rules
                                                                if x.code[0] in "ES" and x.status != "PASS" and x.status != "NOT_APPLICABLE"]))
print(f"rules agree with labels on {ok}/{len(rows)}")
for b in bad:
    print(b)
