"""Deterministic tests for atomic API inference quotas and fail-closed admission (Phase 24)."""

from __future__ import annotations

import ast
import concurrent.futures
import io
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

import pyotp
import pytest
import redis.exceptions
import sqlalchemy as sa
from app.adapters.cache import (
    _INFERENCE_QUOTA_LUA,
    AdmissionUnavailableError,
    InMemoryCacheAdapter,
    QuotaAdmissionResult,
    RedisCacheAdapter,
    _parse_quota_lua_result,
)
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import MetricsRegistry
from app.core.security import CodedHTTPException, enforce_inference_rate_limits
from app.db.models import Membership, Role
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from ml.inference.engine import InferenceOutput, NotTrainedInferenceBackend
from PIL import Image
from redis.backoff import NoBackoff
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


class _FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _SpyStorage(LocalFilesystemStorageAdapter):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir, healthy=True)
        self.get_bytes_calls = 0

    def get_bytes(self, object_key: str, *, expected_sha256: str | None = None) -> bytes:
        self.get_bytes_calls += 1
        return super().get_bytes(object_key, expected_sha256=expected_sha256)


class _SpyBackend(NotTrainedInferenceBackend):
    def __init__(self) -> None:
        self.predict_calls = 0

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        self.predict_calls += 1
        return super().predict(image_bytes, crop_code=crop_code)


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(50, 150, 70)).save(buf, format="PNG")
    return buf.getvalue()


def _register_org_user_and_obs(
    client: TestClient,
    email: str,
    slug: str,
    *,
    upload_image: bool = True,
) -> tuple[dict[str, str], str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "Scout"},
    )
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}
    secret = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
    ver = client.post(
        "/api/v1/auth/mfa/verify",
        headers=h,
        json={"totp_code": pyotp.TOTP(secret).now()},
    )
    h = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    org_id = client.post(
        "/api/v1/organizations/",
        headers=h,
        json={"name": slug, "slug": slug, "country_code": "NG"},
    ).json()["id"]
    farm_id = client.post(
        "/api/v1/farms/",
        headers=h,
        json={
            "organization_id": org_id,
            "name": f"Farm {slug}",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]
    field_id = client.post(
        "/api/v1/fields/",
        headers=h,
        json={"farm_id": farm_id, "name": "Plot 1"},
    ).json()["id"]
    obs_id = client.post(
        "/api/v1/crop-health/observations",
        headers=h,
        json={"field_id": field_id},
    ).json()["id"]
    if upload_image:
        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=h,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up.status_code == 201
    return h, org_id, obs_id


def _register_second_user_in_org(
    client: TestClient,
    db_session: Session,
    org_id: str,
    email: str,
) -> dict[str, str]:
    from uuid import UUID

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "Scout Two"},
    )
    user_id = UUID(reg.json()["id"])
    role_row = db_session.scalar(sa.select(Role).where(Role.name == "EXTENSION_OFFICER"))
    assert role_row is not None
    db_session.add(
        Membership(
            user_id=user_id,
            organization_id=UUID(org_id),
            role_id=role_row.id,
            status="ACTIVE",
        )
    )
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _dev_quota_settings(
    tmp_path: Path,
    temp_db_url: str,
    *,
    user_max: int | None = 2,
    user_window: int | None = 60,
    tenant_max: int | None = 3,
    tenant_window: int | None = 120,
    backend: str | None = "memory",
    redis_url: str = "memory://quota-test",
) -> Settings:
    return Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url=redis_url,
        inference_admission_backend=backend,  # type: ignore[arg-type]
        inference_rate_limit_user_max=user_max,
        inference_rate_limit_user_window_seconds=user_window,
        inference_rate_limit_tenant_max=tenant_max,
        inference_rate_limit_tenant_window_seconds=tenant_window,
    )


