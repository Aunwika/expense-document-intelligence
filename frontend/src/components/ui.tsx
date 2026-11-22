import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, CircleDashed, Clock, Loader2, MinusCircle, XCircle } from "lucide-react";
import { STATUS_TH } from "../api";

/* ---------------- badges (always icon + text, never colour alone) */
const STATUS_STYLE: Record<string, [string, JSX.Element]> = {
  DRAFT: ["b-pending", <CircleDashed size={13} />],
  SUBMITTED: ["b-proc", <Clock size={13} />],
  REVIEWING: ["b-proc", <Loader2 size={13} />],
  NEED_CORRECTION: ["b-review", <AlertCircle size={13} />],
  APPROVED: ["b-pass", <CheckCircle2 size={13} />],
  REJECTED: ["b-fail", <XCircle size={13} />],
};
export function StatusBadge({ status }: { status: string }) {
  const [cls, icon] = STATUS_STYLE[status] ?? ["b-pending", null];
  return <span className={`badge ${cls}`}>{icon}{STATUS_TH[status] ?? status}</span>;
}

const RESULT: Record<string, [string, string, JSX.Element]> = {
  PASS: ["b-pass", "ผ่าน", <CheckCircle2 size={13} />],
  FAIL: ["b-fail", "ไม่ผ่าน", <XCircle size={13} />],
  REVIEW: ["b-review", "ต้องตรวจสอบ", <AlertCircle size={13} />],
  NOT_APPLICABLE: ["b-pending", "ไม่เกี่ยวข้อง", <MinusCircle size={13} />],
  PENDING: ["b-pending", "รอประมวลผล", <Clock size={13} />],
};
export function ResultBadge({ status, prefix }: { status: string; prefix?: string }) {
  const [cls, label, icon] = RESULT[status] ?? RESULT.PENDING;
  return <span className={`badge ${cls}`}>{icon}{prefix ? `${prefix} ` : ""}{label}</span>;
}

export function ConfBadge({ value, state }: { value?: number | null; state?: string }) {
  if (state === "absent") return <span className="conf b-pending">ไม่มีในเอกสาร</span>;
  if (state === "unreadable") return <span className="conf b-review">อ่านไม่ชัด</span>;
  if (value == null) return null;
  const pct = Math.round(value * 100);
  const cls = value >= 0.9 ? "b-pass" : value >= 0.8 ? "b-proc" : "b-review";
  return <span className={`conf ${cls}`} title="ความมั่นใจของ AI">{pct}%</span>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
export function Loading({ h = 120 }: { h?: number }) {
  return <div className="skeleton" style={{ height: h }} aria-label="กำลังโหลด" />;
}

/* ---------------- modal */
export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <h2>{title}</h2>
        {children}
      </div>
    </div>
  );
}

export function ConfirmModal(props: {
  title: string; message: ReactNode; confirmText: string; tone?: "primary" | "approve" | "reject" | "warn";
  needReason?: boolean; reasonLabel?: string; onConfirm: (reason: string) => Promise<void> | void; onClose: () => void;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const go = async () => {
    if (props.needReason && !reason.trim()) { setErr("กรุณาระบุเหตุผล"); return; }
    setBusy(true); setErr("");
    try { await props.onConfirm(reason.trim()); props.onClose(); }
    catch (e: any) { setErr(e.message ?? "ทำรายการไม่สำเร็จ"); }
    finally { setBusy(false); }
  };
  return (
    <Modal title={props.title} onClose={props.onClose}>
      <div className="stack">
        <div>{props.message}</div>
        {(props.needReason || props.reasonLabel) && (
          <div className="field">
            <label htmlFor="reason">{props.reasonLabel ?? "เหตุผล"}{props.needReason ? " *" : " (ถ้ามี)"}</label>
            <textarea id="reason" className="input" rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
        )}
        {err && <div className="err">{err}</div>}
        <div className="row" style={{ justifyContent: "flex-end" }}>
          <button className="btn" onClick={props.onClose} disabled={busy}>ยกเลิก</button>
          <button className={`btn ${props.tone ?? "primary"}`} onClick={go} disabled={busy}>
            {busy && <Loader2 size={16} className="spin" />}{props.confirmText}
          </button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------------- toasts */
type Toast = { id: number; text: string; kind: "ok" | "error" };
const ToastCtx = createContext<(text: string, kind?: "ok" | "error") => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((text: string, kind: "ok" | "error" = "ok") => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, text, kind }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => <div key={t.id} className={`toast ${t.kind === "error" ? "error" : ""}`}>{t.text}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}
