import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Clock, PencilLine, FileSearch, Inbox, Loader2, MinusCircle, XCircle } from "lucide-react";
import { STATUS_TH } from "../api";
import { RESULT_LABEL } from "../labels";

/* ---------------- badges: always icon + text, never colour alone. Same colours on every screen. */
const STATUS_STYLE: Record<string, [string, JSX.Element]> = {
  DRAFT: ["b-draft", <PencilLine size={13} />],
  SUBMITTED: ["b-submitted", <Inbox size={13} />],
  REVIEWING: ["b-reviewing", <FileSearch size={13} />],
  NEED_CORRECTION: ["b-review", <AlertCircle size={13} />],
  APPROVED: ["b-pass", <CheckCircle2 size={13} />],
  REJECTED: ["b-fail", <XCircle size={13} />],
};
/** Document workflow status (draft → submitted → reviewing → approved / rejected / needs correction). */
export function StatusBadge({ status }: { status: string }) {
  const [cls, icon] = STATUS_STYLE[status] ?? ["b-pending", null];
  const label = status === "DRAFT" ? "ฉบับร่าง · ยังไม่ส่ง" : STATUS_TH[status] ?? status;
  const tip = status === "DRAFT" ? "บันทึกไว้ในระบบแล้ว แต่ยังไม่ได้ส่งให้ฝ่ายบัญชี" : undefined;
  return <span className={`badge ${cls}`} title={tip}>{icon}{label}</span>;
}

const RESULT_STYLE: Record<string, [string, JSX.Element]> = {
  PASS: ["b-pass", <CheckCircle2 size={13} />], FAIL: ["b-fail", <XCircle size={13} />],
  REVIEW: ["b-review", <AlertCircle size={13} />], NOT_APPLICABLE: ["b-pending", <MinusCircle size={13} />],
  PENDING: ["b-pending", <Clock size={13} />],
};
/** Result of the document check — a different thing from the approval status. */
export function ResultBadge({ status }: { status: string }) {
  const [cls, icon] = RESULT_STYLE[status] ?? RESULT_STYLE.PENDING;
  return <span className={`badge ${cls}`}>{icon}{RESULT_LABEL[status] ?? RESULT_LABEL.PENDING}</span>;
}

export function Empty({ children, icon, action }: { children: ReactNode; icon?: JSX.Element; action?: ReactNode }) {
  return <div className="empty"><div className="ei">{icon ?? <Inbox size={26} />}</div><div>{children}</div>{action}</div>;
}
export function Loading({ h = 120 }: { h?: number }) {
  return <div className="skeleton" style={{ height: h }} role="status" aria-label="กำลังโหลดข้อมูล" />;
}

export function PageHead({ title, sub, actions, back }: { title: string; sub?: ReactNode; actions?: ReactNode; back?: ReactNode }) {
  return (
    <div>
      {back}
      <div className="page-head">
        <div><h1>{title}</h1>{sub && <div className="sub">{sub}</div>}</div>
        {actions && <div className="row">{actions}</div>}
      </div>
    </div>
  );
}

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

/* ---------------- modal */
export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    ref.current?.querySelector<HTMLElement>("textarea, input, button.primary, button.reject, button.warn, button.approve")?.focus();
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => { window.removeEventListener("keydown", k); prev?.focus?.(); };
  }, [onClose]);
  return (
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} ref={ref}>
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
    if (busy) return;
    if (props.needReason && !reason.trim()) { setErr("กรุณาระบุเหตุผลก่อนดำเนินการต่อ"); return; }
    setBusy(true); setErr("");
    try { await props.onConfirm(reason.trim()); props.onClose(); }
    catch (e: any) { setErr(e.message ?? "ไม่สามารถดำเนินการได้ในขณะนี้ กรุณาลองอีกครั้ง"); }
    finally { setBusy(false); }
  };
  return (
    <Modal title={props.title} onClose={props.onClose}>
      <div>{props.message}</div>
      {(props.needReason || props.reasonLabel) && (
        <div className="field">
          <label htmlFor="reason">{props.reasonLabel ?? "เหตุผล"}{props.needReason ? <span className="req">*</span> : " (ไม่บังคับ)"}</label>
          <textarea id="reason" className={`input ${err && props.needReason && !reason.trim() ? "invalid" : ""}`} rows={3} value={reason}
            onChange={(e) => { setReason(e.target.value); setErr(""); }} />
        </div>
      )}
      {err && <div className="err" role="alert">{err}</div>}
      <div className="row" style={{ justifyContent: "flex-end" }}>
        <button className="btn" onClick={props.onClose} disabled={busy}>ยกเลิก</button>
        <button className={`btn ${props.tone ?? "primary"}`} onClick={go} disabled={busy}>
          {busy && <Loader2 size={16} className="spin" />}{props.confirmText}
        </button>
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
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 2600);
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
