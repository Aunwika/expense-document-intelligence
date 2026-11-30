"""List endpoint: search by employee name and the sort orders used by the redesigned document list."""
from conftest import login, sample
from test_api_flow import upload


def _submit(client, emp, name):
    rid = upload(client, emp, sample(name)).json()["receipt"]["id"]
    client.patch(f"/api/receipts/{rid}", headers=emp, json={"client_name": "คุณเอ", "client_company": "บริษัทบี"})
    assert client.post(f"/api/receipts/{rid}/submit", headers=emp).status_code in (200, 422)
    return rid


def test_search_by_employee_name_and_new_sorts(client):
    emp, acc = login(client, "somying"), login(client, "account")
    a = _submit(client, emp, "D001_valid")
    b = _submit(client, emp, "D002_valid")
    full = client.get("/api/receipts", headers=acc).json()
    ids = [x["id"] for x in full["items"]]
    # employee name search (accountant sees every employee's submitted documents)
    hit = client.get("/api/receipts", headers=acc, params={"q": "สมหญิง"}).json()
    assert hit["total"] == len(ids)
    assert client.get("/api/receipts", headers=acc, params={"q": "ไม่มีชื่อนี้แน่นอน"}).json()["total"] == 0
    # every sort option is accepted and returns the same documents, only reordered
    for sort in ("newest", "oldest", "amount_desc", "amount_asc", "submitted_desc", "submitted_asc", "invoice_desc", "invoice_asc"):
        r = client.get("/api/receipts", headers=acc, params={"sort": sort})
        assert r.status_code == 200, sort
        assert sorted(x["id"] for x in r.json()["items"]) == sorted(ids)
    old = [x["id"] for x in client.get("/api/receipts", headers=acc, params={"sort": "submitted_asc"}).json()["items"]]
    new = [x["id"] for x in client.get("/api/receipts", headers=acc, params={"sort": "submitted_desc"}).json()["items"]]
    assert old == new[::-1]
    assert client.get("/api/receipts", headers=acc, params={"sort": "nonsense"}).status_code == 422
    # status filter accepts a comma-separated list (used by the review queue)
    q = client.get("/api/receipts", headers=acc, params={"status": "SUBMITTED,REVIEWING"}).json()
    assert q["total"] == len(ids) and {a, b} >= set(ids)


def test_confirming_suggested_category_counts_as_a_choice(client):
    emp = login(client, "somying")
    r = upload(client, emp, sample("D001_valid")).json()["receipt"]
    assert r["category_source"] == "ai" and r["category"]
    after = client.patch(f"/api/receipts/{r['id']}", headers=emp, json={"category": r["category"]}).json()
    assert after["category"] == r["category"] and after["category_source"] == "employee"
