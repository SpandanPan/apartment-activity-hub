from datetime import date, timedelta

from tests.conftest import login

API = "/api/v1"


def _comm(client, h, name):
    return next(c["id"] for c in client.get(f"{API}/admin/communities", headers=h).json() if c["name"] == name)


def test_society_admin_overview_members_coaches(client):
    admin = login(client, "society@demo.in")
    cid = _comm(client, admin, "Prestige Lakeside")
    ov = client.get(f"{API}/communities/{cid}/overview", headers=admin).json()
    assert ov["coaches_approved"] >= 3 and ov["batches"] >= 4
    members = client.get(f"{API}/communities/{cid}/members", headers=admin).json()
    assert any(m["full_name"] == "Puneet Sharma" for m in members)
    coaches = client.get(f"{API}/communities/{cid}/coaches", headers=admin).json()
    assert {"Rahul Football Academy", "Meera Swim School"} <= {c["display_name"] for c in coaches}
    # society admin cannot see another society
    other = client.get(f"{API}/auth/communities").json()
    brigade = next(c["id"] for c in other if c["name"] == "Brigade Meadows")
    assert client.get(f"{API}/communities/{brigade}/members", headers=admin).status_code == 403


def test_admin_adds_member_by_mobile_and_associates_coach(client):
    admin = login(client, "society@demo.in")
    cid = _comm(client, admin, "Prestige Lakeside")
    r = client.post(f"{API}/communities/{cid}/members", headers=admin,
                    json={"phone": "9898989898", "full_name": "New Resident", "unit_number": "B-1204", "role": "parent"})
    assert r.status_code == 201 and r.json()["invited"] is True
    assert client.post(f"{API}/communities/{cid}/members", headers=admin,
                       json={"phone": "9797979797"}).status_code == 422  # name needed to invite
    # a coach that signed up elsewhere is associated directly
    client.post(f"{API}/auth/register", json={"email": "c@x.in", "password": "secret123", "full_name": "Coach C",
                                              "roles": ["coach"]})
    c = login(client, "c@x.in", "secret123")
    client.post(f"{API}/coaches", headers=c, json={"display_name": "C Yoga"})
    client.post(f"{API}/communities/{cid}/members", headers=admin, json={"email": "c@x.in", "role": "coach"})
    mine = client.get(f"{API}/coaches/me/communities", headers=c).json()
    assert mine[0]["approval_status"] == "approved"


def test_admin_approves_pending_coach_with_separate_checks(client):
    admin = login(client, "society@demo.in")
    cid = _comm(client, admin, "Prestige Lakeside")
    client.post(f"{API}/auth/register", json={"email": "d@x.in", "password": "secret123", "full_name": "Coach D",
                                              "roles": ["coach"], "community_id": cid})
    d = login(client, "d@x.in", "secret123")
    coach = client.post(f"{API}/coaches", headers=d, json={"display_name": "D Music", "community_ids": [cid]}).json()
    assert client.get(f"{API}/coaches/me/dashboard", headers=d).status_code == 403
    pending = [c for c in client.get(f"{API}/communities/{cid}/coaches", headers=admin).json() if c["status"] == "pending"]
    assert pending[0]["id"] == coach["id"]
    r = client.post(f"{API}/communities/{cid}/coaches/{coach['id']}/approval", headers=admin,
                    json={"approval_status": "approved", "identity_verification": "verified"})
    assert r.json()["identity_verification"] == "verified" and r.json()["background_check"] == "not_started"
    assert client.get(f"{API}/coaches/me/dashboard", headers=d).status_code == 200


def test_platform_admin_creates_society(client):
    pa = login(client, "admin@demo.in")
    r = client.post(f"{API}/communities", headers=pa, json={"name": "Godrej Woods", "city": "Pune"})
    assert r.status_code == 201
    society = login(client, "society@demo.in")
    assert client.post(f"{API}/communities", headers=society, json={"name": "X", "city": "Pune"}).status_code == 403


def test_profiles_schedule_reports(client, ids, parent, coach):
    r = client.patch(f"{API}/auth/me", headers=parent, json={"full_name": "Puneet K Sharma"})
    assert r.json()["full_name"] == "Puneet K Sharma"
    sched = client.get(f"{API}/family/schedule?days=14", headers=parent).json()
    assert sched and all(s["date"] >= str(date.today()) for s in sched)
    assert {"Football", "Swimming", "Dance"} & {s["activity"] for s in sched}
    r = client.patch(f"{API}/coaches/me", headers=coach, json={"bio": "AIFF D licence", "upi_payee_names": ["Rahul M"]})
    assert r.json()["bio"] == "AIFF D licence"
    full = client.get(f"{API}/coaches/me/full", headers=coach).json()
    assert full["upi_payee_names"] == ["Rahul M"]
    rep = client.get(f"{API}/coaches/me/reports", headers=coach).json()
    assert len(rep["months"]) == 6 and rep["batches"][0]["students"] >= 2
    assert sum(float(m["received"]) for m in rep["months"]) == 3000.0


def test_cancelled_class_shows_in_parent_schedule(client, ids, coach, parent):
    sess = client.post(f"{API}/classes", headers=coach, json={"batch_id": ids["football_batch_id"],
                                                              "session_date": str(date.today() + timedelta(days=2))}).json()
    client.patch(f"{API}/classes/{sess['id']}", headers=coach, json={"cancel": True, "cancellation_reason": "Turf repair"})
    sched = client.get(f"{API}/family/schedule", headers=parent).json()
    assert any(s["status"] == "cancelled" and s["cancellation_reason"] == "Turf repair" for s in sched)


def test_coach_ratings_only_by_their_parents(client, ids, parent):
    classes = client.get(f"{API}/batches/discover", headers=parent).json()
    fb = next(c for c in classes if c["activity"] == "Football")
    assert fb["coach_rating"] == 4.5 and fb["coach_rating_count"] == 2 and fb["coach_phone"]
    art = next(c for c in classes if c["activity"] == "Art")
    # Puneet's kids aren't in Sneha's classes -> cannot rate
    assert client.post(f"{API}/coaches/{art['coach_id']}/reviews", headers=parent, json={"rating": 5}).status_code == 403
    # rating out of range
    assert client.post(f"{API}/coaches/{fb['coach_id']}/reviews", headers=parent, json={"rating": 6}).status_code == 422
    # update existing rating
    r = client.post(f"{API}/coaches/{fb['coach_id']}/reviews", headers=parent, json={"rating": 3, "comment": "OK"})
    assert r.json() == {"rating": 3.5, "rating_count": 2}
    rv = client.get(f"{API}/coaches/{fb['coach_id']}/reviews", headers=parent).json()
    assert rv["can_review"] and rv["my_review"]["rating"] == 3
    # a coach can't rate (no enrolled child) and dashboard shows rating
    coach = login(client, "rahul@demo.in")
    assert client.get(f"{API}/coaches/me/dashboard", headers=coach).json()["rating"] == 3.5
    sneha = login(client, "sneha@demo.in")
    assert client.post(f"{API}/coaches/{fb['coach_id']}/reviews", headers=sneha, json={"rating": 1}).status_code == 403
