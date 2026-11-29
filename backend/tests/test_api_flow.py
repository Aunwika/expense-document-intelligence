"""Integration tests: upload → review → submit → accountant decision → export (mock extractor)."""
import io
import zipfile

from openpyxl import load_workbook

from conftest import login, sample


def upload(client, h, path):
    with open(path, "rb") as f:
        return client.post("/api/receipts", headers=h, files={"file": (path.name, f, "image/jpeg")})


def test_login_and_roles(client):
    assert client.post("/api/auth/login", data={"username": "somying", "password": "wrong"}).status_code == 401
    emp = login(client, "somying")
    acc = login(client, "account")
    assert client.get("/api/auth/me", headers=emp).json()["role"] == "employee"
    assert client.get("/api/dashboard", headers=emp).status_code == 403          # employee blocked from accountant API
    assert client.get("/api/me/summary", headers=acc).status_code == 403         # accountant cannot upload as employee
    assert client.get("/api/receipts").status_code == 401                        # no token


def test_full_happy_path(client):
    emp, acc = login(client, "somying"), login(client, "account")
    r = upload(client, emp, sample("D001_valid"))
    body = r.json()
    assert body["accepted"] is True
    rec = body["receipt"]
    assert rec["is_mock"] is True and rec["status"] == "DRAFT"
    assert rec["ai_status"] == "PASS", rec["validations"]
    rid = rec["id"]
    # accountant cannot see drafts
    assert client.get(f"/api/receipts/{rid}", headers=acc).status_code == 404
    if rec["category"] == "client_entertainment":
        client.patch(f"/api/receipts/{rid}", headers=emp, json={"client_name": "คุณเอ", "client_company": "บริษัทบี"})
    s = client.post(f"/api/receipts/{rid}/submit", headers=emp)
    assert s.status_code == 200, s.text
    assert client.post(f"/api/receipts/{rid}/submit", headers=emp).status_code == 409   # no double submit
    assert client.patch(f"/api/receipts/{rid}", headers=emp, json={"note": "x"}).status_code == 409  # locked
    assert client.post(f"/api/receipts/{rid}/receive", headers=acc).json()["status"] == "REVIEWING"
    assert client.post(f"/api/receipts/{rid}/decision", headers=acc, json={"decision": "REJECTED"}).status_code == 422
    d = client.post(f"/api/receipts/{rid}/decision", headers=acc, json={"decision": "APPROVED"})
    assert d.status_code == 200 and d.json()["status"] == "APPROVED"
    hist = [h["to"] for h in d.json()["history"]]
    assert hist == ["DRAFT", "SUBMITTED", "REVIEWING", "APPROVED"]
    x = client.get("/api/export/excel", headers=acc)
    wb = load_workbook(io.BytesIO(x.content))
    assert wb.sheetnames == ["ยอดจ่ายรายคน", "รายการและGL", "ภาษีซื้อ"]
    z = zipfile.ZipFile(io.BytesIO(client.get("/api/export/images.zip", headers=acc).content))
    assert "manifest.csv" in z.namelist() and len(z.namelist()) == 2
    assert client.get("/api/export/csv", headers=acc).status_code == 200
    assert len(client.get("/api/export/json", headers=acc).json()) == 1
    audit = client.get(f"/api/receipts/{rid}/audit", headers=acc).json()
    assert any(a["action"] == "status_change" for a in audit)


def test_ownership_isolation(client):
    a, b = login(client, "somying"), login(client, "anan")
    rid = upload(client, a, sample("D002_valid")).json()["receipt"]["id"]
    assert client.get(f"/api/receipts/{rid}", headers=b).status_code == 404
    assert client.get(f"/api/receipts/{rid}/image", headers=b).status_code == 404
    assert client.get("/api/receipts", headers=b).json()["total"] == 0


def test_duplicate_and_fail_block_submit(client):
    emp = login(client, "somying")
    p = sample("D002_valid")
    upload(client, emp, p)
    dup = upload(client, emp, p).json()["receipt"]
    r5 = next(v for v in dup["validations"] if v["code"] == "R5")
    assert r5["status"] == "FAIL"
    s = client.post(f"/api/receipts/{dup['id']}/submit", headers=emp)
    # the reimbursement rule E8 mirrors R5 and is what blocks the claim
    assert s.status_code == 422 and any("E8" in x for x in s.json()["detail"]["reasons"])


def test_quality_gate_rejects_blurry(client):
    emp = login(client, "somying")
    r = upload(client, emp, sample("D034_valid_blurry")).json()
    assert r["accepted"] is False
    assert any(i["code"] == "blurry" for i in r["quality"]["issues"])
    assert client.get("/api/receipts", headers=emp).json()["total"] == 0


def test_human_edit_is_audited_and_revalidated(client):
    emp = login(client, "somying")
    # B33 (fictional NetLink receipt): printed 1,248.00 + 87.36 but total 1,330.00 → E5 REVIEW (misprint or misread?)
    rec = upload(client, emp, sample("B33_orig")).json()["receipt"]
    assert next(v for v in rec["validations"] if v["code"] == "E5")["status"] == "REVIEW"
    fixed = client.patch(f"/api/receipts/{rec['id']}", headers=emp, json={"fields": {"total_amount": 1335.36}}).json()
    assert next(v for v in fixed["validations"] if v["code"] == "E5")["status"] == "PASS"
    assert fixed["fields"]["total_amount"]["edited_by"] == "employee"
    assert fixed["fields"]["total_amount"]["ai_value"] == 1330.0   # AI's original kept for the accountant


def test_upload_validation(client):
    emp = login(client, "somying")
    r = client.post("/api/receipts", headers=emp, files={"file": ("x.exe", b"MZ....", "application/octet-stream")})
    assert r.status_code == 415
    r = client.post("/api/receipts", headers=emp, files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert r.status_code == 415


def test_delete_draft_keeps_ai_log(client):
    emp, acc = login(client, "somying"), login(client, "account")
    rid = upload(client, emp, sample("D001_valid")).json()["receipt"]["id"]
    r = client.delete(f"/api/receipts/{rid}", headers=emp)
    assert r.status_code == 200, r.text
    assert client.get(f"/api/receipts/{rid}", headers=emp).status_code == 404
    from sqlalchemy.orm import Session
    from app.core.db import AICallLog, get_engine
    with Session(get_engine()) as s:
        logs = s.query(AICallLog).all()
    assert logs and all(l.receipt_id is None for l in logs)   # cost/latency log kept, link removed
