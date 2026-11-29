import React, { useState } from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { CheckCircle2, FileSearch, History, LogIn, ShieldCheck } from "lucide-react";
import "./styles.css";
import { login } from "./api";
import { AuthProvider, useAuth } from "./auth";
import Layout, { Logo, Wordmark } from "./components/Layout";
import { Loading, ToastProvider } from "./components/ui";
import { EmployeeHome, EmployeeReceipt, EmployeeReceipts, UploadPage } from "./pages/Employee";
import {
  AccountantDashboard, AccountantReceipt, AccountantReceipts, ExportPage, SettingsPage,
} from "./pages/Accountant";

function LoginPage() {
  const { setUser } = useAuth();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setErr("");
    try { setUser(await login(u, p)); } catch (x: any) { setErr(x.message || "ไม่สามารถเข้าสู่ระบบได้ในขณะนี้ กรุณาลองอีกครั้ง"); } finally { setBusy(false); }
  };
  return (
    <div className="login-wrap">
      <div className="login-side">
        <div className="row"><Logo full light size={44} />
          <div><Wordmark size={1.5} light /><div style={{ fontSize: ".8rem", letterSpacing: ".08em", opacity: .85 }}>Receipt &amp; Tax Invoice Verification</div></div></div>
        <div>
          <h2>จัดการเอกสารค่าใช้จ่ายขององค์กร<br />รวดเร็ว ถูกต้อง และตรวจสอบได้</h2>
          <ul>
            <li><FileSearch size={22} /><span>อัปโหลดใบเสร็จ ระบบอ่านข้อมูลและตรวจสอบให้ทันที</span></li>
            <li><CheckCircle2 size={22} /><span>บอกชัดเจนว่าเอกสารมีปัญหาอะไร และต้องแก้ไขอย่างไร</span></li>
            <li><History size={22} /><span>ฝ่ายบัญชีอนุมัติและส่งออกข้อมูล พร้อมประวัติการดำเนินการทุกขั้นตอน</span></li>
            <li><ShieldCheck size={22} /><span>ข้อมูลเอกสารถูกประมวลผลในระบบของบริษัท</span></li>
          </ul>
        </div>
        <div style={{ opacity: .8, fontSize: ".85rem" }}>InvoCheck · ระบบตรวจใบเสร็จและใบกำกับภาษีสำหรับองค์กร</div>
      </div>
      <div className="login-form-wrap">
        <form className="login-card stack" onSubmit={submit}>
          <div className="login-logo"><Logo full size={40} /><Wordmark size={1.5} /></div>
          <div><h1>เข้าสู่ระบบ</h1><div className="muted" style={{ marginTop: 4 }}>กรอกชื่อผู้ใช้และรหัสผ่านเพื่อเริ่มใช้งาน</div></div>
          <div className="field"><label htmlFor="u">ชื่อผู้ใช้</label><input id="u" className="input" autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} required /></div>
          <div className="field"><label htmlFor="p">รหัสผ่าน</label><input id="p" type="password" className="input" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} required /></div>
          {err && <div className="alert error" role="alert">{err}</div>}
          <button className="btn primary lg block" disabled={busy}><LogIn size={18} />{busy ? "กำลังเข้าสู่ระบบ…" : "เข้าสู่ระบบ"}</button>
        </form>
      </div>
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
          <Route path="/a/review" element={<AccountantReceipts queue />} />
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
