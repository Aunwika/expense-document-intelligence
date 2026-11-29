"""Small models trained on our own data, stored as plain JSON (no pickles, no extra runtime dependency).

* quality gate — logistic regression on image-quality features → probability the photo is unusable
  (trained by eval/train_quality.py on the real-receipt photos and their degraded versions)
* expense category — linear classifier on character n-grams of the seller name / items / text
  (trained by eval/train_category.py on generated expense texts, tested on real receipts)
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

MODELS = Path(__file__).resolve().parents[1] / "models"


@lru_cache(maxsize=None)
def _load(name: str) -> Optional[dict[str, Any]]:
    p = MODELS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def reset_cache() -> None:
    _load.cache_clear()


# ------------------------------------------------------------------ quality gate
def gate_features(m: dict[str, float]) -> list[float]:
    return [math.log1p(m["blur_lapvar"]), math.log1p(m["tile_sharp_p90"]), m["sharp_tile_share"], m["brightness"] / 255,
            m["contrast"] / 128, m["bright_frac"], m["dark_frac"], math.log(max(m["min_side"], 50) / 1000),
            math.log1p(m["noise_sigma"])]


def gate_probability(m: dict[str, float]) -> Optional[dict[str, float]]:
    model = _load("quality_gate.json")
    if model is None:
        return None
    x = gate_features(m)
    z = model["bias"] + sum(w * (v - mu) / sd for w, v, mu, sd in zip(model["weights"], x, model["mean"], model["std"]))
    return {"prob": 1 / (1 + math.exp(-z)), "threshold": model["threshold"]}


# ------------------------------------------------------------------ expense category
def text_norm(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[0-9]+([.,][0-9]+)?", " 0 ", s)
    return re.sub(r"\s+", " ", s).strip()


def char_ngrams(s: str, n_min: int = 2, n_max: int = 4) -> dict[str, int]:
    s = f" {text_norm(s)} "
    out: dict[str, int] = {}
    for n in range(n_min, n_max + 1):
        for i in range(len(s) - n + 1):
            g = s[i:i + n]
            out[g] = out.get(g, 0) + 1
    return out


def predict_category(text: str) -> Optional[dict[str, Any]]:
    """→ {"category", "confidence", "scores"} or None when no trained model is installed."""
    model = _load("expense_category.json")
    if model is None or not text.strip():
        return None
    vocab, idf = model["vocab"], model["idf"]
    feats: dict[int, float] = {}
    for g, c in char_ngrams(text, model["n_min"], model["n_max"]).items():
        j = vocab.get(g)
        if j is not None:
            feats[j] = (1 + math.log(c)) * idf[j]
    norm = math.sqrt(sum(v * v for v in feats.values())) or 1.0
    scores = []
    for k, cls in enumerate(model["classes"]):
        w = model["coef"][k]
        scores.append(model["intercept"][k] + sum(w[j] * v / norm for j, v in feats.items()))
    mx = max(scores)
    ex = [math.exp(s - mx) for s in scores]
    tot = sum(ex)
    probs = [v / tot for v in ex]
    best = max(range(len(probs)), key=lambda i: probs[i])
    return {"category": model["classes"][best], "confidence": probs[best],
            "scores": {c: round(p, 3) for c, p in zip(model["classes"], probs)}}


# fine category → the four reimbursement groups used by the rules / GL mapping
COARSE = {"fuel": "mobility", "ev": "mobility", "toll": "mobility", "parking": "mobility", "taxi": "mobility",
          "air_rail": "mobility", "car_service": "mobility", "hotel": "accommodation", "client_meal": "client_entertainment",
          "travel_meal": "client_entertainment", "cafe": "client_entertainment", "telecom": "office_comm",
          "office": "office_comm", "courier": "office_comm", "not_business": "not_reimbursable"}
FINE_TH = {"fuel": "ค่าน้ำมัน", "ev": "ค่าชาร์จรถไฟฟ้า", "toll": "ค่าทางด่วน", "parking": "ค่าจอดรถ", "taxi": "แท็กซี่/เรียกรถ",
           "air_rail": "เครื่องบิน/รถไฟ", "car_service": "ซ่อมบำรุงรถ", "hotel": "ที่พัก", "client_meal": "เลี้ยงรับรองลูกค้า",
           "travel_meal": "อาหารระหว่างเดินทาง", "cafe": "เครื่องดื่ม/คาเฟ่", "telecom": "โทรศัพท์/อินเทอร์เน็ต",
           "office": "อุปกรณ์สำนักงาน", "courier": "ส่งเอกสาร/พัสดุ", "not_business": "ไม่ใช่ค่าใช้จ่ายทำงาน"}
