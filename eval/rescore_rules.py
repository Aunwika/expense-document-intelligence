"""Re-apply the CURRENT rule engine to a finished run's stored reader outputs (no model calls).
Writes a new run <run>_v2 and keeps the original untouched.

    python eval/rescore_rules.py test_main_ollama-qwen3.5-4b

The reader's values/states/category are unchanged; only the rule decisions (and the confidence default
for readers that report none) are recomputed. Duplicate results (R5) are reused from the original run.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))
from app.pipeline.categorize import keyword_category  # noqa: E402
from app.pipeline.rules import Company, overall_status, run_rules, RuleResult  # noqa: E402
from run_eval import charts, compute_metrics, report  # noqa: E402

run = sys.argv[1]
src, dst = ROOT / "eval/results" / run, ROOT / "eval/results" / (run + "_v2")
dst.mkdir(exist_ok=True)
co = Company(**{k: v for k, v in json.loads((ROOT / "dataset/company.json").read_text()).items() if not k.startswith("_")})
labels = [json.loads(l) for l in (ROOT / "dataset/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
preds = [json.loads(l) for l in (src / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
out = []
for p in preds:
    if p["stage"] == "done":
        present = {k for k, v in p["values"].items() if v not in (None, "")}
        no_conf = all(p["confidence"].get(k) == 0.5 for k in present)  # reader reported nothing → old default
        conf = {k: (1.0 if (no_conf and k in present) else v) for k, v in p["confidence"].items()}
        kw = keyword_category(p["values"].get("seller_name"), [], "")
        rules = run_rules(p["values"], p["states"], conf, co, p["duplicate"], p["category"] or "unknown",
                          p["category_confidence"] or 0.0, kw)
        if p["suspicious"]:
            rules.append(RuleResult("S1", "S1", "REVIEW", "prompt injection flagged", {}))
        p = dict(p, confidence=conf, ai_status=overall_status(rules),
                 rules=[{"code": r.code, "status": r.status, "message": r.message} for r in rules])
    out.append(p)
with open(dst / "predictions.jsonl", "w", encoding="utf-8") as f:
    for p in out:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
m = compute_metrics([r for r in labels if r["document_id"] in {p["document_id"] for p in out}], out)
m["meta"] = json.loads((src / "metrics.json").read_text(encoding="utf-8"))["meta"] | {"run": run + "_v2"}
(dst / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
charts(m, dst)
(dst / "report.md").write_text(report(m), encoding="utf-8")
shutil.copy(ROOT / "eval/results" / run / "predictions.jsonl", dst / "predictions_v1_original.jsonl")
print("→", dst / "report.md")
