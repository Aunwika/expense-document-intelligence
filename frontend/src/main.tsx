import React, { useState } from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { LogIn } from "lucide-react";
import "./styles.css";
import { login } from "./api";
import { AuthProvider, useAuth } from "./auth";
import Layout from "./components/Layout";
import { Loading, ToastProvider } from "./components/ui";
import { EmployeeHome, EmployeeReceipt, EmployeeReceipts, UploadPage } from "./pages/Employee";
import { AccountantDashboard, AccountantReceipt, AccountantReceipts, ExportPage, SettingsPage } from "./pages/Accountant";

function LoginPage() {
  const { setUser } = useAuth();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { setUser(await login(u, p)); } catch (x: any) { setErr(x.message); } finally { setBusy(false); }
  };
  return (
    <div className="login-wrap">
      <form className="card login-card stack" onSubmit={submit}>
        <div className="row" style={{ gap: 12 }}>
          <svg width="44" height="44" viewBox="0 0 32 32" aria-hidden><rect width="32" height="32" rx="9" fill="#5DAFA3" />
            <path d="M10 8h9l4 4v12H10z" fill="#fff" /><path d="M13 16h7M13 20h5" stroke="#5DAFA3" strokeWidth="2" strokeLinecap="round" /></svg>
          <div><h1 style={{ margin: 0 }}>Expense Document Intelligence</h1><div className="muted small">ระบบ AI ตรวจใบกำกับภาษีสำหรับเบิกค่าใช้จ่าย</div></div>
        </div>
        <div className="field"><label htmlFor="u">ชื่อผู้ใช้</label><input id="u" className="input" autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} required /></div>
        <div className="field"><label htmlFor="p">รหัสผ่าน</label><input id="p" type="password" className="input" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} required /></div>
        {err && <div className="alert error">{err}</div>}
        <button className="btn primary lg" disabled={busy}><LogIn size={18} />{busy ? "กำลังเข้าสู่ระบบ…" : "เข้าสู่ระบบ"}</button>
        <div className="help">บัญชีทดสอบอยู่ใน README (พนักงาน 3 คน, ฝ่ายบัญชี 1 คน)</div>
      </form>
    </div>
  );
}

function Routed() {
  const { user, ready } = useAuth();
  if (!ready) return <div style={{ padding: 40 }}><Loading h={200} /></div>;
  if (!user) return <LoginPage />;
  const home = user.role === "accountant" ? "/a" : "/e";
  return (
    <Routes>
      <Route element={<Layout />}>
        {user.role === "employee" && <>
          <Route path="/e" element={<EmployeeHome />} />
          <Route path="/e/upload" element={<UploadPage />} />
          <Route path="/e/receipts" element={<EmployeeReceipts />} />
          <Route path="/e/receipts/:id" element={<EmployeeReceipt />} />
        </>}
        {user.role === "accountant" && <>
          <Route path="/a" element={<AccountantDashboard />} />
          <Route path="/a/receipts" element={<AccountantReceipts />} />
          <Route path="/a/receipts/:id" element={<AccountantReceipt />} />
          <Route path="/a/export" element={<ExportPage />} />
          <Route path="/a/settings" element={<SettingsPage />} />
        </>}
        <Route path="*" element={<Navigate to={home} replace />} />
      </Route>
    </Routes>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routed />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
