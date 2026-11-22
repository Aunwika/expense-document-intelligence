import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle, Camera, CheckCircle2, ChevronRight, FileText, Image as ImageIcon, Loader2, RotateCw, Search, Trash2, Upload, X,
} from "lucide-react";
import { api, baht, CATEGORIES, del, QualityIssue, ReceiptDetail, ReceiptSummary, STATUS_TH, thDate, uploadWithProgress } from "../api";
import { useAuth } from "../auth";
import ReceiptView, { SubmitButton } from "../components/ReceiptView";
import { ConfirmModal, Empty, Loading, ResultBadge, StatusBadge, useToast } from "../components/ui";

/* ================================================================ dashboard */
export function EmployeeHome() {
  const { user } = useAuth();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api("/api/me/summary").then(setD).catch((e) => setErr(e.message)); }, []);
  const hour = new Date().getHours();
  const greet = hour < 12 ? "สวัสดีตอนเช้า" : hour < 17 ? "สวัสดีตอนบ่าย" : "สวัสดีตอนเย็น";
  const c = d?.counts ?? {};
  const stats: [string, number, string][] = [
    ["ทั้งหมด", d?.total ?? 0, ""], ["รอตรวจสอบ", (c.SUBMITTED ?? 0), "SUBMITTED"], ["กำลังตรวจ", c.REVIEWING ?? 0, "REVIEWING"],
    ["อนุมัติแล้ว", c.APPROVED ?? 0, "APPROVED"], ["ต้องแก้ไข", c.NEED_CORRECTION ?? 0, "NEED_CORRECTION"], ["ไม่อนุมัติ", c.REJECTED ?? 0, "REJECTED"],
  ];
  return (
    <div className="stack">
      <div>
        <h1>{greet}, คุณ{user?.full_name.split(" ")[0]} 👋</h1>
        <div className="muted">ถ่ายรูปใบกำกับภาษีแล้วให้ AI ช่วยตรวจก่อนส่งฝ่ายบัญชี</div>
      </div>
      <Link to="/e/upload" className="btn primary lg block" style={{ minHeight: 64, fontSize: "1.1rem" }}>
        <Camera size={22} />ถ่ายรูป / อัปโหลดใบกำกับภาษี
      </Link>
      {err && <div className="alert error">{err}</div>}
      {(c.NEED_CORRECTION ?? 0) > 0 && (
        <Link to="/e/receipts?status=NEED_CORRECTION" className="alert warn"><AlertCircle size={18} />
          <div>มี {c.NEED_CORRECTION} รายการที่ฝ่ายบัญชีส่งกลับให้แก้ไข — แตะเพื่อดู</div></Link>
      )}
      <div className="grid stats">
        {stats.map(([l, v, s]) => (
          <Link key={l} to={s ? `/e/receipts?status=${s}` : "/e/receipts"} className="card stat" style={{ color: "inherit" }}>
            <div className="label">{l}</div><div className="value num">{d ? v : "…"}</div>
          </Link>
        ))}
      </div>
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between" }}><h2 style={{ margin: 0 }}>รายการล่าสุด</h2><Link to="/e/receipts">ดูทั้งหมด</Link></div>
        {!d ? <Loading /> : d.recent.length === 0 ? <Empty>ยังไม่มีเอกสาร — เริ่มจากถ่ายรูปใบกำกับภาษีใบแรก</Empty> :
          d.recent.map((r: ReceiptSummary) => <ReceiptRow key={r.id} r={r} />)}
      </div>
    </div>
  );
}

function ReceiptRow({ r }: { r: ReceiptSummary }) {
  return (
    <Link to={`/e/receipts/${r.id}`} className="list-item" style={{ color: "inherit" }}>
      <div className="avatar" style={{ background: "var(--primary-50)", color: "var(--primary-600)" }}><FileText size={18} /></div>
      <div className="grow">
        <div className="ellipsis" style={{ fontWeight: 600 }}>{r.seller_name ?? "ยังอ่านชื่อร้านไม่ได้"}</div>
        <div className="muted small">{r.invoice_number ?? "—"} · {thDate(r.invoice_date)} · {r.category ? CATEGORIES[r.category] : "ยังไม่เลือกหมวด"}</div>
        <div className="row" style={{ gap: 6, marginTop: 4 }}><StatusBadge status={r.status} />
          {r.status === "DRAFT" && <ResultBadge status={r.ai_status} prefix="AI:" />}</div>
      </div>
      <div className="num" style={{ fontWeight: 600 }}>{baht(r.total_amount)}</div>
      <ChevronRight size={18} className="muted" />
    </Link>
  );
}

