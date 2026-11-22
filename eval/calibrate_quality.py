"""Print image-quality metrics per image type on the DEV split only (used to set quality.THRESHOLDS)."""
import json, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline import quality as q

split = sys.argv[1] if len(sys.argv) > 1 else "dev"
rows = [json.loads(l) for l in (ROOT / "dataset/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
by = defaultdict(list)
for r in rows:
    if r["split"] != split or r["content_case"] == "duplicate_same_file":
        continue
    rgb, dig = q.load_document(ROOT / r["image_path"])
    rep = q.assess(rgb, dig)
    by[r["image_type"]].append((r["document_id"], rep.metrics, [i["code"] for i in rep.issues]))
keys = ["blur_lapvar", "brightness", "contrast", "noise_sigma", "skew_deg", "glare_frac", "crop_ink_frac", "width"]
for t, items in sorted(by.items()):
    print(f"\n== {t} ({len(items)})")
    for did, m, iss in items:
        print(did, " ".join(f"{k[:6]}={m[k]}" for k in keys), iss)
