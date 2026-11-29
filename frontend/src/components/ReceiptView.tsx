import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle, CheckCircle2, Copy, Download, FileWarning, MessageSquare, MinusCircle, RotateCw, Save, Send, ShieldAlert,
  XCircle, ZoomIn, ZoomOut,
} from "lucide-react";
import {
  api, baht, blobUrl, CATEGORIES, DOC_TYPES, download, FIELD_LABELS, patch, PAYMENT_STATUS, post, ReceiptDetail, STATUS_TH, thDate,
} from "../api";
import { useAuth } from "../auth";
import { ConfBadge, ConfirmModal, Loading, ResultBadge, StatusBadge, useToast } from "./ui";

/* ---------------- image viewer */
export function ImageViewer({ r }: { r: ReceiptDetail }) {
  const [url, setUrl] = useState<string>("");
  const [zoom, setZoom] = useState(1);
  const [rot, setRot] = useState(0);
  const [err, setErr] = useState("");
  useEffect(() => {
    let u = "";
    blobUrl(`/api/receipts/${r.id}/image`).then((x) => { u = x; setUrl(x); }).catch((e) => setErr(e.message));
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [r.id]);
  const isPdf = r.image?.mime_type === "application/pdf";
  return (
    <div className="card viewer">
      <div className="row" style={{ marginBottom: 10 }}>
        <h3 style={{ margin: 0 }}>ภาพต้นฉบับ</h3>
        <span className="muted small ellipsis" style={{ maxWidth: 220 }}>{r.image?.original_name}</span>
        {isPdf && <span className="badge b-proc">PDF (แสดงหน้าแรก)</span>}
      </div>
      <div className="viewer-box">
        {err ? <div className="empty">{err}</div> : url ? (
          <img src={url} alt="ภาพใบกำกับภาษี" style={{ transform: `scale(${zoom}) rotate(${rot}deg)`, width: zoom > 1 ? `${100 * zoom}%` : undefined }} />
        ) : <Loading h={400} />}
      </div>
      <div className="viewer-tools">
        <button className="btn sm" onClick={() => setZoom((z) => Math.min(3, z + 0.25))} aria-label="ซูมเข้า"><ZoomIn size={16} /></button>
        <button className="btn sm" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} aria-label="ซูมออก"><ZoomOut size={16} /></button>
        <button className="btn sm" onClick={() => setRot((x) => (x + 90) % 360)} aria-label="หมุนภาพ"><RotateCw size={16} /></button>
        <span className="muted small" style={{ alignSelf: "center" }}>{Math.round(zoom * 100)}%</span>
        <span className="spacer" />
        <button className="btn sm" onClick={() => download(`/api/receipts/${r.id}/image?original=true&download=true`,
          `receipt_${r.id}${isPdf ? ".pdf" : "." + (r.image?.original_name.split(".").pop() ?? "jpg")}`)}>
          <Download size={16} />ดาวน์โหลดต้นฉบับ
        </button>
      </div>
    </div>
  );
}

/* ---------------- validation list */
const ICON: Record<string, JSX.Element> = {
  PASS: <CheckCircle2 size={18} color="#2F7A4C" />, FAIL: <XCircle size={18} color="#B4483D" />,
  REVIEW: <AlertCircle size={18} color="#A86420" />, NOT_APPLICABLE: <MinusCircle size={18} color="#899691" />,
};
function RuleRow({ v }: { v: ReceiptDetail["validations"][number] }) {
  return (
    <div className="rule">
      <span className="icon">{ICON[v.status]}</span>
      <div style={{ flex: 1 }}>
        <div className="row" style={{ gap: 8 }}><b style={{ fontWeight: 600 }}>{v.name}</b><ResultBadge status={v.status} /></div>
        <div className="small">{v.message}</div>
      </div>
    </div>
  );
}

