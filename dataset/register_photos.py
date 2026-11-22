"""Set P — printed-and-photographed copies of synthetic receipts (real camera conditions, same ground truth).

1. Print some TEST-split images from dataset/images (any printer, A4 or receipt size).
2. Photograph each with a phone (normal office conditions; vary angle/lighting).
3. Save as dataset/real_photos/<DOCUMENT_ID>[_anything].jpg   e.g. D046_desk_lamp.jpg
4. python dataset/register_photos.py   → dataset/labels_photos.jsonl
5. python eval/run_eval.py --labels dataset/labels_photos.jsonl --split all --name photos_opus
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
labels = {json.loads(l)["document_id"]: json.loads(l) for l in (ROOT / "labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
out = []
for p in sorted((ROOT / "real_photos").glob("*")):
    if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".heic", ".webp"):
        continue
    doc_id = p.stem.split("_")[0].upper()
    if doc_id not in labels:
        print("skip (unknown id):", p.name)
        continue
    row = dict(labels[doc_id])
    if row["split"] != "test":
        print("warning: not a test-split document:", p.name)
    if row["content_case"].startswith("duplicate"):
        print("skip duplicates (pool order differs):", p.name)
        continue
    row.update(document_id=f"P_{p.stem}", image_path=f"dataset/real_photos/{p.name}", image_type="real_photo",
               image_quality_label="ok", expected_quality_gate="pass", file_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    if labels[doc_id]["expected_quality_gate"] == "block":  # the content is valid; the photo is new
        row.update(expected_validation_result="PASS", expected_flags=[], expected_failure_reason="")
    out.append(row)
with open(ROOT / "labels_photos.jsonl", "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"{len(out)} photos registered → dataset/labels_photos.jsonl")
