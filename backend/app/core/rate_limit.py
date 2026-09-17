"""Rate limiting.

Sliding-window counter limiter, Redis-backed with an in-memory fallback so
the limit stays enforced even when Redis is down (no silent unlimited).

Two scoping strategies, chosen per route:
  - per-USER   (authenticated routes): scope by user.id. Behind a reverse
    proxy all traffic shares one client IP, so per-IP limiting would lump every
    account into a single shared budget. Each account gets its own fair quota.
  - per-IP     (pre-auth routes like /auth/login|register|refresh, or any
    unauthenticated route): scope by client IP, honoring X-Forwarded-For when
    behind nginx (TRUST_PROXY_HEADERS).
"""
import time

import redis
from fastapi import Depends, HTTPException, Request

from ..api.deps import get_current_user
from ..config import settings
from ..models import User
from ..services.metrics import RATE_LIMIT_REJECTIONS

# Redis client (lazy; some environments may not have Redis running)
_client: redis.Redis | None = None


def get_redis() -> redis.Redis | None:
        global _client
        if _client is None:
                try:
                        _client = redis.Redis.from_url(
                                settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
                        )
                        _client.ping()
                except Exception:
                        # Redis unavailable — degrade gracefully (allow requests)
                        _client = None
        return _client


class SlidingWindowRateLimiter:
        """Sliding-window counter rate limiter backed by Redis (fallback: in-memory)."""

        def __init__(self, limit: int, window_seconds: int = 60):
                self.limit = limit
                self.window = window_seconds
                self._mem: dict[str, list[float]] = {}

        def _redis_key(self, scope: str) -> str:
                return f"ratelimit:{scope}"

        def _redis_allowed(self, key: str) -> bool:
                """Record one call in Redis and report whether the limit holds.

                Caller must only invoke this when Redis is confirmed available
                (via get_redis()); it is the single source of truth there.
                """
                r = get_redis()
                now = time.time()
                pipe = r.pipeline()
                pipe.zremrangebyscore(key, 0, now - self.window)
                pipe.zadd(key, {f"{now}-{now:.6f}": now})
                pipe.zcard(key)
                pipe.expire(key, self.window + 5)
                results = pipe.execute()
                count = results[2]
                return count <= self.limit

        def _mem_allowed(self, key: str) -> bool:
                now = time.time()
                times = [t for t in self._mem.get(key, []) if t > now - self.window]
                times.append(now)
                self._mem[key] = times
                return len(times) <= self.limit

        def check(self, scope: str) -> None:
                """Enforce the rate limit, choosing one source of truth.

                - Redis up  → Redis counters only (no memory double-counting).
                - Redis down → in-memory window only (limit stays enforced,
                  fixing the old bug where a missing Redis disabled the limit).
                """
                key = self._redis_key(scope)
                # Use the endpoint prefix (e.g. "interact", "login") as the
                # label — NOT the full user/IP-scoped key (high cardinality).
                label = scope.split(":")[0]
                if get_redis() is not None:
                        if not self._redis_allowed(key):
                                RATE_LIMIT_REJECTIONS.labels(scope=label).inc()
                                raise HTTPException(status_code=429, detail="Rate limit exceeded")
                        return
                if not self._mem_allowed(key):
                        RATE_LIMIT_REJECTIONS.labels(scope=label).inc()
                        raise HTTPException(status_code=429, detail="Rate limit exceeded")


# Default per-user limiter (kept for /interact and reused for other
# authenticated routes at the same global default).
rate_limiter = SlidingWindowRateLimiter(settings.RATE_LIMIT_PER_MINUTE)


def client_ip(request: Request) -> str:
        """Resolve the effective client IP, honoring X-Forwarded-For when the
        app sits behind nginx/haproxy (TRUST_PROXY_HEADERS=true)."""
        if settings.TRUST_PROXY_HEADERS:
                forwarded = request.headers.get("x-forwarded-for")
                if forwarded:
                        # nginx appends: "<client>, <proxy1>, ..." — take the first.
                        first = forwarded.split(",")[0].strip()
                        if first:
                                return first
        # Uvicorn TestClient and direct connects set client.host.
        return request.client.host if request.client else "unknown"


def rate_limit_dependency(
        request: Request,
        user: User = Depends(get_current_user),
):
        """FastAPI dependency: rate-limit an authenticated route per user.

        Scopes by user id so each account gets its own quota even behind a
        shared reverse-proxy IP. Used by /interact (and applied to the other
        authenticated routes).
        """
        scope = f"interact:{user.id}"
        rate_limiter.check(scope)


def rate_limit_ip_factory(limit_per_minute: int, scope: str):
        """Build an IP-scoped rate-limit dependency for unauthenticated routes.

        Example — brute-force protection on login:

            dependencies=[Depends(rate_limit_ip_factory(20, "login"))]

        Uses its own limiter instance so auth endpoints can have a tighter
        budget than the general `/interact` default.
        """
        limiter = SlidingWindowRateLimiter(limit_per_minute)

        def _dependency(request: Request):
                limiter.check(f"{scope}:{client_ip(request)}")

        return _dependency


def rate_limit_user_factory(limit_per_minute: int, scope: str):
        """Build a user-scoped rate-limit dependency with a custom budget."""
        limiter = SlidingWindowRateLimiter(limit_per_minute)

        def _dependency(
                request: Request,
                user: User = Depends(get_current_user),
        ):
                limiter.check(f"{scope}:{user.id}")

        return _dependency