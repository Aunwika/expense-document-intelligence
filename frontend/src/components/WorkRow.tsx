import { Link } from "react-router-dom";
import { AlertCircle, ChevronRight, CircleCheck, Clock, FileSearch, PencilLine, XCircle } from "lucide-react";
import { baht, ReceiptSummary } from "../api";

type Tone = "ok" | "warn" | "err" | "info" | "draft";
const ICON: Record<Tone, JSX.Element> = {
  ok: <CircleCheck size={18} />, warn: <AlertCircle size={18} />, err: <XCircle size={18} />, info: <Clock size={18} />, draft: <PencilLine size={18} />,
};

/** What the employee should do next with a document — one clear, finished-looking label instead of a raw status. */
export function employeeNext(r: ReceiptSummary): [Tone, string] {
  if (r.status === "NEED_CORRECTION") return ["warn", "ต้องแก้ไขตามที่ฝ่ายบัญชีแจ้ง"];
  if (r.status === "DRAFT") {
    // drafts are always grey: not sent yet. The label says what to do before sending.
    if (r.ai_status === "FAIL") return ["draft", "ฉบับร่าง · ต้องแก้ไขก่อนส่ง"];
    if (r.ai_status === "REVIEW") return ["draft", "ฉบับร่าง · ตรวจข้อมูลแล้วส่ง"];
    return ["draft", "ฉบับร่าง · พร้อมส่ง"];
  }
  if (r.status === "APPROVED") return ["ok", "อนุมัติแล้ว"];
  if (r.status === "REJECTED") return ["err", "ไม่อนุมัติ"];
  if (r.status === "REVIEWING") return ["info", "ฝ่ายบัญชีกำลังตรวจสอบ"];
  return ["info", "รอฝ่ายบัญชีตรวจสอบ"];
}

export function accountantNext(r: ReceiptSummary): [Tone, string] {
  if (r.status === "NEED_CORRECTION") return ["draft", "รอพนักงานแก้ไข"];
  if (r.fail_count > 0) return ["err", "พบรายการไม่ผ่าน"];
  if (r.review_count > 0) return ["warn", "ต้องตรวจสอบเพิ่มเติม"];
  return ["ok", "ผ่านการตรวจสอบ"];
}

/** One row of a "to do" list: status icon · what · next step · amount. Fixed columns so every row lines up. */
export function TaskRow({ to, title, meta, sub, next, amount, compact }: { to: string; title: string; meta?: string; sub: string; next: [Tone, string]; amount: number | null; compact?: boolean }) {
  const [tone, label] = next;
  return (
    <Link to={to} className={`task-row ${compact ? "compact" : ""}`}>
      <span className={`task-ic ${tone}`}>{tone === "info" && label.includes("กำลัง") ? <FileSearch size={18} /> : ICON[tone]}</span>
      <span className="task-main">
        <span className="task-title ellipsis">{title}{meta && <span className="faint"> · {meta}</span>}</span>
        <span className="task-sub ellipsis">{sub}</span>
      </span>
      <span className={`task-next ${tone}`}>{label}</span>
      <span className="task-amt num">{baht(amount)}<small> บาท</small></span>
      <ChevronRight size={18} className="faint" />
    </Link>
  );
}
