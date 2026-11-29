import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, Clock, Cpu, Download, FileArchive, FileJson, FileSpreadsheet, FileText, Inbox, RotateCcw, Save, Search, XCircle } from "lucide-react";
import { api, baht, CATEGORIES, download, post, put, ReceiptDetail, ReceiptSummary, STATUS_TH, thDate, User } from "../api";
import ReceiptView from "../components/ReceiptView";
import { ConfirmModal, Empty, Loading, ResultBadge, StatusBadge, useToast } from "../components/ui";

const PASTEL = ["#5DAFA3", "#A9C9E8", "#F6D5C5", "#A8C8B5", "#F6E9B8", "#C9B8E8"];
const STATUS_COLOR: Record<string, string> = { SUBMITTED: "#A9C9E8", REVIEWING: "#7FB6DA", NEED_CORRECTION: "#F3C892", APPROVED: "#8CCBA0", REJECTED: "#EBA59D" };

function useEmployees() {
  const [emps, setEmps] = useState<User[]>([]);
  useEffect(() => { api<User[]>("/api/employees").then(setEmps).catch(() => {}); }, []);
  return emps;
}

type Filters = { employee_id: string; category: string; date_from: string; date_to: string; status: string };
const EMPTY: Filters = { employee_id: "", category: "", date_from: "", date_to: "", status: "" };
const qs = (f: Partial<Filters> & Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]).toString();

