import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  AlertCircle, BarChart3, CheckCircle2, Download, FileArchive, FileJson, FileSpreadsheet, FileText, Inbox, RotateCcw, Save, Search,
  XCircle,
} from "lucide-react";
import { api, baht, CATEGORIES, download, post, put, ReceiptDetail, ReceiptSummary, STATUS_TH, thDate, User } from "../api";
import ReceiptTable from "../components/ReceiptTable";
import { accountantNext, TaskRow } from "../components/WorkRow";
import ReceiptView from "../components/ReceiptView";
import { ConfirmModal, Empty, Loading, PageHead, useDebounced, useToast } from "../components/ui";
import { SORT_OPTIONS } from "../labels";

const STATUS_COLOR: Record<string, string> = { SUBMITTED: "#3B82C4", REVIEWING: "#7C6BD6", NEED_CORRECTION: "#E5972F", APPROVED: "#2E9E62", REJECTED: "#D6584D" };
const CAT_COLORS = ["#0B7F60", "#3B82C4", "#E5972F", "#7C6BD6", "#A4ADAB"];
const short = (v: number) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : v >= 1000 ? `${(v / 1000).toFixed(v >= 1e4 ? 0 : 1)}K` : `${Math.round(v)}`);
type KpiDef = { label: string; value: number | string; to: string; tone: string; icon: JSX.Element; hint?: string };
export function KpiTiles({ items, ready }: { items: KpiDef[]; ready: boolean }) {
  return (
    <div className="kpis">
      {items.map((k) => (
        <Link key={k.label} to={k.to} className={`kpi tone-${k.tone}`}>
          <div className="label"><span className="kpi-ic">{k.icon}</span>{k.label}</div>
          <div className="value num">{ready ? k.value : "–"}</div>{k.hint && <div className="hint">{k.hint}</div>}
        </Link>
      ))}
    </div>
  );
}
const monthTh = (ym: string) => new Date(ym + "-01T00:00:00").toLocaleDateString("th-TH", { month: "short", year: "numeric" });
const catLabel = (k: string) => CATEGORIES[k] ?? "ยังไม่เลือกหมวด";

function useEmployees() {
  const [emps, setEmps] = useState<User[]>([]);
  useEffect(() => { api<User[]>("/api/employees").then(setEmps).catch(() => {}); }, []);
  return emps;
}

type Filters = { employee_id: string; category: string; date_from: string; date_to: string; status: string };
const EMPTY: Filters = { employee_id: "", category: "", date_from: "", date_to: "", status: "" };
const qs = (f: Record<string, string>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]).toString();

function FilterBar({ f, setF, showStatus = true }: { f: Filters; setF: (f: Filters) => void; showStatus?: boolean }) {
  const emps = useEmployees();
  const quick = (days: number) => {
    const to = new Date(); const from = new Date(Date.now() - days * 864e5);
    setF({ ...f, date_from: from.toISOString().slice(0, 10), date_to: to.toISOString().slice(0, 10) });
  };
  const active = JSON.stringify(f) !== JSON.stringify({ ...EMPTY, status: f.status && !showStatus ? f.status : "" });
  return (
    <div className="card stack-sm">
      <div className="filters">
        <div className="field"><label htmlFor="fe">พนักงาน</label>
          <select id="fe" className="input" value={f.employee_id} onChange={(e) => setF({ ...f, employee_id: e.target.value })}>
            <option value="">พนักงานทั้งหมด</option>{emps.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></div>
        {showStatus && <div className="field"><label htmlFor="fs">สถานะเอกสาร</label>
          <select id="fs" className="input" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
            <option value="">ทุกสถานะ</option>{Object.entries(STATUS_TH).filter(([k]) => k !== "DRAFT").map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>}
        <div className="field"><label htmlFor="fc">หมวดค่าใช้จ่าย</label>
          <select id="fc" className="input" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })}>
            <option value="">ทุกหมวด</option>{Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
        <div className="field"><label htmlFor="ff">ตั้งแต่วันที่</label><input id="ff" type="date" className="input" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} /></div>
        <div className="field"><label htmlFor="ft">ถึงวันที่</label><input id="ft" type="date" className="input" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} /></div>
      </div>
      <div className="row tight">
        <span className="muted small">ช่วงเวลา:</span>
        <button className="chip" onClick={() => quick(0)}>วันนี้</button><button className="chip" onClick={() => quick(7)}>7 วันล่าสุด</button>
        <button className="chip" onClick={() => quick(30)}>30 วันล่าสุด</button><button className="chip" onClick={() => quick(365)}>1 ปีล่าสุด</button>
        <span className="spacer" />
        {active && <button className="btn sm ghost" onClick={() => setF({ ...EMPTY, status: !showStatus ? f.status : "" })}><RotateCcw size={14} />ล้างตัวกรอง</button>}
      </div>
    </div>
  );
}

