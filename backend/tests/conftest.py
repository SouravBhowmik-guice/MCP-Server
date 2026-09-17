"""Pytest fixtures for the MCP Server backend.

Environment is configured BEFORE any app import so Settings and the engine
pick up the test values. All tests share a single in-memory SQLite DB held by
StaticPool; every test resets the schema for isolation.
"""
import hashlib
import math
import os
import shutil

# ── Test environment (must be set before importing app) ────────────
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000000"  # effectively disabled
os.environ["LOGIN_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["REGISTER_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["REFRESH_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["ADMIN_RATE_LIMIT_PER_MINUTE"] = "1000000"
os.environ["REDIS_URL"] = "redis://127.0.0.1:6399/0"  # nothing listens here
os.environ["CHROMA_DIR"] = "./chroma_test"
os.environ["RETENTION_DAYS"] = "90"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, SessionLocal, engine
from tests.helpers import create_user, login


def _hash_vec(text: str, dim: int = 64) -> list[float]:
    """Deterministic pseudo-random unit vector from a string hash."""
    h = hashlib.sha256(text.encode()).digest()
    vec = [
        int.from_bytes(h[i : i + 8], "big") / 2**64 for i in range(0, dim * 8, 8)
    ]
    # keep a few bytes for stable offset
    for i in range(len(vec), dim):
        seed = int.from_bytes(h[0:4], "big") + i
        vec.append(((seed * 9301 + 49297) % 233280) / 233280)
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec[:dim]]


@pytest.fixture(scope="session", autouse=True)
def _session_cleanup():
    yield
    shutil.rmtree("./chroma_test", ignore_errors=True)


@pytest.fixture(autouse=True)
def _reset_db():
    """Blank-slate DB for every test (schema reset, no leftovers)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def deterministic_embeddings(monkeypatch):
    """Avoid loading sentence-transformers in tests.

    Replaces embed_texts with a deterministic hash-based vector so context
    search/ingestion exercise the real code paths without a model download.
    """
    def fake_embed_texts(texts):
        return [_hash_vec(t) for t in texts]

    monkeypatch.setattr("app.services.context_engine.embed_texts", fake_embed_texts)
    monkeypatch.setattr("app.services.embeddings.embed_texts", fake_embed_texts)


# ── Auth helpers (create_user/login live in tests.helpers) ─────────

@pytest.fixture()
def admin_headers(client):
    create_user("admin@test.local", "adminpass", role="admin")
    return login(client, "admin@test.local", "adminpass")


@pytest.fixture()
def reviewer_headers(client):
    create_user("reviewer@test.local", "reviewerpass", role="reviewer")
    return login(client, "reviewer@test.local", "reviewerpass")


@pytest.fixture()
def user_headers(client):
    create_user("user@test.local", "userpass", role="user")
    return login(client, "user@test.local", "userpass")