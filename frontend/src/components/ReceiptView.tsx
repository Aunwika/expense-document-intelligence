import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle, ArrowLeft, CheckCircle2, ChevronRight, Copy, Download, FileWarning, MessageSquare, MinusCircle, RotateCw, Save, Send,
  ShieldAlert, XCircle, ZoomIn, ZoomOut,
} from "lucide-react";
import {
  api, baht, blobUrl, CATEGORIES, DOC_TYPES, download, FIELD_LABELS, patch, PAYMENT_STATUS, post, ReceiptDetail, STATUS_TH, thDate,
} from "../api";
import { useAuth } from "../auth";
import {
  actionLabel, CATEGORY_LOW_CONF, checkAdvice, checkField, checkTitle, groupChecks, plain, RESULT_LABEL, STATUS_HINT_EMPLOYEE,
} from "../labels";
import DocImage from "./DocImage";
import { ConfirmModal, Loading, ResultBadge, StatusBadge, useToast } from "./ui";

/* ================================================================ original document viewer */
export function ImageViewer({ r }: { r: ReceiptDetail }) {
  const [url, setUrl] = useState<string>("");
  const [zoom, setZoom] = useState(1);
  const [rot, setRot] = useState(0);
  const [err, setErr] = useState("");
  useEffect(() => {
    let u = "";
    blobUrl(`/api/receipts/${r.id}/image`).then((x) => { u = x; setUrl(x); }).catch(() => setErr("ไม่สามารถโหลดภาพเอกสารได้ กรุณาลองอีกครั้ง"));
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [r.id]);
  const isPdf = r.image?.mime_type === "application/pdf";
  return (
    <div className="viewer">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3>เอกสารต้นฉบับ</h3>
        <span className="faint small ellipsis" style={{ maxWidth: 260 }} title={r.image?.original_name}>{r.image?.original_name}{isPdf ? " · แสดงหน้าแรก" : ""}</span>
      </div>
      {url && !err ? <DocImage src={url} zoom={zoom} rot={rot} alt="ภาพเอกสารต้นฉบับ" /> : (
        <div className="viewer-box">{err ? <div className="empty">{err}</div> : <div style={{ width: "100%", padding: 16 }}><Loading h={400} /></div>}</div>
      )}
      <div className="viewer-tools">
        <button className="btn sm" onClick={() => setZoom((z) => Math.min(3, z + 0.25))} aria-label="ซูมเข้า"><ZoomIn size={16} /></button>
        <button className="btn sm" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} aria-label="ซูมออก"><ZoomOut size={16} /></button>
        <button className="btn sm" onClick={() => setRot((x) => (x + 90) % 360)} aria-label="หมุนภาพ"><RotateCw size={16} /></button>
        <span className="faint small num">{Math.round(zoom * 100)}%</span>
        {(zoom !== 1 || rot !== 0) && <button className="btn sm ghost" onClick={() => { setZoom(1); setRot(0); }}>พอดีกรอบ</button>}
        <span className="spacer" />
        <button className="btn sm" onClick={() => download(`/api/receipts/${r.id}/image?original=true&download=true`,
          `receipt_${r.id}${isPdf ? ".pdf" : "." + (r.image?.original_name.split(".").pop() ?? "jpg")}`)}>
          <Download size={16} />ดาวน์โหลดต้นฉบับ
        </button>
      </div>
    </div>
  );
}

/* ================================================================ check results */
const ICON: Record<string, JSX.Element> = {
  PASS: <CheckCircle2 size={18} color="#17703F" />, FAIL: <XCircle size={18} color="#B02A1E" />,
  REVIEW: <AlertCircle size={18} color="#9A5208" />, NOT_APPLICABLE: <MinusCircle size={18} color="#778A86" />,
};

function jumpTo(field?: string) {
  if (!field) return;
  const el = document.getElementById(field === "category" ? "cat" : `f-${field}`);
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  setTimeout(() => (el as HTMLElement).focus?.(), 350);
}

function CheckCard({ v, canFix }: { v: ReceiptDetail["validations"][number]; canFix: boolean }) {
  const cls = v.status === "FAIL" ? "fail" : v.status === "REVIEW" ? "review" : "pass";
  const advice = checkAdvice(v.code, v.status);
  const field = checkField(v.code);
  return (
    <div className={`check ${cls}`}>
      <div className="row tight">
        {ICON[v.status]}<span className="t">{checkTitle(v.code, v.name)}</span>
      </div>
      <div style={{ marginTop: 4 }}>{plain(v.message)}</div>
      {advice && (
        <div className="how"><b>วิธีแก้ไข:</b> {advice}
          {canFix && field && <> <button className="btn sm ghost" style={{ marginLeft: 4 }} onClick={() => jumpTo(field)}>ไปที่ช่องนี้ <ChevronRight size={14} /></button></>}
        </div>
      )}
    </div>
  );
}

