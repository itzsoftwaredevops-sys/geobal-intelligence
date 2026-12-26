"""Live Redis 7 atomic inference quota integration suite (Phase 24F, LR-01 to LR-32).

Runs strictly against an ephemeral Redis 7 service pointed to by ``GEOBAL_LIVE_REDIS_URL``.
When ``GEOBAL_REQUIRE_LIVE_REDIS=1`` (mandatory CI mode), missing URL or unreachable Redis
FAILS immediately rather than skipping. Never runs ``FLUSHALL``; cleans up only its own
``geobal:p24f:{ns}:`` keys.
"""

from __future__ import annotations

import concurrent.futures
import os
import threading
import time
import uuid
from typing import Any

import pytest
import redis
import redis.exceptions
from app.adapters.cache import (
    _INFERENCE_QUOTA_LUA,
    AdmissionUnavailableError,
    InMemoryCacheAdapter,
    RedisCacheAdapter,
)
from app.core.config import Settings
from app.core.security import CodedHTTPException, enforce_inference_rate_limits
from redis.backoff import NoBackoff

_REQUIRED = os.getenv("GEOBAL_REQUIRE_LIVE_REDIS") == "1"
_LIVE_URL = os.getenv("GEOBAL_LIVE_REDIS_URL", "").strip()


def _track_key(created_keys: set[str], key: str) -> str:
    created_keys.add(key)
    return key


