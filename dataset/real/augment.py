"""Grow the real-receipt set: every real photo → 12 versions taken under worse conditions (free, OpenCV only).

    .venv/bin/python dataset/real/augment.py

Because the starting point is a REAL photo, every version still looks real — we only change the camera
conditions. The ground truth is inherited from the hand-labelled original:
  mild   (rotate/perspective, JPEG, noise, dim, bright, shadow, smaller)  → same fields, same verdict
  severe (very dark, motion blur, out of focus, tiny, blown out)          → a person cannot read it either:
                                                                            expected quality gate = block, verdict REVIEW (re-take)
Splits are made by ORIGINAL photo (all versions of one receipt stay in one split) so nothing leaks into test.

Outputs
  dataset/real/augmented_private/<base>_<variant>.jpg      (all 41 × 12, kept local — real people/brands)
  dataset/real/public_images/<base>_<variant>.jpg           (only the 15 fictional AI receipts: safe to publish)
  dataset/real/private/labels_augmented.jsonl               (all rows)
  dataset/real/labels_public.jsonl                          (public rows only)
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEED = 20261129
MILD = ["orig", "rotate", "jpeg", "noise", "dim", "bright", "shadow", "small"]
SEVERE = ["dark", "motion", "defocus", "tiny", "blown"]


def load(path: Path) -> np.ndarray:
    im = cv2.imread(str(path), cv2.IMREAD_COLOR)
    return im


def variant(im: np.ndarray, kind: str, rng: np.random.Generator) -> tuple[np.ndarray, int]:
    """Returns (BGR image, jpeg quality)."""
    h, w = im.shape[:2]
    f = im.astype(np.float32)
    q = 90
    if kind == "orig":
        return im, 95
    if kind == "rotate":
        ang = float(rng.uniform(6, 12) * rng.choice([-1, 1]))
        k = 0.06 * min(h, w)
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = src + np.float32([[k, k * 0.5], [-k, 0], [0, 0], [k * 0.3, -k * 0.2]]) * float(rng.uniform(0.5, 1))
        M = cv2.getPerspectiveTransform(src, dst)
        out = cv2.warpPerspective(im, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
        R = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        return cv2.warpAffine(out, R, (w, h), borderMode=cv2.BORDER_REPLICATE), 90
    if kind == "jpeg":
        return im, int(rng.integers(18, 28))
    if kind == "noise":
        n = rng.normal(0, rng.uniform(7, 11), f.shape).astype(np.float32)
        return np.clip(f + n, 0, 255).astype(np.uint8), 88
    if kind == "dim":
        return np.clip(f * rng.uniform(0.55, 0.65), 0, 255).astype(np.uint8), 90
    if kind == "bright":
        return np.clip(f * 1.18 + 18, 0, 255).astype(np.uint8), 90
    if kind == "shadow":
        m = np.zeros((h, w), np.float32)
        cx, cy = rng.uniform(0.5, 0.9) * w, rng.uniform(0.1, 0.4) * h
        pts = np.int32([(cx + rng.uniform(-1, 1) * w * 0.3, cy + rng.uniform(-1, 1) * h * 0.25) for _ in range(6)]
                       + [(w + 20, cy - h * 0.1), (w + 20, cy + h * 0.4)])
        cv2.fillPoly(m, [cv2.convexHull(pts)], 1.0)
        m = cv2.GaussianBlur(m, (0, 0), max(h, w) * 0.03)
        return np.clip(f * (1 - 0.45 * m[..., None]), 0, 255).astype(np.uint8), 90
    if kind == "small":
        s = 1000 / max(h, w)
        return (cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else im), 88
    # ---- severe: a human cannot read the key figures any more
    if kind == "dark":
        g = np.power(f / 255, 1.4) * 255 * rng.uniform(0.10, 0.14)
        return np.clip(g + rng.normal(0, 5, f.shape), 0, 255).astype(np.uint8), 85
    if kind == "motion":
        L = max(9, int(0.035 * max(h, w)))
        kern = np.zeros((L, L), np.float32)
        kern[L // 2, :] = 1
        kern = cv2.warpAffine(kern, cv2.getRotationMatrix2D((L / 2 - 0.5, L / 2 - 0.5), float(rng.uniform(-30, 30)), 1.0), (L, L))
        return cv2.filter2D(im, -1, kern / kern.sum()), 88
    if kind == "defocus":
        return cv2.GaussianBlur(im, (0, 0), max(3.0, 0.0065 * max(h, w))), 88
    if kind == "tiny":
        s = 300 / max(h, w)
        return cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA), 80
    if kind == "blown":
        return np.clip(f * 3.2 + 90, 0, 255).astype(np.uint8), 88
    raise ValueError(kind)


def splits(labels: list[dict], rng: random.Random) -> dict[str, str]:
    """By original photo; stratified by verdict and origin. ≈ 50 % train / 17 % dev / 33 % test."""
    out: dict[str, str] = {}
    groups: dict[tuple, list[str]] = {}
    for r in labels:
        groups.setdefault((r["expected_expense"] == "PASS", r["origin"]), []).append(r["base_id"])
    for ids in groups.values():
        rng.shuffle(ids)
        n = len(ids)
        n_test = max(1, round(n * 0.33)) if n > 1 else 0
        n_dev = max(1, round(n * 0.17)) if n - n_test > 1 else 0
        for k, b in enumerate(ids):
            out[b] = "test" if k < n_test else ("dev" if k < n_test + n_dev else "train")
    return out


def main() -> None:
    labels = [json.loads(l) for l in (HERE / "private/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rng = random.Random(SEED)
    nrng = np.random.default_rng(SEED)
    split = splits(labels, rng)
    priv, pub = HERE / "augmented_private", HERE / "public_images"
    for d in (priv, pub):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    rows = []
    for r in labels:
        im = load(ROOT / r["source_file"])
        for kind in MILD + SEVERE:
            out, q = variant(im, kind, nrng)
            name = f"{r['base_id']}_{kind}.jpg"
            cv2.imwrite(str(priv / name), out, [cv2.IMWRITE_JPEG_QUALITY, q])
            severe = kind in SEVERE
            row = dict(document_id=f"{r['base_id']}_{kind}", base_id=r["base_id"], variant=kind, split=split[r["base_id"]],
                       origin=r["origin"], public=r["public"], image_path=f"dataset/real/augmented_private/{name}",
                       expected_quality_gate="block" if severe else "pass",
                       expected_expense="REVIEW" if severe else r["expected_expense"],
                       expense_reason="ภาพอ่านไม่ได้ ต้องถ่ายใหม่" if severe else r["expense_reason"],
                       vat_claimable=False, ground_truth=r["ground_truth"],
                       file_sha256=hashlib.sha256((priv / name).read_bytes()).hexdigest())
            if r["public"]:
                shutil.copyfile(priv / name, pub / name)
                row["public_image_path"] = f"dataset/real/public_images/{name}"
            rows.append(row)
    with open(HERE / "private/labels_augmented.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with open(HERE / "labels_public.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            if row["public"]:
                f.write(json.dumps({**row, "image_path": row["public_image_path"]}, ensure_ascii=False) + "\n")
    from collections import Counter
    print(len(rows), "images ·", Counter(r["split"] for r in rows), "· bases", Counter(split.values()))
    print("public:", sum(r["public"] for r in rows), "· gate block:", sum(r["expected_quality_gate"] == "block" for r in rows))


if __name__ == "__main__":
    main()
