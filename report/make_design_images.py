"""Renders the three A2 (design and reasons) figures used in README section 2 → docs/assets/design/*.png

    .venv/bin/python report/make_design_images.py

Free and local (Playwright's Chromium). Numbers are the ones already in README / report/round1_baselines.
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs/assets/design"
OUT.mkdir(parents=True, exist_ok=True)

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#F3F7F5;font-family:'Anuphan','Sarabun','Noto Sans Thai',sans-serif;color:#12302B;font-size:17px;line-height:1.55}
.p{width:1600px;padding:44px 52px 40px;background:#F3F7F5}
h1{font-size:34px;margin:0 0 4px;font-weight:700;letter-spacing:-.01em}.sub{color:#4F6661;font-size:19px;margin:0 0 28px}
.row{display:flex;gap:16px}.card{background:#fff;border:1px solid #DAE5E0;border-radius:16px;padding:20px 22px}
.pill{display:inline-block;border-radius:999px;padding:1px 14px;font-weight:600;font-size:15px;white-space:nowrap}
.ok{background:#E6F5EC;color:#17703F}.warn{background:#FEF3E1;color:#9A5208}.err{background:#FCEAE8;color:#B02A1E}
.blue{background:#E6F0FA;color:#2563A0}.pur{background:#EFEBFC;color:#5A48B8}.gray{background:#ECEFEE;color:#3F4B49}.teal{background:#E7F5EF;color:#075640}
.foot{margin-top:22px;color:#778A86;font-size:15px;text-align:right}
"""

FLOW = f"""<div class="p"><style>{CSS}
.steps{{display:grid;grid-template-columns:repeat(6,1fr);gap:14px;position:relative}}
.st{{background:#fff;border:1px solid #DAE5E0;border-radius:16px;padding:18px 16px;position:relative}}
.st .n{{width:38px;height:38px;border-radius:12px;background:#0B7F60;color:#fff;font-weight:700;display:grid;place-items:center;font-size:19px;margin-bottom:10px}}
.st b{{display:block;font-size:19px;margin-bottom:4px}}.st small{{display:block;color:#4F6661;font-size:15px;line-height:1.5}}
.st .who{{margin-bottom:10px}}
.st:not(:last-child)::after{{content:"›";position:absolute;right:-15px;top:46px;font-size:30px;color:#9ED8C1;z-index:2}}
.branch{{margin:16px 0 26px;display:flex;align-items:center;gap:14px;background:#FFF6E8;border:1px solid #F5D9A6;border-radius:14px;padding:14px 20px}}
.branch b{{color:#9A5208}}
.pr{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
.pr .card h3{{margin:0 0 6px;font-size:22px}}.pr .card p{{margin:0;color:#2B4440;font-size:17px}}
.pr .big{{font-size:15px;font-weight:700;letter-spacing:.04em;margin-bottom:8px}}
</style>
<h1>ภาพรวมการออกแบบ</h1><div class="sub">หลักการเดียวทั้งระบบ: <b>AI อ่าน · กฎตัดสิน · คนอนุมัติ</b></div>
<div class="steps">
 <div class="st"><span class="pill blue who">พนักงาน</span><div class="n">1</div><b>อัปโหลด</b><small>ถ่ายรูปหรืออัปโหลดไฟล์ใบเสร็จ / ใบกำกับภาษี / PDF</small></div>
 <div class="st"><span class="pill teal who">ระบบ</span><div class="n">2</div><b>ตรวจคุณภาพภาพ</b><small>โมเดลที่ฝึกเอง ใช้เวลาไม่ถึง 1 วินาที</small></div>
 <div class="st"><span class="pill teal who">ระบบ</span><div class="n">3</div><b>อ่านข้อมูล</b><small>Vision LLM บนเครื่อง (Ollama qwen3.5:4b) ตอบเป็น JSON ตาม schema และบอกสถานะทุกช่อง: มี / ไม่มีบนใบ / อ่านไม่ออก</small></div>
 <div class="st"><span class="pill teal who">ระบบ</span><div class="n">4</div><b>จัดหมวดค่าใช้จ่าย</b><small>15 หมวด ด้วยโมเดลที่ฝึกเอง</small></div>
 <div class="st"><span class="pill teal who">ระบบ</span><div class="n">5</div><b>กฎตัดสิน</b><small>E1–E8 "เบิกได้ไหม" · R1–R8 "ขอคืน VAT ได้ไหม" · ตรวจเอกสารซ้ำ 4 ชั้น</small></div>
 <div class="st"><span class="pill pur who">พนักงาน + ฝ่ายบัญชี</span><div class="n">6</div><b>ตรวจและอนุมัติ</b><small>พนักงานตรวจ/แก้ค่า → ส่ง → ฝ่ายบัญชีอนุมัติ / ส่งกลับ / ไม่อนุมัติ พร้อม audit log ทุกขั้น</small></div>
</div>
<div class="branch"><span class="pill err">ภาพเสีย</span><span>ขั้นที่ 2 ตรวจพบว่าภาพมืด เบลอ หรือเล็กเกินไป →</span><b>บอกให้ถ่ายใหม่ทันที โดยไม่เรียก AI เลย (ตอบใน 0.1 วินาที แทนที่จะรอหลายนาที)</b></div>
<div class="pr">
 <div class="card"><div class="big" style="color:#2563A0">AI อ่าน</div><h3>แปลงภาพเป็นข้อมูลเท่านั้น</h3><p>ต้องแยกให้ได้ว่าช่องไหน "ไม่มีบนเอกสาร" กับช่องไหน "มีแต่อ่านไม่ออก" ไม่เดาค่า</p></div>
 <div class="card"><div class="big" style="color:#0B7F60">กฎตัดสิน</div><h3>โค้ดที่อ่านได้ทุกบรรทัด</h3><p>แต่ละกฎบอกเหตุผลเป็นภาษาไทย ปรับนโยบายได้โดยไม่ต้องแก้ prompt</p></div>
 <div class="card"><div class="big" style="color:#5A48B8">คนอนุมัติ</div><h3>AI ไม่มีสิทธิ์อนุมัติ</h3><p>สถานะอนุมัติตั้งได้เฉพาะฝ่ายบัญชี และทุกการแก้ไขมีบันทึกว่าใครแก้อะไร เมื่อไหร่</p></div>
</div>
<div class="foot">InvoCheck · Receipt &amp; Tax Invoice Verification</div></div>"""

