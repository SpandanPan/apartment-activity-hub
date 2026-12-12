"""Phone OTP login: existing user, new user sign-up, claiming an invited account, limits."""


def _code(client, phone):
    r = client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert r.status_code == 200, r.text
    return r.json()["demo_code"]


def test_existing_user_logs_in_with_otp(client):
    code = _code(client, "+91 98000 00010")  # Puneet, any format
    r = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000010", "code": code})
    body = r.json()
    assert r.status_code == 200 and body["new_user"] is False
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}).json()
    assert me["full_name"] == "Puneet Sharma"


def test_wrong_code_counts_attempts_and_code_is_single_use(client):
    code = _code(client, "9800000011")
    bad = "000000" if code != "000000" else "111111"
    r = client.post("/api/v1/auth/otp/verify", json={"phone": "9800000011", "code": bad})
    assert r.status_code == 400 and "4 tries left" in r.json()["detail"]
    assert client.post("/api/v1/auth/otp/verify", json={"phone": "9800000011", "code": code}).status_code == 200
    assert client.post("/api/v1/auth/otp/verify", json={"phone": "9800000011", "code": code}).status_code == 400


def test_new_number_signs_up_without_password_or_email(client):
    code = _code(client, "9123456780")
    v = client.post("/api/v1/auth/otp/verify", json={"phone": "9123456780", "code": code}).json()
    assert v["new_user"] is True and v["signup_token"]
    comm = client.get("/api/v1/auth/communities").json()[0]["id"]
    r = client.post("/api/v1/auth/otp/register", json={"signup_token": v["signup_token"], "full_name": "Neha Gupta",
                                                       "community_id": comm})
    assert r.status_code == 201
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert me["phone"] == "9123456780" and me["email"] is None and me["roles"] == ["parent"]
    # signing in again goes straight in
    code = _code(client, "9123456780")
    assert client.post("/api/v1/auth/otp/verify", json={"phone": "9123456780", "code": code}).json()["new_user"] is False


def test_invited_parent_claims_account_by_otp(client, ids):
    coach = client.post("/api/v1/auth/login", json={"email": "rahul@demo.in", "password": "password123"}).json()
    h = {"Authorization": f"Bearer {coach['access_token']}"}
    batch = client.get("/api/v1/batches", headers=h).json()[0]["id"]
    r = client.post(f"/api/v1/batches/{batch}/students", headers=h,
                    json={"child_name": "Tara Das", "parent_name": "Anita Das", "parent_phone": "9876500001"})
    assert r.status_code in (200, 201), r.text
    code = _code(client, "98765 00001")
    v = client.post("/api/v1/auth/otp/verify", json={"phone": "9876500001", "code": code}).json()
    assert v["new_user"] is True and v["full_name"] == "Anita Das"
    t = client.post("/api/v1/auth/otp/register", json={"signup_token": v["signup_token"], "full_name": "Anita Das"}).json()
    kids = client.get("/api/v1/children", headers={"Authorization": f"Bearer {t['access_token']}"}).json()
    assert [k["full_name"] for k in kids] == ["Tara Das"]


def test_limits_and_validation(client):
    assert client.post("/api/v1/auth/otp/request", json={"phone": "12345"}).status_code == 422
    for _ in range(3):
        _code(client, "9000000099")
    assert client.post("/api/v1/auth/otp/request", json={"phone": "9000000099"}).status_code == 429
    assert client.post("/api/v1/auth/otp/register", json={"signup_token": "nope", "full_name": "X"}).status_code == 401
