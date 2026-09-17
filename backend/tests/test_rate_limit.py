"""Rate limiter tests.

Without Redis running (test env), the in-memory sliding window is used. These
tests assert the DESIRED behavior: the rate limit must be enforced even when
Redis is down (the "graceful degradation" path).
"""
import pytest
from fastapi import HTTPException

from app.core.rate_limit import SlidingWindowRateLimiter


# ── Unit: in-memory sliding window ─────────────────────────────────
def test_memory_limiter_allows_under_limit():
    limiter = SlidingWindowRateLimiter(limit=3, window_seconds=60)
    for _ in range(3):
        limiter.check("unit")  # no Redis -> memory path must allow up to limit


def test_memory_limiter_blocks_over_limit():
    limiter = SlidingWindowRateLimiter(limit=3, window_seconds=60)
    for _ in range(3):
        limiter.check("unit")
    with pytest.raises(HTTPException) as exc:
        limiter.check("unit")
    assert exc.value.status_code == 429


def test_memory_window_rolls_over():
    import time

    limiter = SlidingWindowRateLimiter(limit=1, window_seconds=10)
    limiter.check("roll")
    with pytest.raises(HTTPException):
        limiter.check("roll")
    # old entry expires out of the window -> allowed again.
    # Note: internal storage is keyed by the full internal key ("ratelimit:roll").
    internal_key = limiter._redis_key("roll")
    limiter._mem[internal_key] = [time.time() - 20]
    limiter.check("roll")


# ── Integration: /interact enforces the limit without Redis ────────
def test_interact_rate_limited(client, admin_headers, monkeypatch, deterministic_embeddings):
    from app.core.rate_limit import rate_limiter
    from app.services.model_service import ModelResult

    ctx = client.post("/api/v1/contexts", headers=admin_headers, json={"name": "RL"}).json()

    async def complete(query, retrieved):
        return ModelResult(text="ok", confidence=0.9)

    monkeypatch.setattr("app.api.v1.interact.complete", complete)
    monkeypatch.setattr(rate_limiter, "limit", 2)

    for _ in range(2):
        r = client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "hi"},
                        headers=admin_headers)
        assert r.status_code == 200, r.text
    r3 = client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "hi"},
                     headers=admin_headers)
    assert r3.status_code == 429


# ── Integration: pre-auth routes are limited per client IP ─────────
def test_ip_factory_limits_per_ip():
    """The dependency built by rate_limit_ip_factory scopes by client IP and
    raises 429 once the per-IP budget is exhausted — the brute-force guard."""
    from fastapi import HTTPException

    from app.core.rate_limit import rate_limit_ip_factory

    dep = rate_limit_ip_factory(3, "login")

    class _Req:
        headers = {}
        client = type("C", (), {"host": "198.51.100.9"})()

    for _ in range(3):
        dep(_Req())  # three allowed
    with pytest.raises(HTTPException) as exc:
        dep(_Req())
    assert exc.value.status_code == 429

    # A different IP has its own budget and is NOT blocked.
    class _Other:
        headers = {}
        client = type("C", (), {"host": "198.51.100.10"})()

    dep(_Other())


# ── Integration: auth login route actually enforces the IP budget ───
def test_login_route_returns_429_under_burst(client):
    """Brute-force surface end-to-end: hammer /auth/login from one client.

    The auth module builds its login limiter at import from settings, so we
    shrink the limiter's budget directly rather than fight import order. The
    route's dependency closure references this limiter instance, so patching
    its `.limit` is the real seam.
    """
    from app.api.v1 import auth as auth_mod

    login_limiter = auth_mod._login_dep.dependency.__closure__[
        0
    ].cell_contents  # SlidingWindowRateLimiter used by _login_dep

    old = login_limiter.limit
    login_limiter.limit = 3
    # Drop windows accumulated by earlier tests in this process (the in-memory
    # fallback is a shared singleton); a clean slate isolates this burst.
    login_limiter._mem = {}
    try:
        for _ in range(3):
            r = client.post("/api/v1/auth/login",
                            json={"email": "burst@test.local", "password": "wrong"})
            assert r.status_code == 401  # invalid creds, allowed so far
        r4 = client.post("/api/v1/auth/login",
                         json={"email": "burst@test.local", "password": "wrong"})
        assert r4.status_code == 429
    finally:
        login_limiter.limit = old


# ── Unit: X-Forwarded-For is honored on pre-auth routes ────────────
def test_client_ip_reads_xff():
    """TRUST_PROXY_HEADERS=true: the first XFF hop is treated as the client."""
    from app.core.rate_limit import client_ip

    class _Req:
        headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}
        client = type("C", (), {"host": "127.0.0.1"})()

    assert client_ip(_Req()) == "203.0.113.7"


def test_client_ip_falls_back_to_socket_when_no_xff():
    from app.core.rate_limit import client_ip

    class _Req:
        headers = {}
        client = type("C", (), {"host": "192.168.1.5"})()

    assert client_ip(_Req()) == "192.168.1.5"