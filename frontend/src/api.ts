// Thin API client. Token lives in sessionStorage (cleared when the tab closes).
export type Role = "employee" | "accountant";
export interface User { id: number; username: string; full_name: string; role: Role; employee_code?: string; department?: string }
export interface FieldVal { value: any; state?: string; confidence?: number; ai_value?: any; edited_by?: string }
export interface Validation { code: string; name: string; status: "PASS" | "FAIL" | "REVIEW" | "NOT_APPLICABLE"; message: string; details: any }
export interface QualityIssue { code: string; severity: "block" | "warn"; message: string; advice: string; source?: string }
export interface ReceiptSummary {
  id: number; status: string; status_th: string; ai_status: string; owner: { id: number; full_name: string };
  reviewer: { id: number; full_name: string } | null; created_at: string; submitted_at: string | null; decided_at: string | null;
  seller_name: string | null; invoice_number: string | null; invoice_date: string | null; total_amount: number | null;
  category: string | null; category_label: string | null; is_mock: boolean; fail_count: number; review_count: number;
  vat_claimable: boolean; vat_status: string | null; fine_category: string | null; fine_category_label: string | null;
}
export interface ReceiptDetail extends ReceiptSummary {
  fields: Record<string, FieldVal>; items: { description: string; amount: number | null }[]; raw_text: string | null;
  category_confidence: number | null; category_reason: string | null; category_source: string; vat_reminder: string | null;
  client_name: string | null; client_company: string | null; note: string | null;
  quality: { passed?: boolean; is_digital?: boolean; metrics?: Record<string, number>; issues?: QualityIssue[] };
  error: string | null; provider: string; model: string | null; latency_ms: number | null;
  input_tokens: number | null; output_tokens: number | null; cost_usd: number | null; duplicate_of_id: number | null;
  validations: Validation[]; image: { id: number; original_name: string; mime_type: string; size_bytes: number } | null;
  history: { from: string | null; to: string; to_th: string; note: string | null; at: string; actor: string }[];
  comments: { id: number; body: string; at: string; author: string; role: Role }[];
}

const TOKEN_KEY = "edi_token";
export const getToken = () => { try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; } };
export const setToken = (t: string | null) => {
  try { t ? sessionStorage.setItem(TOKEN_KEY, t) : sessionStorage.removeItem(TOKEN_KEY); } catch { /* storage blocked */ }
};

export class ApiError extends Error {
  status: number; reasons?: string[];
  constructor(status: number, message: string, reasons?: string[]) { super(message); this.status = status; this.reasons = reasons; }
}

function errorFrom(status: number, body: any): ApiError {
  const d = body?.detail;
  if (typeof d === "string") return new ApiError(status, d);
  if (d && typeof d === "object" && !Array.isArray(d)) return new ApiError(status, d.message ?? "เกิดข้อผิดพลาด", d.reasons);
  if (Array.isArray(d)) return new ApiError(status, "ข้อมูลไม่ถูกต้อง: " + d.map((x: any) => x.msg).join(", "));
  return new ApiError(status, status >= 500 ? "ระบบขัดข้องชั่วคราว กรุณาลองอีกครั้ง" : "ไม่สามารถดำเนินการได้ กรุณาลองอีกครั้ง");
}

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (opts.body && typeof opts.body === "string") headers["Content-Type"] = "application/json";
  let res: Response;
  try { res = await fetch(path, { ...opts, headers }); }
  catch { throw new ApiError(0, "ไม่สามารถเชื่อมต่อระบบได้ กรุณาตรวจสอบการเชื่อมต่อแล้วลองอีกครั้ง"); }
  if (res.status === 401 && path !== "/api/auth/login") { setToken(null); window.dispatchEvent(new Event("edi-logout")); }
  const ct = res.headers.get("content-type") ?? "";
  const body = ct.includes("application/json") ? await res.json().catch(() => null) : null;
  if (!res.ok) throw errorFrom(res.status, body);
  return body as T;
}

export const post = <T = any>(path: string, data?: unknown) => api<T>(path, { method: "POST", body: data === undefined ? undefined : JSON.stringify(data) });
export const patch = <T = any>(path: string, data: unknown) => api<T>(path, { method: "PATCH", body: JSON.stringify(data) });
export const put = <T = any>(path: string, data: unknown) => api<T>(path, { method: "PUT", body: JSON.stringify(data) });
export const del = <T = any>(path: string) => api<T>(path, { method: "DELETE" });