function FilterBar({ f, setF, showStatus = true }: { f: Filters; setF: (f: Filters) => void; showStatus?: boolean }) {
  const emps = useEmployees();
  const quick = (days: number) => {
    const to = new Date(); const from = new Date(Date.now() - days * 864e5);
    setF({ ...f, date_from: from.toISOString().slice(0, 10), date_to: to.toISOString().slice(0, 10) });
  };
  return (
    <div className="card stack" style={{ gap: 10 }}>
      <div className="filters">
        <div className="field"><label htmlFor="fe">พนักงาน</label>
          <select id="fe" className="input" value={f.employee_id} onChange={(e) => setF({ ...f, employee_id: e.target.value })}>
            <option value="">ทุกคน</option>{emps.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></div>
        {showStatus && <div className="field"><label htmlFor="fs">สถานะ</label>
          <select id="fs" className="input" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
            <option value="">ทั้งหมด</option>{Object.entries(STATUS_TH).filter(([k]) => k !== "DRAFT").map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>}
        <div className="field"><label htmlFor="fc">หมวด</label>
          <select id="fc" className="input" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>
            <option value="">ทุกหมวด</option>{Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
        <div className="field"><label htmlFor="ff">ตั้งแต่</label><input id="ff" type="date" className="input" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} /></div>
        <div className="field"><label htmlFor="ft">ถึง</label><input id="ft" type="date" className="input" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} /></div>
      </div>
      <div className="row">
        <button className="btn sm" onClick={() => quick(0)}>วันนี้</button><button className="btn sm" onClick={() => quick(7)}>7 วัน</button>
        <button className="btn sm" onClick={() => quick(30)}>30 วัน</button><button className="btn sm" onClick={() => quick(365)}>1 ปี</button>
        <span className="spacer" /><button className="btn sm ghost" onClick={() => setF(EMPTY)}><RotateCcw size={14} />ล้างตัวกรอง</button>
      </div>
    </div>
  );
}

/* ================================================================ dashboard */
export function AccountantDashboard() {
  const nav = useNavigate();
  const [f, setF] = useState<Filters>(EMPTY);
  const [d, setD] = useState<any>(null);
  const [m, setM] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/api/dashboard?${qs(f)}`).then(setD).catch((e) => setErr(e.message)); }, [f]);
  useEffect(() => { api("/api/metrics/ai").then(setM).catch(() => {}); }, []);
  const c = d?.counts ?? {};
  const cards: [string, number, JSX.Element][] = [
    ["ทั้งหมด", d?.total ?? 0, <FileText size={15} />], ["รอตรวจสอบ", c.SUBMITTED ?? 0, <Inbox size={15} />],
    ["กำลังตรวจสอบ", c.REVIEWING ?? 0, <Clock size={15} />], ["อนุมัติแล้ว", c.APPROVED ?? 0, <CheckCircle2 size={15} />],
    ["ส่งกลับแก้ไข", c.NEED_CORRECTION ?? 0, <RotateCcw size={15} />], ["ไม่อนุมัติ", c.REJECTED ?? 0, <XCircle size={15} />],
  ];
  const statusPie = Object.entries(c).filter(([, v]) => (v as number) > 0).map(([k, v]) => ({ name: STATUS_TH[k], key: k, value: v }));
  return (
    <div className="stack">
      <div className="page-head"><div><h1>Dashboard ฝ่ายบัญชี</h1><div className="muted">ภาพรวมเอกสารเบิกค่าใช้จ่ายที่ส่งเข้ามา</div></div></div>
      <FilterBar f={f} setF={setF} />
      {err && <div className="alert error">{err}</div>}
      <div className="grid stats">
        {cards.map(([l, v, i]) => <div key={l} className="card stat"><div className="label">{i}{l}</div><div className="value num">{d ? v : "…"}</div></div>)}
      </div>
      {!d ? <Loading h={300} /> : d.total === 0 ? <div className="card"><Empty>ยังไม่มีเอกสารตามเงื่อนไขนี้</Empty></div> : (
        <div className="grid charts">
          <div className="card"><h3>จำนวนเอกสารรายวัน</h3>
            <ResponsiveContainer width="100%" height={220}><BarChart data={d.daily}><CartesianGrid stroke="#E8EEEB" vertical={false} />
              <XAxis dataKey="date" tickFormatter={(x) => x.slice(5)} fontSize={12} stroke="#899691" /><YAxis allowDecimals={false} fontSize={12} stroke="#899691" width={30} />
              <Tooltip /><Bar dataKey="count" name="เอกสาร" fill="#5DAFA3" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>
          <div className="card"><h3>สัดส่วนสถานะ</h3>
            <ResponsiveContainer width="100%" height={220}><PieChart><Pie data={statusPie} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={2}>
              {statusPie.map((s) => <Cell key={s.key} fill={STATUS_COLOR[s.key] ?? "#ccc"} />)}</Pie><Tooltip /><Legend wrapperStyle={{ fontSize: 12 }} /></PieChart></ResponsiveContainer></div>
          <div className="card"><h3>ยอดเบิกรายเดือน (บาท)</h3>
            <ResponsiveContainer width="100%" height={220}><LineChart data={d.monthly}><CartesianGrid stroke="#E8EEEB" vertical={false} />
              <XAxis dataKey="month" fontSize={12} stroke="#899691" /><YAxis fontSize={12} stroke="#899691" width={60} />
              <Tooltip formatter={(v: number) => baht(v)} /><Line dataKey="amount" name="ยอดเงิน" stroke="#5DAFA3" strokeWidth={2.5} dot /></LineChart></ResponsiveContainer></div>
          <div className="card"><h3>ค่าใช้จ่ายตามหมวด (บาท)</h3>
            <ResponsiveContainer width="100%" height={220}><BarChart data={d.by_category} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid stroke="#E8EEEB" horizontal={false} /><XAxis type="number" fontSize={12} stroke="#899691" />
              <YAxis type="category" dataKey="label" width={130} fontSize={11} stroke="#899691" /><Tooltip formatter={(v: number) => baht(v)} />
              <Bar dataKey="amount" name="ยอดเงิน" radius={[0, 6, 6, 0]}>{d.by_category.map((_: any, i: number) => <Cell key={i} fill={PASTEL[i % PASTEL.length]} />)}</Bar>
            </BarChart></ResponsiveContainer></div>
        </div>
      )}
      <div className="two-col">
        <div className="card"><h2>รอตรวจสอบ (เก่าสุดก่อน)</h2>
          {!d ? <Loading /> : d.pending.length === 0 ? <Empty>ไม่มีเอกสารค้างตรวจ 🎉</Empty> : d.pending.map((r: ReceiptSummary) => (
            <div key={r.id} className="list-item click" style={{ cursor: "pointer" }} onClick={() => nav(`/a/receipts/${r.id}`)}>
              <div className="grow"><div className="ellipsis" style={{ fontWeight: 600 }}>#{r.id} {r.seller_name ?? "—"}</div>
                <div className="muted small">{r.owner.full_name} · ส่ง {thDate(r.submitted_at, true)}</div></div>
              <ResultBadge status={r.ai_status} /><span className="num">{baht(r.total_amount)}</span>
            </div>))}
        </div>
        <div className="card"><h2><Cpu size={18} style={{ verticalAlign: -3 }} /> ต้นทุนและความเร็วของ AI (จากการใช้งานจริง)</h2>
          {!m ? <Loading /> : m.calls === 0 ? <Empty>ยังไม่มีการเรียก AI</Empty> : (
            <div className="kv">
              <span className="muted">จำนวนครั้งที่เรียก</span><span className="num">{m.calls} (สำเร็จ {m.ok}, ผิดพลาด {m.errors})</span>
              <span className="muted">ผู้ให้บริการ</span><span>{Object.entries(m.providers).map(([k, v]) => `${k} ×${v}`).join(", ")}</span>
              <span className="muted">Latency P50 / P95</span><span className="num">{m.latency_p50_ms ? `${(m.latency_p50_ms / 1000).toFixed(2)} / ${(m.latency_p95_ms / 1000).toFixed(2)} วินาที` : "—"}</span>
              <span className="muted">ต้นทุนเฉลี่ย/ใบ</span><span className="num">{m.avg_cost_usd != null ? `$${m.avg_cost_usd}` : "— (โหมดนี้ไม่มีค่าใช้จ่าย)"}</span>
              <span className="muted">ต้นทุนรวม</span><span className="num">${m.total_cost_usd}</span>
            </div>)}
        </div>
      </div>
    </div>
  );
}

/* ================================================================ list */
export function AccountantReceipts() {
  const nav = useNavigate();
  const [f, setF] = useState<Filters>({ ...EMPTY });
  const [q, setQ] = useState("");
  const [ai, setAi] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ total: number; items: ReceiptSummary[] } | null>(null);
  const [err, setErr] = useState("");
  const size = 20;
  useEffect(() => { setPage(1); }, [f, q, ai, sort]);
  useEffect(() => {
    const t = setTimeout(() => api(`/api/receipts?${qs({ ...f, q, ai_status: ai, sort, page: String(page), page_size: String(size) })}`)
      .then(setData).catch((e) => setErr(e.message)), 250);
    return () => clearTimeout(t);
  }, [f, q, ai, sort, page]);
  const pages = data ? Math.max(1, Math.ceil(data.total / size)) : 1;
  return (
    <div className="stack">
      <div className="page-head"><div><h1>รายการเอกสาร</h1><div className="muted">คลิกที่แถวเพื่อตรวจสอบรายละเอียด</div></div></div>
      <FilterBar f={f} setF={setF} />
      <div className="card filters">
        <div className="field"><label htmlFor="aq">ค้นหา</label><div style={{ position: "relative" }}><Search size={16} style={{ position: "absolute", left: 10, top: 13 }} className="muted" />
          <input id="aq" className="input" style={{ paddingLeft: 32 }} placeholder="เลขที่ใบกำกับ / ชื่อร้าน" value={q} onChange={(e) => setQ(e.target.value)} /></div></div>
        <div className="field"><label htmlFor="aai">ผลตรวจ AI</label><select id="aai" className="input" value={ai} onChange={(e) => setAi(e.target.value)}>
          <option value="">ทั้งหมด</option><option value="PASS">ผ่าน</option><option value="REVIEW">ต้องตรวจสอบ</option><option value="FAIL">ไม่ผ่าน</option></select></div>
        <div className="field"><label htmlFor="asort">เรียงตาม</label><select id="asort" className="input" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="newest">ใหม่ → เก่า</option><option value="oldest">เก่า → ใหม่</option><option value="amount_desc">ยอดมาก → น้อย</option><option value="amount_asc">ยอดน้อย → มาก</option></select></div>
      </div>
      {err && <div className="alert error">{err}</div>}
      <div className="card">
        {!data ? <Loading h={300} /> : data.items.length === 0 ? <Empty>ไม่พบเอกสาร</Empty> : (<>
          <div className="table-wrap table-only"><table className="table">
            <thead><tr><th>ID</th><th>พนักงาน</th><th>วันที่ส่ง</th><th>วันที่เอกสาร</th><th>ร้านค้า</th><th>เลขที่</th><th className="r">ยอดเงิน</th><th>หมวด</th><th>ผล AI</th><th>สถานะ</th><th>ผู้ตรวจ</th></tr></thead>
            <tbody>{data.items.map((r) => (
              <tr key={r.id} className="click" onClick={() => nav(`/a/receipts/${r.id}`)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && nav(`/a/receipts/${r.id}`)}>
                <td>#{r.id}</td><td>{r.owner.full_name}</td><td className="small">{thDate(r.submitted_at)}</td><td className="small">{thDate(r.invoice_date)}</td>
                <td style={{ maxWidth: 220 }} className="ellipsis">{r.seller_name ?? "—"}</td><td className="small">{r.invoice_number ?? "—"}</td>
                <td className="r num">{baht(r.total_amount)}</td><td className="small">{r.category ? CATEGORIES[r.category] : "—"}</td>
                <td><ResultBadge status={r.ai_status} /></td><td><StatusBadge status={r.status} /></td><td className="small">{r.reviewer?.full_name ?? "—"}</td>
              </tr>))}</tbody></table></div>
          <div className="cards-list">{data.items.map((r) => (
            <div key={r.id} className="list-item" onClick={() => nav(`/a/receipts/${r.id}`)}>
              <div className="grow"><div className="ellipsis" style={{ fontWeight: 600 }}>#{r.id} {r.seller_name ?? "—"}</div>
                <div className="muted small">{r.owner.full_name} · {thDate(r.submitted_at)}</div>
                <div className="row" style={{ gap: 6, marginTop: 4 }}><StatusBadge status={r.status} /><ResultBadge status={r.ai_status} /></div></div>
              <b className="num">{baht(r.total_amount)}</b>
            </div>))}</div>
          <div className="pager"><button className="btn sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>ก่อนหน้า</button>
            <span className="muted small">หน้า {page} / {pages} · {data.total} รายการ</span>
            <button className="btn sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>ถัดไป</button></div>
        </>)}
      </div>
    </div>
  );
}

/* ================================================================ detail */
type Act = null | "approve" | "reject" | "correction" | "receive";
export function AccountantReceipt() {
  const { id } = useParams();
  const toast = useToast();
  const [r, setR] = useState<ReceiptDetail | null>(null);
  const [err, setErr] = useState("");
  const [act, setAct] = useState<Act>(null);
  useEffect(() => { setR(null); api<ReceiptDetail>(`/api/receipts/${id}`).then(setR).catch((e) => setErr(e.message)); }, [id]);
  if (err) return <div className="alert error">{err}</div>;
  if (!r) return <Loading h={400} />;
  const open = ["SUBMITTED", "REVIEWING"].includes(r.status);
  const decide = (decision: string) => async (reason: string) => {
    setR(await post<ReceiptDetail>(`/api/receipts/${r.id}/decision`, { decision, reason }));
    toast(decision === "APPROVED" ? "อนุมัติเอกสารแล้ว" : decision === "REJECTED" ? "บันทึกการไม่อนุมัติแล้ว" : "ส่งกลับให้พนักงานแก้ไขแล้ว");
  };
  return (
    <>
      <ReceiptView r={r} setR={setR} actions={open ? <>
        {r.status === "SUBMITTED" && <button className="btn" onClick={() => setAct("receive")}><Inbox size={16} />รับเอกสาร</button>}
        <button className="btn warn" onClick={() => setAct("correction")}><RotateCcw size={16} />ส่งกลับแก้ไข</button>
        <button className="btn reject" onClick={() => setAct("reject")}><XCircle size={16} />ไม่อนุมัติ</button>
        <button className="btn approve" onClick={() => setAct("approve")}><CheckCircle2 size={16} />อนุมัติ</button>
      </> : <span className="muted small">{r.decided_at ? `ตัดสินเมื่อ ${thDate(r.decided_at, true)} โดย ${r.reviewer?.full_name ?? "—"}` : ""}</span>} />
      {act === "receive" && <ConfirmModal title="รับเอกสารเข้าตรวจสอบ?" message="สถานะจะเปลี่ยนเป็น “กำลังตรวจสอบ” และพนักงานจะเห็นว่าฝ่ายบัญชีรับเรื่องแล้ว" confirmText="รับเอกสาร"
        onClose={() => setAct(null)} onConfirm={async () => { setR(await post(`/api/receipts/${r.id}/receive`)); toast("ฝ่ายบัญชีรับเอกสารแล้ว"); }} />}
      {act === "approve" && <ConfirmModal title="อนุมัติการเบิกนี้?" tone="approve" confirmText="ยืนยันอนุมัติ"
        message={<>ยอด <b>{baht(r.total_amount)} บาท</b> ของ {r.owner.full_name}{r.ai_status !== "PASS" && <div className="alert warn" style={{ marginTop: 8 }}>ผลตรวจ AI ยังไม่ผ่านทุกข้อ — ต้องระบุเหตุผลประกอบการอนุมัติ</div>}</>}
        needReason={r.ai_status !== "PASS"} reasonLabel="เหตุผลประกอบ" onClose={() => setAct(null)} onConfirm={decide("APPROVED")} />}
      {act === "reject" && <ConfirmModal title="ไม่อนุมัติเอกสารนี้?" tone="reject" confirmText="ยืนยันไม่อนุมัติ" message="พนักงานจะเห็นเหตุผลที่ระบุ" needReason
        onClose={() => setAct(null)} onConfirm={decide("REJECTED")} />}
      {act === "correction" && <ConfirmModal title="ส่งกลับให้พนักงานแก้ไข" tone="warn" confirmText="ส่งกลับ" message="ระบุสิ่งที่ต้องแก้ เพื่อให้พนักงานแก้ได้ถูกจุด" needReason
        reasonLabel="สิ่งที่ต้องแก้ไข" onClose={() => setAct(null)} onConfirm={decide("NEED_CORRECTION")} />}
    </>
  );
}

/* ================================================================ export */
export function ExportPage() {
  const toast = useToast();
  const [f, setF] = useState<Filters>({ ...EMPTY, status: "APPROVED" });
  const [busy, setBusy] = useState("");
  const run = async (kind: string, file: string) => {
    setBusy(kind);
    try { await download(`/api/export/${kind}?${qs(f)}`, file); toast(`ดาวน์โหลด ${file} แล้ว`); }
    catch (e: any) { toast(e.message, "error"); } finally { setBusy(""); }
  };
  const items: [string, string, string, JSX.Element, string][] = [
    ["excel", "expense_export.xlsx", "Excel 3 Sheet", <FileSpreadsheet size={26} color="#5DAFA3" />, "ยอดจ่ายรายคน · รายการ + GL Code · ภาษีซื้อ"],
    ["csv", "expense_export.csv", "CSV", <FileText size={26} color="#5DAFA3" />, "สำหรับนำเข้าโปรแกรมบัญชี (UTF-8)"],
    ["json", "expense_export.json", "JSON", <FileJson size={26} color="#5DAFA3" />, "สำหรับเชื่อมต่อระบบอื่นผ่าน API"],
    ["images.zip", "receipt_images.zip", "ZIP รูปใบกำกับ", <FileArchive size={26} color="#5DAFA3" />, "ไฟล์ต้นฉบับ + manifest.csv ตั้งชื่อ วันที่_รหัสพนักงาน_เลขเอกสาร"],
  ];
  return (
    <div className="stack">
      <div><h1>Export ข้อมูล</h1><div className="muted">เลือกเงื่อนไข แล้วดาวน์โหลดไฟล์ (ค่าเริ่มต้น: เฉพาะรายการที่อนุมัติแล้ว)</div></div>
      <FilterBar f={f} setF={setF} />
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
        {items.map(([k, file, label, icon, desc]) => (
          <div key={k} className="card stack" style={{ gap: 8 }}>{icon}<b>{label}</b><span className="muted small">{desc}</span>
            <button className="btn primary" disabled={!!busy} onClick={() => run(k, file)}><Download size={16} />{busy === k ? "กำลังสร้างไฟล์…" : "ดาวน์โหลด"}</button></div>
        ))}
      </div>
    </div>
  );
}

/* ================================================================ settings */
export function SettingsPage() {
  const toast = useToast();
  const [co, setCo] = useState<any>(null);
  const [cats, setCats] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[] | null>(null);
  useEffect(() => {
    api("/api/company").then((c) => setCo(c ?? { name: "", name_en: "", tax_id: "", address: "", province: "" }));
    api("/api/categories").then(setCats); api("/api/audit-logs?limit=50").then(setLogs).catch(() => setLogs([]));
  }, []);
  const saveCo = async () => {
    try { setCo(await put("/api/company", co)); toast("บันทึกข้อมูลบริษัทแล้ว — เอกสารใหม่จะตรวจกับข้อมูลนี้"); }
    catch (e: any) { toast(e.message, "error"); }
  };
  const saveGl = async (code: string, gl: string) => {
    try { setCats(await put(`/api/categories/${code}`, { gl_code: gl })); toast("บันทึก GL Code แล้ว"); }
    catch (e: any) { toast(e.message, "error"); }
  };
  return (
    <div className="stack">
      <h1>ตั้งค่า (Master Data)</h1>
      <div className="two-col">
        <div className="card stack">
          <h2>ข้อมูลบริษัท (ใช้ตรวจ E6 / R2 / R3)</h2>
          {!co ? <Loading /> : <>
            <div className="field"><label htmlFor="cn">ชื่อบริษัท</label><input id="cn" className="input" value={co.name} onChange={(e) => setCo({ ...co, name: e.target.value })} />
              <span className="help">ถ้าเว้นว่าง ระบบจะข้ามการตรวจชื่อ (R2 = ไม่เกี่ยวข้อง)</span></div>
            <div className="field"><label htmlFor="cne">ชื่อบริษัทภาษาอังกฤษ</label><input id="cne" className="input" value={co.name_en ?? ""} onChange={(e) => setCo({ ...co, name_en: e.target.value })} />
              <span className="help">ใช้ตรวจใบเสร็จที่ออกในนามบริษัทเป็นภาษาอังกฤษ (E6 / R2)</span></div>
            <div className="field"><label htmlFor="ct">เลขประจำตัวผู้เสียภาษี (13 หลัก)</label><input id="ct" className="input num" inputMode="numeric" value={co.tax_id} onChange={(e) => setCo({ ...co, tax_id: e.target.value })} /></div>
            <div className="field"><label htmlFor="ca">ที่อยู่</label><textarea id="ca" rows={2} className="input" value={co.address} onChange={(e) => setCo({ ...co, address: e.target.value })} /></div>
            <div className="field"><label htmlFor="cp">จังหวัดที่ตั้ง (ใช้ตรวจค่าที่พักต่างจังหวัด)</label><input id="cp" className="input" value={co.province} onChange={(e) => setCo({ ...co, province: e.target.value })} /></div>
            <div><button className="btn primary" onClick={saveCo}><Save size={16} />บันทึก</button></div>
          </>}
        </div>
        <div className="card stack">
          <h2>หมวดค่าใช้จ่ายและ GL Code</h2>
          <div className="help">GL Code ต้องกำหนดโดยฝ่ายบัญชี — ถ้ายังไม่กำหนด ไฟล์ Export จะแสดง “ยังไม่กำหนด” (ระบบไม่สร้างรหัสเอง)</div>
          {cats.map((c) => <GlRow key={c.code} c={c} onSave={saveGl} />)}
        </div>
      </div>
      <div className="card"><h2>Audit Log ล่าสุด</h2>
        {!logs ? <Loading /> : logs.length === 0 ? <Empty>ยังไม่มีบันทึก</Empty> : (
          <div className="table-wrap"><table className="table"><thead><tr><th>เวลา</th><th>ผู้ทำ</th><th>การกระทำ</th><th>เอกสาร</th><th>รายละเอียด</th></tr></thead>
            <tbody>{logs.map((a) => <tr key={a.id}><td className="small">{thDate(a.at, true)}</td><td>{a.actor}</td><td>{a.action}</td>
              <td>{a.entity === "receipt" && a.entity_id ? `#${a.entity_id}` : a.entity}</td>
              <td className="small" style={{ maxWidth: 420 }}><code style={{ wordBreak: "break-all" }}>{a.new ? JSON.stringify(a.new) : a.note ?? ""}</code></td></tr>)}</tbody></table></div>)}
      </div>
    </div>
  );
}

function GlRow({ c, onSave }: { c: any; onSave: (code: string, gl: string) => void }) {
  const [v, setV] = useState(c.gl_code ?? "");
  return (
    <div className="row">
      <div style={{ flex: 1, minWidth: 160 }}><b>{c.name_th}</b><div className="muted small">{c.name_en}{!c.reimbursable && " · ไม่เบิกผ่านระบบ"}</div></div>
      <input className="input" style={{ width: 140 }} placeholder="เช่น 5310-01" value={v} onChange={(e) => setV(e.target.value)} aria-label={`GL Code ${c.name_th}`} />
      <button className="btn sm" disabled={v === (c.gl_code ?? "")} onClick={() => onSave(c.code, v)}>บันทึก</button>
    </div>
  );
}
