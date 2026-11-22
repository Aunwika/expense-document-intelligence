"""Recompute metrics/report/charts for an existing run from its predictions.jsonl (no model calls).
Use after changing the comparison rules so every run is scored by the same code.

    python eval/recompute.py test_main_ollama-qwen3.5-4b [more runs…]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from run_eval import charts, compute_metrics, report  # noqa: E402

labels = [json.loads(l) for l in (ROOT / "dataset/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
for run in sys.argv[1:]:
    out = ROOT / "eval/results" / run
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = {p["document_id"] for p in preds}
    rows = [r for r in labels if r["document_id"] in ids]
    old = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    m = compute_metrics(rows, preds)
    m["meta"] = old["meta"]
    (out / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    charts(m, out)
    (out / "report.md").write_text(report(m), encoding="utf-8")
    print(run, "recomputed:", len(rows), "documents")