/* ================================================================ dashboard */
function whyText(r: ReceiptSummary) {
  if (r.status === "NEED_CORRECTION") return "ส่งกลับให้พนักงานแก้ไขแล้ว รอพนักงานส่งใหม่";
  if (r.fail_count > 0) return `พบ ${r.fail_count} รายการที่ไม่ผ่านการตรวจสอบ`;
  if (r.review_count > 0) return `มี ${r.review_count} รายการที่ต้องตรวจสอบเพิ่มเติม`;
  return r.status === "REVIEWING" ? "กำลังตรวจสอบ" : "รอฝ่ายบัญชีตรวจสอบ";
}

export function AccountantDashboard() {
  const [f, setF] = useState<Filters>(EMPTY);
  const [d, setD] = useState<any>(null);
  const [queue, setQueue] = useState<ReceiptSummary[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    setErr(""); setD(null);
    api(`/api/dashboard?${qs(f)}`).then(setD).catch(() => setErr("ไม่สามารถโหลดข้อมูลภาพรวมได้ในขณะนี้ กรุณาลองอีกครั้ง"));
    const { status: _s, ...rest } = f;
    api<{ items: ReceiptSummary[] }>(`/api/receipts?${qs({ ...rest, status: "SUBMITTED,REVIEWING,NEED_CORRECTION", sort: "submitted_asc", page_size: "10" })}`)
      .then((r) => setQueue(r.items)).catch(() => setQueue([]));
  }, [f]);
  const c = d?.counts ?? {};
  const waiting = (c.SUBMITTED ?? 0) + (c.REVIEWING ?? 0);
  const kpis: KpiDef[] = [
    { label: "เอกสารทั้งหมด", value: d?.total ?? 0, to: "/a/receipts", tone: "total", icon: <FileText size={18} /> },
    { label: "รอตรวจสอบ", value: waiting, to: "/a/review", tone: "submitted", icon: <Inbox size={18} />, hint: c.REVIEWING ? `กำลังตรวจสอบ ${c.REVIEWING} ฉบับ` : undefined },
    { label: "ต้องแก้ไข", value: c.NEED_CORRECTION ?? 0, to: "/a/receipts?status=NEED_CORRECTION", tone: "correction", icon: <RotateCcw size={18} /> },
    { label: "อนุมัติแล้ว", value: c.APPROVED ?? 0, to: "/a/receipts?status=APPROVED", tone: "approved", icon: <CheckCircle2 size={18} /> },
    { label: "ไม่อนุมัติ", value: c.REJECTED ?? 0, to: "/a/receipts?status=REJECTED", tone: "rejected", icon: <XCircle size={18} /> },
  ];
  const statusParts = ["SUBMITTED", "REVIEWING", "NEED_CORRECTION", "APPROVED", "REJECTED"].filter((k) => (c[k] ?? 0) > 0)
    .map((k) => ({ key: k, name: STATUS_TH[k], value: c[k] as number }));
  const totalDocs = d?.total ?? 0;
  const cats: { category: string; amount: number; count: number }[] = (d?.by_category ?? []).slice().sort((a: any, b: any) => b.amount - a.amount);
  const maxCat = Math.max(1, ...cats.map((x) => x.amount));
  const monthly: { month: string; amount: number; count: number }[] = (d?.monthly ?? []).slice(-12);
  const thisMonth = monthly[monthly.length - 1];
  const prev = monthly[monthly.length - 2];
  const change = thisMonth && prev && prev.amount > 0 ? ((thisMonth.amount - prev.amount) / prev.amount) * 100 : null;
  const ai = d?.ai_status ?? {};
  const checkParts = [{ key: "PASS", label: "ผ่านการตรวจสอบ", color: "#2E9E62" }, { key: "REVIEW", label: "ต้องตรวจสอบเพิ่มเติม", color: "#E5972F" },
    { key: "FAIL", label: "ไม่ผ่านการตรวจสอบ", color: "#D6584D" }].map((x) => ({ ...x, value: (ai[x.key] as number) ?? 0 }));
  const aiTotal = checkParts.reduce((a, x) => a + x.value, 0);
  const grand = cats.reduce((a, x) => a + x.amount, 0);
  return (
    <div className="page">
      <PageHead title="ภาพรวม" sub="สถานการณ์เอกสารค่าใช้จ่ายที่ส่งเข้ามา" actions={<Link to="/a/review" className="btn primary"><Inbox size={16} />ไปตรวจสอบเอกสาร</Link>} />
      <FilterBar f={f} setF={setF} />
      {err && <div className="alert error" role="alert"><AlertCircle size={18} />{err}</div>}
      <KpiTiles items={kpis} ready={!!d} />
      <div className="card flush">
        <div className="card-head" style={{ padding: "20px 20px 0" }}><div><h2>รายการที่ต้องดำเนินการ</h2><div className="muted small">เรียงจากเอกสารที่ส่งมาก่อน</div></div>
          <Link to="/a/review" className="small">ดูทั้งหมด</Link></div>
        {!queue ? <div style={{ padding: 20 }}><Loading h={160} /></div> : queue.length === 0 ? (
          <Empty icon={<CheckCircle2 size={26} />}>ไม่มีเอกสารที่ต้องดำเนินการ</Empty>
        ) : queue.map((r) => (
          <TaskRow key={r.id} to={`/a/receipts/${r.id}`} title={r.seller_name ?? "ไม่พบชื่อผู้ขาย"} meta={r.owner.full_name}
            sub={`${whyText(r)} · ส่งเมื่อ ${thDate(r.submitted_at, true)}`} next={accountantNext(r)} amount={r.total_amount} />
        ))}
      </div>
      {!d ? <Loading h={260} /> : totalDocs === 0 ? <div className="card"><Empty icon={<BarChart3 size={26} />}>ยังไม่มีเอกสารตามเงื่อนไขนี้</Empty></div> : (<>
        <div className="dash-grid">
          <div className="card stack">
            <div className="card-head" style={{ marginBottom: 0 }}>
              <div><h2>ยอดเบิกรายเดือน</h2><div className="muted small">ยอดรวมของเอกสารที่ส่งเข้ามาในแต่ละเดือน (บาท)</div></div>
              {thisMonth && <div style={{ textAlign: "right" }}><div className="faint small">{monthTh(thisMonth.month)}</div>
                <div className="num" style={{ fontSize: "1.4rem", fontWeight: 700 }}>{baht(thisMonth.amount)}</div>
                {change != null && <div className={`small ${change >= 0 ? "up" : "down"}`}>{change >= 0 ? "▲" : "▼"} {Math.abs(change).toFixed(0)}% จากเดือนก่อน</div>}</div>}
            </div>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={monthly} margin={{ top: 24, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#E9F0EC" vertical={false} />
                <XAxis dataKey="month" tickFormatter={monthTh} fontSize={12} stroke="#778A86" tickLine={false} />
                <YAxis fontSize={12} stroke="#778A86" width={48} tickFormatter={short} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "#F3F7F5" }} labelFormatter={(x) => monthTh(String(x))}
                  formatter={(v: number, _n, p: any) => [`${baht(v)} บาท (${p.payload.count} ฉบับ)`, "ยอดเบิก"]} />
                <Bar dataKey="amount" radius={[6, 6, 0, 0]} maxBarSize={56}>
                  {monthly.map((m, i) => <Cell key={m.month} fill={i === monthly.length - 1 ? "#0B7F60" : "#9ED8C1"} />)}
                  <LabelList dataKey="amount" position="top" formatter={(v: number) => short(v)} fontSize={12} fill="#4F6661" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="card stack">
            <div><h2>สถานะเอกสาร</h2><div className="muted small">จำนวนเอกสารแยกตามขั้นตอน</div></div>
            <div className="donut-wrap">
              <ResponsiveContainer width="100%" height={190}>
                <PieChart><Pie data={statusParts} dataKey="value" nameKey="name" innerRadius={58} outerRadius={84} paddingAngle={2} stroke="none">
                  {statusParts.map((x) => <Cell key={x.key} fill={STATUS_COLOR[x.key]} />)}</Pie>
                  <Tooltip formatter={(v: number, n: string) => [`${v} ฉบับ`, n]} /></PieChart>
              </ResponsiveContainer>
              <div className="donut-center"><b className="num">{totalDocs}</b><span>ฉบับ</span></div>
            </div>
            <div className="legend-list">
              {statusParts.map((x) => <div key={x.key}><i style={{ background: STATUS_COLOR[x.key] }} /><span>{x.name}</span>
                <b className="num">{x.value}</b><span className="faint num">{Math.round((x.value / totalDocs) * 100)}%</span></div>)}
            </div>
          </div>
        </div>
        <div className="charts-grid">
          <div className="card stack">
            <div><h2>ค่าใช้จ่ายตามหมวด</h2><div className="muted small">ยอดรวม {baht(grand)} บาท</div></div>
            <div className="bar-list">
              {cats.map((x, i) => (
                <div key={x.category}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                    <span>{catLabel(x.category)}</span>
                    <span className="num"><b>{baht(x.amount)}</b> <span className="faint small">· {grand ? Math.round((x.amount / grand) * 100) : 0}%</span></span>
                  </div>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${(x.amount / maxCat) * 100}%`, background: CAT_COLORS[i % CAT_COLORS.length] }} /></div>
                </div>
              ))}
            </div>
          </div>
          <div className="card stack">
            <div><h2>ผลการตรวจสอบเอกสาร</h2><div className="muted small">ระบบตรวจเอกสารแล้วพบอะไรบ้าง</div></div>
            <div className="bar-list">
              {checkParts.map((x) => (
                <div key={x.key}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                    <span>{x.label}</span>
                    <span className="num"><b>{x.value}</b> ฉบับ <span className="faint small">· {aiTotal ? Math.round((x.value / aiTotal) * 100) : 0}%</span></span>
                  </div>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${aiTotal ? (x.value / aiTotal) * 100 : 0}%`, background: x.color, minWidth: x.value ? undefined : 0 }} /></div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </>)}
    </div>
  );
}