/** Two questions, two rule groups: E* = can the employee be paid back? R* = can the company claim input VAT? */
const VAT_BADGE: Record<string, [string, string]> = {
  PASS: ["b-pass", "ได้ — ใบกำกับภาษีเต็มรูปในนามบริษัท"], REVIEW: ["b-pending", "ต้องตรวจ"], FAIL: ["b-fail", "ไม่ได้"],
};

export function Validations({ r }: { r: ReceiptDetail }) {
  const exp = r.validations.filter((v) => v.code.startsWith("E") || v.code.startsWith("S"));
  const tax = r.validations.filter((v) => v.code.startsWith("R"));
  return (
    <div>
      {r.validations.length === 0 && <div className="muted">ยังไม่มีผลตรวจ</div>}
      {exp.length > 0 && <>
        <div className="row" style={{ gap: 8, margin: "4px 0 6px" }}><b>เบิกค่าใช้จ่ายได้ไหม</b><ResultBadge status={r.ai_status} />
          {r.fine_category_label && <span className="badge b-proc">{r.fine_category_label}</span>}</div>
        {exp.map((v) => <RuleRow key={v.code} v={v} />)}
      </>}
      {r.vat_reminder && <div className="alert info" style={{ marginTop: 10 }}>{r.vat_reminder}</div>}
      {tax.length > 0 && <details style={{ marginTop: 12 }}>
        <summary className="row" style={{ gap: 8, cursor: "pointer" }}><b>ขอคืนภาษีซื้อ (VAT) ได้ไหม</b>
          <span className={`badge ${VAT_BADGE[r.vat_status ?? "FAIL"][0]}`}>{VAT_BADGE[r.vat_status ?? "FAIL"][1]}</span></summary>
        <div className="small muted" style={{ margin: "6px 0" }}>ตรวจตาม ม.86/4 และภาษีซื้อต้องห้าม ม.82/5 — ไม่มีผลต่อการเบิก ใช้บอกฝ่ายบัญชีว่าบันทึกภาษีซื้อได้หรือไม่</div>
        {tax.map((v) => <RuleRow key={v.code} v={v} />)}
      </details>}
    </div>
  );
}

function QualityNotes({ r }: { r: ReceiptDetail }) {
  const issues = r.quality?.issues ?? [];
  if (!issues.length) return null;
  return (
    <div className="alert warn"><FileWarning size={18} />
      <div>{issues.map((i) => <div key={i.code}><b>{i.message}</b> — {i.advice}{i.source === "ai" ? " (AI แจ้ง)" : ""}</div>)}</div>
    </div>
  );
}

/* ---------------- field editor */
const MONEY = ["subtotal", "vat_amount", "total_amount"];
const ORDER = ["document_type", "invoice_number", "invoice_date", "seller_name", "seller_tax_id", "seller_address", "seller_phone",
  "buyer_name", "buyer_tax_id", "buyer_address", "subtotal", "vat_amount", "total_amount", "payment_status"];

