"""Tiny cache abstraction: Redis when reachable, else in-memory TTL dict."""
from __future__ import annotations

import json
import time
from typing import Any

from app.core.config import settings

try:
    import redis as _redis
except Exception:  # pragma: no cover
    _redis = None

_mem: dict[str, tuple[float, Any]] = {}
_client = None
_checked = False


def _redis_client():
    global _client, _checked
    if _checked:
        return _client
    _checked = True
    if _redis is None or settings.APP_ENV == "test":
        return None
    try:
        c = _redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.3, socket_timeout=0.5)
        c.ping()
        _client = c
    except Exception:
        _client = None
    return _client


def get(key: str) -> Any | None:
    c = _redis_client()
    if c is not None:
        try:
            raw = c.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            pass
    item = _mem.get(key)
    if not item:
        return None
    exp, val = item
    if exp < time.time():
        _mem.pop(key, None)
        return None
    return val


def set(key: str, value: Any, ttl: int = 60) -> None:  # noqa: A001
    c = _redis_client()
    if c is not None:
        try:
            c.setex(key, ttl, json.dumps(value, default=str))
            return
        except Exception:
            pass
    _mem[key] = (time.time() + ttl, value)


def delete(key: str) -> None:
    c = _redis_client()
    if c is not None:
        try:
            c.delete(key)
        except Exception:
            pass
    _mem.pop(key, None)
