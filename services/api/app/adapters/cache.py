"""Cache adapter interface with Redis (atomic Lua rate limit) and in-memory implementations."""

from __future__ import annotations

import threading
import time
from typing import Protocol

import redis
from redis.exceptions import RedisError

from app.core.schemas import ComponentHealth, ComponentStatus

_INCR_WITH_TTL_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
else
    local ttl = redis.call('TTL', KEYS[1])
    if ttl < 0 then
        redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
    end
end
return current
"""


class CacheBackend(Protocol):
    def health_check(self) -> ComponentHealth: ...
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None: ...
    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int: ...
    def delete(self, key: str) -> None: ...
    def close(self) -> None: ...


class RedisCacheAdapter:
    """Redis 7 cache adapter with explicit socket/connect timeouts and atomic INCR+EXPIRE."""

    def __init__(self, redis_url: str, socket_timeout_seconds: float = 2.0) -> None:
        self._client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=socket_timeout_seconds,
            socket_connect_timeout=socket_timeout_seconds,
        )

    @property
    def client(self) -> redis.Redis:
        return self._client

    def health_check(self) -> ComponentHealth:
        try:
            if self._client.ping():
                return ComponentHealth(status=ComponentStatus.HEALTHY, detail="redis ping ok")
            return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail="redis ping false")
        except RedisError as exc:
            return ComponentHealth(
                status=ComponentStatus.UNAVAILABLE,
                detail=f"redis connection failed ({type(exc).__name__})",
            )

    def get(self, key: str) -> str | None:
        value = self._client.get(key)
        return str(value) if value is not None else None

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        if ttl_seconds is not None:
            self._client.setex(key, ttl_seconds, value)
        else:
            self._client.set(key, value)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        result = self._client.eval(_INCR_WITH_TTL_LUA, 1, key, str(ttl_seconds))
        if isinstance(result, (int, str, bytes)):
            return int(result)
        raise RuntimeError(f"Unexpected Redis EVAL result type: {type(result).__name__}")

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def close(self) -> None:
        self._client.close()


class InMemoryCacheAdapter:
    """Thread-safe deterministic cache adapter with TTL expiry for unit/integration tests."""

    def __init__(self, healthy: bool = True) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, tuple[str, float | None]] = {}
        self.healthy = healthy

    def health_check(self) -> ComponentHealth:
        if self.healthy:
            return ComponentHealth(status=ComponentStatus.HEALTHY, detail="in-memory cache ok")
        return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail="simulated cache outage")

    def _get_unlocked(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def get(self, key: str) -> str | None:
        with self._lock:
            return self._get_unlocked(key)

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        expires_at = (time.monotonic() + ttl_seconds) if ttl_seconds is not None else None
        with self._lock:
            self._store[key] = (value, expires_at)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None or (entry[1] is not None and now >= entry[1]):
                new_count = 1
                self._store[key] = (str(new_count), now + ttl_seconds)
                return new_count
            current = int(entry[0]) if entry[0].isdigit() else 0
            new_count = current + 1
            expires_at = entry[1] if entry[1] is not None else (now + ttl_seconds)
            self._store[key] = (str(new_count), expires_at)
            return new_count

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def close(self) -> None:
        with self._lock:
            self._store.clear()