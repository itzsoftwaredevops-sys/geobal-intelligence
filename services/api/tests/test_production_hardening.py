"""Phase 14 tests: atomic rate limiter, headers, Prometheus /metrics, telemetry & backup drill."""

from __future__ import annotations

import concurrent.futures
import time
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter, RedisCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import get_telemetry_status
from app.core.security import enforce_rate_limit
from app.db.models import Organization
from app.db.seed import seed_reference_data
from app.db.session import create_db_engine
from app.main import create_app
from app.services.backup_drill import (
    run_sqlite_backup_and_restore_drill,
    verify_backup_checksum,
)
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def test_atomic_in_memory_rate_limiter_under_concurrency_and_expiry() -> None:
    cache = InMemoryCacheAdapter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _i: cache.incr_with_ttl("rl:burst", 1), range(40)))
    assert sorted(results) == list(range(1, 41))

    # Window expiry resets counter cleanly.
    time.sleep(1.05)
    assert cache.incr_with_ttl("rl:burst", 5) == 1

    # enforce_rate_limit raises 429 with Retry-After once exceeded.
    enforce_rate_limit(cache, "login:ip1", max_attempts=2, window_seconds=60)
    enforce_rate_limit(cache, "login:ip1", max_attempts=2, window_seconds=60)
    with pytest.raises(HTTPException) as exc_info:
        enforce_rate_limit(cache, "login:ip1", max_attempts=2, window_seconds=60)
    assert exc_info.value.status_code == 429
    assert exc_info.value.headers is not None
    assert exc_info.value.headers["Retry-After"] == "60"


def test_redis_cache_adapter_incr_with_ttl_invokes_atomic_lua() -> None:
    captured: list[tuple[Any, ...]] = []

    class _StubRedisClient:
        def eval(self, script: str, numkeys: int, key: str, ttl: str) -> int:
            captured.append((script, numkeys, key, ttl))
            return 3

    adapter = RedisCacheAdapter.__new__(RedisCacheAdapter)
    adapter._client = _StubRedisClient()  # type: ignore[assignment]
    assert adapter.incr_with_ttl("rl:test", 300) == 3
    assert len(captured) == 1
    assert "INCR" in str(captured[0][0]) and "EXPIRE" in str(captured[0][0])
    assert captured[0][1:] == (1, "rl:test", "300")


def test_security_headers_prometheus_metrics_and_telemetry_status(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str
) -> None:
    strong_secret = "a" * 48
    prod_settings = Settings(
        geobal_env="production",
        secret_key=strong_secret,
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="redis://localhost:6379/0",
        inference_rate_limit_user_max=10,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=50,
        inference_rate_limit_tenant_window_seconds=60,
        metrics_enabled=True,
        metrics_token="secret-scrape-token-123",  # noqa: S106
        sentry_dsn="",
        otel_exporter_otlp_endpoint="",
    )
    tel = get_telemetry_status(prod_settings)
    assert tel.sentry_status == "NOT_CONFIGURED"
    assert tel.otel_status == "NOT_CONFIGURED"

    app = create_app(
        settings=prod_settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "storage", healthy=True),
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        assert (
            live.headers["Content-Security-Policy"]
            == "default-src 'none'; frame-ancestors 'none'"
        )
        assert "max-age=31536000" in live.headers["Strict-Transport-Security"]

        # Auth routes set Cache-Control: no-store
        auth_res = client.post("/api/v1/auth/login", json={})
        assert auth_res.headers.get("Cache-Control") == "no-store"

        # Metrics endpoint enforces X-Metrics-Token
        assert client.get("/metrics").status_code == 401
        assert (
            client.get("/metrics", headers={"X-Metrics-Token": "wrong-token"}).status_code == 401
        )
        ok_metrics = client.get(
            "/metrics", headers={"X-Metrics-Token": "secret-scrape-token-123"}
        )
        assert ok_metrics.status_code == 200
        text = ok_metrics.text
        assert "geobal_http_requests_total" in text
        assert "geobal_http_request_duration_seconds_bucket" in text
        assert 'path="/health/live"' in text

    disabled_settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage2"),
        redis_url="memory://dev-test",
        metrics_enabled=False,
    )
    disabled_app = create_app(
        settings=disabled_settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "storage2", healthy=True),
        queue=InMemoryTaskQueue(),
    )
    with TestClient(disabled_app) as client:
        assert client.get("/metrics").status_code == 404


def test_backup_and_restore_drill_parity_and_tamper_detection(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    db_session.add(
        Organization(
            name="Backup Drill Coop",
            slug="backup-drill-coop",
            org_type="COOPERATIVE",
            country_code="NG",
        )
    )
    db_session.commit()
    migrated_engine.dispose()

    source_db = Path(temp_db_url.replace("sqlite:///", ""))
    drill = run_sqlite_backup_and_restore_drill(source_db, tmp_path / "backups")

    assert drill.checksum_verified is True
    assert drill.parity_verified is True
    assert len(drill.sha256_hex) == 64
    assert drill.source_table_counts == drill.restored_table_counts
    assert drill.source_table_counts["roles"] == 8
    assert drill.source_table_counts["organizations"] == 1

    # Confirm restored DB is readable independently via SQLAlchemy.
    restored_engine = create_db_engine(f"sqlite:///{Path(drill.restored_path).as_posix()}")
    try:
        with Session(restored_engine) as rdb:
            assert (
                rdb.scalar(
                    sa.select(Organization.name).where(Organization.slug == "backup-drill-coop")
                )
                == "Backup Drill Coop"
            )
    finally:
        restored_engine.dispose()

    # Tamper with backup file and confirm checksum verification rejects it.
    bkp = Path(drill.backup_path)
    raw = bytearray(bkp.read_bytes())
    raw[0] ^= 0xFF
    bkp.write_bytes(bytes(raw))
    assert verify_backup_checksum(bkp, Path(drill.checksum_path)) is False
