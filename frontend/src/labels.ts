/** Plain-language wording shared by every screen. Technical rule codes (E1-E8, R1-R8, S1) never reach the UI;
 *  they stay in the backend and the audit log. Results themselves are untouched. */
import type { Validation } from "./api";

export type Result = "PASS" | "REVIEW" | "FAIL" | "NOT_APPLICABLE";

export const RESULT_LABEL: Record<string, string> = {
  PASS: "ผ่านการตรวจสอบ", REVIEW: "ต้องตรวจสอบเพิ่มเติม", FAIL: "ไม่ผ่านการตรวจสอบ",
  NOT_APPLICABLE: "ไม่ต้องตรวจ", PENDING: "รอประมวลผล",
};

interface CheckInfo { title: string; field?: string; fixFail: string; fixReview: string }

/** What the user is told for each check. `field` = the input to jump to when fixing. */
const CHECKS: Record<string, CheckInfo> = {
  E1: { title: "ประเภทเอกสาร", field: "document_type",
    fixFail: "ขอใบเสร็จรับเงินหรือหลักฐานการชำระเงินจากร้านค้า แล้วอัปโหลดเอกสารใหม่",
    fixReview: "แนบหลักฐานการจ่ายเงิน เช่น ใบเสร็จหรือสลิป หรืออธิบายเหตุผลในช่องหมายเหตุ" },
  E2: { title: "ข้อมูลผู้ขายและเลขประจำตัวผู้เสียภาษี", field: "seller_name",
    fixFail: "ตรวจชื่อร้านและเลขประจำตัวผู้เสียภาษีในเอกสารต้นฉบับ หากเอกสารไม่มี ให้ติดต่อผู้ขายเพื่อขอเอกสารที่มีข้อมูลครบถ้วน",
    fixReview: "เทียบข้อมูลผู้ขายกับเอกสารต้นฉบับ แล้วแก้ให้ตรงกับเอกสาร" },
  E3: { title: "เลขที่เอกสารและวันที่ออกเอกสาร", field: "invoice_date",
    fixFail: "ตรวจวันที่และเลขที่ในเอกสารต้นฉบับ แล้วกรอกให้ครบ",
    fixReview: "เทียบวันที่และเลขที่กับเอกสารต้นฉบับ แก้ไขหากไม่ตรง หรือเขียนเหตุผลในหมายเหตุหากส่งเกินกำหนด" },
  E4: { title: "ยอดค่าใช้จ่าย", field: "total_amount",
    fixFail: "กรอกยอดรวมสุทธิให้ตรงกับเอกสารต้นฉบับ",
    fixReview: "เทียบยอดรวมสุทธิกับเอกสารต้นฉบับ" },
  E5: { title: "การตรวจสอบยอดเงินและภาษี", field: "total_amount",
    fixFail: "เทียบยอดก่อนภาษี ภาษี และยอดรวมกับเอกสารต้นฉบับ หากเอกสารพิมพ์ตัวเลขไม่ตรงกันจริง ให้ขอเอกสารใหม่จากร้านค้า",
    fixReview: "เทียบยอดก่อนภาษี ภาษี และยอดรวมกับเอกสารต้นฉบับ แก้ไขหากอ่านไม่ตรง หากเอกสารพิมพ์ผิดจริง ให้ขอเอกสารใหม่จากร้านค้า" },
  E6: { title: "ข้อมูลผู้ซื้อ", field: "buyer_name",
    fixFail: "ขอให้ร้านค้าออกเอกสารในนามบริษัทหรือผู้เบิกที่ถูกต้อง",
    fixReview: "ตรวจชื่อผู้ซื้อในเอกสาร หากออกในนามบุคคลอื่น ให้ขอออกใหม่หรือแจ้งเหตุผลในหมายเหตุ" },
  E7: { title: "หมวดค่าใช้จ่าย", field: "category",
    fixFail: "เลือกหมวดค่าใช้จ่ายให้ตรงกับการใช้งานจริง",
    fixReview: "เลือกหมวดค่าใช้จ่ายให้ตรงกับการใช้งานจริง แล้วกดบันทึก" },
  E8: { title: "การตรวจสอบเอกสารซ้ำ",
    fixFail: "ตรวจว่าเคยส่งเอกสารนี้แล้วหรือไม่ หากซ้ำ ให้ลบฉบับนี้",
    fixReview: "ตรวจว่าเคยส่งเอกสารนี้แล้วหรือไม่ หากไม่ใช่เอกสารเดียวกัน ส่งต่อได้" },
  S1: { title: "ข้อความผิดปกติในเอกสาร",
    fixFail: "เอกสารมีข้อความที่พยายามสั่งระบบ กรุณาให้ฝ่ายบัญชีตรวจสอบเอกสารต้นฉบับ",
    fixReview: "เอกสารมีข้อความผิดปกติ ฝ่ายบัญชีจะตรวจสอบเพิ่มเติม" },
};

