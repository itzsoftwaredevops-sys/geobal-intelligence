"""Cache adapter interface with Redis (atomic Lua rate limit) and in-memory implementations."""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import redis
from redis.backoff import NoBackoff
from redis.exceptions import (
    AuthenticationError as RedisAuthenticationError,
)
from redis.exceptions import (
    ConnectionError as RedisConnectionError,
)
from redis.exceptions import (
    RedisError,
)
from redis.exceptions import (
    TimeoutError as RedisTimeoutError,
)
from redis.retry import Retry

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

_MAX_SAFE_COUNTER = 9_007_199_254_740_990  # IEEE-754 double safe integer minus 1
_MAX_QUOTA_LIMIT = 1_000_000
_MAX_QUOTA_WINDOW_MS = 86_400_000

# Atomic multi-key counter-creation-anchored fixed-window Lua admission script (OD-RP-01/01.1).
# Validates ALL keys, arguments, counter representations, and TTL states BEFORE any mutation.
# NOTE: Redis Lua provides isolation from concurrent commands, NOT automatic rollback if a
# later write fails mid-script; therefore all predictable checks run read-only first and the
# caller must NEVER automatically retry an ambiguous execution outcome.
_INFERENCE_QUOTA_LUA = """
if #KEYS ~= 2 then
    return {-1, 'INVALID_KEY_COUNT', 0}
end
if KEYS[1] == KEYS[2] then
    return {-1, 'DUPLICATE_KEYS', 0}
end
if #ARGV ~= 4 then
    return {-1, 'INVALID_ARG_COUNT', 0}
end

local function parse_pos_int(raw, max_val)
    if type(raw) ~= 'string' or not string.match(raw, '^[0-9]+$') then
        return nil
    end
    if #raw > 16 then
        return nil
    end
    local n = tonumber(raw)
    if not n or n < 1 or n > max_val or math.floor(n) ~= n then
        return nil
    end
    return n
end

local user_limit = parse_pos_int(ARGV[1], 1000000)
local user_window_ms = parse_pos_int(ARGV[2], 86400000)
local tenant_limit = parse_pos_int(ARGV[3], 1000000)
local tenant_window_ms = parse_pos_int(ARGV[4], 86400000)
if not user_limit or not user_window_ms or not tenant_limit or not tenant_window_ms then
    return {-1, 'INVALID_ARGS', 0}
end
if user_window_ms < 1000 or tenant_window_ms < 1000 then
    return {-1, 'INVALID_ARGS', 0}
end

local function inspect_bucket(key)
    local t_resp = redis.call('TYPE', key)
    local ktype = type(t_resp) == 'table' and t_resp.ok or t_resp
    if ktype == 'none' then
        return true, false, 0, 0, 'OK'
    end
    if ktype ~= 'string' then
        return false, false, 0, 0, 'INVALID_KEY_TYPE'
    end
    local raw = redis.call('GET', key)
    if raw == false then
        return true, false, 0, 0, 'OK'
    end
    if type(raw) ~= 'string' or not string.match(raw, '^[0-9]+$') then
        return false, false, 0, 0, 'INVALID_COUNTER'
    end
    if #raw > 16 then
        return false, false, 0, 0, 'COUNTER_OUT_OF_RANGE'
    end
    local count = tonumber(raw)
    if not count or count < 0 or count > 9007199254740990 or math.floor(count) ~= count then
        return false, false, 0, 0, 'COUNTER_OUT_OF_RANGE'
    end
    local pttl = redis.call('PTTL', key)
    if type(pttl) ~= 'number' then
        return false, false, 0, 0, 'INVALID_TTL'
    end
    if pttl == -2 then
        return true, false, 0, 0, 'OK'
    end
    if pttl == -1 then
        return false, false, 0, 0, 'MISSING_TTL'
    end
    if pttl <= 0 or math.floor(pttl) ~= pttl then
        return false, false, 0, 0, 'INVALID_TTL'
    end
    return true, true, count, pttl, 'OK'
end

local u_ok, u_exists, u_count, u_pttl, u_err = inspect_bucket(KEYS[1])
if not u_ok then
    return {-1, u_err, 0}
end
local t_ok, t_exists, t_count, t_pttl, t_err = inspect_bucket(KEYS[2])
if not t_ok then
    return {-1, t_err, 0}
end

local u_exhausted = u_exists and (u_count >= user_limit)
local t_exhausted = t_exists and (t_count >= tenant_limit)
if u_exhausted and t_exhausted then
    local retry_ms = u_pttl > t_pttl and u_pttl or t_pttl
    return {0, 'BOTH_EXHAUSTED', retry_ms}
end
if u_exhausted then
    return {0, 'USER_EXHAUSTED', u_pttl}
end
if t_exhausted then
    return {0, 'TENANT_EXHAUSTED', t_pttl}
end

if u_exists and u_count >= 9007199254740990 then
    return {-1, 'COUNTER_OUT_OF_RANGE', 0}
end
if t_exists and t_count >= 9007199254740990 then
    return {-1, 'COUNTER_OUT_OF_RANGE', 0}
end

if u_exists then
    redis.call('INCR', KEYS[1])
else
    redis.call('SET', KEYS[1], '1', 'PX', tostring(user_window_ms))
end

if t_exists then
    redis.call('INCR', KEYS[2])
else
    redis.call('SET', KEYS[2], '1', 'PX', tostring(tenant_window_ms))
end

return {1, 'ADMITTED', 0}
"""