function Verdict({ r, isAcc }: { r: ReceiptDetail; isAcc: boolean }) {
  const g = groupChecks(r.validations);
  if (r.ai_status === "PENDING" || r.validations.length === 0) return null;
  const parts = [g.fix.length ? `${g.fix.length} รายการที่ต้องแก้ไข` : "", g.review.length ? `${g.review.length} รายการที่ต้องตรวจสอบเพิ่มเติม` : ""].filter(Boolean);
  const cfg = {
    FAIL: { cls: "fail", icon: <XCircle size={26} />, title: "ไม่ผ่านการตรวจสอบ",
      text: `พบ ${parts.join(" และ ")} ${isAcc ? "ตรวจสอบรายการด้านล่างก่อนตัดสินใจ" : "กรุณาแก้ไขตามคำแนะนำด้านล่าง หากเอกสารต้นฉบับมีปัญหา ให้ขอเอกสารใหม่จากร้านค้าแล้วอัปโหลดอีกครั้ง"}` },
    REVIEW: { cls: "review", icon: <AlertCircle size={26} />, title: "ต้องตรวจสอบเพิ่มเติม",
      text: `พบ ${parts.join(" และ ")} ${isAcc ? "เทียบกับเอกสารต้นฉบับก่อนอนุมัติ" : "กรุณาเทียบกับเอกสารต้นฉบับ แล้วยืนยันหรือแก้ไขข้อมูล"}` },
    PASS: { cls: "pass", icon: <CheckCircle2 size={26} />, title: "ผ่านการตรวจสอบ",
      text: "ข้อมูลครบถ้วนและสอดคล้องกัน" + (r.status === "DRAFT" && !isAcc ? " พร้อมส่งให้ฝ่ายบัญชี" : "") },
  }[r.ai_status as "FAIL" | "REVIEW" | "PASS"];
  if (!cfg) return null;
  return (
    <div className={`verdict ${cfg.cls}`} role="status">
      {cfg.icon}
      <div><h2>{cfg.title}</h2><p>{cfg.text}</p></div>
    </div>
  );
}