function FieldsForm({ r, editable, onSaved }: { r: ReceiptDetail; editable: boolean; onSaved: (x: ReceiptDetail) => void }) {
  const toast = useToast();
  const init = useMemo(() => Object.fromEntries(ORDER.map((k) => [k, r.fields[k]?.value ?? ""])), [r]);
  const [vals, setVals] = useState<Record<string, any>>(init);
  const [busy, setBusy] = useState(false);
  useEffect(() => setVals(init), [init]);
  const changed = ORDER.filter((k) => String(vals[k] ?? "") !== String(init[k] ?? ""));
  const save = async () => {
    setBusy(true);
    try {
      const fields: Record<string, any> = {};
      for (const k of changed) {
        const v = vals[k];
        fields[k] = MONEY.includes(k) ? (v === "" ? null : Number(String(v).replace(/,/g, ""))) : v;
      }
      onSaved(await patch<ReceiptDetail>(`/api/receipts/${r.id}`, { fields }));
      toast("บันทึกการแก้ไขและตรวจซ้ำแล้ว");
    } catch (e: any) { toast(e.message, "error"); } finally { setBusy(false); }
  };
  return (
    <div className="stack" style={{ gap: 10 }}>
      {ORDER.map((k) => {
        const f = r.fields[k] ?? {};
        const isChanged = changed.includes(k);
        return (
          <div className="field" key={k}>
            <label htmlFor={`f-${k}`} className="row" style={{ gap: 6 }}>
              {FIELD_LABELS[k]} <ConfBadge value={f.confidence} state={f.state} />
              {f.edited_by && <span className="conf b-mock">แก้โดย{f.edited_by === "employee" ? "พนักงาน" : "ฝ่ายบัญชี"}</span>}
            </label>
            {k === "payment_status" ? (
              <select id={`f-${k}`} className={`input ${isChanged ? "changed" : ""}`} disabled={!editable} value={vals[k] ?? ""}
                onChange={(e) => setVals({ ...vals, [k]: e.target.value })}>
                <option value="">—</option>
                {Object.entries(PAYMENT_STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            ) : k === "document_type" ? (
              <select id={`f-${k}`} className={`input ${isChanged ? "changed" : ""}`} disabled={!editable} value={vals[k] ?? ""}
                onChange={(e) => setVals({ ...vals, [k]: e.target.value })}>
                <option value="">—</option>
                {Object.entries(DOC_TYPES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            ) : k.endsWith("address") ? (
              <textarea id={`f-${k}`} rows={2} className={`input ${isChanged ? "changed" : ""}`} disabled={!editable} value={vals[k] ?? ""}
                onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
            ) : (
              <input id={`f-${k}`} className={`input num ${isChanged ? "changed" : ""}`} disabled={!editable} value={vals[k] ?? ""}
                type={k === "invoice_date" ? "date" : "text"} inputMode={MONEY.includes(k) || k.endsWith("tax_id") ? "decimal" : undefined}
                placeholder={f.state === "absent" ? "ไม่มีในเอกสาร" : f.state === "unreadable" ? "อ่านไม่ชัด — กรอกตามเอกสาร" : ""}
                onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
            )}
            {f.edited_by && f.ai_value !== undefined && String(f.ai_value ?? "") !== String(f.value ?? "") && (
              <span className="help">AI อ่านได้: {f.ai_value === null ? "(ไม่มีค่า)" : String(f.ai_value)}</span>
            )}
          </div>
        );
      })}
      {editable && (
        <div className="row">
          <button className="btn primary" disabled={!changed.length || busy} onClick={save}><Save size={16} />บันทึกและตรวจซ้ำ ({changed.length})</button>
          {changed.length > 0 && <button className="btn" onClick={() => setVals(init)}>ยกเลิกการแก้ไข</button>}
        </div>
      )}
    </div>
  );
}

/* ---------------- category & client */
function CategoryBox({ r, editable, onSaved }: { r: ReceiptDetail; editable: boolean; onSaved: (x: ReceiptDetail) => void }) {
  const toast = useToast();
  const [cat, setCat] = useState(r.category ?? "");
  const [client, setClient] = useState(r.client_name ?? "");
  const [company, setCompany] = useState(r.client_company ?? "");
  const [note, setNote] = useState(r.note ?? "");
  useEffect(() => { setCat(r.category ?? ""); setClient(r.client_name ?? ""); setCompany(r.client_company ?? ""); setNote(r.note ?? ""); }, [r]);
  const dirty = cat !== (r.category ?? "") || client !== (r.client_name ?? "") || company !== (r.client_company ?? "") || note !== (r.note ?? "");
  const save = async () => {
    try {
      onSaved(await patch<ReceiptDetail>(`/api/receipts/${r.id}`, { category: cat || null, client_name: client, client_company: company, note }));
      toast("บันทึกแล้ว");
    } catch (e: any) { toast(e.message, "error"); }
  };
  return (
    <div className="stack" style={{ gap: 10 }}>
      <div className="row" style={{ gap: 8 }}>
        <span className="muted small">AI แนะนำ:</span>
        <b>{r.category_source === "ai" && r.category ? CATEGORIES[r.category] : "—"}</b>
        {r.category_confidence != null && <ConfBadge value={r.category_confidence} />}
      </div>
      {r.category_reason && <div className="help">เหตุผล: {r.category_reason}</div>}
      <div className="field">
        <label htmlFor="cat">หมวดค่าใช้จ่าย</label>
        <select id="cat" className="input" disabled={!editable} value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">— เลือกหมวด —</option>
          {Object.entries(CATEGORIES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>
      {cat === "client_entertainment" && (
        <div className="filters">
          <div className="field"><label htmlFor="cn">ชื่อลูกค้า *</label>
            <input id="cn" className="input" disabled={!editable} value={client} onChange={(e) => setClient(e.target.value)} /></div>
          <div className="field"><label htmlFor="cc">บริษัทลูกค้า *</label>
            <input id="cc" className="input" disabled={!editable} value={company} onChange={(e) => setCompany(e.target.value)} /></div>
        </div>
      )}
      <div className="field"><label htmlFor="note">หมายเหตุเพิ่มเติม</label>
        <input id="note" className="input" disabled={!editable} value={note} onChange={(e) => setNote(e.target.value)} placeholder="เช่น พบลูกค้าที่จังหวัดชลบุรี" /></div>
      {editable && <div><button className="btn" disabled={!dirty} onClick={save}><Save size={16} />บันทึกหมวด/ข้อมูลเพิ่มเติม</button></div>}
    </div>
  );
}

/* ---------------- timeline & comments */
const FLOW = ["DRAFT", "SUBMITTED", "REVIEWING", "APPROVED"];
export function Timeline({ r }: { r: ReceiptDetail }) {
  const last = r.history[r.history.length - 1]?.to;
  const terminal = ["APPROVED", "REJECTED"].includes(r.status);
  const next = terminal ? [] : FLOW.slice(Math.max(0, FLOW.indexOf(last === "NEED_CORRECTION" ? "DRAFT" : last) + 1));
  return (
    <div className="timeline">
      {r.history.map((h, i) => (
        <div key={i} className={`tl ${i === r.history.length - 1 ? "current" : ""}`}>
          <div className="row" style={{ gap: 8 }}><StatusBadge status={h.to} /><span className="muted small">{thDate(h.at, true)}</span></div>
          <div className="small">โดย {h.actor}{h.from ? ` · จาก "${STATUS_TH[h.from] ?? h.from}"` : ""}</div>
          {h.note && <div className="small">“{h.note}”</div>}
        </div>
      ))}
      {next.map((s) => <div key={s} className="tl next"><span className="small">ขั้นตอนถัดไป: {STATUS_TH[s]}</span></div>)}
    </div>
  );
}

function Comments({ r, onSaved }: { r: ReceiptDetail; onSaved: (x: ReceiptDetail) => void }) {
  const [text, setText] = useState("");
  const toast = useToast();
  const send = async () => {
    try { onSaved(await post<ReceiptDetail>(`/api/receipts/${r.id}/comments`, { body: text })); setText(""); }
    catch (e: any) { toast(e.message, "error"); }
  };
  return (
    <div className="stack" style={{ gap: 10 }}>
      {r.comments.length === 0 && <div className="muted small">ยังไม่มีความคิดเห็น</div>}
      {r.comments.map((c) => (
        <div key={c.id} className="card" style={{ padding: 10, background: c.role === "accountant" ? "var(--accent-50)" : "var(--sage-50)", boxShadow: "none" }}>
          <div className="small"><b>{c.author}</b> <span className="muted">· {c.role === "accountant" ? "ฝ่ายบัญชี" : "พนักงาน"} · {thDate(c.at, true)}</span></div>
          <div>{c.body}</div>
        </div>
      ))}
      <div className="row">
        <input className="input" style={{ flex: 1 }} placeholder="เขียนความคิดเห็น…" value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && text.trim() && send()} aria-label="ความคิดเห็น" />
        <button className="btn" disabled={!text.trim()} onClick={send}><MessageSquare size={16} />ส่ง</button>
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
        <b>อาจซ้ำกับรายการเดิม{d.id ? ` #${d.id}` : ""}</b> ({d.owner}, {d.status_th})<br />
        {d.seller_name} · เลขที่ {d.invoice_number ?? "—"} · {thDate(d.invoice_date)} · {baht(d.total_amount)} บาท
        {link && <> · <Link to={link}>เปิดดูรายการเดิม</Link></>}
      </div>
    </div>
  );
}

/* ---------------- main detail */
export default function ReceiptView({ r, setR, actions }: { r: ReceiptDetail; setR: (x: ReceiptDetail) => void; actions: JSX.Element }) {
  const { user } = useAuth();
  const [tab, setTab] = useState<"data" | "timeline" | "comments" | "raw" | "audit">("data");
  const [audit, setAudit] = useState<any[] | null>(null);
  const editable = user?.role === "employee" ? ["DRAFT", "NEED_CORRECTION"].includes(r.status) : ["SUBMITTED", "REVIEWING"].includes(r.status);
  useEffect(() => { if (tab === "audit") api(`/api/receipts/${r.id}/audit`).then(setAudit).catch(() => setAudit([])); }, [tab, r]);
  const injection = r.validations.some((v) => v.code === "S1");
  const lastNote = [...r.history].reverse().find((h) => ["NEED_CORRECTION", "REJECTED"].includes(h.to) && h.note);
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>เอกสาร #{r.id} {r.seller_name ? `· ${r.seller_name}` : ""}</h1>
          <div className="row" style={{ gap: 8 }}>
            <StatusBadge status={r.status} /><ResultBadge status={r.ai_status} prefix="ผลตรวจ AI:" />
            {r.is_mock && <span className="badge b-mock">MOCK</span>}
            <span className="muted small">{r.owner.full_name} · สร้าง {thDate(r.created_at, true)}</span>
          </div>
        </div>
        <div className="row">{actions}</div>
      </div>
      {lastNote && r.status !== "APPROVED" && (
        <div className={`alert ${r.status === "REJECTED" ? "error" : "warn"}`}><AlertCircle size={18} />
          <div><b>{r.status === "REJECTED" ? "เหตุผลที่ไม่อนุมัติ" : "ฝ่ายบัญชีขอให้แก้ไข"}:</b> {lastNote.note}</div></div>
      )}
      {r.error && <div className="alert error"><ShieldAlert size={18} /><div><b>AI อ่านเอกสารไม่สำเร็จ:</b> {r.error} — กรอกข้อมูลจากเอกสารด้วยตนเองได้</div></div>}
      {injection && <div className="alert error"><ShieldAlert size={18} /><div>พบข้อความในเอกสารที่พยายามสั่ง AI — ระบบไม่ทำตามและให้คนตรวจทาน</div></div>}
      <QualityNotes r={r} />
      <DuplicateInfo r={r} />
      <div className="two-col">
        <ImageViewer r={r} />
        <div className="stack">
          <div className="card">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <h2 style={{ margin: 0 }}>ผลตรวจสอบ</h2>
              <span className="muted small">{r.fail_count} ไม่ผ่าน · {r.review_count} ต้องตรวจ</span>
            </div>
            <Validations r={r} />
          </div>
          <div className="card">
            <div className="tabs" role="tablist">
              {([["data", "ข้อมูลที่ AI อ่านได้"], ["timeline", "สถานะ"], ["comments", `ความคิดเห็น (${r.comments.length})`], ["raw", "ข้อความต้นฉบับ"],
                ...(user?.role === "accountant" ? [["audit", "Audit Log"]] : [])] as [typeof tab, string][]).map(([k, l]) => (
                <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>
              ))}
            </div>
            {tab === "data" && (
              <div className="stack">
                <CategoryBox r={r} editable={editable} onSaved={setR} />
                <hr style={{ border: "none", borderTop: "1px solid var(--border)", width: "100%" }} />
                {!editable && <div className="help">ข้อมูลถูกล็อกในสถานะนี้</div>}
                <FieldsForm r={r} editable={editable} onSaved={setR} />
                {r.items.length > 0 && (
                  <div><h3>รายการสินค้า/บริการ</h3>
                    {r.items.map((i, k) => <div key={k} className="row small" style={{ justifyContent: "space-between" }}><span>{i.description}</span><span className="num">{baht(i.amount)}</span></div>)}
                  </div>
                )}
                <div className="help">
                  อ่านโดย {r.provider}{r.model ? ` (${r.model})` : ""} · {r.latency_ms ? `${(r.latency_ms / 1000).toFixed(1)} วินาที` : "—"}
                  {r.cost_usd != null ? ` · ต้นทุน $${r.cost_usd.toFixed(4)}` : ""}{r.input_tokens ? ` · ${r.input_tokens}+${r.output_tokens} tokens` : ""}
                </div>
              </div>
            )}
            {tab === "timeline" && <Timeline r={r} />}
            {tab === "comments" && <Comments r={r} onSaved={setR} />}
            {tab === "raw" && <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: ".85rem", margin: 0 }}>{r.raw_text || "—"}</pre>}
            {tab === "audit" && (audit === null ? <Loading /> : (
              <div className="table-wrap"><table className="table"><thead><tr><th>เวลา</th><th>ผู้ทำ</th><th>การกระทำ</th><th>เดิม → ใหม่</th></tr></thead>
                <tbody>{audit.map((a) => (
                  <tr key={a.id}><td className="small">{thDate(a.at, true)}</td><td>{a.actor}</td><td>{a.action}{a.note ? ` — ${a.note}` : ""}</td>
                    <td className="small"><code>{JSON.stringify(a.old)}</code> → <code>{JSON.stringify(a.new)}</code></td></tr>
                ))}</tbody></table></div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export function SubmitButton({ r, onDone }: { r: ReceiptDetail; onDone: (x: ReceiptDetail) => void }) {
  const [open, setOpen] = useState(false);
  const [reasons, setReasons] = useState<string[]>([]);
  const toast = useToast();
  if (!["DRAFT", "NEED_CORRECTION"].includes(r.status)) return null;
  return (
    <>
      <button className="btn primary lg" onClick={() => { setReasons([]); setOpen(true); }}><Send size={18} />ยืนยันส่งเอกสาร</button>
      {reasons.length > 0 && !open && (
        <div className="alert error" style={{ width: "100%" }}><XCircle size={18} /><div><b>ยังส่งไม่ได้:</b><ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
          {reasons.map((x) => <li key={x}>{x}</li>)}</ul></div></div>
      )}
      {open && (
        <ConfirmModal title="ยืนยันส่งให้ฝ่ายบัญชี?" confirmText="ส่งเอกสาร"
          message={<>เมื่อส่งแล้วจะ <b>แก้ไขหรือลบไม่ได้</b> จนกว่าฝ่ายบัญชีจะส่งกลับ{r.ai_status === "REVIEW" && <><br /><span className="small">มีบางรายการที่ AI ไม่มั่นใจ ฝ่ายบัญชีจะตรวจเพิ่ม</span></>}</>}
          onClose={() => setOpen(false)}
          onConfirm={async () => {
            try { onDone(await post<ReceiptDetail>(`/api/receipts/${r.id}/submit`)); toast("ส่งรายการให้ฝ่ายบัญชีแล้ว"); }
            catch (e: any) {
              if (!e.reasons) throw e;               // network/other error: keep the dialog open with the message
              setReasons(e.reasons); toast(e.message, "error");
            }
          }} />
      )}
    </>
  );
}
