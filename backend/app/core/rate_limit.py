"""Simple sliding-window rate limiter.

Uses Redis when available so limits are shared across workers; falls back to an
in-process dict for local development and tests.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from app.core.config import settings

try:
    import redis as _redis
except Exception:  # pragma: no cover
    _redis = None

_local: dict[str, deque] = defaultdict(deque)
_client = None


def _get_client():
    global _client
    if _client is not None or _redis is None or settings.APP_ENV == "test":
        return _client
    try:
        c = _redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.3, socket_timeout=0.3)
        c.ping()
        _client = c
    except Exception:
        _client = None
    return _client


def allow(key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
    """Return (allowed, remaining)."""
    now = time.time()
    client = _get_client()
    if client is not None:
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(key, 0, now - window_seconds)
            pipe.zadd(key, {f"{now}": now})
            pipe.zcard(key)
            pipe.expire(key, window_seconds)
            _, _, count, _ = pipe.execute()
            return count <= limit, max(0, limit - count)
        except Exception:
            pass
    q = _local[key]
    while q and q[0] < now - window_seconds:
        q.popleft()
    q.append(now)
    return len(q) <= limit, max(0, limit - len(q))
