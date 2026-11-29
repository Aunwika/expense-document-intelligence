import { ReactNode, useEffect, useId, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BarChart3, ClipboardCheck, Download, FileText, FlaskConical, FolderOpen, Home, LogOut, Menu, Settings, Upload, X,
} from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";

type Item = { to: string; label: string; short?: string; icon: JSX.Element; end?: boolean; group?: string; countKey?: string; primary?: boolean };

const EMP: Item[] = [
  { to: "/e", label: "หน้าหลัก", icon: <Home size={19} />, end: true, primary: true },
  { to: "/e/upload", label: "ส่งเอกสารค่าใช้จ่าย", short: "ส่งเอกสาร", icon: <Upload size={19} />, primary: true },
  { to: "/e/receipts", label: "เอกสารของฉัน", icon: <FolderOpen size={19} />, primary: true },
];
const ACC: Item[] = [
  { to: "/a", label: "ภาพรวม", icon: <BarChart3 size={19} />, end: true, group: "งานประจำวัน", primary: true },
  { to: "/a/review", label: "ตรวจสอบเอกสาร", short: "ตรวจสอบ", icon: <ClipboardCheck size={19} />, countKey: "pending", primary: true },
  { to: "/a/receipts", label: "รายการเอกสาร", short: "รายการ", icon: <FileText size={19} />, primary: true },
  { to: "/a/export", label: "รายงานและส่งออก", icon: <Download size={19} />, group: "รายงานและตั้งค่า" },
  { to: "/a/settings", label: "ตั้งค่าระบบ", icon: <Settings size={19} /> },
];

