"""Shared test helpers (safe to import from any test module)."""
from fastapi.testclient import TestClient


def create_user(email: str, password: str, role: str = "user"):
    from app.core.security import hash_password
    from app.database import SessionLocal
    from app.models import User

    db = SessionLocal()
    try:
        u = User(email=email.lower(), hashed_password=hash_password(password), role=role)
        db.add(u)
        db.commit()
        db.refresh(u)
        return u
    finally:
        db.close()


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}