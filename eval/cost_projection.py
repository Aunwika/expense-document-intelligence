"""A6 cost / latency, in two clearly separated parts.

    .venv/bin/python eval/cost_projection.py   → eval/results/cost/report.md + metrics.json

Part 1 — MEASURED in this project (real runs, nothing assumed except the laptop's power draw):
    latency per stage from the real-receipt evaluation (eval/results/real_test/private/predictions.jsonl)
    token counts and failures from the app's own AI call log (storage/app.db, table ai_call_logs)
Part 2 — PROJECTION if this were sold: every number that is not measured is in ASSUMPTIONS below,
    with its source/date. Change them and re-run. Only aggregates are written (no receipt data).
"""
from __future__ import annotations

import json
import sqlite3
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/results/cost"

ASSUMPTIONS = {
    # prices looked up on 2026-11-29 — check again before quoting a customer
    "thb_per_usd": 33.5,            # FRED H.10 2026-11-06: 33.53
    "electricity_thb_per_kwh": 3.95 * 1.07,  # กกพ. average 3.95 บาท/หน่วย (พ.ค.–ส.ค. 2569) + VAT 7%
    "m1_air_watts_under_load": 20,   # MacBook Air M1 (fanless) sustained package power ≈ 15–20 W — estimate
    # self-hosted options
    "mac_mini_m4_16gb_thb": 28_900,  # BNN price, Mac mini M4 16GB/256GB
    "mac_mini_watts": 30,            # estimate under load
    "mac_mini_sec_per_doc": 70,      # ESTIMATE (≈2× the measured M1 Air) — must be measured before selling
    "hardware_months": 36,           # straight-line amortisation
    "gpu_usd_per_hour": 0.69,        # Runpod RTX 4090 on-demand ($0.34 community – $0.89 secure)
    "gpu_sec_per_doc": 15,           # ESTIMATE for a 4B vision model on a 24 GB GPU — must be measured
    # paid API, for comparison only (sends receipt images outside the company)
    "api_name": "Gemini 2.5 Flash-Lite",
    "api_usd_per_m_in": 0.10,        # Google launch price, Jul 2025; Vertex lists discontinuation 2026-07-22
    "api_usd_per_m_out": 0.40,
    # running the product (not AI): small server for the web app + database + images
    "web_server_thb_month": 800,     # small cloud VM / VPS — estimate
    "support_thb_month": 15_000,     # part-time maintenance & support for one customer group — estimate
    # value side: accountant time
    "accountant_thb_per_min": 3.0,   # ≈ 30,000 บาท/เดือน ÷ (22 วัน × 7.5 ชม. × 60) — estimate
    "manual_check_min": 3.0,         # checking one receipt by eye — estimate
    "assisted_pass_min": 1.0,        # glance + approve when the system says PASS — estimate
    "assisted_flag_min": 3.0,        # flagged receipts still need a full check
    "work_hours_month": 22 * 8,
    "good_receipt_share": 0.80,     # share of submitted receipts that are actually fine — estimate
}
VOLUMES = {"บริษัทเล็ก (20 คน × 25 ใบ)": 500, "บริษัทกลาง (100 คน × 25 ใบ)": 2_500, "ขายหลายบริษัท (SaaS)": 25_000}


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[int(q * (len(xs) - 1))]


