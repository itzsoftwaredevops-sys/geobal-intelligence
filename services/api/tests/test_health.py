"""Tests for health probes, error envelopes, security headers, and ML baseline status."""

from __future__ import annotations

from pathlib import Path

from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine


def test_health_live_returns_ok_and_security_headers(test_client: TestClient) -> None:
    response = test_client.get("/health/live", headers={"X-Request-ID": "req-test-123"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "geobal-api"
    assert response.headers["X-Request-ID"] == "req-test-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_health_ready_returns_200_when_dependencies_healthy(test_client: TestClient) -> None:
    response = test_client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["components"]["database"]["status"] == "healthy"
    assert body["components"]["cache"]["status"] == "healthy"
    assert body["components"]["storage"]["status"] == "healthy"


def test_health_ready_returns_503_when_dependency_unhealthy(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str
) -> None:
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="memory://test",
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=False),
        storage=LocalFilesystemStorageAdapter(tmp_path / "storage", healthy=True),
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "unavailable"
        assert body["components"]["cache"]["status"] == "unavailable"


def test_meta_and_honest_not_trained_ml_status(test_client: TestClient) -> None:
    meta = test_client.get("/api/v1/meta")
    assert meta.status_code == 200
    meta_body = meta.json()
    assert meta_body["api_version"] == "v1"
    assert meta_body["cropvision_default_status"] == "NOT_TRAINED"
    assert len(meta_body["planned_domains"]) == 18

    ml_status = test_client.get("/api/v1/ml/status")
    assert ml_status.status_code == 200
    ml_body = ml_status.json()
    assert ml_body["default_status"] == "NOT_TRAINED"
    assert {m["crop_code"] for m in ml_body["models"]} == {"maize", "rice", "sorghum"}
    assert all(m["status"] == "NOT_TRAINED" for m in ml_body["models"])
    assert all(m["independent_eval_completed"] is False for m in ml_body["models"])


def test_404_uses_standard_error_envelope(test_client: TestClient) -> None:
    response = test_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert body["error"]["request_id"]
    assert body["error"]["timestamp"]
