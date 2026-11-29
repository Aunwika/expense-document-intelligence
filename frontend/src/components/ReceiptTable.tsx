import { useNavigate } from "react-router-dom";
import { baht, CATEGORIES, ReceiptSummary, thDate } from "../api";
import { Empty, Loading, ResultBadge, StatusBadge } from "./ui";

/** Shared document list. Approval status and check result are separate columns because they are different things. */
export default function ReceiptTable({ items, role, page, pages, total, onPage, emptyText, loading }: {
  items: ReceiptSummary[] | null; role: "employee" | "accountant"; page: number; pages: number; total: number;
  onPage: (p: number) => void; emptyText?: string; loading?: boolean;
}) {
  const nav = useNavigate();
  const base = role === "accountant" ? "/a/receipts" : "/e/receipts";
  const acc = role === "accountant";
  if (!items) return <Loading h={320} />;
  if (items.length === 0) return <Empty>{emptyText ?? "ไม่พบเอกสารตามเงื่อนไขที่เลือก"}</Empty>;
  const open = (id: number) => nav(`${base}/${id}`);
  return (
    <div style={{ opacity: loading ? 0.6 : 1, transition: "opacity .15s" }}>
      <div className="table-wrap table-only">
        <table className="table">
          <thead><tr>
            <th>เลขที่เอกสาร</th>{acc && <th>พนักงาน</th>}<th>ร้านค้า / ผู้ให้บริการ</th><th>วันที่เอกสาร</th>
            <th className="r">ยอดเงิน (บาท)</th><th>หมวดค่าใช้จ่าย</th><th>ผลการตรวจสอบ</th><th>สถานะเอกสาร</th>
          </tr></thead>
          <tbody>{items.map((r) => (
            <tr key={r.id} className="click" tabIndex={0} onClick={() => open(r.id)} onKeyDown={(e) => e.key === "Enter" && open(r.id)}>
              <td className="no-cell"><div className="main-cell ellipsis" title={r.invoice_number ?? ""}>{r.invoice_number ?? "ไม่พบเลขที่"}</div><div className="faint small">รหัสในระบบ #{r.id}</div></td>
              {acc && <td>{r.owner.full_name}<div className="faint small">ส่งเมื่อ {thDate(r.submitted_at)}</div></td>}
              <td className="shop-cell"><div className="ellipsis" title={r.seller_name ?? ""}>{r.seller_name ?? "ไม่พบชื่อผู้ขาย"}</div></td>
              <td style={{ whiteSpace: "nowrap" }}>{thDate(r.invoice_date)}</td>
              <td className="r num">{baht(r.total_amount)}</td>
              <td>{r.category ? CATEGORIES[r.category] : <span className="faint">ยังไม่เลือกหมวด</span>}</td>
              <td><ResultBadge status={r.ai_status} /></td>
              <td><StatusBadge status={r.status} /></td>
            </tr>))}</tbody>
        </table>
      </div>
      <div className="cards-list">
        {items.map((r) => (
          <div key={r.id} className="list-item click" onClick={() => open(r.id)}>
            <div className="grow">
              <div className="ellipsis" style={{ fontWeight: 600 }}>{r.seller_name ?? "ไม่พบชื่อผู้ขาย"}</div>
              <div className="faint small">{acc ? `${r.owner.full_name} · ` : ""}{r.invoice_number ?? `#${r.id}`} · {thDate(r.invoice_date)}</div>
              <div className="row tight" style={{ marginTop: 6 }}><StatusBadge status={r.status} /><ResultBadge status={r.ai_status} /></div>
            </div>
            <b className="num">{baht(r.total_amount)}</b>
          </div>
        ))}
      </div>
      <div className="pager">
        <span className="muted small">พบ {total.toLocaleString("th-TH")} รายการ · หน้า {page} จาก {pages}</span>
        <div className="row tight">
          <button className="btn sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>ก่อนหน้า</button>
          <button className="btn sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>ถัดไป</button>
        </div>
      </div>
    </div>
  );
}