/* ================================================================ upload */
type Stage = "idle" | "uploading" | "processing" | "done";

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
  const [stage, setStage] = useState<Stage>("idle");
  const [progress, setProgress] = useState(0);
  const [issues, setIssues] = useState<QualityIssue[] | null>(null);
  const [error, setError] = useState("");
  const maxMb = info?.max_upload_mb ?? 10;

  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const pick = (f?: File | null) => {
    setIssues(null); setError(""); setRot(0); setStage("idle");
    if (!f) return;
    if (!/(jpe?g|png|webp|pdf)$/i.test(f.name) && !/^image\/|application\/pdf/.test(f.type)) { setError("รองรับเฉพาะ JPG, PNG, WEBP หรือ PDF"); return; }
    if (f.size > maxMb * 1024 * 1024) { setError(`ไฟล์ใหญ่เกิน ${maxMb} MB`); return; }
    setFile(f); setUrl(f.type === "application/pdf" ? "" : URL.createObjectURL(f));
  };
  const start = async () => {
    if (!file) return;
    setStage("uploading"); setProgress(0); setIssues(null); setError("");
    try {
      const blob = await rotateImage(file, rot);
      const name = rot ? file.name.replace(/\.[^.]+$/, "") + ".jpg" : file.name;
      const res = await uploadWithProgress(blob, name, (p) => { setProgress(p); if (p >= 1) setStage("processing"); });
      if (!res.accepted) { setIssues(res.quality.issues); setStage("idle"); return; }
      setStage("done");
      toast("อัปโหลดเอกสารสำเร็จ — ตรวจสอบข้อมูลก่อนส่ง");
      nav(`/e/receipts/${res.receipt.id}`);
    } catch (e: any) { setError(e.message); setStage("idle"); }
  };
  const busy = stage === "uploading" || stage === "processing";
  return (
    <div className="stack" style={{ maxWidth: 720 }}>
      <div><h1>อัปโหลดใบกำกับภาษี</h1><div className="muted">ถ่ายให้เห็นเอกสารครบทั้งใบ ในที่มีแสงพอ ไม่มีเงาหรือแสงสะท้อน</div></div>
      <input ref={cam} type="file" accept="image/*" capture="environment" hidden onChange={(e) => pick(e.target.files?.[0])} />
      <input ref={gal} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => pick(e.target.files?.[0])} />
      <input ref={pdf} type="file" accept="application/pdf" hidden onChange={(e) => pick(e.target.files?.[0])} />
      {!file ? (
        <div className="drop" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files?.[0]); }}>
          <Upload size={34} color="#5DAFA3" />
          <div style={{ fontWeight: 600, marginTop: 6 }}>เลือกวิธีส่งเอกสาร</div>
          <div className="muted small">หรือลากไฟล์มาวางที่นี่ (JPG, PNG, PDF ไม่เกิน {maxMb} MB)</div>
          <div className="upload-actions">
            <button className="btn primary lg" onClick={() => cam.current?.click()}><Camera size={20} />เปิดกล้อง</button>
            <button className="btn lg" onClick={() => gal.current?.click()}><ImageIcon size={20} />เลือกจากคลังภาพ</button>
            <button className="btn lg" onClick={() => pdf.current?.click()}><FileText size={20} />อัปโหลด PDF</button>
          </div>
        </div>
      ) : (
        <div className="card stack">
          <div className="row"><b className="ellipsis" style={{ flex: 1 }}>{file.name}</b><span className="muted small">{(file.size / 1024).toFixed(0)} KB</span></div>
          <div style={{ textAlign: "center" }}>
            {url ? <img src={url} alt="ตัวอย่างภาพ" className="preview" style={{ transform: `rotate(${rot}deg)` }} />
              : <div className="empty"><FileText size={40} /><div>ไฟล์ PDF — ระบบจะอ่านหน้าแรก</div></div>}
          </div>
          <div className="row">
            {url && <button className="btn" onClick={() => setRot((r) => (r + 90) % 360)} disabled={busy}><RotateCw size={16} />หมุน</button>}
            <button className="btn" onClick={() => { setFile(null); setUrl(""); setIssues(null); }} disabled={busy}><Trash2 size={16} />ลบ/เลือกใหม่</button>
            <span className="spacer" />
            <button className="btn primary lg" onClick={start} disabled={busy}>
              {busy ? <Loader2 size={18} /> : <CheckCircle2 size={18} />}{busy ? "กำลังประมวลผล…" : "ส่งให้ AI ตรวจ"}
            </button>
          </div>
          {busy && (
            <div className="stack" style={{ gap: 8 }}>
              <div className="progress"><div style={{ width: `${stage === "processing" ? 100 : progress * 100}%` }} /></div>
              <div className="steps">
                <div className="step">{progress >= 1 ? <CheckCircle2 size={16} color="#2F7A4C" /> : <Loader2 size={16} />}อัปโหลดไฟล์ {Math.round(progress * 100)}%</div>
                <div className="step">{stage === "processing" ? <Loader2 size={16} /> : <span style={{ width: 16 }} />}ตรวจคุณภาพภาพ → AI อ่านเอกสาร → ตรวจกฎ 7 ข้อ</div>
              </div>
            </div>
          )}
        </div>
      )}
      {error && <div className="alert error"><X size={18} />{error}</div>}
      {issues && (
        <div className="alert error"><AlertCircle size={20} />
          <div>
            <b>ภาพยังไม่พร้อมสำหรับการอ่าน</b>
            <ul style={{ margin: "6px 0", paddingLeft: 18 }}>
              {issues.map((i) => <li key={i.code}><b>{i.message}</b> — {i.advice}</li>)}
            </ul>
            <button className="btn" onClick={() => { setFile(null); setUrl(""); setIssues(null); cam.current?.click(); }}><Camera size={16} />ถ่ายใหม่</button>
          </div>
        </div>
      )}
    </div>
  );
}

