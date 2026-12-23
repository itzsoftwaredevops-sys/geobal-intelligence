"""Phase 21 Workstreams A/B/E: Migration/drill harness safety & failure observability tests."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.logging import JsonLogFormatter
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from verify_pg_migration_lifecycle import (  # noqa: E402
    compare_snapshots,
    validate_disposable_pg_url,
)


def test_pg_migration_harness_safety_guards_and_snapshot_diff() -> None:
    assert validate_disposable_pg_url("postgresql+psycopg://u:p@localhost:5432/postgres")
    assert validate_disposable_pg_url("postgresql://u:p@127.0.0.1:5432/postgres")
    with pytest.raises(ValueError, match="non-local"):
        validate_disposable_pg_url("postgresql://u:p@prod.db.example.com:5432/geobal")
    with pytest.raises(ValueError, match="postgresql"):
        validate_disposable_pg_url("sqlite:///local.db")

    snap_a = {
        "row_counts": {"farms": 1, "fields": 1},
        "pk_sets": {"farms": ["id-1"]},
        "spatial_values": {"farms.centroid": [{"id": "id-1", "srid": 4326, "wkt": "POINT(8 12)"}]},
        "gist_indexes": ["ix_farms_centroid_gist"],
        "extensions": ["pgcrypto", "postgis"],
    }
    assert compare_snapshots(snap_a, snap_a) == []

    snap_bad = {
        **snap_a,
        "row_counts": {"farms": 0, "fields": 1},
        "spatial_values": {"farms.centroid": [{"id": "id-1", "srid": 3857, "wkt": "POINT(8 12)"}]},
    }
    drifts = compare_snapshots(snap_a, snap_bad)
    assert any("row_count drift" in d for d in drifts)
    assert any("spatial geometry/SRID drift" in d for d in drifts)


def test_health_failure_and_storage_error_observability_without_secret_leakage(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str
) -> None:
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=False),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media", healthy=False),
        queue=InMemoryTaskQueue(),
    )
    app.state.metrics.record_storage_error("put_bytes", "HTTP_503")

    with TestClient(app) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 503
        body = ready.json()
        assert body["components"]["cache"]["status"] == "unavailable"
        assert body["components"]["storage"]["status"] == "unavailable"

        metrics = client.get("/metrics").text
        assert 'geobal_dependency_health_failures_total{component="cache"} 1' in metrics
        assert 'geobal_dependency_health_failures_total{component="storage"} 1' in metrics
        assert 'geobal_storage_errors_total{operation="put_bytes",error_type="HTTP_503"} 1' in (
            metrics
        )

    # Confirm log formatter redacts sensitive credentials/GPS/tokens/presigned URLs
    formatter = JsonLogFormatter("geobal-api")
    rec = logging.LogRecord("test", logging.WARNING, __file__, 1, "dep_fail", (), None)
    rec.extra_fields = {
        "component": "storage",
        "presigned_url": "https://s3.test?X-Amz-Signature=secret",
        "latitude": 12.001,
        "longitude": 8.523,
        "access_token": "jwt-secret",
    }
    out = formatter.format(rec)
    for forbidden in ("X-Amz-Signature=secret", "12.001", "8.523", "jwt-secret"):
        assert forbidden not in out


def test_backup_and_drill_scripts_include_schema_version_and_safety_guards() -> None:
    root = Path(__file__).resolve().parents[3]
    backup = (root / "infrastructure" / "database" / "backup.sh").read_text(encoding="utf-8")
    drill = (root / "infrastructure" / "database" / "run_backup_restore_drill.sh").read_text(
        encoding="utf-8"
    )
    assert '"schema_version": "${SCHEMA_VERSION}"' in backup
    assert "REFUSED: PG_ADMIN_URL must target a local disposable host" in drill
    assert "NO_CONFIRM_EXIT" in drill
    assert "TAMPER_EXIT" in drill
    assert "RESTORE_SECONDS" in drill
    assert 'DROP DATABASE IF EXISTS \\"${SRC_DB}\\"' in drill
