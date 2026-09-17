"""Redis search cache with an in-memory fallback.

Semantic search is expensively recomputed on every query (embedding + vector
lookup). Cache top-k results per (context, query, top_k) behind a short TTL.
Mirrors the rate-limiter's resilience pattern: Redis-backed when available,
exact in-memory fallback when not — caching never breaks search, only speeds
it up. Called non-critical paths only (miss == normal path).
"""
import hashlib
import json
import logging
import threading
import time

from ..config import settings
from .metrics import SEARCH_CACHE

logger = logging.getLogger(__name__)

_mem: dict[tuple[str, str], tuple[float, list]] = {}  # key -> (expires_at, results)
_mem_lock = threading.RLock()
_redis = None


def _get_redis():
        global _redis
        if _redis is None:
                try:
                        import redis

                        _redis = redis.Redis.from_url(
                                settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
                        )
                        _redis.ping()
                except Exception:
                        # Fall back to the in-memory cache (still correct, just
                        # not shared across workers).
                        _redis = None
        return _redis


def _key(context_id, query: str, top_k: int) -> str:
        digest = hashlib.sha256(query.strip().lower().encode()).hexdigest()[:16]
        return f"search:{context_id}:{digest}:{top_k}"


def get(context_id, query: str, top_k: int):
        """Return cached results [{content, source, distance}] or None on miss."""
        cache_key = _key(context_id, query, top_k)
        r = _get_redis()
        if r is not None:
                try:
                        raw = r.get(cache_key)
                        if raw is None:
                                SEARCH_CACHE.labels(result="miss").inc()
                                return None
                        SEARCH_CACHE.labels(result="hit").inc()
                        return json.loads(raw)
                except Exception:
                        logger.debug("Redis read failed; falling through to memory", exc_info=True)

        now = time.time()
        with _mem_lock:
                entry = _mem.get(cache_key)
                if entry is None or entry[0] < now:
                        SEARCH_CACHE.labels(result="miss").inc()
                        return None
                SEARCH_CACHE.labels(result="hit").inc()
                return entry[1]


def set(context_id, query: str, top_k: int, results: list) -> None:
        """Store search results for the TTL window. Best-effort."""
        ttl = settings.SEARCH_CACHE_TTL_SECONDS
        try:
                r = _get_redis()
                if r is not None:
                        r.setex(_key(context_id, query, top_k), ttl, json.dumps(results))
        except Exception:
                logger.debug("Redis write failed; using memory cache", exc_info=True)
        with _mem_lock:
                _mem[_key(context_id, query, top_k)] = (time.time() + ttl, results)
                # Bound size: drop expired entries once we exceed a sanity cap.
                if len(_mem) > 10_000:
                        now = time.time()
                        for k in [k for k, (exp, _) in _mem.items() if exp < now]:
                                _mem.pop(k, None)


def invalidate(context_id) -> None:
        """Drop all cached results for a context (after doc upload/delete/reindex)."""
        prefix = f"search:{context_id}:"
        r = _get_redis()
        if r is not None:
                try:
                        cursor, keys = r.scan(match=prefix + "*", count=500)
                        while keys:
                                r.delete(*keys)
                                cursor, keys = r.scan(cursor=cursor, match=prefix + "*", count=500)
                except Exception:
                        logger.debug("Redis invalidation scan failed; memory only", exc_info=True)
        with _mem_lock:
                for k in [k for k in _mem if k.startswith(prefix)]:
                        _mem.pop(k, None)