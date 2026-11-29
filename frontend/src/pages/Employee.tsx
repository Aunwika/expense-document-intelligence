import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  AlertCircle, Camera, CheckCircle2, Inbox, RotateCcw, Send, XCircle, FileText, FolderOpen, Image as ImageIcon, Loader2, RefreshCw, RotateCw, Search, Trash2,
  Upload, X, ZoomIn, ZoomOut,
} from "lucide-react";
import { api, baht, CATEGORIES, del, QualityIssue, ReceiptDetail, ReceiptSummary, thDate, uploadWithProgress } from "../api";
import { useAuth } from "../auth";
import DocImage from "../components/DocImage";
import ReceiptTable from "../components/ReceiptTable";
import { employeeNext, TaskRow } from "../components/WorkRow";
import { KpiTiles } from "./Accountant";
import ReceiptView, { SubmitButton } from "../components/ReceiptView";
import { ConfirmModal, Empty, Loading, PageHead, useDebounced, useToast } from "../components/ui";
import { plain, SORT_OPTIONS } from "../labels";

/* ================================================================ home */
export function EmployeeHome() {
  const { user } = useAuth();
  const [d, setD] = useState<any>(null);
  const [todo, setTodo] = useState<ReceiptSummary[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api("/api/me/summary").then(setD).catch(() => setErr("ไม่สามารถโหลดข้อมูลได้ในขณะนี้ กรุณาลองอีกครั้ง"));
    api<{ items: ReceiptSummary[] }>("/api/receipts?status=NEED_CORRECTION,DRAFT&page_size=8&sort=newest").then((r) => setTodo(r.items)).catch(() => setTodo([]));
  }, []);
  const c = d?.counts ?? {};
  const sent = d ? d.total - (c.DRAFT ?? 0) : 0;
  const waiting = (c.SUBMITTED ?? 0) + (c.REVIEWING ?? 0);
  const kpis = [
    { label: "ส่งแล้วทั้งหมด", value: sent, to: "/e/receipts?status=SUBMITTED,REVIEWING,NEED_CORRECTION,APPROVED,REJECTED", tone: "total", icon: <Send size={18} /> },
    { label: "รอตรวจสอบ", value: waiting, to: "/e/receipts?status=SUBMITTED,REVIEWING", tone: "submitted", icon: <Inbox size={18} /> },
    { label: "ต้องแก้ไข", value: c.NEED_CORRECTION ?? 0, to: "/e/receipts?status=NEED_CORRECTION", tone: "correction", icon: <RotateCcw size={18} /> },
    { label: "อนุมัติแล้ว", value: c.APPROVED ?? 0, to: "/e/receipts?status=APPROVED", tone: "approved", icon: <CheckCircle2 size={18} /> },
    { label: "ไม่อนุมัติ", value: c.REJECTED ?? 0, to: "/e/receipts?status=REJECTED", tone: "rejected", icon: <XCircle size={18} /> },
  ];

  return (
    <div className="page">
      <PageHead title={`สวัสดี คุณ${user?.full_name.split(" ")[0] ?? ""}`} sub="ส่งเอกสารค่าใช้จ่ายและติดตามผลการตรวจสอบได้ที่นี่"
        actions={<Link to="/e/upload" className="btn primary lg"><Upload size={18} />ส่งเอกสารค่าใช้จ่าย</Link>} />
      {err && <div className="alert error" role="alert"><AlertCircle size={18} />{err}</div>}
      <KpiTiles items={kpis} ready={!!d} />
      {d && (d.approved_amount ?? 0) > 0 && <div className="muted">ยอดที่อนุมัติแล้วทั้งหมด <b className="num">{baht(d.approved_amount)}</b> บาท</div>}
      <div className="dash-grid">
        <div className="card flush">
          <div className="card-head" style={{ padding: "20px 20px 0" }}><div><h2>เอกสารที่ต้องดำเนินการ</h2><div className="muted small">ฉบับร่างที่ยังไม่ส่ง และเอกสารที่ฝ่ายบัญชีส่งกลับ</div></div></div>
          {!todo ? <div style={{ padding: 20 }}><Loading /></div> : todo.length === 0 ? (
            <Empty icon={<CheckCircle2 size={26} />}>ไม่มีเอกสารที่ต้องดำเนินการ</Empty>
          ) : todo.map((r) => (
            <TaskRow key={r.id} to={`/e/receipts/${r.id}`} title={r.seller_name ?? "ไม่พบชื่อผู้ขาย"}
              sub={`${thDate(r.invoice_date)} · ${r.category ? CATEGORIES[r.category] : "ยังไม่เลือกหมวด"}`} next={employeeNext(r)} amount={r.total_amount} />
          ))}
        </div>
        <div className="card flush">
          <div className="card-head" style={{ padding: "20px 20px 0" }}><h2>รายการล่าสุด</h2><Link to="/e/receipts" className="small">ดูทั้งหมด</Link></div>
          {!d ? <div style={{ padding: 20 }}><Loading /></div> : d.recent.length === 0 ? (
            <Empty icon={<FileText size={26} />} action={<Link to="/e/upload" className="btn primary">ส่งเอกสารฉบับแรก</Link>}>ยังไม่มีเอกสาร</Empty>
          ) : d.recent.map((r: ReceiptSummary) => (
            <TaskRow key={r.id} to={`/e/receipts/${r.id}`} title={r.seller_name ?? "ไม่พบชื่อผู้ขาย"}
              sub={`${thDate(r.invoice_date)} · ${r.category ? CATEGORIES[r.category] : "ยังไม่เลือกหมวด"}`} next={employeeNext(r)} amount={r.total_amount} compact />
          ))}
        </div>
      </div>
    </div>
  );
}