/* ================================================================ history */
export function EmployeeReceipts() {
  const params = new URLSearchParams(location.search);
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [q, setQ] = useState("");
  const [from, setFrom] = useState(""); const [to, setTo] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ total: number; items: ReceiptSummary[] } | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const p = new URLSearchParams({ sort, page: String(page), page_size: "15" });
    if (status) p.set("status", status); if (q) p.set("q", q); if (from) p.set("date_from", from); if (to) p.set("date_to", to);
    const t = setTimeout(() => api(`/api/receipts?${p}`).then(setData).catch((e) => setErr(e.message)), 250);
    return () => clearTimeout(t);
  }, [status, q, from, to, sort, page]);
  const pages = data ? Math.max(1, Math.ceil(data.total / 15)) : 1;
  return (
    <div className="stack">
      <div className="page-head"><div><h1>ประวัติและสถานะเอกสาร</h1><div className="muted">ติดตามว่าฝ่ายบัญชีตรวจถึงไหนแล้ว</div></div>
        <Link to="/e/upload" className="btn primary"><Upload size={16} />อัปโหลดใหม่</Link></div>
      <div className="card filters">
        <div className="field"><label htmlFor="q">ค้นหา</label>
          <div style={{ position: "relative" }}><Search size={16} style={{ position: "absolute", left: 10, top: 13 }} className="muted" />
            <input id="q" className="input" style={{ paddingLeft: 32 }} placeholder="เลขที่ใบกำกับ / ชื่อร้าน" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div></div>
        <div className="field"><label htmlFor="st">สถานะ</label>
          <select id="st" className="input" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">ทั้งหมด</option>{Object.entries(STATUS_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
        <div className="field"><label htmlFor="df">ตั้งแต่วันที่</label><input id="df" type="date" className="input" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} /></div>
        <div className="field"><label htmlFor="dt">ถึงวันที่</label><input id="dt" type="date" className="input" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} /></div>
        <div className="field"><label htmlFor="so">เรียงตาม</label>
          <select id="so" className="input" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="newest">ใหม่ → เก่า</option><option value="oldest">เก่า → ใหม่</option>
            <option value="amount_desc">ยอดเงินมาก → น้อย</option><option value="amount_asc">ยอดเงินน้อย → มาก</option></select></div>
      </div>
      {err && <div className="alert error">{err}</div>}
      <div className="card">
        {!data ? <Loading /> : data.items.length === 0 ? <Empty>ไม่พบเอกสารตามเงื่อนไข</Empty> : data.items.map((r) => <ReceiptRow key={r.id} r={r} />)}
        {data && data.total > 15 && (
          <div className="pager"><button className="btn sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>ก่อนหน้า</button>
            <span className="muted small">หน้า {page} / {pages} · {data.total} รายการ</span>
            <button className="btn sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>ถัดไป</button></div>
        )}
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
  useEffect(() => { setR(null); api<ReceiptDetail>(`/api/receipts/${id}`).then(setR).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <div className="alert error">{err}</div>;
  if (!r) return <Loading h={400} />;
  return (
    <>
      <ReceiptView r={r} setR={setR} actions={<>
        {r.status === "DRAFT" && <button className="btn" onClick={() => setConfirmDel(true)}><Trash2 size={16} />ลบ แล้วอัปโหลดใหม่</button>}
        <SubmitButton r={r} onDone={setR} />
      </>} />
      {confirmDel && <ConfirmModal title="ลบฉบับร่างนี้?" message="ข้อมูลและรูปภาพของฉบับร่างนี้จะถูกลบ" confirmText="ลบ" tone="reject"
        onClose={() => setConfirmDel(false)}
        onConfirm={async () => { await del(`/api/receipts/${r.id}`); toast("ลบฉบับร่างแล้ว"); nav("/e/upload"); }} />}
    </>
  );
}
