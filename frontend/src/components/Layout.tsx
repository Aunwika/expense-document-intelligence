import { ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { BarChart3, Download, FileText, FlaskConical, History, Home, LogOut, Settings, Upload } from "lucide-react";
import { useAuth } from "../auth";

const EMP = [
  { to: "/e", label: "หน้าหลัก", icon: <Home size={19} />, end: true },
  { to: "/e/upload", label: "อัปโหลด", icon: <Upload size={19} /> },
  { to: "/e/receipts", label: "ประวัติ/สถานะ", icon: <History size={19} /> },
];
const ACC = [
  { to: "/a", label: "Dashboard", icon: <BarChart3 size={19} />, end: true },
  { to: "/a/receipts", label: "รายการเอกสาร", icon: <FileText size={19} /> },
  { to: "/a/export", label: "Export", icon: <Download size={19} /> },
  { to: "/a/settings", label: "ตั้งค่า", icon: <Settings size={19} /> },
];

function Logo() {
  return (
    <svg width="34" height="34" viewBox="0 0 32 32" aria-hidden><rect width="32" height="32" rx="9" fill="#5DAFA3" />
      <path d="M10 8h9l4 4v12H10z" fill="#fff" /><path d="M13 16h7M13 20h5" stroke="#5DAFA3" strokeWidth="2" strokeLinecap="round" /></svg>
  );
}

export function MockBanner() {
  const { info } = useAuth();
  if (!info?.is_mock) return null;
  return (
    <div className="mock-banner"><FlaskConical size={16} />
      MOCK MODE — ระบบไม่ได้เรียก AI จริง ผลการอ่านเป็นข้อมูลจำลองเพื่อทดสอบหน้าจอเท่านั้น (ตั้งค่า EXTRACTOR=ollama เพื่อใช้ AI บนเครื่อง — ฟรี)
    </div>
  );
}

export default function Layout({ children }: { children?: ReactNode }) {
  const { user, logout } = useAuth();
  const items = user?.role === "accountant" ? ACC : EMP;
  const initial = user?.full_name?.[0] ?? "?";
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><Logo /><div><b>Expense Document Intelligence</b><small>ระบบตรวจใบกำกับภาษี</small></div></div>
        <nav className="nav">
          {items.map((i) => <NavLink key={i.to} to={i.to} end={i.end}>{i.icon}{i.label}</NavLink>)}
        </nav>
        <div className="profile">
          <div className="avatar">{initial}</div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="ellipsis" style={{ fontWeight: 600 }}>{user?.full_name}</div>
            <div className="muted small">{user?.role === "accountant" ? "ฝ่ายบัญชี" : `พนักงาน · ${user?.employee_code ?? ""}`}</div>
          </div>
          <button className="btn ghost icon-btn" onClick={logout} title="ออกจากระบบ" aria-label="ออกจากระบบ"><LogOut size={18} /></button>
        </div>
      </aside>
      <header className="topbar">
        <Logo /><b style={{ flex: 1 }}>Expense DI</b>
        <span className="muted small ellipsis" style={{ maxWidth: 140 }}>{user?.full_name}</span>
        <button className="btn ghost icon-btn" onClick={logout} aria-label="ออกจากระบบ"><LogOut size={18} /></button>
      </header>
      <main className="main">
        <MockBanner />
        {children ?? <Outlet />}
      </main>
      <nav className="bottomnav">
        {items.map((i) => <NavLink key={i.to} to={i.to} end={i.end}>{i.icon}<span>{i.label}</span></NavLink>)}
      </nav>
    </div>
  );
}