export async function login(username: string, password: string) {
  const form = new URLSearchParams({ username, password });
  const res = await fetch("/api/auth/login", { method: "POST", body: form });
  const body = await res.json().catch(() => null);
  if (!res.ok) throw errorFrom(res.status, body);
  setToken(body.access_token);
  return body.user as User;
}

/** Fetch a protected binary (image / export) and return an object URL. */
export async function blobUrl(path: string): Promise<string> {
  const res = await fetch(path, { headers: { Authorization: `Bearer ${getToken()}` } });
  if (!res.ok) throw new ApiError(res.status, "โหลดไฟล์ไม่สำเร็จ");
  return URL.createObjectURL(await res.blob());
}

export async function download(path: string, filename: string) {
  const url = await blobUrl(path);
  const a = document.createElement("a");
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Upload with progress (fetch has no upload progress). */
export function uploadWithProgress(file: Blob, name: string, onProgress: (p: number) => void): Promise<any> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/receipts");
    xhr.setRequestHeader("Authorization", `Bearer ${getToken()}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      let body: any = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* not json */ }
      xhr.status < 300 ? resolve(body) : reject(errorFrom(xhr.status, body));
    };
    xhr.onerror = () => reject(new ApiError(0, "อัปโหลดไม่สำเร็จ กรุณาตรวจสอบการเชื่อมต่ออินเทอร์เน็ตแล้วลองอีกครั้ง"));
    const fd = new FormData();
    fd.append("file", file, name);
    xhr.send(fd);
  });
}

export const baht = (n: number | null | undefined) =>
  n == null ? "—" : n.toLocaleString("th-TH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const thDate = (iso: string | null | undefined, withTime = false) => {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
  return d.toLocaleString("th-TH", withTime ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" });
};

export const FIELD_LABELS: Record<string, string> = {
  document_type: "ประเภทเอกสาร", invoice_number: "เลขที่เอกสาร", invoice_date: "วันที่ออกเอกสาร",
  seller_name: "ชื่อผู้ขาย / ร้านค้า", seller_tax_id: "เลขประจำตัวผู้เสียภาษีผู้ขาย", seller_address: "ที่อยู่ผู้ขาย",
  seller_phone: "เบอร์โทรผู้ขาย", buyer_name: "ชื่อผู้ซื้อ", buyer_tax_id: "เลขประจำตัวผู้เสียภาษีผู้ซื้อ",
  buyer_address: "ที่อยู่ผู้ซื้อ", subtotal: "ยอดก่อนภาษี", vat_amount: "ภาษีมูลค่าเพิ่ม", total_amount: "ยอดรวมสุทธิ",
  payment_status: "สถานะการชำระเงิน",
};
export const PAYMENT_STATUS: Record<string, string> = {
  paid: "ชำระแล้ว", unpaid: "ยังไม่ชำระ / ขายเชื่อ", unknown: "ไม่ระบุ",
};
export const DOC_TYPES: Record<string, string> = {
  tax_invoice_full: "ใบกำกับภาษีเต็มรูป", tax_invoice_receipt: "ใบกำกับภาษี/ใบเสร็จรับเงิน",
  tax_invoice_abbreviated: "ใบกำกับภาษีอย่างย่อ", general_receipt: "ใบเสร็จทั่วไป",
  substitute_receipt: "ใบรับรองแทนใบเสร็จ / ใบสำคัญรับเงิน", bill: "บิล / ใบแจ้งหนี้ (ยังไม่ใช่ใบเสร็จ)",
  other: "เอกสารอื่น (สลิป เมนู ใบเสนอราคา)", unknown: "ระบุไม่ได้",
};
export const CATEGORIES: Record<string, string> = {
  mobility: "ค่าเดินทาง", client_entertainment: "ค่ารับรองลูกค้า/อาหาร", accommodation: "ค่าที่พัก",
  office_comm: "ค่าสื่อสาร/สำนักงาน/ส่งพัสดุ", not_reimbursable: "ไม่อยู่ในหมวดที่เบิกได้",
};
export const STATUS_TH: Record<string, string> = {
  DRAFT: "ฉบับร่าง", SUBMITTED: "รอตรวจสอบ", REVIEWING: "กำลังตรวจสอบ", NEED_CORRECTION: "ต้องแก้ไข",
  APPROVED: "อนุมัติแล้ว", REJECTED: "ไม่อนุมัติ",
};
