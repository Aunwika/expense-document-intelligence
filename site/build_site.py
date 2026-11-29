"""Build the free GitHub Pages showcase into docs/ (Settings → Pages → Branch: main, folder: /docs).

    .venv/bin/python site/build_site.py

Copies only PUBLIC material: the fictional AI-made receipts (dataset/real/public_images, originals + a few conditions)
and the aggregate metrics (no real people's data). The page is static HTML + a little JS; no server, no cost.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    pub = [json.loads(l) for l in (ROOT / "dataset/real/labels_public.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    gallery = []
    for r in pub:
        if r["variant"] not in ("orig", "rotate", "dark", "motion"):
            continue
        src = ROOT / r["image_path"]
        im = cv2.imread(str(src))
        h, w = im.shape[:2]
        s = min(1.0, 900 / max(h, w))
        name = f"{r['document_id']}.jpg"
        cv2.imwrite(str(ASSETS / name), cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 82])
        g = r["ground_truth"]
        gallery.append({"img": f"assets/{name}", "id": r["document_id"], "variant": r["variant"],
                        "seller": g["seller_name"], "total": g["total_amount"], "category": g["category"],
                        "expected": r["expected_expense"], "reason": r["expense_reason"], "gate": r["expected_quality_gate"]})
    data = {"gallery": gallery}
    for key, path in (("quality", "eval/results/quality_gate/metrics.json"), ("category", "eval/results/category/metrics.json"),
                      ("real", "eval/results/real_test/metrics.json")):
        p = ROOT / path
        data[key] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    (DOCS / "data.js").write_text("window.SITE = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    shutil.copyfile(ROOT / "site/index.html", DOCS / "index.html")
    shutil.copyfile(ROOT / "site/guide.html", DOCS / "guide.html")   # user guide (screenshots live in docs/assets/guide)
    for name in ("invocheck-logo.svg", "invocheck-mark.svg"):
        shutil.copyfile(ROOT / "brand" / name, ASSETS / name)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    print(f"docs/ ready: {len(gallery)} gallery images, metrics: {[k for k in ('quality', 'category', 'real') if data[k]]}")


if __name__ == "__main__":
    main()
