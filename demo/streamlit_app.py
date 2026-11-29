"""Streamlit demo: one page that shows the whole pipeline on a single receipt.

    .venv/bin/streamlit run demo/streamlit_app.py

Uses exactly the same pipeline as the web app and the evaluation (backend/app/pipeline/run.py):
quality gate → local Vision LLM via Ollama (free, nothing leaves this computer) → rule engine.
The main app (React + FastAPI) is still the real product; this page is for demos and the video.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.pipeline.duplicates import Fingerprint  # noqa: E402
from app.pipeline.extractors import build_extractor  # noqa: E402
from app.pipeline.rules import Company  # noqa: E402
from app.pipeline.run import process_document  # noqa: E402

st.set_page_config(page_title="Expense DI — Demo", page_icon="🧾", layout="wide")

FIELD_TH = {
    "document_type": "ประเภทเอกสาร", "invoice_number": "เลขที่เอกสาร", "invoice_date": "วันที่",
    "seller_name": "ชื่อผู้ขาย", "seller_tax_id": "เลขผู้เสียภาษีผู้ขาย", "seller_address": "ที่อยู่ผู้ขาย",
    "seller_phone": "โทรศัพท์ผู้ขาย", "buyer_name": "ชื่อผู้ซื้อ", "buyer_tax_id": "เลขผู้เสียภาษีผู้ซื้อ",
    "buyer_address": "ที่อยู่ผู้ซื้อ", "subtotal": "ยอดก่อน VAT", "vat_amount": "VAT", "total_amount": "ยอดรวมสุทธิ",
}
STATUS = {"PASS": ("ผ่าน", "#2e7d5b", "#e3f4ec"), "REVIEW": ("ต้องตรวจ", "#9a6a00", "#fdf3d8"),
          "FAIL": ("ไม่ผ่าน", "#b3261e", "#fbe7e5"), "NOT_APPLICABLE": ("ไม่เกี่ยวข้อง", "#5f6b6a", "#eef1f0")}
STATE_TH = {"present": "อ่านได้", "absent": "ไม่มีบนเอกสาร", "unreadable": "อ่านไม่ชัด"}

st.markdown("""
<style>
.badge{display:inline-block;padding:4px 14px;border-radius:999px;font-weight:700;font-size:1.05rem}
.rule{border:1px solid #dfe8e6;border-radius:12px;padding:10px 14px;margin-bottom:8px;background:#fff}
.rule small{color:#5f6b6a}
.hint{color:#5f6b6a;font-size:.9rem}
</style>""", unsafe_allow_html=True)


def badge(status: str) -> str:
    th, fg, bg = STATUS.get(status, (status, "#333", "#eee"))
    return f"<span class='badge' style='color:{fg};background:{bg}'>{status} · {th}</span>"


@st.cache_resource
def company() -> Company:
    data = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))
    return Company(**{k: v for k, v in data.items() if not k.startswith("_")})


@st.cache_data
def samples() -> list[dict]:
    rows = []
    for name in ("labels_realistic.jsonl", "labels.jsonl"):
        p = ROOT / "dataset" / name
        if p.exists():
            rows += [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows


def ollama_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


# ----------------------------------------------------------------- sidebar
s = get_settings()
st.sidebar.title("🧾 Expense DI")
st.sidebar.caption("ระบบตรวจใบกำกับภาษีค่าใช้จ่ายพนักงาน — หน้าเดโม")
up = ollama_ok(s.ollama_url)
st.sidebar.markdown(f"**AI บนเครื่อง:** `{s.ollama_model}` ผ่าน Ollama — " + ("🟢 พร้อม" if up else "🔴 ยังไม่เปิด"))
if not up:
    st.sidebar.warning("เปิด Ollama ก่อน: รัน `ollama serve` ใน Terminal")
st.sidebar.markdown("**ค่าใช้จ่าย:** ฟรี (รันบนเครื่อง ไม่ส่งรูปออกไปที่ไหน)")
st.sidebar.markdown(f"**บริษัทผู้ซื้อ:** {company().name}  \n**เลขผู้เสียภาษี:** `{company().tax_id}`")
if "pool" not in st.session_state:
    st.session_state.pool = []  # documents already checked in this session → duplicate detection (R5)
st.sidebar.markdown(f"**เอกสารที่ตรวจแล้วในรอบนี้:** {len(st.session_state.pool)} ใบ")
if st.sidebar.button("ล้างประวัติ (สำหรับทดสอบเอกสารซ้ำ)"):
    st.session_state.pool = []
    st.session_state.pop("result", None)

# ----------------------------------------------------------------- input
st.title("AI อ่าน · กฎตัดสิน")
st.markdown("<div class='hint'>AI (Vision LLM) อ่านเอกสารเป็นข้อมูล แล้ว Rule Engine ที่เป็นโค้ดตัดสินตามกฎ ม.86/4 "
            "และนโยบายบริษัท — AI ไม่ได้เป็นคนอนุมัติ</div>", unsafe_allow_html=True)

tab_sample, tab_upload = st.tabs(["เลือกภาพตัวอย่าง", "อัปโหลดเอง"])
path, truth = None, None
with tab_sample:
    rows = samples()
    srcs = sorted({r.get("source", "synthetic") for r in rows})
    c1, c2 = st.columns([1, 3])
    src = c1.selectbox("ชุดข้อมูล", ["photo", "electronic", "synthetic"], format_func=lambda x: {
        "photo": "ชุด R · ภาพถ่ายมือถือ", "electronic": "ชุด R · อิเล็กทรอนิกส์", "synthetic": "ชุดหลัก (106)"}[x])
    opts = [r for r in rows if r.get("source", "synthetic") == src]
    pick = c2.selectbox("เอกสาร", opts, format_func=lambda r: f"{r['document_id']} · {r.get('test_case_id', r['content_case'])} · "
                        f"{r.get('problem_description_th', r['image_type'])} → คาดหวัง {r['expected_validation_result']}")
    if pick:
        path, truth = ROOT / pick["image_path"], pick
with tab_upload:
    f = st.file_uploader("รูปใบเสร็จ / ใบกำกับภาษี (JPG, PNG, PDF)", type=["jpg", "jpeg", "png", "pdf"])
    if f is not None:
        data = f.getvalue()
        dest = ROOT / "storage" / "demo_uploads" / f"{hashlib.sha256(data).hexdigest()[:16]}{Path(f.name).suffix.lower()}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        path, truth = dest, None
        st.info("ใช้ไฟล์ที่อัปโหลด (แท็บนี้มีผลก่อนแท็บตัวอย่าง)")

if path is None:
    st.stop()

left, right = st.columns([2, 3], gap="large")
with left:
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(path) as doc:
            st.image(doc[0].get_pixmap(dpi=110).tobytes("png"), caption=path.name, width="stretch")
    else:
        st.image(str(path), caption=path.name, width="stretch")
    if truth:
        st.markdown(f"**ผลที่คาดหวัง (ground truth):** {badge(truth['expected_validation_result'])}", unsafe_allow_html=True)
        if truth.get("expected_failure_reason"):
            st.caption("เหตุผล: " + truth["expected_failure_reason"])

with right:
    run = st.button("▶ ตรวจเอกสารนี้", type="primary", disabled=not up, width="stretch")
    key = f"{path}:{path.stat().st_mtime}"
    if run:
        with st.status("กำลังตรวจ… (AI บนเครื่องใช้เวลาประมาณ 1 นาที)", expanded=True) as box:
            st.write("1) ตรวจคุณภาพภาพ → 2) AI อ่านข้อมูล → 3) ตรวจซ้ำ → 4) รันกฎ")
            ex = build_extractor("ollama", s.ollama_model, s.ollama_url)
            res = process_document(path, company(), st.session_state.pool, ex, receipt_id=len(st.session_state.pool) + 1)
            if res.stage == "done":
                v = res.values
                st.session_state.pool.append(Fingerprint(len(st.session_state.pool) + 1, res.sha256, res.phash,
                                                         v.get("seller_tax_id"), v.get("invoice_number"),
                                                         v.get("invoice_date"), v.get("total_amount")))
            st.session_state.result = (key, res)
            box.update(label=f"เสร็จใน {res.timings_ms.get('total', 0) / 1000:.1f} วินาที", state="complete", expanded=False)
    got = st.session_state.get("result")
    if not got or got[0] != key:
        st.info("กดปุ่ม ▶ เพื่อให้ AI อ่านและตรวจเอกสารนี้")
        st.stop()
    res = got[1]

    st.markdown(f"### ผลการตรวจ {badge(res.ai_status)}", unsafe_allow_html=True)
    if truth:
        same = res.ai_status == truth["expected_validation_result"]
        st.caption(("✅ ตรงกับผลที่คาดหวัง" if same else "⚠️ ไม่ตรงกับผลที่คาดหวัง — เคสนี้เป็นตัวอย่างข้อผิดพลาดของระบบ"))

    issues = res.quality.get("issues", [])
    with st.expander(f"คุณภาพภาพ · {'ผ่าน' if res.stage != 'quality_failed' else 'ไม่ผ่าน — ให้ถ่ายใหม่'}",
                     expanded=res.stage == "quality_failed"):
        if not issues:
            st.write("ไม่พบปัญหา")
        for i in issues:
            st.write(f"{'⛔' if i['severity'] == 'block' else '⚠️'} **{i['message']}** — {i['advice']}")
        m = res.quality.get("metrics", {})
        if m:
            st.caption(" · ".join(f"{k} {v}" for k, v in m.items()))

    if res.stage == "quality_failed":
        st.warning("ภาพไม่ผ่านเกณฑ์คุณภาพ ระบบจึงไม่ส่งให้ AI อ่าน (ประหยัดเวลา และให้พนักงานถ่ายใหม่ทันที)")
        st.stop()
    if res.stage == "extraction_failed":
        st.error(f"AI อ่านไม่สำเร็จ: {res.error}")
        st.stop()

    st.markdown("#### กฎที่ใช้ตัดสิน")
    for r in res.rules:
        th, fg, bg = STATUS.get(r.status, (r.status, "#333", "#eee"))
        st.markdown(f"<div class='rule' style='border-left:6px solid {fg}'><b>{r.name}</b> "
                    f"<span class='badge' style='font-size:.8rem;color:{fg};background:{bg}'>{r.status}</span><br>"
                    f"<small>{r.message}</small></div>", unsafe_allow_html=True)

    st.markdown("#### ข้อมูลที่ AI อ่านได้")
    gt = (truth or {}).get("ground_truth", {})
    rows_out = []
    for k, th in FIELD_TH.items():
        row = {"ฟิลด์": th, "ค่าที่อ่านได้": res.values.get(k), "สถานะ": STATE_TH.get(res.states.get(k, ""), res.states.get(k, "")),
               "ความมั่นใจ": round(res.confidence.get(k, 0.0), 2)}
        if truth:
            g, gs = gt.get(k), gt.get("field_status", {}).get(k, "present")
            row["ค่าจริง (ground truth)"] = g if gs == "present" else f"({STATE_TH.get(gs, gs)})"
        rows_out.append(row)
    st.dataframe(pd.DataFrame(rows_out).astype(str), hide_index=True, width="stretch")
    items = res.values.get("items") or []
    if items:
        with st.expander(f"รายการสินค้า/บริการ ({len(items)})"):
            st.dataframe(pd.DataFrame(items), hide_index=True, width="stretch")
    st.caption("เวลาแต่ละขั้น (ms): " + " · ".join(f"{k} {v:,.0f}" for k, v in res.timings_ms.items()) + " · ค่าใช้จ่าย 0 บาท")
