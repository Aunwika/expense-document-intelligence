"""Train the learned quality gate on the real receipts (+ degraded versions) and compare with the round-1 gate.

    .venv/bin/python eval/train_quality.py

train split → fit logistic regression · dev split → choose the threshold · test split → report (never tuned on).
Writes backend/app/models/quality_gate.json and eval/results/quality_gate/{metrics.json,report.md}.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline import learned, quality as q  # noqa: E402

LABELS = ROOT / "dataset/real/private/labels_augmented.jsonl"
OUT = ROOT / "eval/results/quality_gate"


def old_gate(m: dict) -> bool:
    """Round-1 rule: True = block."""
    t = q.THRESHOLDS
    return min(m["width"], m["height"]) < t["min_side_px"] or m["brightness"] < t["dark_mean"] or m["blur_lapvar"] < t["blur_lapvar"]


def confusion(y: np.ndarray, pred: np.ndarray) -> dict:
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None, "recall": round(tp / (tp + fn), 4) if tp + fn else None,
            "false_block_rate": round(fp / (fp + tn), 4) if fp + tn else None, "accuracy": round((tp + tn) / len(y), 4)}


def main() -> None:
    from sklearn.linear_model import LogisticRegression

    (learned.MODELS / "quality_gate.json").unlink(missing_ok=True)  # features must not depend on an old model
    learned.reset_cache()
    rows = [json.loads(l) for l in LABELS.read_text(encoding="utf-8").splitlines() if l.strip()]
    X, y, split, metr = [], [], [], []
    for r in rows:
        rgb, dig = q.load_document(ROOT / r["image_path"])
        m = q.assess(rgb, dig).metrics
        X.append(learned.gate_features(m)); y.append(1 if r["expected_quality_gate"] == "block" else 0)
        split.append(r["split"]); metr.append(m)
    X, y, split = np.array(X), np.array(y), np.array(split)
    mu, sd = X[split == "train"].mean(0), X[split == "train"].std(0) + 1e-6
    Z = (X - mu) / sd
    clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(Z[split == "train"], y[split == "train"])
    p = clf.predict_proba(Z)[:, 1]
    # threshold on dev: fewest errors, ties → fewer false blocks (re-taking a good photo annoys employees)
    best = min(np.arange(0.2, 0.81, 0.02), key=lambda t: (((p[split == "dev"] >= t) != y[split == "dev"]).sum(),
                                                         ((p[split == "dev"] >= t) & (y[split == "dev"] == 0)).sum()))
    thr = float(round(best, 2))
    model = {"weights": clf.coef_[0].round(6).tolist(), "bias": float(clf.intercept_[0]), "mean": mu.round(6).tolist(),
             "std": sd.round(6).tolist(), "threshold": thr,
             "features": ["log_blur", "log_tile_sharp_p90", "sharp_tile_share", "brightness", "contrast", "bright_frac",
                          "dark_frac", "log_min_side", "log_noise"],
             "trained_on": f"{int((split == 'train').sum())} photos (train split of dataset/real)"}
    (learned.MODELS / "quality_gate.json").write_text(json.dumps(model, indent=1), encoding="utf-8")
    res = {"threshold": thr}
    for s in ("train", "dev", "test"):
        k = split == s
        res[s] = {"n": int(k.sum()), "learned": confusion(y[k], (p[k] >= thr).astype(int)),
                  "round1_rules": confusion(y[k], np.array([old_gate(m) for m, kk in zip(metr, k) if kk]).astype(int))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    t = res["test"]
    L = ["# Quality gate: learned vs round-1 rules (test split, never used for training or threshold)", "",
         f"Test photos: {t['n']} (from {len({r['base_id'] for r in rows if r['split'] == 'test'})} real receipts never seen in training)", "",
         "| Gate | precision (block) | recall (block) | false-block rate on readable photos | accuracy |", "|---|---:|---:|---:|---:|"]
    for k, lab in (("round1_rules", "Round 1 (hand-set thresholds)"), ("learned", f"Learned (logistic regression, threshold {thr})")):
        c = t[k]
        L.append(f"| {lab} | {c['precision']} | {c['recall']} | {c['false_block_rate']} | {c['accuracy']} |")
    L += ["", "Feature weights (standardised): " + ", ".join(f"{n} {w:+.2f}" for n, w in zip(model["features"], model["weights"]))]
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