/** Input-VAT checks shown (collapsed) under "ภาษีซื้อ". */
const VAT_CHECKS: Record<string, string> = {
  R1: "ประเภทเอกสาร (ต้องเป็นใบกำกับภาษีเต็มรูป)", R2: "ชื่อผู้ซื้อ (ต้องเป็นชื่อบริษัท)",
  R3: "เลขประจำตัวผู้เสียภาษีผู้ซื้อ", R4: "ข้อมูลครบตามที่กฎหมายกำหนด", R5: "เอกสารซ้ำ",
  R6: "การแสดงยอดภาษี", R7: "ความถูกต้องของภาษี 7%", R8: "ประเภทค่าใช้จ่ายที่ขอคืนภาษีไม่ได้",
};

export const checkTitle = (code: string, fallback: string) => CHECKS[code]?.title ?? VAT_CHECKS[code] ?? fallback.replace(/^[A-Z]\d\s*/, "");
export const checkField = (code: string) => CHECKS[code]?.field;
export const checkAdvice = (code: string, status: string) =>
  status === "FAIL" ? CHECKS[code]?.fixFail : status === "REVIEW" ? CHECKS[code]?.fixReview : undefined;

/** Wording only: the product screens say "ระบบ", never "AI". The check outcome and numbers are never changed. */
export const plain = (t?: string | null) =>
  (t ?? "").replace(/(^|[\s(])[ERSC]\d(?=\s)\s?/g, "$1").replace(/ประมวลผลด้วย\s*AI/g, "ประมวลผลเอกสาร").replace(/AI\s*แจ้ง/g, "ระบบแจ้ง").replace(/AI\s*อ่าน/g, "ระบบอ่าน").replace(/\bAI\b/g, "ระบบ")
    .replace(/โปรดเลือกหมวดเอง/g, "กรุณาเลือกหมวดค่าใช้จ่ายด้วยตนเอง").replace(/โปรดตรวจ/g, "กรุณาตรวจสอบ");

export interface Grouped { fix: Validation[]; review: Validation[]; passed: Validation[]; vat: Validation[] }
export function groupChecks(vs: Validation[]): Grouped {
  const exp = vs.filter((v) => v.code[0] === "E" || v.code[0] === "S");
  return {
    fix: exp.filter((v) => v.status === "FAIL"),
    review: exp.filter((v) => v.status === "REVIEW"),
    passed: exp.filter((v) => v.status === "PASS" || v.status === "NOT_APPLICABLE"),
    vat: vs.filter((v) => v.code[0] === "R"),
  };
}

/** Category state shown to the user: system-identified / user-chosen / saved. Uses the existing 0.45 gate, no new threshold. */
export const CATEGORY_LOW_CONF = 0.45;

export const STATUS_HINT_EMPLOYEE: Record<string, string> = {
  DRAFT: "ตรวจสอบข้อมูลให้ถูกต้อง แล้วกด “ส่งเอกสาร” เพื่อส่งให้ฝ่ายบัญชี",
  SUBMITTED: "ส่งเอกสารแล้ว รอฝ่ายบัญชีรับเรื่อง ไม่ต้องดำเนินการเพิ่ม",
  REVIEWING: "ฝ่ายบัญชีกำลังตรวจสอบเอกสารของคุณ",
  NEED_CORRECTION: "ฝ่ายบัญชีขอให้แก้ไข ดูเหตุผลด้านล่าง แก้ข้อมูลแล้วส่งเอกสารอีกครั้ง",
  APPROVED: "เอกสารนี้ได้รับการอนุมัติแล้ว",
  REJECTED: "เอกสารนี้ไม่ได้รับการอนุมัติ ดูเหตุผลด้านล่าง",
};

export const ACTION_LABEL: Record<string, string> = {
  login: "เข้าสู่ระบบ", login_failed: "เข้าสู่ระบบไม่สำเร็จ", upload: "อัปโหลดเอกสาร", upload_rejected_quality: "ภาพไม่ผ่านการตรวจคุณภาพ",
  edit_fields: "แก้ไขข้อมูลเอกสาร", edit_category: "เปลี่ยนหมวดค่าใช้จ่าย", status_change: "เปลี่ยนสถานะเอกสาร", delete_draft: "ลบฉบับร่าง",
  comment: "เพิ่มความคิดเห็น", export: "ส่งออกข้อมูล", update_company: "แก้ไขข้อมูลบริษัท", update_category: "แก้ไข GL Code",
  submit: "ส่งเอกสาร", decision: "ตัดสินเอกสาร", receive: "รับเอกสารเข้าตรวจสอบ", revalidate: "ตรวจสอบเอกสารซ้ำ",
};
export const actionLabel = (a: string) => ACTION_LABEL[a] ?? a.replace(/_/g, " ");

export const SORT_OPTIONS: [string, string][] = [
  ["newest", "สร้างล่าสุดก่อน"], ["oldest", "สร้างเก่าสุดก่อน"],
  ["submitted_desc", "วันที่ส่งเอกสาร (ใหม่ → เก่า)"], ["submitted_asc", "วันที่ส่งเอกสาร (เก่า → ใหม่)"],
  ["invoice_desc", "วันที่ออกเอกสาร (ใหม่ → เก่า)"], ["invoice_asc", "วันที่ออกเอกสาร (เก่า → ใหม่)"],
  ["amount_desc", "ยอดเงิน (มาก → น้อย)"], ["amount_asc", "ยอดเงิน (น้อย → มาก)"],
];