def test_live_redis_inference_quotas_lr01_to_lr32() -> None:
    if not _LIVE_URL:
        if _REQUIRED:
            pytest.fail(
                "GEOBAL_REQUIRE_LIVE_REDIS=1 but GEOBAL_LIVE_REDIS_URL is missing or empty."
            )
        pytest.skip("GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI")

    ns = uuid.uuid4().hex[:10]
    prefix = f"geobal:p24f:{ns}"
    created_keys: set[str] = set()
    passed: list[str] = []
    failed: list[str] = []
    server_version = "unknown"
    atomicity_ok = False

    def _run_scenario(code: str, fn: Any) -> None:
        try:
            fn()
            passed.append(code)
        except Exception:
            failed.append(code)
            raise

    adapter = RedisCacheAdapter(_LIVE_URL, socket_timeout_seconds=3.0)
    raw = adapter.client

    def _mk(suffix: str) -> str:
        return _track_key(created_keys, f"{prefix}:{suffix}")

    try:
        # LR-01: Verify Redis server major version 7
        def _lr01() -> None:
            nonlocal server_version
            info = raw.info("server")
            server_version = str(info.get("redis_version", ""))
            assert server_version.startswith("7."), f"Expected Redis 7.x, got {server_version!r}"

        _run_scenario("LR-01", _lr01)

        # LR-02: Verify actual production Lua script execution
        def _lr02() -> None:
            u = _mk("lr02:user:1")
            t = _mk("lr02:tenant:1")
            res = adapter.admit_inference_quota(
                user_key=u,
                tenant_key=t,
                user_limit=5,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=60,
            )
            assert res.allowed is True and res.reason == "ADMITTED"
            # Directly verify script runs on live Redis
            direct = raw.eval(
                _INFERENCE_QUOTA_LUA,
                2,
                _mk("lr02:d:u"),
                _mk("lr02:d:t"),
                "5",
                "60000",
                "5",
                "60000",
            )
            assert isinstance(direct, list) and direct[0] == 1

        _run_scenario("LR-02", _lr02)

        # LR-03: First valid admission creates both quota counters
        u3, t3 = _mk("lr03:user:1"), _mk("lr03:tenant:1")

        def _lr03() -> None:
            res = adapter.admit_inference_quota(
                user_key=u3,
                tenant_key=t3,
                user_limit=3,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert res.allowed is True
            assert raw.get(u3) == "1"
            assert raw.get(t3) == "1"

        _run_scenario("LR-03", _lr03)

        # LR-04: New counters receive correct expiration
        u3_pttl = 0
        t3_pttl = 0

        def _lr04() -> None:
            nonlocal u3_pttl, t3_pttl
            u3_pttl = int(raw.pttl(u3))  # type: ignore[arg-type]
            t3_pttl = int(raw.pttl(t3))  # type: ignore[arg-type]
            assert 50_000 <= u3_pttl <= 60_000, f"Unexpected user PTTL: {u3_pttl}"
            assert 110_000 <= t3_pttl <= 120_000, f"Unexpected tenant PTTL: {t3_pttl}"

        _run_scenario("LR-04", _lr04)

        # LR-05: Repeated admission increments both counters
        def _lr05() -> None:
            time.sleep(0.15)
            res = adapter.admit_inference_quota(
                user_key=u3,
                tenant_key=t3,
                user_limit=3,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert res.allowed is True
            assert raw.get(u3) == "2"
            assert raw.get(t3) == "2"

        _run_scenario("LR-05", _lr05)

        # LR-06: Existing expiration is NOT refreshed on subsequent admission
        def _lr06() -> None:
            u_after = int(raw.pttl(u3))  # type: ignore[arg-type]
            t_after = int(raw.pttl(t3))  # type: ignore[arg-type]
            assert 0 < u_after <= u3_pttl
            assert 0 < t_after <= t3_pttl

        _run_scenario("LR-06", _lr06)

        # LR-07: Exact user quota boundary
        def _lr07() -> None:
            res = adapter.admit_inference_quota(
                user_key=u3,
                tenant_key=t3,
                user_limit=3,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert res.allowed is True
            assert raw.get(u3) == "3"
            assert raw.get(t3) == "3"

        _run_scenario("LR-07", _lr07)

        # LR-08: User quota rejection
        def _lr08() -> None:
            res = adapter.admit_inference_quota(
                user_key=u3,
                tenant_key=t3,
                user_limit=3,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert res.allowed is False and res.reason == "USER_EXHAUSTED"
            assert res.retry_after_seconds is not None and res.retry_after_seconds >= 1

        _run_scenario("LR-08", _lr08)

        # LR-09 & LR-10 & LR-11: Exact tenant boundary, tenant rejection, both exhausted
        u_other = _mk("lr03:user:2")

        def _lr09() -> None:
            for _ in range(2):
                r = adapter.admit_inference_quota(
                    user_key=u_other,
                    tenant_key=t3,
                    user_limit=10,
                    user_window_seconds=60,
                    tenant_limit=5,
                    tenant_window_seconds=120,
                )
                assert r.allowed is True
            assert raw.get(t3) == "5"

        _run_scenario("LR-09", _lr09)

        def _lr10() -> None:
            r = adapter.admit_inference_quota(
                user_key=u_other,
                tenant_key=t3,
                user_limit=10,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert r.allowed is False and r.reason == "TENANT_EXHAUSTED"

        _run_scenario("LR-10", _lr10)

        def _lr11() -> None:
            r = adapter.admit_inference_quota(
                user_key=u3,
                tenant_key=t3,
                user_limit=3,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert r.allowed is False and r.reason == "BOTH_EXHAUSTED"

        _run_scenario("LR-11", _lr11)

        # LR-12: No counter mutation on normal rejection
        def _lr12() -> None:
            assert raw.get(u3) == "3"
            assert raw.get(u_other) == "2"
            assert raw.get(t3) == "5"

        _run_scenario("LR-12", _lr12)

        # LR-13: No unnecessary missing-counter creation on rejection
        def _lr13() -> None:
            u_new = _mk("lr13:user:fresh")
            r = adapter.admit_inference_quota(
                user_key=u_new,
                tenant_key=t3,
                user_limit=10,
                user_window_seconds=60,
                tenant_limit=5,
                tenant_window_seconds=120,
            )
            assert r.allowed is False and r.reason == "TENANT_EXHAUSTED"
            assert raw.exists(u_new) == 0

        _run_scenario("LR-13", _lr13)

        # LR-14: Multiple users share tenant quota
        def _lr14() -> None:
            ua, ub, tn = _mk("lr14:u:a"), _mk("lr14:u:b"), _mk("lr14:t:1")
            assert adapter.admit_inference_quota(
                user_key=ua, tenant_key=tn, user_limit=5, user_window_seconds=60,
                tenant_limit=2, tenant_window_seconds=60,
            ).allowed is True
            assert adapter.admit_inference_quota(
                user_key=ub, tenant_key=tn, user_limit=5, user_window_seconds=60,
                tenant_limit=2, tenant_window_seconds=60,
            ).allowed is True
            r = adapter.admit_inference_quota(
                user_key=_mk("lr14:u:c"), tenant_key=tn, user_limit=5, user_window_seconds=60,
                tenant_limit=2, tenant_window_seconds=60,
            )
            assert r.allowed is False and r.reason == "TENANT_EXHAUSTED"

        _run_scenario("LR-14", _lr14)

        # LR-15: Same-user cross-tenant behavior matches user-wide identity policy (P24-F04)
        def _lr15() -> None:
            u_shared = _mk("lr15:user:shared")
            t_org_a = _mk("lr15:tenant:a")
            t_org_b = _mk("lr15:tenant:b")
            assert adapter.admit_inference_quota(
                user_key=u_shared, tenant_key=t_org_a, user_limit=1, user_window_seconds=60,
                tenant_limit=10, tenant_window_seconds=60,
            ).allowed is True
            r = adapter.admit_inference_quota(
                user_key=u_shared, tenant_key=t_org_b, user_limit=1, user_window_seconds=60,
                tenant_limit=10, tenant_window_seconds=60,
            )
            assert r.allowed is False and r.reason == "USER_EXHAUSTED"
            assert raw.exists(t_org_b) == 0

        _run_scenario("LR-15", _lr15)

        # LR-16: Independent tenant isolation
        def _lr16() -> None:
            r = adapter.admit_inference_quota(
                user_key=_mk("lr16:u:iso"),
                tenant_key=_mk("lr16:t:iso"),
                user_limit=2,
                user_window_seconds=60,
                tenant_limit=2,
                tenant_window_seconds=60,
            )
            assert r.allowed is True

        _run_scenario("LR-16", _lr16)

        # LR-17: Concurrent admission against a shared user quota
        def _lr17() -> None:
            uc = _mk("lr17:user:conc")
            barrier = threading.Barrier(24)

            def _hit(idx: int) -> bool:
                tn = _mk(f"lr17:tenant:{idx}")
                barrier.wait(timeout=10)
                return adapter.admit_inference_quota(
                    user_key=uc, tenant_key=tn, user_limit=6, user_window_seconds=60,
                    tenant_limit=50, tenant_window_seconds=60,
                ).allowed

            with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
                outcomes = list(pool.map(_hit, range(24)))
            assert outcomes.count(True) == 6
            assert outcomes.count(False) == 18
            assert raw.get(uc) == "6"

        _run_scenario("LR-17", _lr17)

        # LR-18: Concurrent admission against a shared tenant quota (40 threads, limit 10)
        def _lr18() -> None:
            tc = _mk("lr18:tenant:conc")
            barrier = threading.Barrier(40)

            def _hit(idx: int) -> bool:
                uu = _mk(f"lr18:user:{idx}")
                barrier.wait(timeout=10)
                return adapter.admit_inference_quota(
                    user_key=uu, tenant_key=tc, user_limit=10, user_window_seconds=60,
                    tenant_limit=10, tenant_window_seconds=60,
                ).allowed

            with concurrent.futures.ThreadPoolExecutor(max_workers=40) as pool:
                outcomes = list(pool.map(_hit, range(40)))
            assert outcomes.count(True) == 10
            assert outcomes.count(False) == 30
            assert raw.get(tc) == "10"

        _run_scenario("LR-18", _lr18)

        # LR-19: Concurrent admission against both quota dimensions
        def _lr19() -> None:
            nonlocal atomicity_ok
            ub, tb = _mk("lr19:user:both"), _mk("lr19:tenant:both")
            barrier = threading.Barrier(30)

            def _hit(_idx: int) -> bool:
                barrier.wait(timeout=10)
                return adapter.admit_inference_quota(
                    user_key=ub, tenant_key=tb, user_limit=7, user_window_seconds=60,
                    tenant_limit=9, tenant_window_seconds=60,
                ).allowed

            with concurrent.futures.ThreadPoolExecutor(max_workers=30) as pool:
                outcomes = list(pool.map(_hit, range(30)))
            assert outcomes.count(True) == 7
            assert outcomes.count(False) == 23
            assert raw.get(ub) == "7" and raw.get(tb) == "7"
            atomicity_ok = True

        _run_scenario("LR-19", _lr19)

        # LR-20: Malformed string counter rejected
        def _lr20() -> None:
            uk, tk = _mk("lr20:bad"), _mk("lr20:t")
            raw.set(uk, "not-an-int", ex=60)
            with pytest.raises(AdmissionUnavailableError, match="invalid_counter"):
                adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                    tenant_limit=5, tenant_window_seconds=60,
                )
            assert raw.get(uk) == "not-an-int"
            assert raw.exists(tk) == 0

        _run_scenario("LR-20", _lr20)

        # LR-21: Wrong Redis key type rejected
        def _lr21() -> None:
            uk, tk = _mk("lr21:list"), _mk("lr21:t")
            raw.lpush(uk, "item")
            with pytest.raises(AdmissionUnavailableError, match="invalid_key_type"):
                adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                    tenant_limit=5, tenant_window_seconds=60,
                )
            assert raw.exists(tk) == 0

        _run_scenario("LR-21", _lr21)

        # LR-22: Negative counter rejected
        def _lr22() -> None:
            uk, tk = _mk("lr22:neg"), _mk("lr22:t")
            raw.set(uk, "-3", ex=60)
            with pytest.raises(AdmissionUnavailableError, match="invalid_counter"):
                adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                    tenant_limit=5, tenant_window_seconds=60,
                )

        _run_scenario("LR-22", _lr22)

        # LR-23: Counter outside permitted numerical range rejected
        def _lr23() -> None:
            uk, tk = _mk("lr23:huge"), _mk("lr23:t")
            raw.set(uk, "9007199254740991", ex=60)
            with pytest.raises(AdmissionUnavailableError, match="counter_out_of_range"):
                adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                    tenant_limit=5, tenant_window_seconds=60,
                )

        _run_scenario("LR-23", _lr23)

        # LR-24: Existing key without expiration rejected
        def _lr24() -> None:
            uk, tk = _mk("lr24:nottl"), _mk("lr24:t")
            raw.set(uk, "1")  # no TTL
            with pytest.raises(AdmissionUnavailableError, match="missing_ttl"):
                adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                    tenant_limit=5, tenant_window_seconds=60,
                )
            assert raw.pttl(uk) == -1

        _run_scenario("LR-24", _lr24)

        # LR-25: Expired-key admission behavior (bounded polling deadline)
        def _lr25() -> None:
            uk, tk = _mk("lr25:exp:u"), _mk("lr25:exp:t")
            assert adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=1,
                tenant_limit=1, tenant_window_seconds=1,
            ).allowed is True
            assert adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=1,
                tenant_limit=1, tenant_window_seconds=1,
            ).allowed is False
            deadline = time.monotonic() + 3.0
            readmitted = False
            while time.monotonic() < deadline:
                if adapter.admit_inference_quota(
                    user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=1,
                    tenant_limit=1, tenant_window_seconds=1,
                ).allowed:
                    readmitted = True
                    break
                time.sleep(0.1)
            assert readmitted is True

        _run_scenario("LR-25", _lr25)

        # LR-26: Accurate Retry-After for single blocking dimension
        def _lr26() -> None:
            uk, tk = _mk("lr26:u"), _mk("lr26:t")
            assert adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=15,
                tenant_limit=5, tenant_window_seconds=60,
            ).allowed is True
            pttl_ms = int(raw.pttl(uk))  # type: ignore[arg-type]
            r = adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=15,
                tenant_limit=5, tenant_window_seconds=60,
            )
            assert r.allowed is False and r.reason == "USER_EXHAUSTED"
            assert r.retry_after_seconds is not None
            expected = (pttl_ms + 999) // 1000
            assert expected - 1 <= r.retry_after_seconds <= expected

        _run_scenario("LR-26", _lr26)

        # LR-27: Accurate Retry-After for both blocking dimensions (uses max blocking TTL)
        def _lr27() -> None:
            uk, tk = _mk("lr27:u"), _mk("lr27:t")
            assert adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=10,
                tenant_limit=1, tenant_window_seconds=45,
            ).allowed is True
            r = adapter.admit_inference_quota(
                user_key=uk, tenant_key=tk, user_limit=1, user_window_seconds=10,
                tenant_limit=1, tenant_window_seconds=45,
            )
            assert r.allowed is False and r.reason == "BOTH_EXHAUSTED"
            assert r.retry_after_seconds is not None and 40 <= r.retry_after_seconds <= 45

        _run_scenario("LR-27", _lr27)

        # LR-28: Actual adapter connection failure fails closed
        def _lr28() -> None:
            bad = RedisCacheAdapter("redis://127.0.0.1:1/0", socket_timeout_seconds=0.3)
            try:
                with pytest.raises(AdmissionUnavailableError, match="redis_"):
                    bad.admit_inference_quota(
                        user_key=_mk("lr28:u"), tenant_key=_mk("lr28:t"),
                        user_limit=5, user_window_seconds=60,
                        tenant_limit=5, tenant_window_seconds=60,
                    )
            finally:
                bad.close()

        _run_scenario("LR-28", _lr28)

        # LR-29: No production memory fallback
        def _lr29() -> None:
            prod_cfg = Settings(
                geobal_env="production",
                secret_key="p" * 48,  # noqa: S106
                redis_url=_LIVE_URL,
                inference_rate_limit_user_max=5,
                inference_rate_limit_user_window_seconds=60,
                inference_rate_limit_tenant_max=10,
                inference_rate_limit_tenant_window_seconds=60,
            )
            with pytest.raises(CodedHTTPException) as exc:
                enforce_inference_rate_limits(
                    InMemoryCacheAdapter(healthy=True),
                    prod_cfg,
                    user_id=uuid.uuid4(),
                    organization_id=uuid.uuid4(),
                )
            assert exc.value.status_code == 503 and exc.value.error_code == "ADMISSION_UNAVAILABLE"

        _run_scenario("LR-29", _lr29)

        # LR-30: No unsafe retry after ambiguous post-execution transport failure
        # (Synthetic fault wrapper around REAL Redis execution — NOT a real network partition.)
        def _lr30() -> None:
            uk, tk = _mk("lr30:u"), _mk("lr30:t")
            calls = 0
            real_eval = raw.eval

            def _drop_after_exec(*args: Any, **kwargs: Any) -> Any:
                nonlocal calls
                calls += 1
                real_eval(*args, **kwargs)
                raise redis.exceptions.TimeoutError("synthetic lost reply after execution")

            fault_adapter = RedisCacheAdapter(_LIVE_URL, socket_timeout_seconds=2.0)
            try:
                fault_adapter._client.eval = _drop_after_exec  # type: ignore[method-assign]
                with pytest.raises(AdmissionUnavailableError, match="redis_timeout"):
                    fault_adapter.admit_inference_quota(
                        user_key=uk, tenant_key=tk, user_limit=5, user_window_seconds=60,
                        tenant_limit=5, tenant_window_seconds=60,
                    )
                assert calls == 1
                assert raw.get(uk) == "1" and raw.get(tk) == "1"
            finally:
                fault_adapter.close()

        _run_scenario("LR-30", _lr30)

        # LR-31: Pinned-client compatibility & retry policy verification
        def _lr31() -> None:
            kwargs = raw.connection_pool.connection_kwargs
            retry = kwargs["retry"]
            assert retry._retries == 0
            assert isinstance(retry._backoff, NoBackoff)
            assert kwargs["retry_on_timeout"] is False
            assert kwargs["retry_on_error"] == []
            assert redis.__version__

        _run_scenario("LR-31", _lr31)
    finally:
        # LR-32: Explicit per-key namespace cleanup (ZERO FLUSHALL)
        if created_keys:
            raw.delete(*sorted(created_keys))
        remaining = sum(int(raw.exists(k)) for k in created_keys)
        adapter.close()

    if remaining == 0:
        passed.append("LR-32")
    else:
        failed.append("LR-32")

    total = 32
    skipped = max(0, total - len(passed) - len(failed))
    print(f"LIVE_INFERENCE_REDIS_VERSION={server_version}")
    print(f"LIVE_INFERENCE_REDIS_CLIENT_VERSION={redis.__version__}")
    print(f"LIVE_INFERENCE_REDIS_SCENARIOS_TOTAL={total}")
    print(f"LIVE_INFERENCE_REDIS_SCENARIOS_PASSED={len(passed)}")
    print(f"LIVE_INFERENCE_REDIS_SCENARIOS_FAILED={len(failed)}")
    print(f"LIVE_INFERENCE_REDIS_SCENARIOS_SKIPPED={skipped}")
    print(f"LIVE_INFERENCE_REDIS_ATOMICITY_VERIFIED={'true' if atomicity_ok else 'false'}")
    assert remaining == 0, f"Cleanup left {remaining} live Redis test keys"
    assert len(passed) == 32 and not failed
