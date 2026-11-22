"""Sanity check of the rule engine against the dataset's specification, using MOCK extraction
(ground-truth values). This tests the RULES, not the AI. Default: dev split only."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline.run import process_document
from app.pipeline.extractors import MockExtractor
from app.pipeline.rules import Company
from app.pipeline.duplicates import Fingerprint

split = sys.argv[1] if len(sys.argv) > 1 else "dev"
co = Company(**{k: v for k, v in json.load(open(ROOT / "dataset/company.json")).items() if not k.startswith("_")})
rows = [json.loads(l) for l in open(ROOT / "dataset/labels.jsonl", encoding="utf-8") if l.strip()]
rows = [r for r in rows if split == "all" or r["split"] == split]
ex, fps, bad = MockExtractor(), [], 0
for r in rows:
    res = process_document(ROOT / r["image_path"], co, fps, ex, receipt_id=len(fps) + 1)
    if res.stage == "done":
        v = res.values
        fps.append(Fingerprint(len(fps) + 1, res.sha256, res.phash, v.get("seller_tax_id"), v.get("invoice_number"),
                               v.get("invoice_date"), v.get("total_amount")))
    flagged = {x.code for x in res.rules if x.status != "PASS"} | ({"QUALITY"} if res.stage == "quality_failed" else set())
    exp_flags = set(r["expected_flags"]) - {"S1"}  # S1 comes from the AI reader, not from mock values
    if res.ai_status != r["expected_validation_result"] or not exp_flags <= flagged:
        bad += 1
        print(r["document_id"], r["content_case"], r["image_type"], "exp", r["expected_validation_result"],
              sorted(exp_flags), "got", res.ai_status, sorted(flagged))
print(f"{split}: mismatches {bad} / {len(rows)}")