_DENIED_QUOTA_REASONS = frozenset({"USER_EXHAUSTED", "TENANT_EXHAUSTED", "BOTH_EXHAUSTED"})
_FAILURE_LUA_REASONS = frozenset(
    {
        "INVALID_KEY_COUNT",
        "DUPLICATE_KEYS",
        "INVALID_ARG_COUNT",
        "INVALID_ARGS",
        "INVALID_KEY_TYPE",
        "INVALID_COUNTER",
        "COUNTER_OUT_OF_RANGE",
        "MISSING_TTL",
        "INVALID_TTL",
    }
)


@dataclass(frozen=True)
class QuotaAdmissionResult:
    """Strict structured outcome from atomic multi-key quota admission."""

    allowed: bool
    reason: str
    retry_after_seconds: int | None = None


class AdmissionUnavailableError(RuntimeError):
    """Fail-closed admission failure carrying a bounded, secret-safe reason code."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"admission_unavailable:{reason}")


def _validate_quota_inputs(
    *,
    user_key: str,
    tenant_key: str,
    user_limit: int,
    user_window_seconds: int,
    tenant_limit: int,
    tenant_window_seconds: int,
) -> None:
    if (
        not isinstance(user_key, str)
        or not isinstance(tenant_key, str)
        or not user_key
        or not tenant_key
        or user_key == tenant_key
        or len(user_key) > 256
        or len(tenant_key) > 256
    ):
        raise AdmissionUnavailableError("invalid_quota_keys")
    for val in (user_limit, tenant_limit):
        if isinstance(val, bool) or not isinstance(val, int) or val < 1 or val > _MAX_QUOTA_LIMIT:
            raise AdmissionUnavailableError("invalid_quota_limit")
    for win in (user_window_seconds, tenant_window_seconds):
        if (
            isinstance(win, bool)
            or not isinstance(win, int)
            or win < 1
            or win * 1000 > _MAX_QUOTA_WINDOW_MS
        ):
            raise AdmissionUnavailableError("invalid_quota_window")


def _parse_quota_lua_result(result: object) -> QuotaAdmissionResult:
    """Strictly parse Lua admission reply; reject malformed or contradictory responses."""
    if not isinstance(result, (list, tuple)) or len(result) != 3:
        raise AdmissionUnavailableError("invalid_script_response")
    raw_status, raw_reason, raw_retry_ms = result

    if isinstance(raw_status, bool) or not isinstance(raw_status, int):
        raise AdmissionUnavailableError("invalid_script_response")
    if isinstance(raw_retry_ms, bool) or not isinstance(raw_retry_ms, int):
        raise AdmissionUnavailableError("invalid_script_response")

    if isinstance(raw_reason, bytes):
        try:
            reason = raw_reason.decode("ascii")
        except UnicodeDecodeError as exc:
            raise AdmissionUnavailableError("invalid_script_response") from exc
    elif isinstance(raw_reason, str):
        reason = raw_reason
    else:
        raise AdmissionUnavailableError("invalid_script_response")

    if raw_status == 1:
        if reason != "ADMITTED" or raw_retry_ms != 0:
            raise AdmissionUnavailableError("invalid_script_response")
        return QuotaAdmissionResult(allowed=True, reason="ADMITTED", retry_after_seconds=None)

    if raw_status == 0:
        if reason not in _DENIED_QUOTA_REASONS:
            raise AdmissionUnavailableError("invalid_script_response")
        if raw_retry_ms <= 0 or raw_retry_ms > _MAX_QUOTA_WINDOW_MS:
            raise AdmissionUnavailableError("invalid_ttl")
        # Round positive millisecond TTL upward to integer seconds (HTTP Retry-After).
        retry_seconds = (raw_retry_ms + 999) // 1000
        return QuotaAdmissionResult(
            allowed=False,
            reason=reason,
            retry_after_seconds=retry_seconds,
        )

    if raw_status == -1 and reason in _FAILURE_LUA_REASONS:
        raise AdmissionUnavailableError(reason.lower())

    raise AdmissionUnavailableError("invalid_script_response")


class CacheBackend(Protocol):
    is_distributed_redis: bool

    def health_check(self) -> ComponentHealth: ...
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None: ...
    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int: ...
    def admit_inference_quota(
        self,
        *,
        user_key: str,
        tenant_key: str,
        user_limit: int,
        user_window_seconds: int,
        tenant_limit: int,
        tenant_window_seconds: int,
    ) -> QuotaAdmissionResult: ...
    def delete(self, key: str) -> None: ...
    def close(self) -> None: ...


class RedisCacheAdapter:
    """Redis 7 cache adapter with explicit socket/connect timeouts and zero ambiguous retries."""

    is_distributed_redis: bool = True

    def __init__(self, redis_url: str, socket_timeout_seconds: float = 2.0) -> None:
        self._client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=socket_timeout_seconds,
            socket_connect_timeout=socket_timeout_seconds,
            # Disable client-level automatic retries to prevent ambiguous mutation re-execution.
            retry=Retry(NoBackoff(), 0),
            retry_on_timeout=False,
            retry_on_error=[],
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

    def admit_inference_quota(
        self,
        *,
        user_key: str,
        tenant_key: str,
        user_limit: int,
        user_window_seconds: int,
        tenant_limit: int,
        tenant_window_seconds: int,
    ) -> QuotaAdmissionResult:
        _validate_quota_inputs(
            user_key=user_key,
            tenant_key=tenant_key,
            user_limit=user_limit,
            user_window_seconds=user_window_seconds,
            tenant_limit=tenant_limit,
            tenant_window_seconds=tenant_window_seconds,
        )
        try:
            result = self._client.eval(
                _INFERENCE_QUOTA_LUA,
                2,
                user_key,
                tenant_key,
                str(user_limit),
                str(user_window_seconds * 1000),
                str(tenant_limit),
                str(tenant_window_seconds * 1000),
            )
        except (RedisTimeoutError, TimeoutError) as exc:
            raise AdmissionUnavailableError("redis_timeout") from exc
        except RedisAuthenticationError as exc:
            raise AdmissionUnavailableError("redis_auth_failed") from exc
        except (RedisConnectionError, OSError) as exc:
            raise AdmissionUnavailableError("redis_connection_failed") from exc
        except RedisError as exc:
            raise AdmissionUnavailableError("redis_command_failed") from exc
        return _parse_quota_lua_result(result)

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def close(self) -> None:
        self._client.close()


class InMemoryCacheAdapter:
    """Thread-safe deterministic cache adapter (development/tests ONLY — never prod fallback)."""

    is_distributed_redis: bool = False

    def __init__(
        self,
        healthy: bool = True,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_quota_entries: int = 10_000,
    ) -> None:
        if (
            isinstance(max_quota_entries, bool)
            or not isinstance(max_quota_entries, int)
            or max_quota_entries < 2
        ):
            raise ValueError("max_quota_entries must be an integer >= 2.")
        self._lock = threading.Lock()
        self._store: dict[str, tuple[str, float | None]] = {}
        self._quota_store: dict[str, tuple[int, float]] = {}
        self._clock = clock
        self._max_quota_entries = max_quota_entries
        self.healthy = healthy

    @property
    def quota_entry_count(self) -> int:
        with self._lock:
            return len(self._quota_store)

    def health_check(self) -> ComponentHealth:
        if self.healthy:
            return ComponentHealth(status=ComponentStatus.HEALTHY, detail="in-memory cache ok")
        return ComponentHealth(status=ComponentStatus.UNAVAILABLE, detail="simulated cache outage")

    def _get_unlocked(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and self._clock() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def get(self, key: str) -> str | None:
        with self._lock:
            return self._get_unlocked(key)

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        expires_at = (self._clock() + ttl_seconds) if ttl_seconds is not None else None
        with self._lock:
            self._store[key] = (value, expires_at)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        now = self._clock()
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

    def _sweep_expired_quotas_unlocked(self, now: float) -> None:
        expired = [k for k, (_cnt, exp) in self._quota_store.items() if now >= exp]
        for k in expired:
            self._quota_store.pop(k, None)

    def _inspect_quota_unlocked(self, key: str, now: float) -> tuple[bool, int, float]:
        entry = self._quota_store.get(key)
        if entry is None:
            return False, 0, 0.0
        count, expires_at = entry
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise AdmissionUnavailableError("invalid_counter")
        if count > _MAX_SAFE_COUNTER:
            raise AdmissionUnavailableError("counter_out_of_range")
        if not math.isfinite(expires_at):
            raise AdmissionUnavailableError("invalid_ttl")
        if now >= expires_at:
            self._quota_store.pop(key, None)
            return False, 0, 0.0
        return True, count, expires_at - now

    def admit_inference_quota(
        self,
        *,
        user_key: str,
        tenant_key: str,
        user_limit: int,
        user_window_seconds: int,
        tenant_limit: int,
        tenant_window_seconds: int,
    ) -> QuotaAdmissionResult:
        _validate_quota_inputs(
            user_key=user_key,
            tenant_key=tenant_key,
            user_limit=user_limit,
            user_window_seconds=user_window_seconds,
            tenant_limit=tenant_limit,
            tenant_window_seconds=tenant_window_seconds,
        )
        if not self.healthy:
            raise AdmissionUnavailableError("cache_unhealthy")

        now = self._clock()
        with self._lock:
            self._sweep_expired_quotas_unlocked(now)
            u_exists, u_count, u_rem = self._inspect_quota_unlocked(user_key, now)
            t_exists, t_count, t_rem = self._inspect_quota_unlocked(tenant_key, now)

            u_exhausted = u_exists and u_count >= user_limit
            t_exhausted = t_exists and t_count >= tenant_limit
            if u_exhausted and t_exhausted:
                retry_s = max(1, int(math.ceil(max(u_rem, t_rem))))
                return QuotaAdmissionResult(
                    allowed=False, reason="BOTH_EXHAUSTED", retry_after_seconds=retry_s
                )
            if u_exhausted:
                retry_s = max(1, int(math.ceil(u_rem)))
                return QuotaAdmissionResult(
                    allowed=False, reason="USER_EXHAUSTED", retry_after_seconds=retry_s
                )
            if t_exhausted:
                retry_s = max(1, int(math.ceil(t_rem)))
                return QuotaAdmissionResult(
                    allowed=False, reason="TENANT_EXHAUSTED", retry_after_seconds=retry_s
                )

            if (u_exists and u_count >= _MAX_SAFE_COUNTER) or (
                t_exists and t_count >= _MAX_SAFE_COUNTER
            ):
                raise AdmissionUnavailableError("counter_out_of_range")

            new_keys_needed = int(not u_exists) + int(not t_exists)
            if len(self._quota_store) + new_keys_needed > self._max_quota_entries:
                raise AdmissionUnavailableError("memory_quota_capacity_exceeded")

            if u_exists:
                self._quota_store[user_key] = (u_count + 1, self._quota_store[user_key][1])
            else:
                self._quota_store[user_key] = (1, now + float(user_window_seconds))

            if t_exists:
                self._quota_store[tenant_key] = (t_count + 1, self._quota_store[tenant_key][1])
            else:
                self._quota_store[tenant_key] = (1, now + float(tenant_window_seconds))

            return QuotaAdmissionResult(allowed=True, reason="ADMITTED", retry_after_seconds=None)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)
            self._quota_store.pop(key, None)

    def close(self) -> None:
        with self._lock:
            self._store.clear()
            self._quota_store.clear()