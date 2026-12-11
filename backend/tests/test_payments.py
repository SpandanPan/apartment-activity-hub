from datetime import date

from app.ai.payment_parser import parse_upi_text
from tests.conftest import login

API = "/api/v1"
GPAY = """
₹2,000
Paid to
Rahul Football Academy
rahulfootball@okaxis
Completed
{d} , 6:42 pm
UPI transaction ID
434599990001
To: Rahul Football Academy
From: Puneet Sharma (HDFC Bank)
Google transaction ID
CICAgOCx9Kz1Ag
"""


def _gpay(d: date, ref="434599990001", amount="2,000"):
    return GPAY.format(d=d.strftime("%d %b %Y")).replace("434599990001", ref).replace("2,000", amount)


def test_parser_gpay():
    ex, warnings = parse_upi_text(_gpay(date(2026, 12, 10)))
    assert ex.amount == 2000 and ex.reference == "434599990001" and ex.paid_on == date(2026, 12, 10)
    assert ex.payee == "Rahul Football Academy" and ex.payee_vpa == "rahulfootball@okaxis"
    assert ex.screenshot_indicates_success is True and not warnings


def test_parser_phonepe_and_failure():
    text = "Transaction Failed\nPaid to\nPriya Nair\n₹ 2400\nUTR: 512345678901\n12/11/2026 18:02"
    ex, warnings = parse_upi_text(text)
    assert ex.amount == 2400 and ex.reference == "512345678901" and ex.paid_on == date(2026, 11, 12)
    assert ex.screenshot_indicates_success is False
    assert any("FAILED" in w for w in warnings)


def test_parser_paytm():
    ex, _ = parse_upi_text("Paid Successfully to Meera Swim School\nRs.2,500\nUPI Ref No: 612398765432\nDec 9, 2026")
    assert ex.amount == 2500 and ex.reference == "612398765432" and ex.payee == "Meera Swim School"
    assert ex.paid_on == date(2026, 12, 9)


def test_screenshot_to_verified_payment(client, parent, coach):
    today = date.today()
    r = client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": _gpay(today)})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["matched_coach_name"] == "Rahul Football Academy"
    assert body["payment"]["status"] == "reported"
    alloc = body["payment"]["allocations"]
    assert len(alloc) == 1 and alloc[0]["description"].startswith(today.strftime("%B"))
    assert "does not establish" in body["disclaimer"]

    # Not money yet: invoice still shows the full balance, with an amount awaiting verification.
    inv = next(i for i in client.get(f"{API}/invoices", headers=parent).json() if i["id"] == alloc[0]["invoice_id"])
    assert float(inv["balance"]) == 2000 and float(inv["pending_verification"]) == 2000

    pid = body["payment"]["id"]
    assert client.get(f"{API}/payments/{pid}/receipt", headers=parent).status_code == 409
    v = client.post(f"{API}/payments/{pid}/verify", headers=coach, json={"approve": True}).json()
    assert v["status"] == "verified" and v["receipt_number"].startswith("RCPT-")
    rc = client.get(f"{API}/payments/{pid}/receipt", headers=parent).json()
    assert float(rc["amount"]) == 2000 and rc["coach_name"] == "Rahul Football Academy"
    inv = next(i for i in client.get(f"{API}/invoices", headers=parent).json() if i["id"] == alloc[0]["invoice_id"])
    assert inv["payment_status"] == "paid"


def test_duplicate_reference_blocked(client, parent):
    today = date.today()
    client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": _gpay(today)})
    r = client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": _gpay(today) + "\n"})
    body = r.json()
    assert body["duplicate_of_payment_id"] and body["payment"] is None
    # Existing seeded UTR is also caught.
    r = client.post(f"{API}/payments/evidence", headers=parent,
                    data={"ocr_text": _gpay(today, ref="434512340001")}).json()
    assert r["duplicate_of_payment_id"]


