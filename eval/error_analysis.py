"""Error analysis for one evaluation run: which fields the reader got wrong, how, and why
valid documents were stopped. Writes eval/results/<run>/error_analysis.md.

    python eval/error_analysis.py test_main_ollama-qwen3.5-4b
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from run_eval import FIELDS, field_match  # noqa: E402


def classify(field: str, pred, gt) -> str:
    """Name the kind of mistake so patterns become visible."""
    if pred in (None, ""):
        return "missing (null)"
    if field.endswith("tax_id"):
        p, g = "".join(c for c in str(pred) if c.isdigit()), str(gt)
        if len(p) != len(g):
            return f"length {len(p)} vs {len(g)}"
        return f"{sum(a != b for a, b in zip(p, g))} digit(s) differ"
    if field == "invoice_date":
        return "wrong year" if str(pred)[4:] == str(gt)[4:] else "wrong day/month"
    if field in ("subtotal", "vat_amount", "total_amount"):
        return "different amount"
    if field == "invoice_number":
        return "character confusion (e.g. I↔1, O↔0)" if len(str(pred)) == len(str(gt)) else "length differs"
    if field.endswith("name") or field.endswith("address"):
        return "Thai spelling / spacing differs"
    return "different value"


def main(run: str) -> None:
    out = ROOT / "eval" / "results" / run
    labels = {json.loads(l)["document_id"]: json.loads(l) for l in (ROOT / "dataset/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    kinds: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, list] = defaultdict(list)
    stopped_valid = []
    for p in preds:
        r = labels[p["document_id"]]
        if p["stage"] != "done" or r["content_case"] == "non_invoice":
            continue
        gt, st = r["ground_truth"], r["ground_truth"].get("field_status", {})
        for f in FIELDS:
            if st.get(f, "present") != "present":
                continue
            if not field_match(f, p["values"].get(f), gt.get(f)):
                k = classify(f, p["values"].get(f), gt.get(f))
                kinds[f][k] += 1
                if len(examples[f]) < 3:
                    examples[f].append((p["document_id"], p["values"].get(f), gt.get(f)))
        if r["expected_validation_result"] == "PASS" and p["ai_status"] != "PASS":
            why = [f"{x['code']}: {x['message']}" for x in p["rules"] if x["status"] != "PASS"]
            stopped_valid.append((p["document_id"], r["image_type"], p["ai_status"], why))
    rule_blame = Counter(w.split(":")[0] for _, _, _, ws in stopped_valid for w in ws)
    L = [f"# Error analysis — `{run}`", "", "Generated from `predictions.jsonl` (no hand-entered numbers).", "",
         "## Field errors by type", "", "| Field | errors | error types | examples (predicted → truth) |", "|---|---:|---|---|"]
    for f in FIELDS:
        if kinds[f]:
            ex = "; ".join(f"{d}: `{pv}` → `{gv}`" for d, pv, gv in examples[f])
            L.append(f"| {f} | {sum(kinds[f].values())} | " + ", ".join(f"{k} ×{n}" for k, n in kinds[f].most_common())
                     + f" | {ex} |")
    L += ["", f"## Valid documents that were stopped ({len(stopped_valid)})", "",
          "Rules responsible: " + ", ".join(f"{k} ×{n}" for k, n in rule_blame.most_common()), "",
          "| Document | image | system result | reasons |", "|---|---|---|---|"]
    for d, it, s, why in stopped_valid:
        L.append(f"| {d} | {it} | {s} | {'<br>'.join(why)[:400]} |")
    (out / "error_analysis.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test_main_ollama-qwen3.5-4b")
