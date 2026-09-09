import time

import redis
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ..config import settings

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
                r = get_redis()
                if r is None:
                        return True  # no Redis -> rely on memory fallback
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
                key = self._redis_key(scope)
                if self._redis_allowed(key):
                        return
                if not self._mem_allowed(key):
                        raise HTTPException(status_code=429, detail="Rate limit exceeded")


rate_limiter = SlidingWindowRateLimiter(settings.RATE_LIMIT_PER_MINUTE)


async def rate_limit_dependency(request: Request):
        """FastAPI dependency to rate-limit a route by client IP."""
        client_ip = request.client.host if request.client else "unknown"
        # Incorporate authenticated user ID when available (set by auth dependency)
        user_id = getattr(request.state, "user_id", None)
        scope = f"interact:{user_id or client_ip}"
        rate_limiter.check(scope)