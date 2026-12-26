def test_health_check(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"


def test_register_login_and_me(client):
    payload = {
        "full_name": "QA Test Engineer",
        "email": "qa.engineer@example.com",
        "password": "StrongPassword123!",
        "organization": "Test Food Lab",
        "job_title": "QA Lead",
    }
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 201, r.text
    data = r.json()
    assert "access_token" in data
    assert data["user"]["role"] == "user"
    assert "hashed_password" not in data["user"]

    # Duplicate registration rejected with 409
    r_dup = client.post("/api/auth/register", json=payload)
    assert r_dup.status_code == 409

    # Login with valid credentials
    r_login = client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert r_login.status_code == 200
    token = r_login.json()["access_token"]

    # Login with wrong password fails
    r_bad = client.post("/api/auth/login", json={"email": payload["email"], "password": "wrong"})
    assert r_bad.status_code == 401

    # /me protected route
    assert client.get("/api/auth/me").status_code == 401
    r_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r_me.status_code == 200
    assert r_me.json()["email"] == payload["email"]

    # Update profile
    r_upd = client.put(
        "/api/auth/me",
        json={"organization": "Updated Lab"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["organization"] == "Updated Lab"