def test_a01_to_a15_memory_quota_boundaries_isolation_and_retry_after() -> None:
    """A01–A10, A15 & RP-G01/03/04/07: deterministic fake-clock fixed-window parity."""
    clock = _FakeClock(1000.0)
    cache = InMemoryCacheAdapter(healthy=True, clock=clock)
    org_a, org_b = uuid4(), uuid4()
    user_1, user_2 = uuid4(), uuid4()

    # P24-F04: User-wide quota key shared across orgs; tenant-wide key per organization.
    uk_1 = f"rl:v1:infer:user:{user_1}"
    uk_2 = f"rl:v1:infer:user:{user_2}"
    tk_a = f"rl:v1:infer:tenant:{org_a}"
    tk_b = f"rl:v1:infer:tenant:{org_b}"

    # A01, A02, A03: user_limit=2, user_window=10, tenant_limit=3, tenant_window=30
    r1 = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r1 == QuotaAdmissionResult(allowed=True, reason="ADMITTED", retry_after_seconds=None)

    # Advance 4s: existing TTL must NOT be refreshed (OD-RP-01.1)
    clock.advance(4.0)
    r2 = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r2.allowed is True

    # A04: user_1 exhausted (remaining user TTL = 6s, tenant still has 1 left)
    r3 = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r3 == QuotaAdmissionResult(
        allowed=False, reason="USER_EXHAUSTED", retry_after_seconds=6
    )

    # P24-F04: Same user_1 in org_b is STILL blocked by user-wide quota without consuming org_b!
    r_b_blocked = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_b,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r_b_blocked == QuotaAdmissionResult(
        allowed=False, reason="USER_EXHAUSTED", retry_after_seconds=6
    )

    # A05, A08: user_2 in same org consumes the 3rd tenant slot (user_2 count=1, tenant=3)
    r4 = cache.admit_inference_quota(
        user_key=uk_2,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r4.allowed is True

    # A06: tenant exhausted while user_2 still has user capacity (tenant rem = 26s)
    r5 = cache.admit_inference_quota(
        user_key=uk_2,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r5 == QuotaAdmissionResult(
        allowed=False, reason="TENANT_EXHAUSTED", retry_after_seconds=26
    )

    # A07: both exhausted -> Retry-After uses max(user_rem=6, tenant_rem=26) = 26
    r6 = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r6 == QuotaAdmissionResult(
        allowed=False, reason="BOTH_EXHAUSTED", retry_after_seconds=26
    )

    # A09 & A10: different user_2 in different tenant org_b unaffected by org_a tenant exhaustion
    r_b = cache.admit_inference_quota(
        user_key=uk_2,
        tenant_key=tk_b,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r_b.allowed is True

    # A15: advance past user_1 window (remaining tenant TTL = 19.3 -> rounds UP to 20s)
    clock.advance(6.7)
    r_ceil = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r_ceil == QuotaAdmissionResult(
        allowed=False, reason="TENANT_EXHAUSTED", retry_after_seconds=20
    )

    # Advance past tenant window -> resets cleanly
    clock.advance(20.0)
    r_reset = cache.admit_inference_quota(
        user_key=uk_1,
        tenant_key=tk_a,
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=3,
        tenant_window_seconds=30,
    )
    assert r_reset.allowed is True


def test_memory_adapter_concurrency_and_bounded_sweep() -> None:
    # P24-F06: Reject invalid max_quota_entries strictly (no silent clamping)
    for bad_cap in (0, 1, -5, True, False):
        with pytest.raises(ValueError, match="max_quota_entries"):
            InMemoryCacheAdapter(max_quota_entries=bad_cap)  # type: ignore[arg-type]

    clock = _FakeClock(50.0)
    cache = InMemoryCacheAdapter(healthy=True, clock=clock, max_quota_entries=4)

    def _attempt(_i: int) -> bool:
        return cache.admit_inference_quota(
            user_key="rl:v1:infer:user:u1",
            tenant_key="rl:v1:infer:tenant:t1",
            user_limit=3,
            user_window_seconds=60,
            tenant_limit=3,
            tenant_window_seconds=60,
        ).allowed

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(_attempt, range(20)))
    assert outcomes.count(True) == 3
    assert outcomes.count(False) == 17
    assert cache.quota_entry_count == 2  # capacity minus 2

    # Second tenant + new user fills exact capacity (4 total active keys)
    assert cache.admit_inference_quota(
        user_key="rl:v1:infer:user:u2",
        tenant_key="rl:v1:infer:tenant:t2",
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=2,
        tenant_window_seconds=10,
    ).allowed is True
    assert cache.quota_entry_count == 4

    # Existing active identity at capacity is STILL admitted (no active eviction)
    assert cache.admit_inference_quota(
        user_key="rl:v1:infer:user:u2",
        tenant_key="rl:v1:infer:tenant:t2",
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=2,
        tenant_window_seconds=10,
    ).allowed is True
    assert cache.quota_entry_count == 4

    # Third tenant fails closed due to max_quota_entries=4; active u2 stays exhausted (no bypass)
    with pytest.raises(AdmissionUnavailableError, match="memory_quota_capacity_exceeded"):
        cache.admit_inference_quota(
            user_key="rl:v1:infer:user:u3",
            tenant_key="rl:v1:infer:tenant:t3",
            user_limit=2,
            user_window_seconds=10,
            tenant_limit=2,
            tenant_window_seconds=10,
        )
    assert cache.quota_entry_count == 4
    still_blocked = cache.admit_inference_quota(
        user_key="rl:v1:infer:user:u2",
        tenant_key="rl:v1:infer:tenant:t2",
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=2,
        tenant_window_seconds=10,
    )
    assert still_blocked.allowed is False and still_blocked.reason == "BOTH_EXHAUSTED"

    # Both-or-neither allocation when only 1 slot remains (capacity=5)
    c5 = InMemoryCacheAdapter(healthy=True, clock=clock, max_quota_entries=5)
    assert c5.admit_inference_quota(
        user_key="rl:v1:infer:user:a",
        tenant_key="rl:v1:infer:tenant:1",
        user_limit=2,
        user_window_seconds=60,
        tenant_limit=2,
        tenant_window_seconds=60,
    ).allowed is True
    assert c5.admit_inference_quota(
        user_key="rl:v1:infer:user:b",
        tenant_key="rl:v1:infer:tenant:2",
        user_limit=2,
        user_window_seconds=60,
        tenant_limit=2,
        tenant_window_seconds=60,
    ).allowed is True
    assert c5.quota_entry_count == 4
    with pytest.raises(AdmissionUnavailableError, match="memory_quota_capacity_exceeded"):
        c5.admit_inference_quota(
            user_key="rl:v1:infer:user:c",
            tenant_key="rl:v1:infer:tenant:3",
            user_limit=2,
            user_window_seconds=60,
            tenant_limit=2,
            tenant_window_seconds=60,
        )
    assert c5.quota_entry_count == 4  # neither new key allocated

    # Advance past u2/t2 expiry (10s) -> sweep reclaims 2 entries so u3/t3 fits cleanly
    clock.advance(11.0)
    assert cache.admit_inference_quota(
        user_key="rl:v1:infer:user:u3",
        tenant_key="rl:v1:infer:tenant:t3",
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=2,
        tenant_window_seconds=10,
    ).allowed is True
    assert cache.quota_entry_count == 4

    # Advance past all expiries -> clean reclaim
    clock.advance(61.0)
    assert cache.admit_inference_quota(
        user_key="rl:v1:infer:user:u4",
        tenant_key="rl:v1:infer:tenant:t4",
        user_limit=2,
        user_window_seconds=10,
        tenant_limit=2,
        tenant_window_seconds=10,
    ).allowed is True
    assert cache.quota_entry_count == 2


def test_p24_f04_cross_org_user_wide_quota_and_global_admin_no_bypass(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """P24-F04: Single user across two orgs shares user-wide quota; GLOBAL_ADMIN has no bypass."""
    from uuid import UUID

    seed_reference_data(db_session)
    clock = _FakeClock(400.0)
    cache = InMemoryCacheAdapter(healthy=True, clock=clock)
    storage = _SpyStorage(tmp_path / "storage")
    backend = _SpyBackend()
    settings = _dev_quota_settings(
        tmp_path,
        temp_db_url,
        user_max=1,
        user_window=60,
        tenant_max=5,
        tenant_window=60,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=cache,
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=backend,
    )
    with TestClient(app) as client:
        h_u1, org_a_id, obs_a = _register_org_user_and_obs(client, "multi@example.com", "multi-a")
        org_b_id = client.post(
            "/api/v1/organizations/",
            headers=h_u1,
            json={"name": "multi-b", "slug": "multi-b", "country_code": "NG"},
        ).json()["id"]
        farm_b_id = client.post(
            "/api/v1/farms/",
            headers=h_u1,
            json={
                "organization_id": org_b_id,
                "name": "Farm B",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_b_id = client.post(
            "/api/v1/fields/",
            headers=h_u1,
            json={"farm_id": farm_b_id, "name": "Plot B1"},
        ).json()["id"]
        obs_b = client.post(
            "/api/v1/crop-health/observations",
            headers=h_u1,
            json={"field_id": field_b_id},
        ).json()["id"]
        assert client.post(
            f"/api/v1/crop-health/observations/{obs_b}/images",
            headers=h_u1,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        ).status_code == 201

        assert client.post(
            f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_u1
        ).status_code == 200
        r_cross = client.post(
            f"/api/v1/crop-health/observations/{obs_b}/analyze", headers=h_u1
        )
        assert r_cross.status_code == 429
        assert r_cross.json()["error"]["code"] == "RATE_LIMITED"
        assert f"rl:v1:infer:tenant:{org_b_id}" not in cache._quota_store

        h_u2 = _register_second_user_in_org(client, db_session, org_b_id, "u2-b@example.com")
        assert client.post(
            f"/api/v1/crop-health/observations/{obs_b}/analyze", headers=h_u2
        ).status_code == 200

        ga_role = db_session.scalar(sa.select(Role).where(Role.name == "GLOBAL_ADMIN"))
        assert ga_role is not None
        ga_reg = client.post(
            "/api/v1/auth/register",
            json={"email": "ga-q@example.com", "password": "SafePass1234", "full_name": "GA"},
        )
        db_session.add(
            Membership(
                user_id=UUID(ga_reg.json()["id"]),
                organization_id=UUID(org_a_id),
                role_id=ga_role.id,
                status="ACTIVE",
            )
        )
        db_session.commit()
        ga_login = client.post(
            "/api/v1/auth/login",
            json={"email": "ga-q@example.com", "password": "SafePass1234"},
        )
        h_ga = {"Authorization": f"Bearer {ga_login.json()['access_token']}"}
        assert client.post(
            f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_ga
        ).status_code == 200
        assert client.post(
            f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_ga
        ).status_code == 429


def test_a11_to_a14_route_ordering_zero_downstream_calls_and_metrics(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """A11–A14 & RP-G06/08: auth/RBAC/ownership before quota, quota before storage/inference."""
    seed_reference_data(db_session)
    clock = _FakeClock(200.0)
    cache = InMemoryCacheAdapter(healthy=True, clock=clock)
    storage = _SpyStorage(tmp_path / "storage")
    backend = _SpyBackend()
    settings = _dev_quota_settings(
        tmp_path,
        temp_db_url,
        user_max=1,
        user_window=60,
        tenant_max=2,
        tenant_window=60,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=cache,
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=backend,
    )

    with TestClient(app) as client:
        h_a1, org_a_id, obs_a = _register_org_user_and_obs(client, "qa1@example.com", "q-org-a")
        h_a2 = _register_second_user_in_org(client, db_session, org_a_id, "qa2@example.com")
        h_b, _org_b_id, _obs_b = _register_org_user_and_obs(client, "qb1@example.com", "q-org-b")

        # A11: unauthenticated does not consume quota or reach storage/inference
        assert client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze").status_code == 401
        # A13: cross-tenant probe returns 404 without consuming Org A quota
        cross_res = client.post(
            f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_b
        )
        assert cross_res.status_code == 404
        assert storage.get_bytes_calls == 0
        assert backend.predict_calls == 0

        # A01: User A1's 1st call succeeds
        r1 = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a1)
        assert r1.status_code == 200
        assert r1.json()["status"] == "NOT_TRAINED"
        assert storage.get_bytes_calls == 1
        assert backend.predict_calls == 1

        # A04/A14: User A1's 2nd call rejected 429; storage & inference NOT called
        r2 = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a1)
        assert r2.status_code == 429
        assert r2.json()["error"]["code"] == "RATE_LIMITED"
        assert int(r2.headers["Retry-After"]) == 60
        assert storage.get_bytes_calls == 1
        assert backend.predict_calls == 1

        # User A2 in same Org A gets the 2nd tenant slot (proves A1 didn't consume quota on 429)
        r3 = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a2)
        assert r3.status_code == 200
        assert storage.get_bytes_calls == 2
        assert backend.predict_calls == 2

        # User A2 now hits TENANT_EXHAUSTED
        r4 = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a2)
        assert r4.status_code == 429
        assert storage.get_bytes_calls == 2
        assert backend.predict_calls == 2

        # RP-G08: Low-cardinality metrics contain zero user/org/obs UUID labels
        metrics_text = client.get("/metrics").text
        assert 'geobal_inference_admission_total{outcome="ADMITTED",reason="ADMITTED"} 2' in (
            metrics_text
        )
        assert 'geobal_inference_admission_total{outcome="QUOTA_EXCEEDED"' in metrics_text
        assert org_a_id not in metrics_text
        assert obs_a not in metrics_text


def test_g03_unconfigured_development_inference_fails_closed_503(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    storage = _SpyStorage(tmp_path / "storage")
    backend = _SpyBackend()
    settings = _dev_quota_settings(
        tmp_path,
        temp_db_url,
        user_max=None,
        user_window=None,
        tenant_max=None,
        tenant_window=None,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=backend,
    )
    with TestClient(app) as client:
        h_a, _org_a, obs_a = _register_org_user_and_obs(client, "unconf@example.com", "unconf-org")
        res = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a)
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "ADMISSION_UNAVAILABLE"
        assert res.headers.get("Cache-Control") == "no-store"
        assert "Retry-After" not in res.headers
        assert storage.get_bytes_calls == 0
        assert backend.predict_calls == 0


def test_b01_to_b09_redis_lua_contract_no_retry_and_fail_closed(
    tmp_path: Path,
    migrated_engine: Engine,
    temp_db_url: str,
    db_session: Session,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """B01–B10 & RP-G01/02/05: controlled Redis stub verifying script contract & zero retries."""
    # Static check on Lua script: validation runs before SET/INCR, no TTL refresh on INCR.
    assert _INFERENCE_QUOTA_LUA.index("inspect_bucket(KEYS[1])") < _INFERENCE_QUOTA_LUA.index(
        "redis.call('INCR'"
    )
    assert _INFERENCE_QUOTA_LUA.index("inspect_bucket(KEYS[2])") < _INFERENCE_QUOTA_LUA.index(
        "redis.call('SET'"
    )
    assert "EXPIRE" not in _INFERENCE_QUOTA_LUA.replace("PEXPIRE", "")
    assert "MISSING_TTL" in _INFERENCE_QUOTA_LUA
    assert "INVALID_KEY_TYPE" in _INFERENCE_QUOTA_LUA

    # Verify RedisCacheAdapter explicitly disables client-level automatic retries (B09/RP-G05).
    real_cfg_adapter = RedisCacheAdapter(
        "redis://CANARY_REDIS_USER:CANARY_REDIS_PASS@127.0.0.1:6399/0",
        socket_timeout_seconds=1.0,
    )
    try:
        conn_retry = real_cfg_adapter.client.connection_pool.connection_kwargs["retry"]
        assert conn_retry._retries == 0
        assert isinstance(conn_retry._backoff, NoBackoff)
        assert real_cfg_adapter.client.connection_pool.connection_kwargs["retry_on_timeout"] is (
            False
        )
        assert real_cfg_adapter.client.connection_pool.connection_kwargs["retry_on_error"] == []
    finally:
        real_cfg_adapter.close()

    # Verify strict response parser (B04–B08)
    for bad_resp in (
        None,
        "OK",
        [1, "ADMITTED"],
        [True, "ADMITTED", 0],
        [1, "WRONG", 0],
        [1, "ADMITTED", 1000],
        [0, "USER_EXHAUSTED", 0],
        [0, "USER_EXHAUSTED", -5],
        [0, "UNKNOWN", 1000],
        [-1, "MISSING_TTL", 0],
        [-1, "INVALID_KEY_TYPE", 0],
        [-1, "INVALID_COUNTER", 0],
        [-1, "COUNTER_OUT_OF_RANGE", 0],
        [-1, "INVALID_TTL", 0],
        [99, "ADMITTED", 0],
    ):
        with pytest.raises(AdmissionUnavailableError):
            _parse_quota_lua_result(bad_resp)

    assert _parse_quota_lua_result([0, "USER_EXHAUSTED", 1001]) == QuotaAdmissionResult(
        allowed=False, reason="USER_EXHAUSTED", retry_after_seconds=2
    )

    # Verify B01–B03 fail closed with zero retries and sanitized 503 via route
    seed_reference_data(db_session)
    canary = "CANARY_SECRET_REDIS_PW_9876"
    eval_calls: list[tuple[Any, ...]] = []
    next_exc: list[Exception | None] = [redis.exceptions.ConnectionError(f"failed {canary}")]

    class _StubRedis:
        def eval(self, script: str, numkeys: int, *args: Any) -> Any:
            if numkeys == 1:
                return 1
            eval_calls.append((script, numkeys, *args))
            if next_exc[0] is not None:
                raise next_exc[0]
            return [1, "ADMITTED", 0]

        def close(self) -> None:
            return None

    redis_adapter = RedisCacheAdapter.__new__(RedisCacheAdapter)
    redis_adapter._client = _StubRedis()  # type: ignore[assignment]
    storage = _SpyStorage(tmp_path / "storage")
    backend = _SpyBackend()
    settings = _dev_quota_settings(
        tmp_path,
        temp_db_url,
        backend="redis",
        redis_url="redis://127.0.0.1:6379/0",
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=redis_adapter,
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=backend,
    )
    caplog.set_level(logging.WARNING)
    with TestClient(app) as client:
        h_a, _org_a, obs_a = _register_org_user_and_obs(client, "red@example.com", "red-org")
        for exc in (
            redis.exceptions.ConnectionError(f"conn {canary}"),
            redis.exceptions.TimeoutError(f"timeout {canary}"),
            redis.exceptions.ResponseError(f"lua err {canary}"),
        ):
            before_calls = len(eval_calls)
            next_exc[0] = exc
            res = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a)
            assert res.status_code == 503
            assert res.json()["error"]["code"] == "ADMISSION_UNAVAILABLE"
            assert canary not in res.text
            assert canary not in caplog.text
            assert "Retry-After" not in res.headers
            # Exactly 1 eval call (zero ambiguous retry!)
            assert len(eval_calls) == before_calls + 1
            assert storage.get_bytes_calls == 0
            assert backend.predict_calls == 0

        # Recovery when Redis returns healthy result (independent new request)
        next_exc[0] = None
        ok_res = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a)
        assert ok_res.status_code == 200
        assert storage.get_bytes_calls == 1
        assert backend.predict_calls == 1


def test_b10_no_memory_fallback_outside_development() -> None:
    prod_cfg = Settings(
        geobal_env="production",
        secret_key="p" * 48,  # noqa: S106
        redis_url="redis://localhost:6379/0",
        inference_rate_limit_user_max=5,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=10,
        inference_rate_limit_tenant_window_seconds=60,
    )
    mem = InMemoryCacheAdapter(healthy=True)
    metrics = MetricsRegistry()
    with pytest.raises(CodedHTTPException) as exc_info:
        enforce_inference_rate_limits(
            mem,
            prod_cfg,
            user_id=uuid4(),
            organization_id=uuid4(),
            metrics=metrics,
        )
    assert exc_info.value.status_code == 503
    assert exc_info.value.error_code == "ADMISSION_UNAVAILABLE"


def test_static_crop_health_is_sole_api_inference_route() -> None:
    api_dir = Path(__file__).resolve().parents[1] / "app" / "api"
    callers: list[str] = []
    for py_file in sorted(api_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "predict"
            ):
                callers.append(py_file.name)
    assert callers == ["crop_health.py"]
