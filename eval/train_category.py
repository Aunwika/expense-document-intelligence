"""Train the expense-category classifier (15 classes) on generated expense texts; test on the real receipts.

    .venv/bin/python eval/train_category.py

Training text is GENERATED (shop names × typical line items × Thai/English mixes) — no real receipt is used for
training, so the real receipts stay a fair test. Model = TF-IDF over character 2–4-grams + logistic regression,
exported to backend/app/models/expense_category.json (plain JSON, read by app/pipeline/learned.py).
Baseline for comparison: the round-1 keyword list (coarse 4 groups only).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline import learned  # noqa: E402
from app.pipeline.categorize import keyword_category  # noqa: E402

SEED = 20261129
OUT = ROOT / "eval/results/category"
# class → (shop words, item words)
LEX = {
    "fuel": (["ปั๊มน้ำมัน", "สถานีบริการน้ำมัน", "Fuel Station", "Petroleum", "ปิโตรเลียม", "ออยล์", "Oil", "gas station", "น้ำมันและการค้าปลีก"],
             ["แก๊สโซฮอล์ 95", "แก๊สโซฮอล์ 91", "ดีเซล B7", "เบนซิน 95", "E20", "Gasoline 95", "Diesel", "ลิตร", "L", "น้ำมันดีเซล"]),
    "ev": (["EV Charge", "สถานีชาร์จ", "ชาร์จไฟฟ้า", "EV Station", "Charging", "Volt", "อีวี ชาร์จ"],
           ["ชาร์จไฟ DC", "kWh", "ค่าบริการชาร์จรถยนต์ไฟฟ้า", "AC Charger", "Energy Delivered", "ค่าจอดเกินเวลา"]),
    "toll": (["ทางพิเศษ", "ทางด่วน", "Expressway", "มอเตอร์เวย์", "Motorway", "ด่านเก็บค่าผ่านทาง", "Toll"],
             ["ค่าผ่านทาง", "Toll Fee", "รถ 4 ล้อ", "Vehicle Class", "Easy Pass", "M-Flow", "ด่าน"]),
    "parking": (["อาคารจอดรถ", "Parking", "ที่จอดรถ", "ลานจอด", "Car Park", "พาร์คกิ้ง"],
                ["ค่าจอดรถ", "Parking Fee", "ชั่วโมง", "เวลาเข้า", "เวลาออก", "Ticket", "บัตรจอด"]),
    "taxi": (["แท็กซี่", "Taxi", "เรียกรถ", "Ride", "Mobility", "ไปด้วยกัน", "Cab"],
             ["ค่าโดยสาร", "Fare", "Trip", "ระยะทาง กม.", "ค่าบริการเรียกรถ", "Pickup", "Destination", "มิเตอร์"]),
    "air_rail": (["สายการบิน", "Airways", "Airlines", "Railway", "รถไฟ", "เรลเวย์", "Air"],
                 ["ค่าโดยสาร DMK", "ตั๋วโดยสาร", "e-Ticket", "Booking ref", "ชั้นประหยัด", "ค่าธรรมเนียมสนามบิน", "ที่นั่ง", "Flight"]),
    "car_service": (["ศูนย์บริการ", "Auto Service", "อู่ซ่อมรถ", "ยางรถยนต์", "Car Care", "ออโต้"],
                    ["น้ำมันเครื่อง", "ไส้กรอง", "ผ้าเบรก", "เปลี่ยนยาง", "ค่าแรง", "ตรวจเช็คระยะ", "แบตเตอรี่รถยนต์", "ล้างรถ"]),
    "hotel": (["โรงแรม", "Hotel", "Resort", "รีสอร์ท", "Boutique Hotel", "Inn", "ที่พัก"],
              ["ค่าห้องพัก", "Room Charge", "Deluxe Room", "คืน", "Night", "Check-in", "Folio", "อาหารเช้า", "Breakfast", "Service Charge"]),
    "client_meal": (["ห้องอาหาร", "ร้านอาหาร", "Restaurant", "ครัว", "ซีฟู้ด", "Seafood", "Dining", "ภัตตาคาร", "หมูกระทะ", "ชาบู"],
                    ["ต้มยำกุ้ง", "ปลากะพง", "ผัดผักรวม", "ข้าวสวย", "แกงเขียวหวาน", "ปูผัดผงกะหรี่", "สุกี้", "ซาชิมิ", "เบียร์", "ไวน์", "โต๊ะ"]),
    "travel_meal": (["ข้าวมันไก่", "ก๋วยเตี๋ยว", "ร้านข้าวแกง", "มินิมาร์ท", "ร้านสะดวกซื้อ", "Mart", "จุดพักรถ"],
                    ["ข้าวมันไก่", "ก๋วยเตี๋ยวเรือ", "ข้าวกะเพรา", "น้ำดื่ม", "แซนด์วิช", "ไข่ต้ม", "ขนมปัง", "ข้าวผัด"]),
    "cafe": (["กาแฟ", "Coffee", "Cafe", "Café", "คาเฟ่", "Tea", "ชา", "Bakery", "เบเกอรี่"],
             ["อเมริกาโน่", "Americano", "Latte", "ลาเต้", "คาปูชิโน่", "ชาเขียว", "Matcha", "ครัวซองต์", "Croissant", "เค้ก", "Espresso", "Mocha"]),
    "telecom": (["Telecom", "Mobile", "โทรคมนาคม", "Internet", "Broadband", "สื่อสาร", "NetLink"],
                ["ค่าบริการรายเดือน", "Mobile Plan", "Home Internet", "SIM Card", "ค่าโทร", "แพ็กเกจเน็ต", "Fiber", "อินเทอร์เน็ต"]),
    "office": (["เครื่องเขียน", "Office", "Stationery", "ออฟฟิศ", "Supply", "ซัพพลาย", "คอมพิวเตอร์"],
               ["กระดาษ A4", "หมึกพิมพ์", "แฟ้มเอกสาร", "ปากกา", "โพสต์อิท", "ลวดเย็บ", "ซองเอกสาร", "เมาส์", "Toner"]),
    "courier": (["Express", "Courier", "ขนส่ง", "พัสดุ", "Logistics", "ไปรษณีย์", "Shipping"],
                ["ส่งพัสดุ", "ส่งเอกสาร", "Parcel", "Delivery", "น้ำหนัก กก.", "กล่องพัสดุ", "Tracking", "Shipping Fee"]),
    "not_business": (["ซูเปอร์มาร์เก็ต", "Supermarket", "ร้านขายยา", "Pharmacy", "แฟชั่น", "Fashion", "การไฟฟ้า", "Shopee", "Lazada", "ห้าง"],
                     ["ยาสีฟัน", "แชมพู", "ผงซักฟอก", "เสื้อยืด", "กางเกง", "ผ้าอ้อม", "น้ำมันมะกอก", "ค่าไฟฟ้า", "ของเล่น", "เครื่องสำอาง", "สบู่"]),
}
NOISE = ["ใบเสร็จรับเงิน", "Receipt", "ใบกำกับภาษี", "Tax Invoice", "บริษัท", "จำกัด", "Co., Ltd.", "สาขา", "Branch", "รวม",
         "Total", "VAT 7%", "เงินสด", "Credit Card", "ขอบคุณที่ใช้บริการ", "Thank you", "เลขที่", "No.", "กรุงเทพมหานคร", "โทร"]


def make_text(cls: str, rng: random.Random) -> str:
    shop, items = LEX[cls]
    parts = [f"{rng.choice(['', 'บริษัท ', 'ร้าน '])}{rng.choice(shop)} {rng.choice(['', 'สาขา ' + rng.choice(['บางนา', 'สีลม', 'อารีย์', 'Central'])])}"]
    parts += rng.sample(items, k=min(len(items), rng.randint(1, 4)))
    parts += rng.sample(NOISE, k=rng.randint(1, 5))
    rng.shuffle(parts[1:])
    return " ".join(parts)


def main() -> None:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    rng = random.Random(SEED)
    classes = list(LEX)
    X, y = [], []
    for c in classes:
        for _ in range(400):
            X.append(make_text(c, rng)); y.append(c)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True, preprocessor=learned.text_norm)
    M = vec.fit_transform(X)
    clf = LogisticRegression(C=4.0, max_iter=3000).fit(M, y)
    vocab = {g: int(j) for g, j in vec.vocabulary_.items()}
    model = {"classes": list(clf.classes_), "vocab": vocab, "idf": vec.idf_.round(5).tolist(), "n_min": 2, "n_max": 4,
             "coef": clf.coef_.round(5).tolist(), "intercept": clf.intercept_.round(5).tolist(),
             "trained_on": f"{len(X)} generated expense texts (no real receipts)"}
    (learned.MODELS / "expense_category.json").write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
    learned.reset_cache()
    # ---- test on the 41 real receipts: input = the printed seller name (what the reader sees first)
    labels = [json.loads(l) for l in (ROOT / "dataset/real/private/labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ok_f = ok_c = ok_kw = n = 0
    rows = []
    for r in labels:
        g = r["ground_truth"]
        text = g["seller_name"] or ""
        p = learned.predict_category(text)
        pred = p["category"] if p else None
        kw = keyword_category(text)
        gold_c = learned.COARSE[g["category"]]
        n += 1
        ok_f += pred == g["category"]
        ok_c += pred is not None and learned.COARSE[pred] == gold_c
        kw_c = {"mobility": "mobility", "client_entertainment": "client_entertainment", "accommodation": "accommodation",
                "not_reimbursable": "not_reimbursable"}.get(kw)
        ok_kw += kw_c == gold_c
        rows.append((r["base_id"], text[:40], g["category"], pred, round(p["confidence"], 2) if p else None, kw))
    res = {"n": n, "learned_fine_accuracy": round(ok_f / n, 4), "learned_group_accuracy": round(ok_c / n, 4),
           "keyword_group_accuracy": round(ok_kw / n, 4), "input": "printed seller name only (ground truth text)"}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    L = ["# Expense category on the 41 real receipts (input: printed seller name)", "",
         f"- learned classifier, 15 categories: **{res['learned_fine_accuracy']:.1%}**",
         f"- learned classifier, 5 groups: **{res['learned_group_accuracy']:.1%}**",
         f"- round-1 keyword list, groups: **{res['keyword_group_accuracy']:.1%}**", "",
         "| receipt | seller (first 40 chars) | truth | learned | conf. | keywords |", "|---|---|---|---|---:|---|"]
    L += [f"| {a} | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in rows]
    (OUT / "report_private.md").write_text("\n".join(L) + "\n", encoding="utf-8")  # names real shops → private
    print("\n".join(L[:6]))


if __name__ == "__main__":
    main()