def test_failed_screenshot_creates_no_payment(client, parent):
    text = _gpay(date.today()).replace("Completed", "Payment failed")
    body = client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": text}).json()
    assert body["payment"] is None and body["extracted"]["screenshot_indicates_success"] is False


def test_coach_rejects_payment(client, parent, coach):
    body = client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": _gpay(date.today())}).json()
    pid = body["payment"]["id"]
    r = client.post(f"{API}/payments/{pid}/verify", headers=coach, json={"approve": False,
                                                                        "rejection_reason": "Not in my account"})
    assert r.json()["status"] == "rejected"
    notes = client.get(f"{API}/notifications", headers=parent).json()
    assert any(n["type"] == "payment_rejected" for n in notes)


def test_partial_payments_and_overpay_guard(client, other_parent, coach):
    invs = client.get(f"{API}/invoices?open_only=true", headers=other_parent).json()
    old = min(invs, key=lambda i: i["due_date"])
    assert float(old["balance"]) == 1000  # seeded partial
    r = client.post(f"{API}/payments", headers=other_parent, json={
        "amount": 1500, "reference": "777766665555", "paid_on": str(date.today()),
        "allocations": [{"invoice_id": old["id"], "amount": 1500}]})
    assert r.status_code == 422  # exceeds the balance
    r = client.post(f"{API}/payments", headers=other_parent, json={
        "amount": 1000, "reference": "777766665555", "paid_on": str(date.today()),
        "allocations": [{"invoice_id": old["id"], "amount": 1000}]})
    assert r.status_code == 201 and r.json()["status"] == "reported"
    client.post(f"{API}/payments/{r.json()['id']}/verify", headers=coach, json={"approve": True})
    inv = next(i for i in client.get(f"{API}/invoices", headers=other_parent).json() if i["id"] == old["id"])
    assert inv["payment_status"] == "paid"


def test_coach_cash_entry_auto_verified(client, ids, coach):
    invs = client.get(f"{API}/invoices?open_only=true", headers=coach).json()
    target = invs[0]
    r = client.post(f"{API}/payments", headers=coach, json={
        "amount": float(target["balance"]), "method": "cash", "paid_on": str(date.today()),
        "allocations": [{"invoice_id": target["id"], "amount": float(target["balance"])}]})
    assert r.status_code == 201 and r.json()["status"] == "verified"


def test_parent_cannot_pay_someone_elses_invoice(client, parent, other_parent):
    kabir_inv = client.get(f"{API}/invoices?open_only=true", headers=other_parent).json()[0]
    r = client.post(f"{API}/payments", headers=parent, json={
        "amount": 100, "reference": "111122223333", "paid_on": str(date.today()),
        "allocations": [{"invoice_id": kabir_inv["id"], "amount": 100}]})
    assert r.status_code == 422


def test_other_coach_cannot_verify(client, parent):
    body = client.post(f"{API}/payments/evidence", headers=parent, data={"ocr_text": _gpay(date.today())}).json()
    priya = login(client, "priya@demo.in")
    r = client.post(f"{API}/payments/{body['payment']['id']}/verify", headers=priya, json={"approve": True})
    assert r.status_code == 404


def test_png_upload_without_ocr_engine(client, parent):
    png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
    r = client.post(f"{API}/payments/evidence", headers=parent, files={"file": ("s.png", png, "image/png")})
    assert r.status_code == 201
    body = r.json()
    assert body["evidence_id"] and body["payment"] is None
    assert any("No OCR engine" in w for w in body["warnings"])
    assert client.get(f"{API}/payments/evidence/{body['evidence_id']}/file", headers=parent).status_code == 200


def test_parser_handles_ocr_misread_rupee_symbol():
    ex, warnings = parse_upi_text("Paid to rahulfootball@okaxis\n~2,000\nCompleted\n11 Dec 2026\nUPI transaction ID\n434599991234")
    assert ex.amount == 2000 and ex.confidence["amount"] < 0.7
    assert any("without a currency symbol" in w for w in warnings)
