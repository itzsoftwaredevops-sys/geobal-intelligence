"""Cache adapter interface with Redis and in-memory implementations."""

from __future__ import annotations

from typing import Protocol

import redis
from redis.exceptions import RedisError

from app.core.schemas import ComponentHealth, ComponentStatus


class CacheBackend(Protocol):
    def health_check(self) -> ComponentHealth: ...
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None: ...
    def delete(self, key: str) -> None: ...
    def close(self) -> None: ...


class RedisCacheAdapter:
    """Redis 7 cache adapter with explicit socket/connect timeouts."""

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
            return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail=str(exc))

    def get(self, key: str) -> str | None:
        value = self._client.get(key)
        return str(value) if value is not None else None

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        if ttl_seconds is not None:
            self._client.setex(key, ttl_seconds, value)
        else:
            self._client.set(key, value)

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def close(self) -> None:
        self._client.close()


class InMemoryCacheAdapter:
    """Lightweight deterministic cache adapter for unit/integration tests."""

    def __init__(self, healthy: bool = True) -> None:
        self._store: dict[str, str] = {}
        self.healthy = healthy

    def health_check(self) -> ComponentHealth:
        if self.healthy:
            return ComponentHealth(status=ComponentStatus.HEALTHY, detail="in-memory cache ok")
        return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail="simulated cache outage")

    def get(self, key: str) -> str | None:
        return self._store.get(key)

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        _ = ttl_seconds
        self._store[key] = value

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def close(self) -> None:
        self._store.clear()