/* ================================================================ document list / review queue */
export function AccountantReceipts({ queue = false }: { queue?: boolean }) {
  const [f, setF] = useState<Filters>(() => {
    const st = new URLSearchParams(location.search).get("status") ?? "";
    return { ...EMPTY, status: queue ? "SUBMITTED,REVIEWING" : st };
  });
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [ai, setAi] = useState("");
  const [sort, setSort] = useState(queue ? "submitted_asc" : "newest");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ total: number; items: ReceiptSummary[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const size = 20;
  useEffect(() => { setPage(1); }, [f, dq, ai, sort]);
  useEffect(() => {
    setLoading(true); setErr("");
    api(`/api/receipts?${qs({ ...f, q: dq, ai_status: ai, sort, page: String(page), page_size: String(size) })}`)
      .then(setData).catch(() => setErr("ไม่สามารถโหลดรายการได้ในขณะนี้ กรุณาลองอีกครั้ง")).finally(() => setLoading(false));
  }, [f, dq, ai, sort, page]);
  const pages = data ? Math.max(1, Math.ceil(data.total / size)) : 1;
  const QUEUE_TABS: [string, string][] = [["SUBMITTED,REVIEWING", "รอตรวจสอบและกำลังตรวจสอบ"], ["NEED_CORRECTION", "รอพนักงานแก้ไข"], ["SUBMITTED,REVIEWING,NEED_CORRECTION", "ทั้งหมดที่ยังไม่เสร็จสิ้น"]];
  return (
    <div className="page">
      <PageHead title={queue ? "ตรวจสอบเอกสาร" : "รายการเอกสาร"}
        sub={queue ? "เอกสารที่รอฝ่ายบัญชี เรียงจากส่งมาก่อน คลิกแถวเพื่อตรวจสอบ" : "เอกสารทั้งหมดที่ส่งเข้ามา คลิกแถวเพื่อดูรายละเอียด"} />
      {queue && <div className="chips">{QUEUE_TABS.map(([k, l]) => <button key={k} className={`chip ${f.status === k ? "on" : ""}`} onClick={() => setF({ ...f, status: k })}>{l}</button>)}</div>}
      <FilterBar f={f} setF={setF} showStatus={!queue} />
      <div className="card">
        <div className="filters">
          <div className="field" style={{ gridColumn: "span 2" }}><label htmlFor="aq">ค้นหา</label>
            <div className="search"><Search size={16} /><input id="aq" className="input" placeholder="ค้นหาเลขที่เอกสาร ร้านค้า หรือชื่อพนักงาน" value={q} onChange={(e) => setQ(e.target.value)} /></div></div>
          <div className="field"><label htmlFor="aai">ผลการตรวจสอบ</label><select id="aai" className="input" value={ai} onChange={(e) => setAi(e.target.value)}>
            <option value="">ทุกผลการตรวจสอบ</option><option value="PASS">ผ่านการตรวจสอบ</option><option value="REVIEW">ต้องตรวจสอบเพิ่มเติม</option><option value="FAIL">ไม่ผ่านการตรวจสอบ</option></select></div>
          <div className="field"><label htmlFor="asort">เรียงตาม</label><select id="asort" className="input" value={sort} onChange={(e) => setSort(e.target.value)}>
            {SORT_OPTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        </div>
      </div>
      {err && <div className="alert error" role="alert"><AlertCircle size={18} />{err}</div>}
      <div className="card flush">
        <ReceiptTable items={data?.items ?? null} role="accountant" page={page} pages={pages} total={data?.total ?? 0} onPage={setPage} loading={loading}
          emptyText={queue ? "ไม่มีเอกสารที่รอตรวจสอบตามเงื่อนไขที่เลือก" : "ไม่พบเอกสารตามเงื่อนไขที่เลือก"} />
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
  useEffect(() => { setR(null); setErr(""); api<ReceiptDetail>(`/api/receipts/${id}`).then(setR).catch(() => setErr("ไม่พบเอกสารนี้")); }, [id]);
  if (err) return <div className="page"><div className="alert error" role="alert"><AlertCircle size={18} />{err}</div><Link to="/a/receipts" className="btn" style={{ alignSelf: "flex-start" }}>กลับไปรายการเอกสาร</Link></div>;
  if (!r) return <div className="page"><Loading h={500} /></div>;
  const open = ["SUBMITTED", "REVIEWING"].includes(r.status);
  const decide = (decision: string) => async (reason: string) => {
    setR(await post<ReceiptDetail>(`/api/receipts/${r.id}/decision`, { decision, reason }));
    toast(decision === "APPROVED" ? "อนุมัติเอกสารแล้ว" : decision === "REJECTED" ? "บันทึกการไม่อนุมัติแล้ว" : "ส่งกลับให้พนักงานแก้ไขแล้ว");
  };
  return (
    <>
      <ReceiptView r={r} setR={setR} actions={open ? <>
        {r.status === "SUBMITTED" && <button className="btn" onClick={() => setAct("receive")}><Inbox size={16} />รับเอกสารเข้าตรวจสอบ</button>}
        <button className="btn warn" onClick={() => setAct("correction")}><RotateCcw size={16} />ส่งกลับให้แก้ไข</button>
        <button className="btn reject" onClick={() => setAct("reject")}><XCircle size={16} />ไม่อนุมัติ</button>
        <button className="btn approve" onClick={() => setAct("approve")}><CheckCircle2 size={16} />อนุมัติ</button>
      </> : r.status === "APPROVED" ? <></> : <span className="muted small">{r.decided_at ? `ตัดสินเมื่อ ${thDate(r.decided_at, true)} โดย ${r.reviewer?.full_name ?? "—"}` : ""}</span>} />
      {act === "receive" && <ConfirmModal title="รับเอกสารเข้าตรวจสอบ?" message="สถานะจะเปลี่ยนเป็น “กำลังตรวจสอบ” และพนักงานจะเห็นว่าฝ่ายบัญชีรับเรื่องแล้ว" confirmText="รับเอกสาร"
        onClose={() => setAct(null)} onConfirm={async () => { setR(await post(`/api/receipts/${r.id}/receive`)); toast("รับเอกสารเข้าตรวจสอบแล้ว"); }} />}
      {act === "approve" && <ConfirmModal title="อนุมัติการเบิกนี้?" tone="approve" confirmText="ยืนยันอนุมัติ"
        message={<>ยอด <b>{baht(r.total_amount)} บาท</b> ของ {r.owner.full_name}{r.ai_status !== "PASS" && <div className="alert warn" style={{ marginTop: 8 }}><AlertCircle size={18} />เอกสารนี้ยังไม่ผ่านการตรวจสอบทุกรายการ กรุณาระบุเหตุผลประกอบการอนุมัติ</div>}</>}
        needReason={r.ai_status !== "PASS"} reasonLabel="เหตุผลประกอบการอนุมัติ" onClose={() => setAct(null)} onConfirm={decide("APPROVED")} />}
      {act === "reject" && <ConfirmModal title="ไม่อนุมัติเอกสารนี้?" tone="reject" confirmText="ยืนยันไม่อนุมัติ" message="พนักงานจะเห็นเหตุผลที่ระบุ" needReason reasonLabel="เหตุผลที่ไม่อนุมัติ"
        onClose={() => setAct(null)} onConfirm={decide("REJECTED")} />}
      {act === "correction" && <ConfirmModal title="ส่งกลับให้พนักงานแก้ไข" tone="warn" confirmText="ส่งกลับ" message="ระบุสิ่งที่ต้องแก้ไข เพื่อให้พนักงานแก้ไขได้ถูกจุด" needReason
        reasonLabel="สิ่งที่ต้องแก้ไข" onClose={() => setAct(null)} onConfirm={decide("NEED_CORRECTION")} />}
    </>
  );
}

/* ================================================================ export */
export function ExportPage() {
  const toast = useToast();
  const [f, setF] = useState<Filters>({ ...EMPTY, status: "APPROVED" });
  const [busy, setBusy] = useState("");
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => { setCount(null); api<{ total: number }>(`/api/receipts?${qs({ ...f, page_size: "1" })}`).then((r) => setCount(r.total)).catch(() => setCount(null)); }, [f]);
  const run = async (kind: string, file: string) => {
    setBusy(kind);
    try { await download(`/api/export/${kind}?${qs(f)}`, file); toast(`ดาวน์โหลดไฟล์ ${file} แล้ว`); }
    catch (e: any) { toast(e.message || "ไม่สามารถสร้างไฟล์ได้ในขณะนี้ กรุณาลองอีกครั้ง", "error"); } finally { setBusy(""); }
  };
  const items: [string, string, string, JSX.Element, string][] = [
    ["excel", "expense_export.xlsx", "รายงาน Excel", <FileSpreadsheet size={28} color="#0B7F60" />, "ยอดจ่ายรายคน รายการพร้อม GL Code และภาษีซื้อ (3 แผ่นงาน)"],
    ["csv", "expense_export.csv", "ไฟล์ CSV", <FileText size={28} color="#0B7F60" />, "สำหรับนำเข้าโปรแกรมบัญชี (UTF-8)"],
    ["json", "expense_export.json", "ไฟล์ JSON", <FileJson size={28} color="#0B7F60" />, "สำหรับเชื่อมต่อกับระบบอื่น"],
    ["images.zip", "receipt_images.zip", "ภาพเอกสารต้นฉบับ (ZIP)", <FileArchive size={28} color="#0B7F60" />, "ไฟล์ภาพต้นฉบับพร้อมรายการ ตั้งชื่อเป็น วันที่_รหัสพนักงาน_เลขที่เอกสาร"],
  ];
  return (
    <div className="page">
      <PageHead title="รายงานและส่งออก" sub="เลือกเงื่อนไข แล้วดาวน์โหลดข้อมูล ค่าเริ่มต้นคือเฉพาะเอกสารที่อนุมัติแล้ว" />
      <FilterBar f={f} setF={setF} />
      <div className="muted">{count === null ? "กำลังนับจำนวนเอกสาร…" : count === 0 ? <span className="req">ไม่มีเอกสารตามเงื่อนไขนี้ ไฟล์ที่ส่งออกจะว่างเปล่า</span> : <>จะส่งออกเอกสาร <b className="num">{count.toLocaleString("th-TH")}</b> ฉบับ</>}</div>
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))" }}>
        {items.map(([k, file, label, icon, desc]) => (
          <div key={k} className="card stack-sm">{icon}<b>{label}</b><span className="muted small" style={{ flex: 1 }}>{desc}</span>
            <button className="btn primary" disabled={!!busy || count === 0} onClick={() => run(k, file)}><Download size={16} />{busy === k ? "กำลังสร้างไฟล์…" : "ดาวน์โหลด"}</button></div>
        ))}
      </div>
    </div>
  );
}

