from tests.conftest import login

API = "/api/v1"


def _communities(client):
    return {c["name"]: c["id"] for c in client.get(f"{API}/auth/communities").json()}


def test_public_communities_and_signup(client):
    comms = _communities(client)
    assert {"Prestige Lakeside", "Brigade Meadows"} <= set(comms)
    r = client.post(f"{API}/auth/register", json={"email": "new@p.in", "password": "secret123", "full_name": "New Parent",
                                                  "community_id": comms["Brigade Meadows"]})
    assert r.status_code == 201
    h = login(client, "new@p.in", "secret123")
    mine = [c["name"] for c in client.get(f"{API}/family/communities", headers=h).json() if c["member"]]
    assert mine == ["Brigade Meadows"]


def test_parent_adds_child_discovers_and_books_trial(client, parent):
    child = client.post(f"{API}/children", headers=parent, json={"full_name": "Kiaan Sharma"}).json()
    classes = client.get(f"{API}/batches/discover", headers=parent).json()
    art = next(c for c in classes if c["activity"] == "Art" and c["community"] == "Prestige Lakeside")
    assert art["coach"] == "Sneha's Art & Chess Club" and float(art["fee"]) == 1800
    r = client.post(f"{API}/batches/{art['id']}/join", headers=parent, json={"child_id": child["id"]})
    assert r.status_code == 201 and r.json()["status"] == "trial"
    assert client.post(f"{API}/batches/{art['id']}/join", headers=parent, json={"child_id": child["id"]}).status_code == 409
    # Brigade Meadows classes need membership first
    comms = _communities(client)
    assert client.get(f"{API}/batches/discover?community_id={comms['Brigade Meadows']}", headers=parent).status_code == 403
    client.post(f"{API}/family/communities/{comms['Brigade Meadows']}/join", headers=parent)
    chess = client.get(f"{API}/batches/discover?community_id={comms['Brigade Meadows']}", headers=parent).json()
    assert any(c["activity"] == "Chess" for c in chess)
    # coach sees the trial and approves it
    sneha = login(client, "sneha@demo.in")
    students = client.get(f"{API}/batches/{art['id']}/students", headers=sneha).json()
    trial = next(s for s in students if s["name"] == "Kiaan Sharma")
    assert trial["status"] == "trial"
    r = client.patch(f"{API}/batches/{art['id']}/enrollments/{trial['enrollment_id']}?status=active", headers=sneha)
    assert r.json()["status"] == "active"


def test_parent_cannot_join_with_someone_elses_child(client, ids, other_parent):
    art = next(c for c in client.get(f"{API}/batches/discover", headers=other_parent).json() if c["activity"] == "Art")
    r = client.post(f"{API}/batches/{art['id']}/join", headers=other_parent, json={"child_id": ids["aarav_id"]})
    assert r.status_code == 404


def test_coach_creates_batch_by_activity_name(client, coach):
    comms = _communities(client)
    plan = client.post(f"{API}/coaches/me/fee-plans", headers=coach,
                       json={"name": "Monthly", "plan_type": "monthly", "amount": 2200}).json()
    r = client.post(f"{API}/batches", headers=coach, json={
        "name": "Futsal seniors", "activity_name": "futsal", "community_id": comms["Brigade Meadows"],
        "default_fee_plan_id": plan["id"], "days_of_week": [1, 3], "start_time": "18:00", "capacity": 12})
    assert r.status_code == 201
    acts = [a["name"] for a in client.get(f"{API}/activities", headers=coach).json()]
    assert "Futsal" in acts
    r = client.post(f"{API}/batches", headers=coach, json={
        "name": "X", "activity_name": "Futsal", "community_id": comms["Sobha Dream Acres"]})
    assert r.status_code == 403  # not approved there


def test_coach_adds_student_and_parent_claims_account(client, ids, coach):
    r = client.post(f"{API}/batches/{ids['football_batch_id']}/students", headers=coach, json={
        "child_name": "Advait Rao", "parent_name": "Kavya Rao", "parent_phone": "9811122233"})
    assert r.status_code == 201 and r.json()["parent_invited"] is True
    # same child again -> conflict
    r = client.post(f"{API}/batches/{ids['football_batch_id']}/students", headers=coach, json={
        "child_name": "Advait Rao", "parent_name": "Kavya Rao", "parent_phone": "9811122233"})
    assert r.status_code == 409
    # parent signs up with the same phone and sees the child already there
    r = client.post(f"{API}/auth/register", json={"email": "kavya@x.in", "password": "secret123",
                                                  "full_name": "Kavya Rao", "phone": "9811122233"})
    assert r.status_code == 201
    h = login(client, "kavya@x.in", "secret123")
    assert [c["full_name"] for c in client.get(f"{API}/children", headers=h).json()] == ["Advait Rao"]
    # an existing parent is linked, not duplicated
    r = client.post(f"{API}/batches/{ids['football_batch_id']}/students", headers=coach, json={
        "child_name": "Diya Sharma", "parent_name": "Puneet", "parent_email": "puneet@demo.in"})
    assert r.status_code == 201 and r.json()["parent_invited"] is False
    assert r.json()["child_id"] == ids["diya_id"]


def test_register_conflict_for_real_account(client):
    r = client.post(f"{API}/auth/register", json={"email": "puneet@demo.in", "password": "secret123", "full_name": "X"})
    assert r.status_code == 409


def test_cities_and_coach_society_request(client, coach):
    comms = client.get(f"{API}/auth/communities").json()
    assert {c["city"] for c in comms} == {"Bengaluru", "Pune", "Hyderabad"}
    amanora = next(c for c in comms if c["name"] == "Amanora Park Town")
    r = client.post(f"{API}/coaches/me/communities/{amanora['id']}", headers=coach)
    assert r.status_code == 201 and r.json()["approval_status"] == "pending"
    assert client.post(f"{API}/coaches/me/communities/{amanora['id']}", headers=coach).status_code == 409
    mine = {c["name"]: c["approval_status"] for c in client.get(f"{API}/coaches/me/communities", headers=coach).json()}
    assert mine["Amanora Park Town"] == "pending" and mine["Prestige Lakeside"] == "approved"
    # can't create a batch there until approved
    r = client.post(f"{API}/batches", headers=coach, json={"name": "X", "activity_name": "Football",
                                                           "community_id": amanora["id"]})
    assert r.status_code == 403