RULES = f"""<div class="p"><style>{CSS}
.lg{{display:flex;gap:12px;align-items:center;margin-bottom:22px;flex-wrap:wrap;color:#2B4440}}
.grid{{display:grid;grid-template-columns:1fr;gap:20px}}
table{{width:100%;border-collapse:collapse;font-size:16px;background:#fff;border:1px solid #DAE5E0;border-radius:16px;overflow:hidden}}
th{{background:#F7FAF8;text-align:left;color:#4F6661;font-size:14px;padding:10px 14px;border-bottom:1px solid #DAE5E0}}
td{{padding:10px 14px;border-bottom:1px solid #E9F0EC;vertical-align:top}} tr:last-child td{{border-bottom:none}}
td.c{{font-weight:700;color:#075640;white-space:nowrap}} td small{{color:#778A86}}
.vat{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:10px}}
.vat div{{background:#fff;border:1px solid #DAE5E0;border-radius:14px;padding:12px 16px;font-size:15.5px}}.vat b{{color:#075640;display:block}}
h2{{margin:8px 0 4px;font-size:24px}}.note{{color:#4F6661;font-size:16px;margin:0 0 10px}}
</style>
<h1>กฎ 2 ชุด ตอบคนละคำถาม</h1><div class="sub">ออกแบบจากหลักบัญชีและภาษี · รายละเอียดเต็มและแหล่งอ้างอิง: report/RULES.md</div>
<div class="lg"><b>หลักเดียวกันทุกกฎ:</b><span class="pill err">ไม่ผ่าน</span>มั่นใจว่าเอกสารใช้ไม่ได้ (พนักงานกดส่งไม่ได้)<span class="pill warn">ต้องตรวจสอบเพิ่มเติม</span>อาจเป็นเพราะระบบอ่านผิด หรือต้องใช้ดุลยพินิจ (ส่งได้)<span class="pill ok">ผ่าน</span></div>
<h2>ชุดที่ 1 · "เบิกค่าใช้จ่ายได้ไหม" (E1–E8 และ S1)</h2>
<table><tr><th>กฎ</th><th>หลักที่ใช้</th><th>ไม่ผ่านเมื่อ</th><th>ต้องตรวจสอบเพิ่มเติมเมื่อ</th></tr>
<tr><td class="c">E1 หลักฐานการจ่ายเงิน</td><td>ต้องจ่ายจริง</td><td>บิล/ใบแจ้งหนี้ · สลิปอย่างเดียว · เอกสารระบุว่ายังไม่ชำระ</td><td>ใบกำกับภาษีที่ไม่บอกว่าชำระแล้ว · ใบรับรองแทนใบเสร็จ</td></tr>
<tr><td class="c">E2 ระบุตัวผู้รับเงินได้</td><td>ม.65 ตรี (18)</td><td>ไม่มีชื่อร้าน</td><td>ไม่มีที่อยู่ · ไม่มีเลขผู้เสียภาษี · เลขไม่ครบ 13 หลัก</td></tr>
<tr><td class="c">E3 เลขที่ วันที่ อายุเอกสาร</td><td>พิสูจน์ว่าจ่ายเมื่อใด</td><td>ไม่มีวันที่</td><td>ไม่มีเลขที่ · วันที่ในอนาคต · เกินกำหนดส่งเบิก 90 วัน</td></tr>
<tr><td class="c">E4 ยอดเงิน (บาท)</td><td>พิสูจน์ว่าจ่ายเท่าไหร่</td><td>ไม่มียอด · เงินต่างประเทศ</td><td>อ่านยอดไม่ได้</td></tr>
<tr><td class="c">E5 ตัวเลขสอดคล้อง</td><td>ความถูกต้อง</td><td>—</td><td>ตัวเลขไม่ลงกัน (รู้จักค่าบริการ 10% และร้านที่ไม่คิด VAT)</td></tr>
<tr><td class="c">E6 ออกในนามใคร</td><td>ค่าใช้จ่ายของบริษัทเรา</td><td>ออกในนามบริษัทอื่นชัดเจน</td><td>ชื่อบุคคลที่ไม่ใช่ผู้เบิก · ชื่อคล้ายบริษัทเรา</td></tr>
<tr><td class="c">E7 เพื่อกิจการ</td><td>ไม่ใช่ของส่วนตัว</td><td>พนักงานเลือกเองว่าไม่ใช่งาน</td><td>ระบบไม่มั่นใจหมวด · ที่พักจังหวัดเดียวกับบริษัท</td></tr>
<tr><td class="c">E8 ไม่ซ้ำ</td><td>กันเบิกซ้ำ</td><td>ซ้ำแน่นอน</td><td>อาจซ้ำ (เลขที่ต่างเล็กน้อย / ภาพคล้ายกัน)</td></tr>
<tr><td class="c">S1 ความปลอดภัย</td><td>prompt injection</td><td>—</td><td>พบข้อความในภาพที่พยายามสั่งระบบ</td></tr></table>
<h2 style="margin-top:26px">ชุดที่ 2 · "ขอคืนภาษีซื้อ (VAT) ได้ไหม" (R1–R8)</h2>
<p class="note">ไม่บล็อกการเบิก · "ขอคืนได้" ต้องผ่านครบทุกข้อ R1–R8</p>
<div class="vat">
 <div><b>R1 ใบกำกับภาษีเต็มรูป</b>ใบอย่างย่อขอคืนไม่ได้</div><div><b>R2–R3 ผู้ซื้อเป็นบริษัทเรา</b>ชื่อและเลขผู้เสียภาษี (ไทย / อังกฤษ)</div>
 <div><b>R4 ข้อมูลบังคับ ม.86/4</b>รวมรายการสินค้า</div><div><b>R5 ไม่ซ้ำ</b>กันขอคืนซ้ำ</div>
 <div><b>R6 แสดง VAT แยก</b>ต้องเห็นยอดภาษีชัด</div><div><b>R7 VAT 7% ถูกต้อง</b>ยอดก่อนภาษี × 7%</div>
 <div style="grid-column:span 2;border-color:#F5D9A6;background:#FFFBF2"><b style="color:#9A5208">R8 ภาษีซื้อต้องห้าม ม.82/5</b>ค่ารับรอง → ขอคืนไม่ได้ · น้ำมัน/รถ → ต้องตรวจ เพราะรถยนต์นั่งต้องห้าม รถกระบะได้</div>
</div>
<div class="foot">InvoCheck · Receipt &amp; Tax Invoice Verification</div></div>"""