def measured() -> dict:
    preds = [json.loads(l) for l in (ROOT / "eval/results/real_test/private/predictions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    read = [p for p in preds if p["stage"] == "done" and p["ai_ms"]]
    gate = [p for p in preds if p["stage"] == "quality_failed"]
    tot = [p["latency_ms"] / 1000 for p in read]
    ai = [p["ai_ms"] / 1000 for p in read]
    rest = [(p["latency_ms"] - p["ai_ms"]) / 1000 for p in read]
    g = [p["latency_ms"] / 1000 for p in gate]
    m = {"machine": "MacBook Air M1, RAM 8 GB, Ollama qwen3.5:4b (ทีละ 1 ใบ)",
         "n_read": len(read), "n_gate_blocked": len(gate),
         "read_p50_s": round(st.median(tot), 1), "read_p95_s": round(pct(tot, .95), 1), "read_mean_s": round(st.mean(tot), 1),
         "read_min_s": round(min(tot), 1), "read_max_s": round(max(tot), 1),
         "ai_share": round(sum(ai) / sum(tot), 4), "non_ai_mean_s": round(st.mean(rest), 2),
         "gate_p50_s": round(st.median(g), 3), "gate_max_s": round(max(g), 3),
         "eval_wall_hours": round((sum(tot) + sum(g)) / 3600, 2)}
    m["throughput_docs_per_hour"] = round(3600 / m["read_mean_s"], 1)
    db = ROOT / "storage/app.db"
    if db.exists():
        rows = sqlite3.connect(db).execute("select ok, input_tokens, output_tokens from ai_call_logs").fetchall()
        ok = [r for r in rows if r[0] and r[1]]
        m.update({"app_ai_calls": len(rows), "app_ai_failures": len(rows) - len(ok),
                  "tokens_in_mean": round(st.mean(r[1] for r in ok)), "tokens_out_mean": round(st.mean(r[2] for r in ok))})
    a = ASSUMPTIONS
    kwh_doc = a["m1_air_watts_under_load"] * m["read_mean_s"] / 3600 / 1000
    m["money_spent_thb"] = 0
    m["electricity_thb_per_doc"] = round(kwh_doc * a["electricity_thb_per_kwh"], 4)
    m["electricity_thb_whole_eval"] = round(a["m1_air_watts_under_load"] * m["eval_wall_hours"] / 1000 * a["electricity_thb_per_kwh"], 2)
    return m


PASS_RECALL = json.loads((ROOT / "eval/results/real_test/metrics.json").read_text(encoding="utf-8"))["pass_recall"]


def projection(m: dict) -> dict:
    a = ASSUMPTIONS
    tin, tout = m.get("tokens_in_mean", 2000), m.get("tokens_out_mean", 700)
    per_doc = {
        "mac_mini": (a["mac_mini_watts"] * a["mac_mini_sec_per_doc"] / 3600 / 1000) * a["electricity_thb_per_kwh"],
        "gpu_cloud": a["gpu_usd_per_hour"] * a["gpu_sec_per_doc"] / 3600 * a["thb_per_usd"],
        "api": (tin * a["api_usd_per_m_in"] + tout * a["api_usd_per_m_out"]) / 1e6 * a["thb_per_usd"],
    }
    capacity = {"mac_mini": a["work_hours_month"] * 3600 / a["mac_mini_sec_per_doc"],
                "gpu_cloud": 730 * 3600 / a["gpu_sec_per_doc"]}
    fixed = {"mac_mini": a["mac_mini_m4_16gb_thb"] / a["hardware_months"], "gpu_cloud": 0, "api": 0}
    out = {}
    for name, n in VOLUMES.items():
        row = {}
        for opt in ("mac_mini", "gpu_cloud", "api"):
            machines = 1 if opt != "mac_mini" else max(1, -(-n // int(capacity["mac_mini"])))
            ai = per_doc[opt] * n + fixed[opt] * machines
            if opt == "gpu_cloud":
                ai = max(ai, a["gpu_usd_per_hour"] * 2 * 22 * a["thb_per_usd"])  # at least 2 GPU-hours per working day
            total = ai + a["web_server_thb_month"] + a["support_thb_month"]
            row[opt] = {"machines": machines, "ai_thb_month": round(ai), "total_thb_month": round(total),
                        "thb_per_doc": round(total / n, 2)}
        manual = n * a["manual_check_min"] * a["accountant_thb_per_min"]
        pass_share = a["good_receipt_share"] * PASS_RECALL  # measured PASS recall × estimated share of good receipts
        assisted = n * (pass_share * a["assisted_pass_min"] + (1 - pass_share) * a["assisted_flag_min"]) * a["accountant_thb_per_min"]
        row["accountant_manual_thb_month"] = round(manual)
        row["accountant_assisted_thb_month"] = round(assisted)
        row["saving_thb_month"] = round(manual - assisted)
        row["saving_thb_per_doc"] = round((manual - assisted) / n, 2)
        out[name] = {"docs_month": n, **row}
    return {"per_doc_ai_thb": {k: round(v, 4) for k, v in per_doc.items()},
            "mac_mini_capacity_docs_month": int(capacity["mac_mini"]), "gpu_capacity_docs_month": int(capacity["gpu_cloud"]),
            "pass_share_used": round(a["good_receipt_share"] * PASS_RECALL, 3), "scenarios": out}


def main() -> None:
    m = measured()
    p = projection(m)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps({"measured": m, "assumptions": ASSUMPTIONS, "projection": p},
                                                 indent=1, ensure_ascii=False), encoding="utf-8")
    a = ASSUMPTIONS
    L = ["# ต้นทุนและความเร็ว (A6)", "",
         "สร้างจาก `eval/cost_projection.py` · ส่วนที่ 1 วัดจริง · ส่วนที่ 2 ประมาณการ (สมมติฐานทั้งหมดอยู่ในสคริปต์)", "",
         "## ส่วนที่ 1 — วัดจริงจากโปรเจค", "", f"เครื่อง: {m['machine']}", "",
         "| รายการ | ผลจริง |", "|---|---:|",
         "| เงินที่จ่ายจริงทั้งโปรเจค | **0 บาท** (ไม่มี API, cloud หรือ license เสียเงิน) |",
         f"| ค่าไฟโดยประมาณต่อใบ (MacBook {a['m1_air_watts_under_load']} W) | ~{m['electricity_thb_per_doc']:.4f} บาท |",
         f"| ค่าไฟโดยประมาณทั้งการประเมิน ({m['eval_wall_hours']} ชม.) | ~{m['electricity_thb_whole_eval']:.2f} บาท |",
         f"| ภาพเสีย: ตีกลับโดยไม่เรียก AI (P50 / สูงสุด) | {m['gate_p50_s'] * 1000:.0f} ms / {m['gate_max_s']:.2f} วิ |",
         f"| ภาพอ่านได้: เวลาทั้งระบบ P50 / P95 | {m['read_p50_s']:.0f} วิ / {m['read_p95_s']:.0f} วิ |",
         f"| ภาพอ่านได้: เร็วสุด / ช้าสุด | {m['read_min_s']:.0f} วิ / {m['read_max_s']:.0f} วิ |",
         f"| สัดส่วนเวลาที่เป็นของ AI | {m['ai_share']:.1%} (ส่วนอื่นรวมกันเฉลี่ย {m['non_ai_mean_s']:.2f} วิ) |",
         f"| ปริมาณงานต่อชั่วโมง (เครื่องเดียว ทีละใบ) | ~{m['throughput_docs_per_hour']:.0f} ใบ |"]
    if "tokens_in_mean" in m:
        L += [f"| token เฉลี่ยต่อใบ (เข้า / ออก) | {m['tokens_in_mean']:,} / {m['tokens_out_mean']:,} |",
              f"| AI ค้างเกินเวลา (timeout 10 นาที) ในแอป | {m['app_ai_failures']} จาก {m['app_ai_calls']} ครั้ง → ระบบแจ้ง error ให้ลองใหม่ ไม่เดาค่า |"]
    L += ["", f"ตัวเลขเวลาจากภาพใบเสร็จจริงชุด test ({m['n_read']} ภาพที่ AI อ่าน + {m['n_gate_blocked']} ภาพที่ถูกตีกลับ)",
          "ค่าไฟเป็นค่าประมาณจากกำลังไฟของเครื่อง (ไม่ได้วัดด้วยมิเตอร์)", "",
          "## ส่วนที่ 2 — ประมาณการถ้าทำขายจริง", "",
          "ต้นทุน AI ต่อใบ (เฉพาะค่าประมวลผล):", "",
          "| ทางเลือก | ต้นทุน AI ต่อใบ | รองรับต่อเดือน | ข้อดี / ข้อเสีย |", "|---|---:|---:|---|",
          f"| A. ติดตั้งในบริษัทลูกค้า: Mac mini M4 16 GB ({a['mac_mini_m4_16gb_thb']:,} บาท ผ่อนตัดค่า {a['hardware_months']} เดือน) | {p['per_doc_ai_thb']['mac_mini']:.3f} บาท + ค่าเครื่อง {a['mac_mini_m4_16gb_thb'] / a['hardware_months']:,.0f} บาท/เดือน | ~{p['mac_mini_capacity_docs_month']:,} ใบ (เวลาทำงาน) | รูปไม่ออกนอกบริษัท · ต้องดูแลเครื่อง |",
          f"| B. เช่า GPU cloud (RTX 4090 ~${a['gpu_usd_per_hour']}/ชม.) | {p['per_doc_ai_thb']['gpu_cloud']:.3f} บาท | ~{p['gpu_capacity_docs_month']:,} ใบ (24 ชม.) | เร็ว ขยายได้ · รูปอยู่บน cloud ที่เราคุม |",
          f"| C. API เสียเงิน ({a['api_name']}) | {p['per_doc_ai_thb']['api']:.3f} บาท | ไม่จำกัด | ถูกและง่าย · **รูปใบเสร็จส่งออกนอกบริษัท** และรุ่นโมเดลถูกเลิกได้ |",
          "", "ต้นทุนทั้งระบบต่อเดือน (AI + เซิร์ฟเวอร์เว็บ "
          f"{a['web_server_thb_month']:,} บาท + ดูแลระบบ {a['support_thb_month']:,} บาท):", "",
          "| ขนาดลูกค้า | ใบ/เดือน | A. Mac mini | B. GPU cloud | C. API | ค่าเวลาฝ่ายบัญชีที่ประหยัดได้ |",
         "|---|---:|---:|---:|---:|---:|"]
    for name, s in p["scenarios"].items():
        cell = lambda o: f"{s[o]['total_thb_month']:,} ({s[o]['thb_per_doc']:.2f}/ใบ)" + (f" · {s[o]['machines']} เครื่อง" if o == "mac_mini" and s[o]["machines"] > 1 else "")
        L.append(f"| {name} | {s['docs_month']:,} | {cell('mac_mini')} | {cell('gpu_cloud')} | {cell('api')} | "
                 f"{s['saving_thb_month']:,} ({s['saving_thb_per_doc']:.2f}/ใบ) |")
    L += ["", "**อ่านตารางนี้อย่างไร:**",
          "- ค่า AI ต่อใบเล็กมาก (ไม่ถึง 1 บาท) ต้นทุนหลักของการขายจริงคือ **คนดูแลระบบและเซิร์ฟเวอร์** ไม่ใช่ AI",
          "- ลูกค้าบริษัทเดียวคุ้มสุดถ้าติดตั้งในบริษัท (A) · ขายหลายบริษัทคุ้มสุดถ้าเช่า GPU รวม (B) และหารค่าดูแลระบบกันได้",
          "- C ถูกที่สุดในตาราง แต่ขัดกับเหตุผลที่ออกแบบระบบนี้ (ข้อมูลใบเสร็จมีชื่อคน/เลขผู้เสียภาษี) จึงใส่ไว้เพื่อเทียบเท่านั้น",
          f"- ค่าเวลาที่ประหยัด: ตรวจเอง {a['manual_check_min']:.0f} นาที/ใบ → ใบที่ระบบให้ผ่านเหลือ {a['assisted_pass_min']:.0f} นาที · ระบบให้ผ่าน ~{p['pass_share_used']:.0%} ของใบ "
          f"(ใบดี {a['good_receipt_share']:.0%} × PASS recall ที่วัดจริง {PASS_RECALL:.0%}) · นาทีต่อใบเป็นค่าสมมติ ต้องจับเวลาจริงกับผู้ใช้",
          "- **คุ้มเมื่อไหร่:** บริษัทเดียวขนาดเล็ก/กลาง ค่าเวลาที่ประหยัดยังไม่พอจ่ายค่าดูแลระบบรายเดือน · ต้องขายแบบหลายบริษัทใช้ระบบร่วมกัน (SaaS) "
          "ต้นทุนจึงต่ำกว่าค่าเวลาที่ประหยัดได้ต่อใบ และถ้าเพิ่ม PASS recall (ลดใบดีที่ถูกหยุด) ค่าที่ประหยัดจะเพิ่มขึ้นตรงๆ",
          "", "**ข้อจำกัดของประมาณการ:** ความเร็วบน Mac mini M4 และ GPU ยังไม่ได้วัดจริง (ใส่เป็นค่าประมาณในสคริปต์) "
          "ราคาเครื่อง/GPU/API ค้นเมื่อ 29 พ.ย. 2569 และเปลี่ยนได้ ก่อนเสนอราคาลูกค้าต้องวัดความเร็วบนเครื่องจริงและเช็กราคาใหม่"]
    (OUT / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
