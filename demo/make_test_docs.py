"""Three fictional documents for the paths the 41 real receipts do not cover (report/RULES.md §9):

    .venv/bin/python demo/make_test_docs.py
    → demo/receipts/5_ใบรับรองแทนใบเสร็จ_ต้องตรวจ.png      (no shop receipt: taxi → substitute receipt, A = REVIEW)
    → demo/receipts/6_ใบกำกับภาษีขายเชื่อ_ไม่ผ่าน.png       (full tax invoice on 30-day credit, not paid, A = FAIL)
    → demo/receipts/7_ใบเสร็จนามบริษัทภาษาอังกฤษ_ผ่าน.png  (receipt billed to our company in English, A = PASS)

Free and local (Playwright's bundled Chromium). All marked SYNTHETIC; seller tax IDs carry a valid checksum.
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo/receipts"
CO = json.loads((ROOT / "dataset/company.json").read_text(encoding="utf-8"))

CSS = """body{margin:0;background:#fff;font-family:'Sarabun','Thonburi',sans-serif;color:#1d1d1d}
.p{width:820px;padding:40px 44px;position:relative} h1{font-size:24px;margin:0 0 4px} h2{font-size:26px;margin:0}
.s{font-size:15px;line-height:1.6} .c{text-align:center} .r{text-align:right}
table{width:100%;border-collapse:collapse;margin-top:16px;font-size:15px} th{background:#eee;border:1px solid #666;padding:7px}
td{border:1px solid #999;padding:7px} .n{text-align:right} .box{border:1px solid #666;padding:10px 12px;margin-top:14px}
.g td{font-weight:700;font-size:17px} .sig{display:flex;justify-content:space-between;margin-top:40px;font-size:14px;text-align:center}
.sig div{width:42%;border-top:1px dotted #555;padding-top:6px}
.wm{position:absolute;left:-5%;top:45%;width:110%;text-align:center;transform:rotate(-20deg);color:rgba(200,40,40,.16);font:700 38px sans-serif}
.foot{margin-top:20px;font:600 12px sans-serif;color:#b33;text-align:center;border-top:1px solid #ddd;padding-top:6px}"""
MARK = ('<div class="wm">SYNTHETIC TEST DOCUMENT</div><div class="foot">เอกสารสังเคราะห์เพื่อทดสอบระบบ '
        'ใช้เบิกค่าใช้จ่ายจริงไม่ได้ · SYNTHETIC TEST DOCUMENT – NOT VALID</div>')


def with_checksum(first12: str) -> str:
    s = sum(int(first12[i]) * (13 - i) for i in range(12))
    return first12 + str((11 - s % 11) % 10)


def page(body: str) -> str:
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="p">{body}{MARK}</div></body></html>'


SUBSTITUTE = page(f"""
<div class="c"><h2>ใบรับรองแทนใบเสร็จรับเงิน</h2><div class="s">{CO['name']}</div></div>
<table><tr><th style="width:22%">วัน เดือน ปี</th><th>รายละเอียดรายจ่าย</th><th style="width:18%">จำนวนเงิน (บาท)</th><th style="width:20%">หมายเหตุ</th></tr>
<tr><td>25 พ.ย. 2569</td><td>ค่าแท็กซี่ (รถมิเตอร์) จากสำนักงาน ไปพบลูกค้า บริษัท ตัวอย่างลูกค้า จำกัด</td><td class="n">180.00</td><td>แท็กซี่ไม่ออกใบเสร็จ</td></tr>
<tr class="g"><td colspan=2 class="r">รวมทั้งสิ้น (หนึ่งร้อยแปดสิบบาทถ้วน)</td><td class="n">180.00</td><td></td></tr></table>
<div class="s" style="margin-top:18px">ข้าพเจ้า นางสาวสมหญิง ขายเก่ง ตำแหน่ง พนักงานขาย ขอรับรองว่า รายจ่ายข้างต้นนี้ไม่อาจเรียกเก็บใบเสร็จรับเงินจากผู้รับได้
และข้าพเจ้าได้จ่ายไปในงานของบริษัทโดยแท้</div>
<div class="sig"><div>ผู้เบิก (สมหญิง ขายเก่ง) · 25 พ.ย. 2569</div><div>ผู้อนุมัติ (หัวหน้าฝ่ายขาย)</div></div>""")

CREDIT_TAX = with_checksum("010555700321")
CREDIT = page(f"""
<div style="display:flex;justify-content:space-between"><div><h1>บริษัท ออฟฟิศพลัส ซัพพลาย (ตัวอย่าง) จำกัด</h1>
<div class="s">สำนักงานใหญ่<br>55 ถนนสาทรใต้ แขวงยานนาวา เขตสาทร กรุงเทพมหานคร 10120<br>เลขประจำตัวผู้เสียภาษีอากร {CREDIT_TAX}</div></div>
<div class="r"><h2 style="border:2px solid #222;padding:6px 18px">ใบกำกับภาษี</h2><div class="s">TAX INVOICE</div></div></div>
<div class="box s" style="display:flex;justify-content:space-between"><div><b>ผู้ซื้อ:</b> {CO['name']} (สำนักงานใหญ่)<br><b>ที่อยู่:</b> {CO['address']}<br>
<b>เลขประจำตัวผู้เสียภาษีอากร:</b> {CO['tax_id']}</div>
<div><b>เลขที่:</b> IV2611-00488<br><b>วันที่:</b> 25 พฤศจิกายน 2569<br><b>เงื่อนไขการชำระ:</b> เครดิต 30 วัน<br><b>ครบกำหนดชำระ:</b> 25 ธันวาคม 2569</div></div>
<table><tr><th>ลำดับ</th><th>รายการ</th><th>จำนวน</th><th>ราคาต่อหน่วย</th><th>จำนวนเงิน</th></tr>
<tr><td>1</td><td>เก้าอี้สำนักงาน รุ่น ตัวอย่าง</td><td class="n">2</td><td class="n">2,500.00</td><td class="n">5,000.00</td></tr>
<tr><td colspan=4 class="r">รวมเป็นเงิน (ก่อนภาษี)</td><td class="n">5,000.00</td></tr>
<tr><td colspan=4 class="r">ภาษีมูลค่าเพิ่ม 7%</td><td class="n">350.00</td></tr>
<tr class="g"><td colspan=4 class="r">จำนวนเงินรวมทั้งสิ้น</td><td class="n">5,350.00</td></tr></table>
<div class="s" style="margin-top:8px"><b>สถานะ: ยังไม่ชำระเงิน (ค้างชำระ)</b></div>""")

EN_TAX = with_checksum("010555900456")
ENGLISH = page(f"""
<div style="display:flex;justify-content:space-between"><div><h1>Bangkok Business Printing (Sample) Co., Ltd.</h1>
<div class="s">Head Office · 77 Silom Road, Suriyawong, Bang Rak, Bangkok 10500<br>Tax ID {EN_TAX} · Tel. 02-111-2222</div></div>
<div class="r"><h2 style="border:2px solid #222;padding:6px 18px">TAX INVOICE / RECEIPT</h2></div></div>
<div class="box s" style="display:flex;justify-content:space-between"><div><b>Bill to:</b> {CO['name_en']} (Head Office)<br>
<b>Address:</b> 99/9 Example Road, Suriyawong, Bang Rak, Bangkok 10500<br><b>Tax ID:</b> {CO['tax_id']}</div>
<div><b>No.:</b> BP-2611-0312<br><b>Date:</b> 26 Nov 2026<br><b>Payment:</b> Paid by bank transfer</div></div>
<table><tr><th>No.</th><th>Description</th><th>Qty</th><th>Unit price</th><th>Amount (THB)</th></tr>
<tr><td>1</td><td>Business cards printing (box of 100)</td><td class="n">4</td><td class="n">350.00</td><td class="n">1,400.00</td></tr>
<tr><td>2</td><td>Sales brochure A4, 2-sided</td><td class="n">200</td><td class="n">8.00</td><td class="n">1,600.00</td></tr>
<tr><td colspan=4 class="r">Subtotal</td><td class="n">3,000.00</td></tr>
<tr><td colspan=4 class="r">VAT 7%</td><td class="n">210.00</td></tr>
<tr class="g"><td colspan=4 class="r">Total</td><td class="n">3,210.00</td></tr></table>
<div class="s" style="margin-top:8px">Received with thanks — PAID</div>""")

DOCS = {"5_ใบรับรองแทนใบเสร็จ_ต้องตรวจ.png": SUBSTITUTE, "6_ใบกำกับภาษีขายเชื่อ_ไม่ผ่าน.png": CREDIT,
        "7_ใบเสร็จนามบริษัทภาษาอังกฤษ_ผ่าน.png": ENGLISH}


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(device_scale_factor=1.5)
        for name, html in DOCS.items():
            pg.set_content(html)
            pg.locator(".p").screenshot(path=str(OUT / name))
            print(name)
        b.close()


if __name__ == "__main__":
    main()