/* ================================================================ settings (company + processing stats) */
export function SettingsPage() {
  const toast = useToast();
  const [co, setCo] = useState<any>(null);
  const [cats, setCats] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api("/api/company").then((c) => setCo(c ?? { name: "", name_en: "", tax_id: "", address: "", province: "" })).catch(() => setCo({ name: "", name_en: "", tax_id: "", address: "", province: "" }));
    api("/api/categories").then(setCats).catch(() => setCats([]));
  }, []);
  const saveGl = async (code: string, gl: string) => {
    try { setCats(await put(`/api/categories/${code}`, { gl_code: gl })); toast("บันทึกรหัสบัญชีแล้ว"); }
    catch (e: any) { toast(e.message || "ไม่สามารถบันทึกข้อมูลได้ในขณะนี้ กรุณาลองอีกครั้ง", "error"); }
  };
  const taxBad = co && co.tax_id && !/^\d{13}$/.test(String(co.tax_id));
  const saveCo = async () => {
    if (taxBad || busy) return;
    setBusy(true);
    try { setCo(await put("/api/company", co)); toast("บันทึกข้อมูลบริษัทแล้ว เอกสารที่ส่งใหม่จะตรวจสอบกับข้อมูลนี้"); }
    catch (e: any) { toast(e.message || "ไม่สามารถบันทึกข้อมูลได้ในขณะนี้ กรุณาลองอีกครั้ง", "error"); } finally { setBusy(false); }
  };
  return (
    <div className="page">
      <PageHead title="ตั้งค่าระบบ" sub="ข้อมูลบริษัทที่ใช้ตรวจสอบเอกสาร และรหัสบัญชีสำหรับไฟล์ส่งออก" />
      <div className="dash-grid">
        <div className="card stack">
          <h2>ข้อมูลบริษัท</h2>
          {!co ? <Loading /> : <>
            <div className="form-grid">
              <div className="field wide"><label htmlFor="cn">ชื่อบริษัท</label><input id="cn" className="input" value={co.name} onChange={(e) => setCo({ ...co, name: e.target.value })} />
                <span className="help">หากเว้นว่าง ระบบจะไม่ตรวจสอบชื่อผู้ซื้อในเอกสาร</span></div>
              <div className="field wide"><label htmlFor="cne">ชื่อบริษัทภาษาอังกฤษ</label><input id="cne" className="input" value={co.name_en ?? ""} onChange={(e) => setCo({ ...co, name_en: e.target.value })} />
                <span className="help">ใช้ตรวจสอบเอกสารที่ออกในนามบริษัทเป็นภาษาอังกฤษ</span></div>
              <div className="field"><label htmlFor="ct">เลขประจำตัวผู้เสียภาษี (13 หลัก)</label>
                <input id="ct" className={`input num ${taxBad ? "invalid" : ""}`} inputMode="numeric" value={co.tax_id} onChange={(e) => setCo({ ...co, tax_id: e.target.value })} />
                {taxBad && <span className="err">เลขประจำตัวผู้เสียภาษีต้องมี 13 หลัก และเป็นตัวเลขเท่านั้น</span>}</div>
              <div className="field"><label htmlFor="cp">จังหวัดที่ตั้ง</label><input id="cp" className="input" value={co.province} onChange={(e) => setCo({ ...co, province: e.target.value })} />
                <span className="help">ใช้ตรวจสอบค่าที่พักในจังหวัดเดียวกับที่ตั้งบริษัท</span></div>
              <div className="field wide"><label htmlFor="ca">ที่อยู่</label><textarea id="ca" rows={2} className="input" value={co.address} onChange={(e) => setCo({ ...co, address: e.target.value })} /></div>
            </div>
            <div><button className="btn primary" onClick={saveCo} disabled={!!taxBad || busy}><Save size={16} />บันทึกข้อมูลบริษัท</button></div>
          </>}
        </div>
        <div className="card stack">
          <div><h2>รหัสบัญชี (GL Code)</h2>
            <div className="muted small" style={{ marginTop: 4 }}>ใช้ในไฟล์ Excel ที่ส่งออก ตั้งครั้งเดียว หากยังไม่กำหนด ไฟล์จะแสดง “ยังไม่กำหนด”</div></div>
          {!cats ? <Loading /> : <div>{cats.map((c) => <GlRow key={c.code} c={c} onSave={saveGl} />)}</div>}
        </div>
      </div>
    </div>
  );
}

/* ================================================================ categories & GL */
function GlRow({ c, onSave }: { c: any; onSave: (code: string, gl: string) => void }) {
  const [v, setV] = useState(c.gl_code ?? "");
  useEffect(() => setV(c.gl_code ?? ""), [c.gl_code]);
  return (
    <div className="list-item" style={{ padding: "12px 0" }}>
      <div className="grow"><b>{CATEGORIES[c.code] ?? c.name_th}</b>{!c.reimbursable && <div className="faint small">ไม่เบิกผ่านระบบ</div>}</div>
      <input className="input" style={{ width: 160 }} placeholder="ยังไม่กำหนด" value={v} onChange={(e) => setV(e.target.value)} aria-label={`GL Code ของ${c.name_th}`} />
      <button className="btn sm primary" disabled={v === (c.gl_code ?? "")} onClick={() => onSave(c.code, v)}>บันทึก</button>
    </div>
  );
}
