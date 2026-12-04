"""Evaluate the whole system on the REAL receipts that were never used for training the models (test split). Note: the rules were adjusted after trying this set, so re-measure on new receipts.

    .venv/bin/python eval/run_real_eval.py            # resumes if interrupted
    .venv/bin/python eval/run_real_eval.py --report   # only rebuild the report from saved predictions

Per receipt: the original photo + 3 everyday degradations (rotate/perspective, heavy JPEG, dim light) + 5 severe ones
(very dark, motion blur, out of focus, tiny, blown out). Free: local Ollama model, ~1 min per readable photo.
Predictions contain real people's data → eval/results/real_test/private/ (git-ignored); the report has numbers only.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))

from app.core.config import get_settings  # noqa: E402
from app.pipeline.duplicates import Fingerprint  # noqa: E402
from app.pipeline.expense import ClaimContext, vat_status  # noqa: E402
from app.pipeline.extractors import build_extractor  # noqa: E402
from app.pipeline.learned import COARSE  # noqa: E402
from app.pipeline.rules import Company  # noqa: E402
from app.pipeline.run import process_document  # noqa: E402
from run_eval import field_match  # noqa: E402

OUT = ROOT / "eval/results/real_test"
PRIV = OUT / "private"
VARIANTS = ["orig", "rotate", "jpeg", "dim", "dark", "motion", "defocus", "tiny", "blown"]
FIELDS = ["seller_tax_id", "invoice_number", "invoice_date", "subtotal", "vat_amount", "total_amount"]
EMPLOYEE = "สมหญิง ขายเก่ง"  # the demo claimant (same as eval/check_expense_rules.py)


def claim_context(r: dict) -> ClaimContext:
    """Assumption: the employee submits the receipt 7 days after the date printed on it (policy: within 90 days)."""
    d = r["ground_truth"].get("invoice_date")
    return ClaimContext(employee_name=EMPLOYEE, reference_date=date.fromisoformat(d) + timedelta(days=7) if d else None,
                        max_age_days=90)


def rows() -> list[dict]:
    allr = [json.loads(l) for l in (ROOT / "dataset/real/private/labels_augmented.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in allr if r["split"] == "test" and r["variant"] in VARIANTS]


def run() -> None:
    PRIV.mkdir(parents=True, exist_ok=True)
    pred_path = PRIV / "predictions.jsonl"
    done = {json.loads(l)["document_id"] for l in pred_path.read_text(encoding="utf-8").splitlines() if l.strip()} if pred_path.exists() else set()
    s = get_settings()
    cj = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))
    co = Company(tax_id=cj["tax_id"], name=cj["name"], address=cj["address"], province=cj["province"],
                 name_en=cj.get("name_en", ""))
    ex = build_extractor("ollama", s.ollama_model, s.ollama_url)
    todo = [r for r in rows() if r["document_id"] not in done]
    print(f"{len(todo)} to go ({len(done)} already done)", flush=True)
    for i, r in enumerate(todo, 1):
        t = time.time()
        res = process_document(ROOT / r["image_path"], co, [], ex, receipt_id=i,  # no pool: duplicates are tested elsewhere
                               ctx=claim_context(r))
        p = {"document_id": r["document_id"], "stage": res.stage, "decision": res.ai_status, "error": res.error,
             "vat_claimable": res.vat_claimable, "vat_status": vat_status(res.rules) if res.rules else None,
             "fine_category": (res.fine_category or {}).get("category"),
             "values": {k: res.values.get(k) for k in FIELDS + ["document_type", "seller_name", "seller_address",
                                                                 "buyer_name", "buyer_tax_id", "payment_status"]},
             "rules": [{"code": x.code, "status": x.status, "message": x.message} for x in res.rules],
             "quality": res.quality, "latency_ms": res.timings_ms.get("total"), "ai_ms": res.timings_ms.get("ai")}
        with open(pred_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
        print(f"[{i}/{len(todo)}] {r['document_id']:12s} {res.stage:15s} {res.ai_status:6s} exp {r['expected_expense']:6s} "
              f"{time.time() - t:5.0f}s", flush=True)


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    return p, r, (2 * p * r / (p + r) if p and r else None)


def report() -> None:
    labels = {r["document_id"]: r for r in rows()}
    preds = [json.loads(l) for l in (PRIV / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    preds = [p for p in preds if p["document_id"] in labels]
    m: dict = {"n_documents": len(preds), "n_receipts": len({labels[p["document_id"]]["base_id"] for p in preds})}
    # decision (3 classes) and "can be paid" (PASS) as a binary
    m["decision_accuracy"] = round(sum(p["decision"] == labels[p["document_id"]]["expected_expense"] for p in preds) / len(preds), 4)
    tp = sum(p["decision"] == "PASS" and labels[p["document_id"]]["expected_expense"] == "PASS" for p in preds)
    fp = sum(p["decision"] == "PASS" and labels[p["document_id"]]["expected_expense"] != "PASS" for p in preds)
    fn = sum(p["decision"] != "PASS" and labels[p["document_id"]]["expected_expense"] == "PASS" for p in preds)
    n_bad = sum(labels[p["document_id"]]["expected_expense"] != "PASS" for p in preds)
    n_good = len(preds) - n_bad
    m["wrongly_paid_rate"] = round(fp / n_bad, 4) if n_bad else None      # false acceptance — the costly error
    m["good_receipt_stopped_rate"] = round(fn / n_good, 4) if n_good else None
    p_, r_, f_ = prf(tp, fp, fn)
    m["pass_precision"], m["pass_recall"] = (round(p_, 4) if p_ else p_), (round(r_, 4) if r_ else r_)
    # gate
    gtp = sum(p["stage"] == "quality_failed" and labels[p["document_id"]]["expected_quality_gate"] == "block" for p in preds)
    gfp = sum(p["stage"] == "quality_failed" and labels[p["document_id"]]["expected_quality_gate"] == "pass" for p in preds)
    gfn = sum(p["stage"] != "quality_failed" and labels[p["document_id"]]["expected_quality_gate"] == "block" for p in preds)
    gp, gr, _ = prf(gtp, gfp, gfn)
    m["gate_precision"], m["gate_recall"] = (round(gp, 4) if gp else gp), (round(gr, 4) if gr else gr)
    # fields + category on photos the system read
    read = [p for p in preds if p["stage"] == "done"]
    per = {}
    for f in FIELDS:
        ok = n = 0
        for p in read:
            g = labels[p["document_id"]]["ground_truth"]
            if g["field_status"].get(f) != "present":
                continue
            n += 1
            ok += field_match(f, p["values"].get(f), g[f])
        per[f] = round(ok / n, 4) if n else None
    m["field_accuracy"] = per
    cat = [p for p in read if p["fine_category"]]
    m["category_fine_accuracy"] = round(sum(p["fine_category"] == labels[p["document_id"]]["ground_truth"]["category"] for p in cat) / len(cat), 4) if cat else None
    m["category_group_accuracy"] = round(sum(COARSE[p["fine_category"]] == COARSE[labels[p["document_id"]]["ground_truth"]["category"]] for p in cat) / len(cat), 4) if cat else None
    lat = sorted(p["latency_ms"] for p in read if p["latency_ms"])
    m["latency_ms_p50"] = round(statistics.median(lat)) if lat else None
    m["latency_ms_p95"] = round(lat[int(0.95 * (len(lat) - 1))]) if lat else None
    m["vat_claimable_rate"] = round(sum(p["vat_claimable"] for p in read) / len(read), 4) if read else None
    m["cost_per_document_thb"] = 0
    by_var = {}
    for v in VARIANTS:
        ps = [p for p in preds if p["document_id"].endswith("_" + v)]
        if ps:
            by_var[v] = round(sum(p["decision"] == labels[p["document_id"]]["expected_expense"] for p in ps) / len(ps), 3)
    m["decision_accuracy_by_condition"] = by_var
    blame = Counter(x["code"] for p in read for x in p["rules"]
                    if x["code"][0] == "E" and x["status"] != "PASS" and x["status"] != "NOT_APPLICABLE"
                    and labels[p["document_id"]]["expected_expense"] == "PASS")
    m["rules_stopping_good_receipts"] = dict(blame.most_common())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    L = ["# Evaluation on real receipts (test split — never used to train the models; rules were adjusted after trying this set)", "",
         f"{m['n_documents']} photos from {m['n_receipts']} real receipts · local AI (Ollama qwen3.5:4b) · cost 0 บาท", "",
         "| Metric | Value |", "|---|---:|",
         f"| Decision accuracy (PASS / REVIEW / FAIL) | {m['decision_accuracy']:.1%} |",
         f"| Bad receipts wrongly marked payable (false acceptance) | {m['wrongly_paid_rate']:.1%} |" if m["wrongly_paid_rate"] is not None else "",
         f"| Good receipts stopped (false rejection) | {m['good_receipt_stopped_rate']:.1%} |" if m["good_receipt_stopped_rate"] is not None else "",
         f"| Quality gate precision / recall (block) | {m['gate_precision']} / {m['gate_recall']} |",
         f"| Category accuracy: 15 classes / 5 groups | {m['category_fine_accuracy']} / {m['category_group_accuracy']} |",
         f"| Latency P50 / P95 (readable photos) | {m['latency_ms_p50'] / 1000:.0f} s / {m['latency_ms_p95'] / 1000:.0f} s |" if lat else "",
         "", "Field exact match (fields printed on the receipt): " + ", ".join(f"{k} {v:.0%}" for k, v in per.items() if v is not None),
         "", "Decision accuracy by photo condition: " + ", ".join(f"{k} {v:.0%}" for k, v in by_var.items()),
         "", "Rules that stopped good receipts: " + ", ".join(f"{k} ×{v}" for k, v in m["rules_stopping_good_receipts"].items())]
    (OUT / "report.md").write_text("\n".join(x for x in L if x is not None) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if "--report" not in sys.argv:
        run()
    report()
