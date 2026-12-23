"""Authentication flow tests: register → login → me, plus access control."""
from app.core.security import ROLE_HOSPITAL_STAFF, ROLE_PATIENT


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_login_me(client):
    payload = {
        "email": "patient@example.com",
        "password": "strong-pass-123",
        "full_name": "Test Patient",
        "role": ROLE_PATIENT,
    }
    r = client.post("/api/v1/auth/register", json=payload)
    assert r.status_code == 201
    assert r.json()["role"] == ROLE_PATIENT

    r = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert r.status_code == 200
    tokens = r.json()
    assert tokens["token_type"] == "bearer"

    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert r.status_code == 200
    assert r.json()["email"] == payload["email"]


def test_duplicate_email_rejected(client):
    payload = {"email": "dupe@example.com", "password": "strong-pass-123", "full_name": "A"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_wrong_password_rejected(client):
    payload = {"email": "wrongpw@example.com", "password": "strong-pass-123", "full_name": "B"}
    client.post("/api/v1/auth/register", json=payload)
    r = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": "nope-nope"})
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_register_cannot_self_assign_privileged_role(client):
    """Regression: client-supplied role must be ignored (always patient)."""
    for i, role in enumerate(["super_admin", "hospital_staff", "doctor"]):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"wannabe-{i}@example.com",
                "password": "strong-pass-123",
                "full_name": "Wannabe",
                "role": role,
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["role"] == ROLE_PATIENT