/** InvoCheck mark: document outline + check (brand/invocheck-mark.svg). */
export function Logo({ size = 36, full = false, light = false }: { size?: number; full?: boolean; light?: boolean }) {
  // unique gradient ids: a hidden copy (e.g. the sidebar on mobile) must not own the gradient other copies use
  const id = useId().replace(/:/g, "");
  return (
    <svg width={full ? size * 82 / 64 : size} height={size} viewBox={full ? "-18 0 82 64" : "0 0 64 64"} aria-hidden>
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={light ? "#FFFFFF" : "#2CC08A"} /><stop offset="1" stopColor={light ? "#D3F5E6" : "#0B7F60"} /></linearGradient>
        <linearGradient id={`k${id}`} x1="0" y1="1" x2="1" y2="0"><stop offset="0" stopColor={light ? "#9BE8C6" : "#0E5E4B"} /><stop offset="1" stopColor={light ? "#C8F5E1" : "#22B07D"} /></linearGradient>
      </defs>
      {full && <g stroke={light ? "rgba(255,255,255,.55)" : "#8EDBBE"} strokeWidth="5" strokeLinecap="round"><path d="M-16 28h12M-18 36h14M-16 44h12" /></g>}
      <path d="M39 8H19a11 11 0 0 0-11 11v26a11 11 0 0 0 11 11h24a11 11 0 0 0 11-11v-7" fill="none" stroke={`url(#g${id})`} strokeWidth="7" strokeLinecap="round" />
      <path d="M44 4.5 57.5 18H49a5 5 0 0 1-5-5z" fill={`url(#g${id})`} />
      <path d="M21 33.5 30 42.5 58 15" fill="none" stroke={`url(#k${id})`} strokeWidth="7.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Wordmark({ size = 1.3, light = false }: { size?: number; light?: boolean }) {
  return <b className={`wordmark ${light ? "light" : ""}`} style={{ fontSize: `${size}rem` }}><span className="invo">Invo</span><span className="chk">Check</span></b>;
}

export function MockBanner() {
  const { info } = useAuth();
  if (!info?.is_mock) return null;
  return (
    <div className="mock-banner"><FlaskConical size={16} />
      โหมดทดสอบ: ข้อมูลที่อ่านจากเอกสารเป็นข้อมูลจำลอง ไม่ใช่ผลจากการอ่านเอกสารจริง
    </div>
  );
}

export default function Layout({ children }: { children?: ReactNode }) {
  const { user, logout } = useAuth();
  const loc = useLocation();
  const items = user?.role === "accountant" ? ACC : EMP;
  const initial = user?.full_name?.[0] ?? "?";
  const [menu, setMenu] = useState(false);
  const [pending, setPending] = useState(0);
  useEffect(() => setMenu(false), [loc.pathname]);
  useEffect(() => {
    if (user?.role !== "accountant") return;
    api<{ total: number }>("/api/receipts?status=SUBMITTED,REVIEWING&page_size=1").then((r) => setPending(r.total)).catch(() => {});
  }, [user, loc.pathname]);
  const count = (i: Item) => (i.countKey === "pending" && pending > 0 ? pending : 0);
  const roleText = user?.role === "accountant" ? "ฝ่ายบัญชี" : `พนักงาน${user?.employee_code ? ` · ${user.employee_code}` : ""}`;
  const link = (i: Item) => (
    <NavLink key={i.to} to={i.to} end={i.end} title={i.label}>{i.icon}<span className="t">{i.label}</span>
      {count(i) > 0 && <span className="count">{count(i)}</span>}</NavLink>
  );
  return (
    <div className="app">
      <aside className="sidebar" aria-label="เมนูหลัก">
        <div className="brand"><Logo full size={34} /><div><Wordmark /><small>ระบบตรวจใบเสร็จและใบกำกับภาษี</small></div></div>
        <nav className="nav">
          {items.map((i, idx) => (
            <span key={i.to} style={{ display: "contents" }}>
              {i.group && <div className="nav-label">{i.group}</div>}
              {idx === 0 && !i.group && <div className="nav-label">เมนู</div>}
              {link(i)}
            </span>
          ))}
        </nav>
        <div className="profile">
          <div className="avatar">{initial}</div>
          <div className="who" style={{ flex: 1, minWidth: 0 }}>
            <div className="ellipsis" style={{ fontWeight: 600 }}>{user?.full_name}</div>
            <div className="faint small">{roleText}</div>
          </div>
          <button className="btn ghost icon-btn" onClick={logout} title="ออกจากระบบ" aria-label="ออกจากระบบ"><LogOut size={18} /></button>
        </div>
      </aside>
      <header className="topbar">
        <Logo full size={28} /><span style={{ flex: 1 }}><Wordmark size={1.1} /></span>
        <span className="muted small ellipsis" style={{ maxWidth: 120 }}>{user?.full_name}</span>
      </header>
      <main className="main">
        <MockBanner />
        {children ?? <Outlet />}
      </main>
      <nav className="bottomnav" aria-label="เมนูหลัก">
        {items.filter((i) => i.primary).map((i) => (
          <NavLink key={i.to} to={i.to} end={i.end}>{i.icon}<span>{i.short ?? i.label}</span></NavLink>
        ))}
        <button onClick={() => setMenu(true)} aria-label="เมนูเพิ่มเติม"><Menu size={19} /><span>เมนู</span></button>
      </nav>
      {menu && <>
        <div className="sheet-bg" onClick={() => setMenu(false)} />
        <div className="sheet" role="dialog" aria-label="เมนูทั้งหมด">
          <div className="row" style={{ justifyContent: "space-between", padding: "0 4px 8px" }}>
            <div><b>{user?.full_name}</b><div className="faint small">{roleText}</div></div>
            <button onClick={() => setMenu(false)} aria-label="ปิดเมนู" style={{ width: 40 }}><X size={20} /></button>
          </div>
          {items.map((i) => <NavLink key={i.to} to={i.to} end={i.end}>{i.icon}{i.label}</NavLink>)}
          <button onClick={logout}><LogOut size={19} />ออกจากระบบ</button>
        </div>
      </>}
    </div>
  );
}