/* ================================================================ upload */
type Stage = "idle" | "uploading" | "processing";

async function rotateImage(file: File, deg: number): Promise<Blob> {
  if (deg % 360 === 0 || file.type === "application/pdf") return file;
  const bmp = await createImageBitmap(file);
  const c = document.createElement("canvas");
  const swap = deg % 180 !== 0;
  c.width = swap ? bmp.height : bmp.width; c.height = swap ? bmp.width : bmp.height;
  const ctx = c.getContext("2d")!;
  ctx.translate(c.width / 2, c.height / 2); ctx.rotate((deg * Math.PI) / 180);
  ctx.drawImage(bmp, -bmp.width / 2, -bmp.height / 2);
  return await new Promise((res) => c.toBlob((b) => res(b!), "image/jpeg", 0.92));
}

export function UploadPage() {
  const nav = useNavigate();
  const toast = useToast();
  const { info } = useAuth();
  const cam = useRef<HTMLInputElement>(null), gal = useRef<HTMLInputElement>(null), pdf = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [rot, setRot] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [over, setOver] = useState(false);
  const [stage, setStage] = useState<Stage>("idle");
  const [progress, setProgress] = useState(0);
  const [issues, setIssues] = useState<QualityIssue[] | null>(null);
  const [error, setError] = useState("");
  const maxMb = info?.max_upload_mb ?? 10;
  const busy = stage !== "idle";

  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  const reset = () => { setFile(null); setUrl(""); setIssues(null); setError(""); setRot(0); setZoom(1); setStage("idle"); };
  const pick = (f?: File | null) => {
    setIssues(null); setError(""); setRot(0); setZoom(1); setStage("idle");
    if (!f) return;
    if (!/(jpe?g|png|webp|pdf)$/i.test(f.name) && !/^image\/|application\/pdf/.test(f.type)) { setError("ไฟล์นี้ไม่รองรับ กรุณาเลือกไฟล์ JPG, PNG, WebP หรือ PDF"); return; }
    if (f.size > maxMb * 1024 * 1024) { setError(`ไฟล์ใหญ่เกิน ${maxMb} MB กรุณาเลือกไฟล์ที่เล็กลงหรือถ่ายภาพใหม่`); return; }
    setFile(f); setUrl(f.type === "application/pdf" ? "" : URL.createObjectURL(f));
  };
  const start = async () => {
    if (!file || busy) return;
    setStage("uploading"); setProgress(0); setIssues(null); setError("");
    try {
      const blob = await rotateImage(file, rot);
      const name = rot ? file.name.replace(/\.[^.]+$/, "") + ".jpg" : file.name;
      const res = await uploadWithProgress(blob, name, (p) => { setProgress(p); if (p >= 1) setStage("processing"); });
      if (!res.accepted) { setIssues(res.quality.issues); setStage("idle"); return; }
      toast("ประมวลผลเอกสารเสร็จสิ้น กรุณาตรวจสอบข้อมูลก่อนส่ง");
      nav(`/e/receipts/${res.receipt.id}`);
    } catch (e: any) { setError(e.message || "ไม่สามารถประมวลผลเอกสารได้ กรุณาลองอีกครั้ง"); setStage("idle"); }
  };
  return (
    <div className="page">
      <PageHead title="ส่งเอกสารค่าใช้จ่าย" sub="อัปโหลดใบเสร็จรับเงินหรือใบกำกับภาษี เพื่อให้ระบบอ่านข้อมูลและตรวจสอบเอกสาร" />
      <input ref={cam} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
      <input ref={gal} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
      <input ref={pdf} type="file" accept="application/pdf" hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
      {error && <div className="alert error" role="alert"><X size={18} />{error}</div>}

      {!file ? (
        <div className="upload-grid">
          <div className={`drop ${over ? "over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files?.[0]); }}>
            <div className="big-icon"><Upload size={32} /></div>
            <h2 style={{ fontSize: "1.3rem" }}>ลากไฟล์มาวางที่นี่ หรือเลือกวิธีส่งเอกสาร</h2>
            <div className="muted">รองรับไฟล์ JPG, PNG, WebP และ PDF ขนาดไม่เกิน {maxMb} MB</div>
            <div className="pick-grid">
              <button className="pick main" onClick={() => cam.current?.click()}><Camera size={26} />ถ่ายภาพเอกสาร<small>เปิดกล้องบนอุปกรณ์</small></button>
              <button className="pick" onClick={() => gal.current?.click()}><ImageIcon size={26} color="#0B7F60" />เลือกรูปภาพ<small className="muted">จากอุปกรณ์ของคุณ</small></button>
              <button className="pick" onClick={() => pdf.current?.click()}><FileText size={26} color="#0B7F60" />อัปโหลดไฟล์ PDF<small className="muted">ระบบอ่านหน้าแรก</small></button>
            </div>
          </div>
          <div className="card guide stack">
            <h2>ขั้นตอนการส่งเอกสาร</h2>
            <ol>
              <li><b>เลือกเอกสาร</b><div className="muted small">ถ่ายภาพหรือเลือกไฟล์ใบเสร็จ</div></li>
              <li><b>ตรวจดูภาพ</b><div className="muted small">ซูมหรือหมุนภาพให้อ่านได้ชัด</div></li>
              <li><b>ให้ระบบตรวจสอบ</b><div className="muted small">ระบบอ่านข้อมูลและตรวจสอบเอกสารให้</div></li>
              <li><b>ตรวจผลแล้วส่งให้ฝ่ายบัญชี</b><div className="muted small">แก้ไขข้อมูลที่ไม่ถูกต้องก่อนส่ง</div></li>
            </ol>
            <hr className="divider" />
            <h3>เคล็ดลับการถ่ายภาพ</h3>
            <ul className="muted small" style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 6 }}>
              <li>ให้เห็นเอกสารครบทั้งใบ ไม่ตัดขอบ</li>
              <li>ถ่ายในที่มีแสงพอ ไม่มีเงาหรือแสงสะท้อน</li>
              <li>วางเอกสารบนพื้นเรียบ ถือกล้องให้นิ่งและตรงกับเอกสาร</li>
            </ul>
          </div>
        </div>
      ) : (
        <div className="upload-grid">
          <div className="card preview-card stack">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <h3>ตัวอย่างเอกสาร</h3>
              <span className="faint small ellipsis" style={{ maxWidth: 280 }} title={file.name}>{file.name} · {(file.size / 1024).toFixed(0)} KB</span>
            </div>
            {url ? <DocImage src={url} zoom={zoom} rot={rot} alt="ตัวอย่างภาพเอกสาร" />
              : <div className="viewer-box"><Empty icon={<FileText size={26} />}>ไฟล์ PDF ระบบจะอ่านหน้าแรก</Empty></div>}
            <div className="viewer-tools">
              {url && <>
                <button className="btn sm" onClick={() => setZoom((z) => Math.min(3, z + 0.25))} aria-label="ซูมเข้า"><ZoomIn size={16} /></button>
                <button className="btn sm" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} aria-label="ซูมออก"><ZoomOut size={16} /></button>
                <button className="btn sm" onClick={() => setRot((r) => (r + 90) % 360)} disabled={busy}><RotateCw size={16} />หมุนภาพ</button>
              </>}
              <span className="spacer" />
              <button className="btn sm" onClick={() => (file.type === "application/pdf" ? pdf : gal).current?.click()} disabled={busy}><RefreshCw size={16} />เปลี่ยนไฟล์</button>
              <button className="btn sm reject" onClick={reset} disabled={busy}><Trash2 size={16} />ลบไฟล์</button>
            </div>
          </div>
          <div className="card stack" style={{ alignSelf: "start" }}>
            <h2>ส่งเอกสารให้ระบบตรวจสอบ</h2>
            {!busy && !issues && <>
              <div className="muted">ตรวจดูว่าภาพชัดเจนและเห็นเอกสารครบทั้งใบ แล้วกดส่งเพื่อให้ระบบอ่านข้อมูลและตรวจสอบเอกสาร</div>
              <button className="btn primary lg block" onClick={start}><CheckCircle2 size={18} />ส่งเอกสารให้ระบบตรวจสอบ</button>
            </>}
            {busy && (
              <div className="stack">
                <div className={`progress ${stage === "processing" ? "indet" : ""}`}><div style={stage === "uploading" ? { width: `${progress * 100}%` } : undefined} /></div>
                <div className="steps" aria-live="polite">
                  <div className={`step ${stage === "uploading" ? "now" : "done"}`}>
                    <span className="dot">{stage === "uploading" ? <Loader2 size={14} className="spin" /> : <CheckCircle2 size={14} />}</span>
                    <div><b>{stage === "uploading" ? "กำลังอัปโหลดเอกสาร" : "อัปโหลดเอกสารแล้ว"}</b>{stage === "uploading" && <div className="muted small">{Math.round(progress * 100)}%</div>}</div>
                  </div>
                  <div className={`step ${stage === "processing" ? "now" : ""}`}>
                    <span className="dot">{stage === "processing" ? <Loader2 size={14} className="spin" /> : "2"}</span>
                    <div><b>กำลังประมวลผลเอกสาร</b>
                      <div className="muted small">ตรวจคุณภาพภาพ อ่านข้อมูล และตรวจสอบเอกสาร</div></div>
                  </div>
                  <div className="step"><span className="dot">3</span><div><b>แสดงผลการตรวจสอบ</b><div className="muted small">ระบบจะเปิดหน้าผลการตรวจสอบให้อัตโนมัติ</div></div></div>
                </div>
                <div className="alert info"><AlertCircle size={18} />กรุณาอย่าปิดหน้านี้ระหว่างประมวลผล</div>
              </div>
            )}
            {issues && (
              <div className="stack">
                <div className="alert error" role="alert"><AlertCircle size={20} />
                  <div><b>ภาพยังไม่พร้อมสำหรับการอ่านข้อมูล</b>
                    <ul style={{ margin: "8px 0 0", paddingLeft: 18, display: "flex", flexDirection: "column", gap: 6 }}>
                      {issues.map((i) => <li key={i.code}><b>{plain(i.message)}</b><div>วิธีแก้ไข: {plain(i.advice)}</div></li>)}
                    </ul></div></div>
                <div className="row">
                  <button className="btn primary" onClick={() => { reset(); setTimeout(() => cam.current?.click(), 50); }}><Camera size={16} />ถ่ายภาพใหม่</button>
                  <button className="btn" onClick={() => { reset(); setTimeout(() => gal.current?.click(), 50); }}><ImageIcon size={16} />เลือกไฟล์ใหม่</button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/* ================================================================ my documents */
const TABS: [string, string][] = [
  ["", "ทั้งหมด"], ["DRAFT", "ฉบับร่าง"], ["SUBMITTED,REVIEWING", "รอตรวจสอบ"], ["NEED_CORRECTION", "ต้องแก้ไข"], ["APPROVED", "อนุมัติแล้ว"], ["REJECTED", "ไม่อนุมัติ"],
];
export function EmployeeReceipts() {
  const [sp] = useSearchParams();
  const [status, setStatus] = useState(sp.get("status") ?? "");
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [from, setFrom] = useState(""); const [to, setTo] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ total: number; items: ReceiptSummary[] } | null>(null);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { setStatus(sp.get("status") ?? ""); setPage(1); }, [sp]);
  useEffect(() => { api("/api/me/summary").then((d) => setCounts(d.counts)).catch(() => {}); }, []);
  useEffect(() => {
    const p = new URLSearchParams({ sort, page: String(page), page_size: "15" });
    if (status) p.set("status", status); if (dq) p.set("q", dq); if (from) p.set("date_from", from); if (to) p.set("date_to", to);
    setLoading(true); setErr("");
    api(`/api/receipts?${p}`).then(setData).catch(() => setErr("ไม่สามารถโหลดรายการได้ในขณะนี้ กรุณาลองอีกครั้ง")).finally(() => setLoading(false));
  }, [status, dq, from, to, sort, page]);
  const pages = data ? Math.max(1, Math.ceil(data.total / 15)) : 1;
  const tabCount = (k: string) => (k === "" ? Object.values(counts).reduce((a, b) => a + b, 0) : k.split(",").reduce((a, s) => a + (counts[s] ?? 0), 0));
  return (
    <div className="page">
      <PageHead title="เอกสารของฉัน" sub="ติดตามสถานะเอกสารที่ส่งและประวัติการดำเนินการ" actions={<Link to="/e/upload" className="btn primary"><Upload size={16} />ส่งเอกสารค่าใช้จ่าย</Link>} />
      <div className="chips" role="tablist" aria-label="กรองตามสถานะเอกสาร">
        {TABS.map(([k, l]) => (
          <button key={k} className={`chip ${status === k ? "on" : ""}`} onClick={() => { setStatus(k); setPage(1); }}>{l}<span className="n">{tabCount(k)}</span></button>
        ))}
      </div>
      <div className="card">
        <div className="filters">
          <div className="field" style={{ gridColumn: "span 2" }}><label htmlFor="q">ค้นหา</label>
            <div className="search"><Search size={16} /><input id="q" className="input" placeholder="ค้นหาเลขที่เอกสารหรือชื่อร้านค้า" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div></div>
          <div className="field"><label htmlFor="df">ตั้งแต่วันที่</label><input id="df" type="date" className="input" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} /></div>
          <div className="field"><label htmlFor="dt">ถึงวันที่</label><input id="dt" type="date" className="input" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} /></div>
          <div className="field"><label htmlFor="so">เรียงตาม</label>
            <select id="so" className="input" value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }}>
              {SORT_OPTIONS.filter(([k]) => !k.startsWith("submitted") || true).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        </div>
      </div>
      {err && <div className="alert error" role="alert"><AlertCircle size={18} />{err}</div>}
      <div className="card flush">
        <ReceiptTable items={data?.items ?? null} role="employee" page={page} pages={pages} total={data?.total ?? 0} onPage={setPage} loading={loading}
          emptyText={status || q || from || to ? "ไม่พบเอกสารตามเงื่อนไขที่เลือก" : "ยังไม่มีเอกสาร เริ่มต้นด้วยการส่งเอกสารค่าใช้จ่ายฉบับแรก"} />
      </div>
    </div>
  );
}

/* ================================================================ detail */
export function EmployeeReceipt() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const [r, setR] = useState<ReceiptDetail | null>(null);
  const [err, setErr] = useState("");
  const [confirmDel, setConfirmDel] = useState(false);
  useEffect(() => { setR(null); setErr(""); api<ReceiptDetail>(`/api/receipts/${id}`).then(setR).catch(() => setErr("ไม่พบเอกสารนี้ หรือคุณไม่มีสิทธิ์เข้าถึง")); }, [id]);
  if (err) return <div className="page"><div className="alert error" role="alert"><AlertCircle size={18} />{err}</div><Link to="/e/receipts" className="btn" style={{ alignSelf: "flex-start" }}><FolderOpen size={16} />กลับไปเอกสารของฉัน</Link></div>;
  if (!r) return <div className="page"><Loading h={500} /></div>;
  return (
    <>
      <ReceiptView r={r} setR={setR} actions={<>
        {r.status === "DRAFT" && <button className="btn" onClick={() => setConfirmDel(true)}><Trash2 size={16} />ลบและอัปโหลดใหม่</button>}
        <SubmitButton r={r} onDone={setR} />
      </>} />
      {confirmDel && <ConfirmModal title="ลบฉบับร่างนี้?" message="ข้อมูลและภาพเอกสารของฉบับร่างนี้จะถูกลบ และไม่สามารถกู้คืนได้" confirmText="ลบฉบับร่าง" tone="reject"
        onClose={() => setConfirmDel(false)}
        onConfirm={async () => { await del(`/api/receipts/${r.id}`); toast("ลบฉบับร่างแล้ว"); nav("/e/upload"); }} />}
    </>
  );
}