function CheckGroups({ r, canFix }: { r: ReceiptDetail; canFix: boolean }) {
  const g = groupChecks(r.validations);
  if (r.validations.length === 0) return <div className="muted">ยังไม่มีผลการตรวจสอบ</div>;
  return (
    <div className="stack">
      {g.fix.length > 0 && (
        <div className="stack-sm">
          <div className="group-title"><XCircle size={18} color="#B02A1E" />ต้องแก้ไข<span className="n b-fail">{g.fix.length}</span></div>
          {g.fix.map((v) => <CheckCard key={v.code} v={v} canFix={canFix} />)}
        </div>
      )}
      {g.review.length > 0 && (
        <div className="stack-sm">
          <div className="group-title"><AlertCircle size={18} color="#9A5208" />ต้องตรวจสอบเพิ่มเติม<span className="n b-review">{g.review.length}</span></div>
          {g.review.map((v) => <CheckCard key={v.code} v={v} canFix={canFix} />)}
        </div>
      )}
      {g.passed.length > 0 && (
        <details className="fold" open={g.fix.length + g.review.length === 0}>
          <summary><ChevronRight size={16} className="chev" /><CheckCircle2 size={18} color="#17703F" />ผ่านการตรวจสอบ<span className="tag">{g.passed.length}</span></summary>
          <div style={{ paddingLeft: 24 }}>
            {g.passed.map((v) => (
              <div key={v.code} className="mini-check">
                {ICON[v.status]}
                <div><b style={{ fontWeight: 600 }}>{checkTitle(v.code, v.name)}</b><div className="muted small">{plain(v.message)}</div></div>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

const VAT_BADGE: Record<string, [string, string]> = {
  PASS: ["b-pass", "ขอคืนภาษีซื้อได้"], REVIEW: ["b-review", "ต้องตรวจสอบก่อนขอคืนภาษี"], FAIL: ["b-fail", "ขอคืนภาษีซื้อไม่ได้"],
};
function VatSection({ r }: { r: ReceiptDetail }) {
  const tax = r.validations.filter((v) => v.code.startsWith("R"));
  if (tax.length === 0) return null;
  const [cls, label] = VAT_BADGE[r.vat_status ?? "FAIL"];
  return (
    <div className="card">
      <details className="fold">
        <summary><ChevronRight size={16} className="chev" />ภาษีซื้อ (VAT) <span className={`badge ${cls}`}>{label}</span></summary>
        <div className="stack" style={{ marginTop: 12 }}>
          <div className="muted small">ตรวจตามเงื่อนไขของใบกำกับภาษีเต็มรูปและภาษีซื้อต้องห้าม ผลส่วนนี้ไม่มีผลต่อการเบิกค่าใช้จ่าย ใช้บอกฝ่ายบัญชีว่าบันทึกภาษีซื้อได้หรือไม่</div>
          {r.vat_reminder && <div className="alert info">{plain(r.vat_reminder)}</div>}
          <div>
            {tax.map((v) => (
              <div key={v.code} className="mini-check">{ICON[v.status]}
                <div><b style={{ fontWeight: 600 }}>{checkTitle(v.code, v.name)}</b><div className="muted small">{plain(v.message)}</div></div></div>
            ))}
          </div>
        </div>
      </details>
    </div>
  );
}

function QualityNotes({ r }: { r: ReceiptDetail }) {
  const issues = r.quality?.issues ?? [];
  if (!issues.length) return null;
  return (
    <div className="alert warn"><FileWarning size={18} />
      <div>{issues.map((i) => <div key={i.code}><b>{plain(i.message)}</b> — {plain(i.advice)}</div>)}</div>
    </div>
  );
}

/* ================================================================ data from the document (editable) */
const MONEY = ["subtotal", "vat_amount", "total_amount"];
const SECTIONS: [string, string[]][] = [
  ["เอกสาร", ["document_type", "invoice_number", "invoice_date", "payment_status"]],
  ["ผู้ขาย", ["seller_name", "seller_tax_id", "seller_address", "seller_phone"]],
  ["ผู้ซื้อ", ["buyer_name", "buyer_tax_id", "buyer_address"]],
  ["ยอดเงิน", ["subtotal", "vat_amount", "total_amount"]],
];
const ORDER = SECTIONS.flatMap(([, ks]) => ks);

function FieldsForm({ r, editable, onSaved }: { r: ReceiptDetail; editable: boolean; onSaved: (x: ReceiptDetail) => void }) {
  const toast = useToast();
  const init = useMemo(() => Object.fromEntries(ORDER.map((k) => [k, r.fields[k]?.value ?? ""])), [r]);
  const [vals, setVals] = useState<Record<string, any>>(init);
  const [busy, setBusy] = useState(false);
  useEffect(() => setVals(init), [init]);
  const changed = ORDER.filter((k) => String(vals[k] ?? "") !== String(init[k] ?? ""));
  const save = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const fields: Record<string, any> = {};
      for (const k of changed) {
        const v = vals[k];
        fields[k] = MONEY.includes(k) ? (v === "" ? null : Number(String(v).replace(/,/g, ""))) : v;
      }
      onSaved(await patch<ReceiptDetail>(`/api/receipts/${r.id}`, { fields }));
      toast("บันทึกการแก้ไขและตรวจสอบเอกสารอีกครั้งแล้ว");
    } catch (e: any) { toast(e.message || "ไม่สามารถบันทึกข้อมูลได้ในขณะนี้ กรุณาลองอีกครั้ง", "error"); } finally { setBusy(false); }
  };
  const set = (k: string, v: string) => setVals({ ...vals, [k]: v });
  const field = (k: string) => {
    const f = r.fields[k] ?? {};
    const isChanged = changed.includes(k);
    const doubtful = f.state === "unreadable" || (f.confidence != null && f.confidence < 0.8 && f.state !== "absent");
    const taxBad = k.endsWith("tax_id") && String(vals[k] ?? "") !== "" && !/^\d{13}$/.test(String(vals[k]).replace(/[\s-]/g, ""));
    const cls = `input ${isChanged ? "changed" : ""} ${taxBad ? "invalid" : ""}`;
    const common = { id: `f-${k}`, disabled: !editable, value: vals[k] ?? "", onChange: (e: any) => set(k, e.target.value) };
    return (
      <div className={`field ${k.endsWith("address") ? "wide" : ""}`} key={k}>
        <label htmlFor={`f-${k}`}>
          {FIELD_LABELS[k]}
          {doubtful && <span className="tag warn">กรุณาตรวจสอบ</span>}
          {f.edited_by && <span className="tag edit">แก้ไขโดย{f.edited_by === "employee" ? "พนักงาน" : "ฝ่ายบัญชี"}</span>}
        </label>
        {k === "payment_status" ? (
          <select {...common} className={cls}><option value="">ไม่พบข้อมูล</option>
            {Object.entries(PAYMENT_STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        ) : k === "document_type" ? (
          <select {...common} className={cls}><option value="">ไม่พบข้อมูล</option>
            {Object.entries(DOC_TYPES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        ) : k.endsWith("address") ? (
          <textarea {...common} rows={2} className={cls} placeholder={f.state === "absent" ? "ไม่พบข้อมูล" : ""} />
        ) : (
          <input {...common} className={`${cls} num`} type={k === "invoice_date" ? "date" : "text"}
            inputMode={MONEY.includes(k) ? "decimal" : k.endsWith("tax_id") || k.endsWith("phone") ? "numeric" : undefined}
            placeholder={f.state === "absent" ? "ไม่พบข้อมูล" : f.state === "unreadable" ? "อ่านไม่ชัด กรุณากรอกตามเอกสาร" : ""} />
        )}
        {taxBad && <span className="err">เลขประจำตัวผู้เสียภาษีควรมี 13 หลัก</span>}
        {f.edited_by && f.ai_value !== undefined && String(f.ai_value ?? "") !== String(f.value ?? "") && (
          <span className="help">ค่าที่อ่านได้จากเอกสารเดิม: {f.ai_value === null ? "ไม่มีค่า" : String(f.ai_value)}</span>
        )}
      </div>
    );
  };
  return (
    <div className="stack">
      {!editable && <div className="alert info"><AlertCircle size={18} />ข้อมูลถูกล็อกในสถานะนี้ แก้ไขไม่ได้</div>}
      {SECTIONS.map(([title, keys]) => (
        <div className="data-section" key={title}>
          <h3>{title}</h3>
          <div className="form-grid">{keys.map(field)}</div>
        </div>
      ))}
      {editable && (
        <div className="row">
          <button className="btn primary" disabled={!changed.length || busy} onClick={save}><Save size={16} />บันทึกและตรวจสอบอีกครั้ง{changed.length ? ` (${changed.length})` : ""}</button>
          {changed.length > 0 && <button className="btn" onClick={() => setVals(init)} disabled={busy}>ยกเลิกการแก้ไข</button>}
        </div>
      )}
    </div>
  );
}

/* ================================================================ category: system-identified / user-chosen / saved */
function CategoryBox({ r, editable, onSaved }: { r: ReceiptDetail; editable: boolean; onSaved: (x: ReceiptDetail) => void }) {
  const toast = useToast();
  const userChose = r.category_source === "employee" || r.category_source === "accountant";
  const lowConf = !userChose && (!r.category || (r.category_confidence ?? 1) < CATEGORY_LOW_CONF);
  const initial = lowConf ? "" : r.category ?? "";
  const [cat, setCat] = useState(initial);
  const [client, setClient] = useState(r.client_name ?? "");
  const [company, setCompany] = useState(r.client_company ?? "");
  const [note, setNote] = useState(r.note ?? "");
  const [busy, setBusy] = useState(false);
  useEffect(() => { setCat(initial); setClient(r.client_name ?? ""); setCompany(r.client_company ?? ""); setNote(r.note ?? ""); }, [r]); // eslint-disable-line
  const catDirty = cat !== (lowConf ? "" : r.category ?? "");
  const dirty = catDirty || client !== (r.client_name ?? "") || company !== (r.client_company ?? "") || note !== (r.note ?? "");
  const needClient = cat === "client_entertainment";
  const missingClient = needClient && (!client.trim() || !company.trim());
  const save = async () => {
    if (busy) return;
    setBusy(true);
    try {
      onSaved(await patch<ReceiptDetail>(`/api/receipts/${r.id}`, { category: cat || null, client_name: client, client_company: company, note }));
      toast("บันทึกหมวดค่าใช้จ่ายและข้อมูลเพิ่มเติมแล้ว");
    } catch (e: any) { toast(e.message || "ไม่สามารถบันทึกข้อมูลได้ในขณะนี้ กรุณาลองอีกครั้ง", "error"); } finally { setBusy(false); }
  };
  const substitute = r.fields.document_type?.value === "substitute_receipt";
  return (
    <div className="card stack" id="category-card">
      <div className="card-head" style={{ marginBottom: 0 }}>
        <h2>หมวดค่าใช้จ่าย</h2>
        {userChose && !catDirty && r.category && <span className="badge b-pass"><CheckCircle2 size={13} />บันทึกแล้ว · {CATEGORIES[r.category]}</span>}
        {!userChose && !lowConf && !catDirty && r.category && <span className="badge b-proc">ระบบระบุ: {CATEGORIES[r.category]} · รอยืนยัน</span>}
        {lowConf && !catDirty && <span className="badge b-review"><AlertCircle size={13} />ยังไม่สามารถระบุหมวดได้</span>}
        {catDirty && <span className="badge b-review">ยังไม่ได้บันทึก: {cat ? CATEGORIES[cat] : "ไม่ได้เลือกหมวด"}</span>}
      </div>
      {lowConf && !catDirty && <div className="alert warn"><AlertCircle size={18} />ระบบยังไม่สามารถระบุหมวดค่าใช้จ่ายได้อย่างมั่นใจ กรุณาเลือกหมวดด้วยตนเอง</div>}
      {!userChose && !lowConf && !catDirty && <div className="muted small">ระบบระบุหมวดจากรายการในเอกสาร กรุณาตรวจสอบและยืนยันหมวดก่อนส่งเอกสาร</div>}
      {r.fine_category_label && <div className="faint small">ประเภทรายการที่พบในเอกสาร: {r.fine_category_label}</div>}
      <div className="form-grid">
        <div className="field wide">
          <label htmlFor="cat">เลือกหมวดค่าใช้จ่าย</label>
          <select id="cat" className={`input ${catDirty ? "changed" : ""}`} disabled={!editable} value={cat} onChange={(e) => setCat(e.target.value)}>
            <option value="">กรุณาเลือกหมวดค่าใช้จ่าย</option>
            {Object.entries(CATEGORIES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
        {needClient && <>
          <div className="field"><label htmlFor="cn">ชื่อลูกค้า<span className="req">*</span></label>
            <input id="cn" className={`input ${!client.trim() ? "invalid" : ""}`} disabled={!editable} value={client} onChange={(e) => setClient(e.target.value)} /></div>
          <div className="field"><label htmlFor="cc">บริษัทลูกค้า<span className="req">*</span></label>
            <input id="cc" className={`input ${!company.trim() ? "invalid" : ""}`} disabled={!editable} value={company} onChange={(e) => setCompany(e.target.value)} /></div>
          {missingClient && editable && <div className="err wide">ค่ารับรองลูกค้าต้องระบุชื่อลูกค้าและบริษัทลูกค้า</div>}
        </>}
        <div className="field wide"><label htmlFor="note">หมายเหตุเพิ่มเติม{substitute && <span className="req">* จำเป็นสำหรับใบรับรองแทนใบเสร็จ</span>}</label>
          <input id="note" className="input" disabled={!editable} value={note} onChange={(e) => setNote(e.target.value)}
            placeholder={substitute ? "อธิบายเหตุผลที่ไม่มีใบเสร็จ" : "เช่น พบลูกค้าที่จังหวัดชลบุรี"} /></div>
      </div>
      {editable && <div><button className="btn primary" disabled={!dirty || busy} onClick={save}><Save size={16} />บันทึกหมวดและข้อมูลเพิ่มเติม</button></div>}
    </div>
  );
}

/* ================================================================ history, comments, raw text */
const FLOW = ["DRAFT", "SUBMITTED", "REVIEWING", "APPROVED"];
export function Timeline({ r }: { r: ReceiptDetail }) {
  const last = r.history[r.history.length - 1]?.to;
  const terminal = ["APPROVED", "REJECTED"].includes(r.status);
  const next = terminal ? [] : FLOW.slice(Math.max(0, FLOW.indexOf(last === "NEED_CORRECTION" ? "DRAFT" : last) + 1));
  return (
    <div className="timeline">
      {r.history.map((h, i) => (
        <div key={i} className={`tl ${i === r.history.length - 1 ? "current" : ""}`}>
          <div className="row tight"><StatusBadge status={h.to} /><span className="faint small">{thDate(h.at, true)}</span></div>
          <div className="small muted">โดย {h.actor}{h.from ? ` · เปลี่ยนจาก “${STATUS_TH[h.from] ?? h.from}”` : ""}</div>
          {h.note && <div className="note-box small" style={{ marginTop: 4 }}>{plain(h.note)}</div>}
        </div>
      ))}
      {next.map((s) => <div key={s} className="tl next"><span className="small">ขั้นตอนถัดไป: {STATUS_TH[s]}</span></div>)}
    </div>
  );
}

const SOURCE_TH: Record<string, string> = { ai: "ระบบ", employee: "พนักงาน", accountant: "ฝ่ายบัญชี" };
const HIDDEN_KEYS = new Set(["provider", "is_mock", "model", "receipt_id", "id"]);
function fmtVal(k: string, v: any): string {
  if (v === null || v === undefined || v === "") return "ไม่มีค่า";
  if (k === "status") return STATUS_TH[v] ?? String(v);
  if (k === "category") return CATEGORIES[v] ?? String(v);
  if (k === "category_source") return SOURCE_TH[v] ?? String(v);
  if (k === "ai_status") return RESULT_LABEL[v] ?? String(v);
  if (k === "document_type") return DOC_TYPES[v] ?? String(v);
  if (k === "payment_status") return PAYMENT_STATUS[v] ?? String(v);
  return String(v);
}
const KEY_TH: Record<string, string> = {
  file: "ไฟล์", status: "สถานะ", category: "หมวดค่าใช้จ่าย", category_source: "ผู้เลือกหมวด", ai_status: "ผลการตรวจสอบ",
  client_name: "ชื่อลูกค้า", client_company: "บริษัทลูกค้า", note: "หมายเหตุ", ...FIELD_LABELS,
};
function changeText(a: any) {
  const o = a.old ?? {}, n = a.new ?? {};
  if (typeof n !== "object" || typeof o !== "object") return plain(a.note ?? "");
  const parts = Object.keys(n).filter((k) => !HIDDEN_KEYS.has(k) && fmtVal(k, o[k]) !== fmtVal(k, n[k])).map((k) =>
    a.action === "upload" ? `${KEY_TH[k] ?? k}: ${fmtVal(k, n[k])}` : `${KEY_TH[k] ?? k}: ${fmtVal(k, o[k])} → ${fmtVal(k, n[k])}`);
  return parts.join(" · ") || plain(a.note ?? "");
}

function Comments({ r, onSaved }: { r: ReceiptDetail; onSaved: (x: ReceiptDetail) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const send = async () => {
    if (busy || !text.trim()) return;
    setBusy(true);
    try { onSaved(await post<ReceiptDetail>(`/api/receipts/${r.id}/comments`, { body: text })); setText(""); toast("ส่งความคิดเห็นแล้ว"); }
    catch (e: any) { toast(e.message || "ไม่สามารถส่งความคิดเห็นได้ กรุณาลองอีกครั้ง", "error"); } finally { setBusy(false); }
  };
  return (
    <div className="stack-sm">
      {r.comments.length === 0 && <div className="muted small">ยังไม่มีความคิดเห็น</div>}
      {r.comments.map((c) => (
        <div key={c.id} className="note-box" style={{ background: c.role === "accountant" ? "var(--info-bg)" : "var(--surface-2)" }}>
          <div className="small"><b>{c.author}</b> <span className="muted">· {c.role === "accountant" ? "ฝ่ายบัญชี" : "พนักงาน"} · {thDate(c.at, true)}</span></div>
          <div>{c.body}</div>
        </div>
      ))}
      <div className="row" style={{ flexWrap: "nowrap" }}>
        <input className="input" placeholder="เขียนความคิดเห็น" value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()} aria-label="ความคิดเห็น" />
        <button className="btn" disabled={!text.trim() || busy} onClick={send}><MessageSquare size={16} />ส่ง</button>
      </div>
    </div>
  );
}

function DuplicateInfo({ r }: { r: ReceiptDetail }) {
  const [d, setD] = useState<any>(null);
  const { user } = useAuth();
  useEffect(() => { if (r.duplicate_of_id) api(`/api/receipts/${r.id}/duplicate`).then(setD).catch(() => {}); }, [r.id, r.duplicate_of_id]);
  if (!r.duplicate_of_id || !d) return null;
  const link = d.id ? (user?.role === "accountant" ? `/a/receipts/${d.id}` : `/e/receipts/${d.id}`) : null;
  return (
    <div className="alert warn"><Copy size={18} />
      <div>
        <b>อาจเป็นเอกสารซ้ำกับรายการเดิม{d.id ? ` #${d.id}` : ""}</b> ({d.owner} · {d.status_th})<br />
        {d.seller_name} · เลขที่ {d.invoice_number ?? "—"} · {thDate(d.invoice_date)} · {baht(d.total_amount)} บาท
        {link && <> · <Link to={link}>เปิดดูรายการเดิม</Link></>}
      </div>
    </div>
  );
}

/* ================================================================ main detail page */
export default function ReceiptView({ r, setR, actions }: { r: ReceiptDetail; setR: (x: ReceiptDetail) => void; actions: JSX.Element }) {
  const { user } = useAuth();
  const isAcc = user?.role === "accountant";
  const [tab, setTab] = useState<"history" | "comments" | "raw">("history");
  const [audit, setAudit] = useState<any[] | null>(null);
  const editable = isAcc ? ["SUBMITTED", "REVIEWING"].includes(r.status) : ["DRAFT", "NEED_CORRECTION"].includes(r.status);
  useEffect(() => { if (isAcc && tab === "history") api(`/api/receipts/${r.id}/audit`).then(setAudit).catch(() => setAudit([])); }, [tab, r, isAcc]);
  const lastNote = ["NEED_CORRECTION", "REJECTED"].includes(r.status) ? [...r.history].reverse().find((h) => h.to === r.status && h.note) : undefined;
  // One message per situation: drafts are explained by the result banner below, and "approved" has its own banner
  const hint = !isAcc && !["DRAFT", "APPROVED"].includes(r.status) ? STATUS_HINT_EMPLOYEE[r.status] : undefined;
  return (
    <div className="page">
      <div>
        <Link to={isAcc ? "/a/receipts" : "/e/receipts"} className="crumb"><ArrowLeft size={15} />กลับไปรายการเอกสาร</Link>
        <div className="page-head">
          <div>
            <h1>เอกสาร #{r.id}{r.seller_name ? ` · ${r.seller_name}` : ""}</h1>
            <div className="row tight" style={{ marginTop: 8 }}>
              <StatusBadge status={r.status} />
              {r.ai_status !== "PENDING" && <ResultBadge status={r.ai_status} />}
              {r.is_mock && <span className="tag warn">ข้อมูลจำลอง</span>}
              <span className="faint small">{r.owner.full_name} · สร้างเมื่อ {thDate(r.created_at, true)}</span>
            </div>
          </div>
          <div className="row">{actions}</div>
        </div>
      </div>
      {hint && !lastNote && <div className="alert info"><AlertCircle size={18} />{hint}</div>}
      {lastNote && (
        <div className={`alert ${r.status === "REJECTED" ? "error" : "warn"}`}><AlertCircle size={18} />
          <div><b>{r.status === "REJECTED" ? "เหตุผลที่ไม่อนุมัติ" : "สิ่งที่ฝ่ายบัญชีขอให้แก้ไข"}:</b> {lastNote.note}
            {!isAcc && r.status === "NEED_CORRECTION" && <div className="small" style={{ marginTop: 4 }}>แก้ไขข้อมูลตามที่ระบุ แล้วกด “ส่งเอกสาร” อีกครั้ง</div>}</div></div>
      )}
      {r.status === "APPROVED" && <div className="alert ok"><CheckCircle2 size={18} /><div><b>อนุมัติแล้ว</b>{r.decided_at ? ` เมื่อ ${thDate(r.decided_at, true)}` : ""}{r.reviewer ? ` โดย ${r.reviewer.full_name}` : ""}</div></div>}
      {r.error && (
        <div className="alert error"><ShieldAlert size={18} /><div><b>ไม่สามารถประมวลผลเอกสารได้</b><div className="small">กรุณากรอกข้อมูลจากเอกสารด้วยตนเอง หรืออัปโหลดเอกสารอีกครั้ง</div></div></div>
      )}
      <QualityNotes r={r} />
      <DuplicateInfo r={r} />
      <div className="doc-layout">
        <ImageViewer r={r} />
        <div className="stack">
          <Verdict r={r} isAcc={isAcc} />
          <div className="card stack">
            <h2>ผลการตรวจสอบ</h2>
            <CheckGroups r={r} canFix={editable} />
          </div>
          <CategoryBox r={r} editable={editable} onSaved={setR} />
          <div className="card stack">
            <div className="card-head" style={{ marginBottom: 0 }}><h2>ข้อมูลจากเอกสาร</h2>
              <span className="faint small">เทียบกับเอกสารต้นฉบับ และแก้ไขช่องที่ไม่ถูกต้อง</span></div>
            <FieldsForm r={r} editable={editable} onSaved={setR} />
            <hr className="divider" />
            <div className="data-section">
              <h3>รายการสินค้าและบริการ</h3>
              {r.items.length === 0 ? <div className="muted">ไม่พบรายการสินค้าหรือบริการในเอกสาร</div> : (
                <div className="table-wrap"><table className="table">
                  <thead><tr><th style={{ width: 48 }}>#</th><th>รายการ</th><th className="r">จำนวนเงิน (บาท)</th></tr></thead>
                  <tbody>{r.items.map((i, k) => <tr key={k}><td>{k + 1}</td><td>{i.description}</td><td className="r num">{baht(i.amount)}</td></tr>)}</tbody>
                </table></div>
              )}
            </div>
          </div>
          <VatSection r={r} />
          <div className="card">
            <div className="tabs" role="tablist">
              {([["history", "ประวัติการดำเนินการ"], ["comments", `ความคิดเห็น (${r.comments.length})`], ["raw", "ข้อความที่อ่านจากเอกสาร"]] as [typeof tab, string][]).map(([k, l]) => (
                <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>
              ))}
            </div>
            {tab === "history" && (
              <div className="stack">
                <Timeline r={r} />
                {isAcc && <>
                  <hr className="divider" />
                  <h3>การแก้ไขข้อมูล</h3>
                  {audit === null ? <Loading /> : audit.length === 0 ? <div className="muted small">ยังไม่มีบันทึก</div> : (
                    <div className="table-wrap"><table className="table">
                      <thead><tr><th>เวลา</th><th>ผู้ดำเนินการ</th><th>การดำเนินการ</th><th>รายละเอียด</th></tr></thead>
                      <tbody>{audit.map((a) => (
                        <tr key={a.id}><td className="small">{thDate(a.at, true)}</td><td>{a.actor}</td><td>{actionLabel(a.action)}</td>
                          <td className="small">{changeText(a)}</td></tr>
                      ))}</tbody></table></div>
                  )}
                </>}
              </div>
            )}
            {tab === "comments" && <Comments r={r} onSaved={setR} />}
            {tab === "raw" && (
              <div className="stack-sm">
                <div className="help">ข้อความตามที่อ่านได้จากเอกสาร ไม่มีการแก้ไข ใช้เทียบกับภาพต้นฉบับ</div>
                <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: ".9rem", margin: 0 }}>{r.raw_text || "ไม่พบข้อความ"}</pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ================================================================ submit */
export function SubmitButton({ r, onDone }: { r: ReceiptDetail; onDone: (x: ReceiptDetail) => void }) {
  const [open, setOpen] = useState(false);
  const [reasons, setReasons] = useState<string[]>([]);
  const toast = useToast();
  if (!["DRAFT", "NEED_CORRECTION"].includes(r.status)) return null;
  return (
    <>
      <button className="btn primary lg" onClick={() => { setReasons([]); setOpen(true); }}><Send size={18} />ส่งเอกสาร</button>
      {reasons.length > 0 && !open && (
        <div className="alert error" style={{ flexBasis: "100%" }}><XCircle size={18} /><div><b>ยังส่งเอกสารไม่ได้ กรุณาแก้ไขรายการต่อไปนี้:</b>
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{reasons.map((x) => <li key={x}>{plain(x)}</li>)}</ul></div></div>
      )}
      {open && (
        <ConfirmModal title="ส่งเอกสารให้ฝ่ายบัญชี?" confirmText="ส่งเอกสาร"
          message={<>เมื่อส่งแล้วจะ <b>แก้ไขหรือลบเอกสารไม่ได้</b> จนกว่าฝ่ายบัญชีจะส่งกลับ{r.ai_status === "REVIEW" && <><br /><span className="small muted">มีรายการที่ควรตรวจสอบเพิ่มเติม ฝ่ายบัญชีจะตรวจสอบต่อ</span></>}</>}
          onClose={() => setOpen(false)}
          onConfirm={async () => {
            try { onDone(await post<ReceiptDetail>(`/api/receipts/${r.id}/submit`)); toast("ส่งเอกสารให้ฝ่ายบัญชีแล้ว"); }
            catch (e: any) {
              if (!e.reasons) throw e;
              setReasons(e.reasons); toast("ยังส่งเอกสารไม่ได้ กรุณาแก้ไขตามรายการที่แจ้ง", "error");
            }
          }} />
      )}
    </>
  );
}
