"""Make ONE fictional full tax invoice (ใบกำกับภาษีเต็มรูป, ม.86/4) addressed to the demo company,
so the demo can show a receipt that passes BOTH decisions: reimbursable (E1–E8) and input VAT claimable (R1–R7).

    .venv/bin/python demo/make_tax_invoice.py   → demo/receipts/4_ใบกำกับภาษีเต็มรูป_ผ่านทุกข้อ.png

Free and local: HTML rendered by Playwright's bundled Chromium. Seller is invented (marked "ตัวอย่าง" + SYNTHETIC).
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo/receipts/4_ใบกำกับภาษีเต็มรูป_ผ่านทุกข้อ.png"


def with_checksum(first12: str) -> str:
    s = sum(int(first12[i]) * (13 - i) for i in range(12))
    return first12 + str((11 - s % 11) % 10)


SELLER = {
    "name": "บริษัท ปากกาทอง ซัพพลาย (ตัวอย่าง) จำกัด",
    "branch": "สำนักงานใหญ่",
    "address": "88/12 ถนนพระราม 4 แขวงสีลม เขตบางรัก กรุงเทพมหานคร 10500",
    "tax_id": with_checksum("010555801234"),
    "phone": "02-234-5678",
}
ITEMS = [("กระดาษ A4 80 แกรม (กล่อง 5 รีม)", 2, 650.00), ("หมึกพิมพ์เลเซอร์ สีดำ", 1, 1890.00),
         ("แฟ้มเอกสาร 3 ห่วง", 10, 45.00), ("ปากกาลูกลื่น สีน้ำเงิน (โหล)", 2, 120.00)]


def money(x: float) -> str:
    return f"{x:,.2f}"


def html(co: dict) -> str:
    rows = "".join(f"<tr><td>{i}</td><td>{d}</td><td class=n>{q}</td><td class=n>{money(p)}</td><td class=n>{money(q * p)}</td></tr>"
                   for i, (d, q, p) in enumerate(ITEMS, 1))
    sub = round(sum(q * p for _, q, p in ITEMS), 2)
    vat = round(sub * 0.07, 2)
    tot = round(sub + vat, 2)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
 body{{margin:0;background:#fff;font-family:'Sarabun','Thonburi',sans-serif;color:#1d1d1d}}
 .p{{width:820px;padding:40px 44px;position:relative}}
 .top{{display:flex;justify-content:space-between;align-items:flex-start}}
 h1{{font-size:24px;margin:0 0 4px}} .s{{font-size:15px;line-height:1.6}}
 .title{{text-align:right}} .title h2{{margin:0;font-size:26px;border:2px solid #222;padding:6px 18px}}
 .title div{{font-size:13px;margin-top:4px}}
 .box{{border:1px solid #666;padding:10px 12px;margin-top:16px;display:flex;justify-content:space-between;gap:18px}}
 table{{width:100%;border-collapse:collapse;margin-top:16px;font-size:15px}}
 th{{background:#eee;border:1px solid #666;padding:7px}} td{{border:1px solid #999;padding:7px}} .n{{text-align:right}}
 .tot td{{border:none;padding:4px 7px}} .g td{{font-weight:700;font-size:18px;border-top:2px solid #222}}
 .sig{{display:flex;justify-content:space-between;margin-top:46px;font-size:14px;text-align:center}}
 .sig div{{width:40%;border-top:1px dotted #555;padding-top:6px}}
 .wm{{position:absolute;left:-5%;top:45%;width:110%;text-align:center;transform:rotate(-20deg);
   color:rgba(200,40,40,.16);font:700 38px sans-serif}}
 .foot{{margin-top:22px;font:600 12px sans-serif;color:#b33;text-align:center;border-top:1px solid #ddd;padding-top:6px}}
</style></head><body><div class="p">
 <div class="top"><div><h1>{SELLER['name']}</h1><div class="s">{SELLER['branch']}<br>{SELLER['address']}<br>
  เลขประจำตัวผู้เสียภาษีอากร {SELLER['tax_id']} &nbsp; โทร {SELLER['phone']}</div></div>
  <div class="title"><h2>ใบกำกับภาษี</h2><div>TAX INVOICE (ต้นฉบับ)</div></div></div>
 <div class="box s"><div><b>ผู้ซื้อ:</b> {co['name']} (สำนักงานใหญ่)<br><b>ที่อยู่:</b> {co['address']}<br>
  <b>เลขประจำตัวผู้เสียภาษีอากร:</b> {co['tax_id']}</div>
  <div style="white-space:nowrap"><b>เลขที่:</b> IV2611-00157<br><b>วันที่:</b> 24 พฤศจิกายน 2569<br><b>เงื่อนไข:</b> ชำระแล้ว (โอนเงิน)</div></div>
 <table><tr><th>ลำดับ</th><th>รายการ</th><th>จำนวน</th><th>ราคาต่อหน่วย</th><th>จำนวนเงิน (บาท)</th></tr>{rows}
  <tr class=tot><td colspan=4 class=n>รวมเป็นเงิน (ก่อนภาษี)</td><td class=n>{money(sub)}</td></tr>
  <tr class=tot><td colspan=4 class=n>ภาษีมูลค่าเพิ่ม 7%</td><td class=n>{money(vat)}</td></tr>
  <tr class="tot g"><td colspan=4 class=n>จำนวนเงินรวมทั้งสิ้น</td><td class=n>{money(tot)}</td></tr></table>
 <div class="s" style="margin-top:8px">ได้รับเงินครบถ้วนแล้ว</div>
 <div class="sig"><div>ผู้รับเงิน</div><div>ผู้มีอำนาจลงนาม</div></div>
 <div class="wm">SYNTHETIC TEST DOCUMENT</div>
 <div class="foot">เอกสารสังเคราะห์เพื่อทดสอบระบบ ใช้เบิกค่าใช้จ่ายจริงไม่ได้ · SYNTHETIC TEST DOCUMENT – NOT VALID</div>
</div></body></html>""", sub, vat, tot


def main() -> None:
    co = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))
    page_html, sub, vat, tot = html(co)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(device_scale_factor=1.5)
        pg.set_content(page_html)
        pg.locator(".p").screenshot(path=str(OUT))
        b.close()
    print(f"{OUT.name}: subtotal {sub:,.2f} + VAT {vat:,.2f} = {tot:,.2f} · seller tax id {SELLER['tax_id']}")


if __name__ == "__main__":
    main()