def bar(label_a, a, label_b, b, unit="%", good_low=False, max_v=100):
    ca, cb = ("#B02A1E", "#0B7F60")
    return (f'<div style="margin:4px 0"><div style="display:flex;justify-content:space-between;font-size:14.5px;color:#4F6661"><span>{label_a}</span><b style="color:{ca}">{a}{unit}</b></div>'
            f'<div style="height:10px;background:#EDF2EF;border-radius:6px"><div style="width:{a/max_v*100}%;height:100%;background:{ca};border-radius:6px"></div></div>'
            f'<div style="display:flex;justify-content:space-between;font-size:14.5px;color:#4F6661;margin-top:6px"><span>{label_b}</span><b style="color:{cb}">{b}{unit}</b></div>'
            f'<div style="height:10px;background:#EDF2EF;border-radius:6px"><div style="width:{b/max_v*100}%;height:100%;background:{cb};border-radius:6px"></div></div></div>')

WHY = f"""<div class="p"><style>{CSS}
.g{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}
.w{{background:#fff;border:1px solid #DAE5E0;border-radius:16px;padding:20px 22px;display:flex;flex-direction:column;gap:8px}}
.w .alt{{font-size:20px;font-weight:700}}.w .tag{{align-self:flex-start}}.w p{{margin:0;color:#2B4440;font-size:16.5px}}
.w .res{{margin-top:auto;padding-top:10px;border-top:1px dashed #DAE5E0}}
</style>
<h1>ทำไมไม่ใช้แบบที่ง่ายกว่า</h1><div class="sub">ทุกทางเลือกลองวัดจริงหรือมีเหตุผลชัดเจน · หลักฐาน: report/round1_baselines/</div>
<div class="g">
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 1</span><div class="alt">ให้คนตรวจด้วยตาทั้งหมด</div><p>ช้า ตรวจไม่เหมือนกันในแต่ละคน และไม่มีบันทึกเหตุผล</p><div class="res"><span class="pill err">ไม่เลือก</span> ฝ่ายบัญชียังเป็นคนอนุมัติ แต่ให้ระบบช่วยตรวจก่อน</div></div>
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 2</span><div class="alt">OCR (Tesseract) + Regex</div><p>ใบเสร็จไทยมีรูปแบบหลากหลายมาก เขียน regex ครอบคลุมไม่ได้</p><div class="res">อ่านฟิลด์ถูก (ยิ่งสูงยิ่งดี){bar("OCR + Regex",21.2,"ระบบของเรา",62.8)}<div style="margin-top:10px"><span class="pill err">ไม่เลือก</span> ใช้ Vision LLM อ่านแทน แล้วให้กฎเป็นคนตัดสิน</div></div></div>
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 3</span><div class="alt">ให้ LLM ตัดสินเองทั้งหมด</div><p>คะแนนตัดสินใกล้กัน (F1 83.6% เทียบ 80.0%) แต่<b>ไม่มีค่าฟิลด์ให้คนแก้ อธิบายรายกฎไม่ได้</b> และเปลี่ยนนโยบายต้องแก้ prompt</p><div class="res"><span class="pill err">ไม่เลือก</span> เสียความโปร่งใสโดยไม่ได้ความแม่นยำเพิ่ม</div></div>
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 4</span><div class="alt">กฎตายตัวตรวจภาพเบลอ / มืด</div><p>ตั้งเกณฑ์ตายตัวแล้วตีกลับภาพที่ดีอยู่ผิดๆ มาก</p><div class="res">ตีกลับภาพดีผิด (ยิ่งต่ำยิ่งดี){bar("กฎตายตัว",16.3,"โมเดลที่ฝึกเอง",6.7)}<div style="margin-top:10px"><span class="pill ok">เปลี่ยน</span> ใช้โมเดลที่ฝึกจากใบเสร็จจริงแทน</div></div></div>
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 5</span><div class="alt">จัดหมวดด้วยคำสำคัญ</div><p>ชื่อร้านและรายการหลากหลาย คำสำคัญจับได้น้อย</p><div class="res">จัดหมวดถูกระดับกลุ่ม (ยิ่งสูงยิ่งดี){bar("คำสำคัญ",34,"โมเดลที่ฝึกเอง",78)}<div style="margin-top:10px"><span class="pill ok">เปลี่ยน</span> ใช้โมเดลจัดหมวดที่ฝึกเองแทน</div></div></div>
 <div class="w"><span class="pill gray tag">ทางเลือกที่ 6</span><div class="alt">ใช้ API ที่เสียเงิน</div><p>ผิดเงื่อนไขงบ <b>0 บาท</b> และต้องส่งรูปใบเสร็จที่มีชื่อคนและเลขผู้เสียภาษีออกนอกบริษัท</p><div class="res"><span class="pill err">ไม่เลือก</span> ใช้โมเดลบนเครื่อง (Ollama) ข้อมูลไม่ออกนอกเครื่อง</div></div>
</div>
<div class="foot">InvoCheck · Receipt &amp; Tax Invoice Verification</div></div>"""

def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1.5)
        for name, html in (("a2_01_overview", FLOW), ("a2_02_rules", RULES), ("a2_03_why_not_simpler", WHY)):
            pg.set_content('<!doctype html><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Anuphan:wght@400;600;700&display=swap" rel="stylesheet">' + html)
            pg.wait_for_timeout(1500)
            pg.locator(".p").screenshot(path=str(OUT / f"{name}.png"))
            print(name)
        b.close()


if __name__ == "__main__":
    main()
