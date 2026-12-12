from datetime import date, timedelta

from tests.conftest import login

API = "/api/v1"


def test_register_login_me(client):
    r = client.post(f"{API}/auth/register", json={"email": "new@x.in", "password": "secret123",
                                                  "full_name": "New Parent"})
    assert r.status_code == 201 and r.json()["roles"] == ["parent"]
    h = login(client, "new@x.in", "secret123")
    assert client.get(f"{API}/auth/me", headers=h).json()["email"] == "new@x.in"


def test_cannot_self_register_as_admin(client):
    r = client.post(f"{API}/auth/register", json={"email": "evil@x.in", "password": "secret123",
                                                  "full_name": "E", "roles": ["platform_admin"]})
    assert r.status_code == 403


def test_parent_isolation(client, ids, parent, other_parent):
    assert client.get(f"{API}/children/{ids['aarav_id']}", headers=parent).status_code == 200
    assert client.get(f"{API}/children/{ids['aarav_id']}", headers=other_parent).status_code == 404
    names = {c["full_name"] for c in client.get(f"{API}/children", headers=other_parent).json()}
    assert names == {"Kabir Iyer"}


def test_coach_can_view_enrolled_child_only(client, ids):
    rahul = login(client, "rahul@demo.in")
    priya = login(client, "priya@demo.in")
    assert client.get(f"{API}/children/{ids['kabir_id']}", headers=rahul).status_code == 200
    assert client.get(f"{API}/children/{ids['kabir_id']}", headers=priya).status_code == 404


def test_family_dashboard(client, parent):
    d = client.get(f"{API}/family/dashboard", headers=parent).json()
    assert d["greeting_name"] == "Puneet"
    assert {c["name"] for c in d["children"]} == {"Aarav Sharma", "Diya Sharma"}
    assert float(d["totals"]["pending_amount"]) == 4500.0  # Dec football 2000 + swim renewal 2500
    assert d["announcements"][0]["title"].startswith("Inter-apartment")


def test_cancelled_class_not_deducted_and_notifies(client, ids, coach, parent):
    today = date.today()
    s = client.post(f"{API}/classes", headers=coach, json={"batch_id": ids["football_batch_id"],
                                                           "session_date": str(today)}).json()
    r = client.patch(f"{API}/classes/{s['id']}", headers=coach, json={"cancel": True, "cancellation_reason": "Rain"})
    assert r.json()["status"] == "cancelled"
    notes = client.get(f"{API}/notifications", headers=parent).json()
    assert any(n["type"] == "class_cancelled" for n in notes)
    r = client.post(f"{API}/classes/{s['id']}/attendance", headers=coach, json={"default_status": "present"})
    assert r.status_code == 409


def test_attendance_marking_and_package_consumption(client, ids):
    meera = login(client, "meera@demo.in")
    parent = login(client, "puneet@demo.in")
    dash = client.get(f"{API}/children/{ids['aarav_id']}/dashboard", headers=parent).json()
    swim = next(a for a in dash["activities"] if a["activity"] == "Swimming")
    before = swim["remaining"]
    assert swim["remaining_basis"] == "package" and swim["credits_purchased"] == 20

    batches = client.get(f"{API}/batches", headers=meera).json()
    s = client.post(f"{API}/classes", headers=meera, json={"batch_id": batches[0]["id"],
                                                           "session_date": str(date.today())}).json()
    r = client.post(f"{API}/classes/{s['id']}/attendance", headers=meera, json={"default_status": "present"})
    assert r.status_code == 200 and r.json()[0]["status"] == "present"
    after = next(a for a in client.get(f"{API}/children/{ids['aarav_id']}/dashboard", headers=parent)
                 .json()["activities"] if a["activity"] == "Swimming")["remaining"]
    assert after == before - 1


def test_excused_absence_does_not_consume(client, ids):
    meera = login(client, "meera@demo.in")
    parent = login(client, "puneet@demo.in")
    batch_id = client.get(f"{API}/batches", headers=meera).json()[0]["id"]
    students = client.get(f"{API}/batches/{batch_id}/students", headers=meera).json()
    before = client.get(f"{API}/children/{ids['aarav_id']}/dashboard", headers=parent).json()
    rem = lambda d: next(a for a in d["activities"] if a["activity"] == "Swimming")["remaining"]  # noqa: E731
    s = client.post(f"{API}/classes", headers=meera, json={"batch_id": batch_id,
                                                           "session_date": str(date.today())}).json()
    client.post(f"{API}/classes/{s['id']}/attendance", headers=meera, json={
        "records": [{"enrollment_id": students[0]["enrollment_id"], "status": "excused"}]})
    after = client.get(f"{API}/children/{ids['aarav_id']}/dashboard", headers=parent).json()
    assert rem(after) == rem(before)


def test_attendance_correction_flow(client, ids, parent):
    rows = client.get(f"{API}/children/{ids['aarav_id']}/attendance", headers=parent).json()
    rec = next(r for r in rows if not r.get("summary") and r["attendance"] == "absent")
    r = client.post(f"{API}/attendance/{rec['attendance_id']}/corrections", headers=parent,
                    json={"requested_status": "present", "reason": "He was there, I dropped him"})
    assert r.status_code == 201
    coach_h = login(client, "rahul@demo.in" if rec["activity"] == "Football" else "meera@demo.in")
    open_ = client.get(f"{API}/attendance/corrections", headers=coach_h).json()
    assert len(open_) == 1
    r = client.post(f"{API}/attendance/corrections/{open_[0]['id']}/resolve", headers=coach_h,
                    json={"accept": True, "note": "Sorry, my mistake"})
    assert r.json()["status"] == "accepted"
    rows = client.get(f"{API}/children/{ids['aarav_id']}/attendance", headers=parent).json()
    assert next(x for x in rows if x.get("attendance_id") == rec["attendance_id"])["attendance"] == "present"


def test_generate_sessions_skips_existing(client, ids, coach):
    today = date.today()
    body = {"batch_id": ids["football_batch_id"], "from_date": str(today + timedelta(days=30)),
            "to_date": str(today + timedelta(days=44))}
    first = client.post(f"{API}/classes/generate", headers=coach, json=body).json()
    second = client.post(f"{API}/classes/generate", headers=coach, json=body).json()
    span = [today + timedelta(days=d) for d in range(30, 45)]
    assert len(first) == sum(1 for d in span if d.weekday() in (0, 2, 4)) and second == []


def test_announcement_reaches_parents(client, ids, coach, other_parent):
    r = client.post(f"{API}/announcements", headers=coach, json={"batch_id": ids["football_batch_id"],
                                                                "title": "No class Friday", "body": "Diwali"})
    assert r.status_code == 201
    assert any(a["title"] == "No class Friday" for a in client.get(f"{API}/announcements", headers=other_parent).json())


def test_family_dashboard_per_child_totals(client, ids, parent):
    d = client.get(f"{API}/family/dashboard", headers=parent).json()
    kids = {c["name"]: c for c in d["children"]}
    aarav, diya = kids["Aarav Sharma"]["totals"], kids["Diya Sharma"]["totals"]
    for k in ("attended_this_month", "remaining", "upcoming_7_days"):
        assert aarav[k] + diya[k] == d["totals"][k]
    assert float(aarav["pending_amount"]) == 4500 and float(diya["pending_amount"]) == 0
    assert kids["Diya Sharma"]["next_due"] is None and kids["Aarav Sharma"]["next_due"]["child_name"] == "Aarav Sharma"
    assert all("child_id" in u for u in d["upcoming_classes"])
