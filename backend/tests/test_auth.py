"""Authentication & authorization tests."""
from tests.helpers import create_user, login


def test_register_and_login(client):
    r = client.post("/api/v1/auth/register", json={
        "email": "New.User@Example.com", "password": "secret123", "full_name": "New"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "new.user@example.com"  # normalized
    assert body["role"] == "user"
    assert "hashed_password" not in body

    # login with the same (lowercased) email
    r = client.post("/api/v1/auth/login", json={
        "email": "new.user@example.com", "password": "secret123"})
    assert r.status_code == 200
    assert set(r.json().keys()) == {"access_token", "refresh_token", "token_type"}


def test_register_duplicate_email_409(client):
    create_user("dup@test.local", "pw")
    r = client.post("/api/v1/auth/register", json={"email": "dup@test.local", "password": "other"})
    assert r.status_code == 409


def test_register_invalid_email_422(client):
    r = client.post("/api/v1/auth/register", json={"email": "not-an-email", "password": "pw"})
    assert r.status_code == 422


def test_login_wrong_password_401(client):
    create_user("u@test.local", "right")
    r = client.post("/api/v1/auth/login", json={"email": "u@test.local", "password": "wrong"})
    assert r.status_code == 401


def test_login_inactive_user_403(client, db):
    from app.models import User
    u = create_user("off@test.local", "pw")
    u.is_active = False
    db.add(u)
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": "off@test.local", "password": "pw"})
    assert r.status_code == 403


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_profile(client, user_headers):
    r = client.get("/api/v1/auth/me", headers=user_headers)
    assert r.status_code == 200
    assert r.json()["email"] == "user@test.local"


def test_refresh_rotates_tokens(client):
    create_user("r@test.local", "pw")
    t = client.post("/api/v1/auth/login", json={"email": "r@test.local", "password": "pw"}).json()
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]})
    assert r.status_code == 200
    assert r.json()["access_token"]
    assert r.json()["refresh_token"] != t["refresh_token"]


def test_refresh_rejects_access_token(client):
    create_user("r2@test.local", "pw")
    t = client.post("/api/v1/auth/login", json={"email": "r2@test.local", "password": "pw"}).json()
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": t["access_token"]})
    assert r.status_code == 401


def test_create_user_admin_only(client, user_headers):
    r = client.post("/api/v1/auth/create-user",
                    json={"email": "x@test.local", "password": "pw", "role": "reviewer"},
                    headers=user_headers)
    assert r.status_code == 403


def test_create_user_with_role(client, admin_headers):
    r = client.post("/api/v1/auth/create-user",
                    json={"email": "x@test.local", "password": "pw", "role": "reviewer",
                          "full_name": "X"},
                    headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["role"] == "reviewer"


def test_create_user_invalid_role_422(client, admin_headers):
    r = client.post("/api/v1/auth/create-user",
                    json={"email": "y@test.local", "password": "pw", "role": "superadmin"},
                    headers=admin_headers)
    assert r.status_code == 422


def test_plain_user_cannot_be_reviewer(client):
    # reviewer-only area is inaccessible to a plain user
    create_user("plain@test.local", "pw")
    h = login(client, "plain@test.local", "pw")
    r = client.get("/api/v1/reviews", headers=h)
    assert r.status_code == 403