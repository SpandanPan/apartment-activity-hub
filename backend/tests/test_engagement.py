from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.database import SessionLocal
from app.models import Batch, ClassSession, Invoice, OutboundMessage
from app.services.reminders import run
from tests.conftest import login

API = "/api/v1"


def test_absence_notice_excused_and_coach_notified(client, ids, parent):
    sched = client.get(f"{API}/family/schedule", headers=parent).json()
    fb = next(s for s in sched if s["activity"] == "Football" and s["status"] == "scheduled")
    r = client.post(f"{API}/children/{fb['child_id']}/absence", headers=parent,
                    json={"session_id": fb["session_id"], "reason": "Fever"})
    assert r.status_code == 201
    again = next(s for s in client.get(f"{API}/family/schedule", headers=parent).json() if s["session_id"] == fb["session_id"])
    assert again["absence"] == "Parent: Fever"
    coach = login(client, "rahul@demo.in")
    notes = client.get(f"{API}/notifications", headers=coach).json()
    assert any(n["title"] == "Absence notice" and "Fever" in n["body"] for n in notes)
    # coach sees it pre-marked; saving with "everyone present" for others keeps it excused
    marks = client.get(f"{API}/classes/{fb['session_id']}/attendance", headers=coach).json()
    assert marks[0]["status"] == "excused"
    # parent can withdraw it
    client.delete(f"{API}/children/{fb['child_id']}/absence/{fb['session_id']}", headers=parent)
    again = next(s for s in client.get(f"{API}/family/schedule", headers=parent).json() if s["session_id"] == fb["session_id"])
    assert again["absence"] is None
    # other parents can't
    other = login(client, "vikram@demo.in")
    assert client.post(f"{API}/children/{fb['child_id']}/absence", headers=other,
                       json={"session_id": fb["session_id"]}).status_code == 404


def test_upi_pay_link(client, parent, other_parent):
    inv = next(i for i in client.get(f"{API}/invoices?open_only=true", headers=parent).json() if i["activity"] == "Football")
    r = client.get(f"{API}/invoices/{inv['id']}/pay", headers=parent).json()
    assert r["upi_url"].startswith("upi://pay?pa=rahulfootball%40okaxis") and "am=2000.00" in r["upi_url"]
    assert r["qr_svg"].startswith("<svg")
    assert client.get(f"{API}/invoices/{inv['id']}/pay", headers=other_parent).status_code == 404


def test_invite_link_join(client, ids, coach):
    code = client.post(f"{API}/batches/{ids['football_batch_id']}/invite", headers=coach).json()["code"]
    assert client.post(f"{API}/batches/{ids['football_batch_id']}/invite", headers=coach).json()["code"] == code
    info = client.get(f"{API}/invites/{code}").json()  # public
    assert info["activity"] == "Football" and info["coach"] == "Rahul Football Academy"
    client.post(f"{API}/auth/register", json={"email": "n@x.in", "password": "secret123", "full_name": "New Mom"})
    h = login(client, "n@x.in", "secret123")
    kid = client.post(f"{API}/children", headers=h, json={"full_name": "Tia M"}).json()
    r = client.post(f"{API}/invites/{code}/join", headers=h, json={"child_id": kid["id"]})
    assert r.status_code == 201 and r.json()["status"] == "active"
    assert client.post(f"{API}/invites/{code}/join", headers=h, json={"child_id": kid["id"]}).status_code == 409
    assert any(c["member"] for c in client.get(f"{API}/family/communities", headers=h).json())
    assert client.get(f"{API}/invites/nope").status_code == 404


def test_whatsapp_reminders_dedupe_and_optout(client, ids, parent):
    tz = ZoneInfo("Asia/Kolkata")
    now = datetime.now(tz).replace(hour=15, minute=30, second=0, microsecond=0)
    with SessionLocal() as db:
        b = db.get(Batch, ids["football_batch_id"])
        db.add(ClassSession(batch_id=b.id, session_date=now.date(), start_time=b.start_time, end_time=b.end_time))
        inv = db.query(Invoice).filter(Invoice.child_id == ids["aarav_id"], Invoice.description.like("%fee")).order_by(Invoice.due_date.desc()).first()
        inv.due_date = now.date() + timedelta(days=1)
        db.commit()
        first = run(db, now)
        second = run(db, now)
        assert first["queued"]["class_today"] >= 2 and first["queued"]["fees"] >= 1 and first["sent"] >= 3
        assert second["queued"] == {"class_today": 0, "fees": 0}
    mine = client.get(f"{API}/me/whatsapp", headers=parent).json()
    assert {"class_today", "fee_due"} <= {m["kind"] for m in mine}
    assert any("today at 5 PM" in m["body"] for m in mine)
    # opt out -> skipped
    client.patch(f"{API}/auth/me", headers=parent, json={"whatsapp_opt_in": False})
    coach = login(client, "rahul@demo.in")
    client.post(f"{API}/announcements", headers=coach, json={"batch_id": ids["football_batch_id"], "title": "Hi", "body": "Hello"})
    ann = [m for m in client.get(f"{API}/me/whatsapp", headers=parent).json() if m["kind"] == "announcement"]
    assert ann and ann[0]["status"] == "skipped"
    admin = login(client, "admin@demo.in")
    assert client.get(f"{API}/admin/outbox", headers=admin).json()


def test_meta_exposes_support_email(client):
    r = client.get("/api/v1/meta")
    assert r.status_code == 200
    assert "@" in r.json()["support_email"]
