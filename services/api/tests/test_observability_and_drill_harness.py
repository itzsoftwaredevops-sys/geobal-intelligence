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
    EXPECTED_0001_APP_TABLES,
    EXPECTED_0002_APP_TABLES,
    HISTORICAL_0001_COMMIT,
    HISTORICAL_0001_FIXTURE,
    HISTORICAL_0001_SHA256,
    PHASE_20_TABLES,
    _make_alembic_cfg,
    assert_expected_app_tables,
    build_historical_alembic_dir,
    capture_snapshot,
    compare_snapshots,
    historical_metadata_scope,
    partition_tables,
    validate_disposable_pg_url,
    verify_historical_0001_fixture,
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
    assert 'ALEMBIC_SRC_URL="postgresql+psycopg://' in drill
    assert 'awk -v f="${TAMPERED}"' in drill
    assert 'DST_GIST}" != "8"' in drill
    assert 'bash "${BACKUP_SCRIPT}"' in drill
    assert 'bash "${RESTORE_SCRIPT}"' in drill
    assert '"encrypted": true' in drill
    assert '"manifest_version": "2.0"' in drill
    assert '"schema_version": "20261226_0003"' in drill
    assert "DR_HMAC_VERIFIED=true" in drill
    assert "DR_WRONG_KEY_REJECTED=true" in drill
    assert "DR_MANIFEST_TAMPER_REJECTED=true" in drill
    assert "DR_UNSAFE_TARGET_REJECTED=true" in drill
    assert '"off_host_uploaded": false' in drill
    assert "string_agg(id::text" in drill
    # Ensure zero direct executable-bit-dependent script invocations remain
    for line in drill.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or "=" in stripped.split(" ")[0]:
            continue
        if '"${BACKUP_SCRIPT}"' in stripped or '"${RESTORE_SCRIPT}"' in stripped:
            assert 'bash "${BACKUP_SCRIPT}"' in stripped or 'bash "${RESTORE_SCRIPT}"' in stripped


def test_ci_workflow_isolates_reliability_jobs_without_pyyaml() -> None:
    root = Path(__file__).resolve().parents[3]
    ci_text = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for job_key in (
        "  frontend:",
        "  backend-static-and-unit:",
        "  postgres-migrations:",
        "  backup-restore-drill:",
        "  redis-worker-reliability:",
        "  supply-chain-security:",
    ):
        assert job_key in ci_text
    assert "bash ../../infrastructure/database/run_backup_restore_drill.sh" in ci_text
    assert "GEOBAL_LIVE_REDIS_URL: redis://localhost:6379/0" in ci_text
    assert "tests/test_redis_worker_reliability.py" in ci_text


def test_postgis_extension_table_exclusion_and_exact_table_set_validation() -> None:
    raw_0001 = sorted(EXPECTED_0001_APP_TABLES | {"spatial_ref_sys", "alembic_version"})
    app_0001, ext_0001 = partition_tables(raw_0001)
    assert ext_0001 == ["spatial_ref_sys"]
    assert_expected_app_tables(app_0001, EXPECTED_0001_APP_TABLES, context="test_0001")

    # Dynamically discovered extension-owned relation is also separated cleanly
    raw_ext = sorted(EXPECTED_0002_APP_TABLES | {"spatial_ref_sys", "custom_ext_tbl"})
    app_0002, ext_0002 = partition_tables(raw_ext, extension_owned={"custom_ext_tbl"})
    assert ext_0002 == ["custom_ext_tbl", "spatial_ref_sys"]
    assert_expected_app_tables(app_0002, EXPECTED_0002_APP_TABLES, context="test_0002")

    # Exact set check catches swapped table even when integer count matches (40 == 40)
    swapped = (EXPECTED_0001_APP_TABLES - {"farms"}) | {"rogue_table"}
    assert len(swapped) == len(EXPECTED_0001_APP_TABLES)
    with pytest.raises(
        AssertionError,
        match=r"missing=\['farms'\] unexpected=\['rogue_table'\]",
    ):
        assert_expected_app_tables(swapped, EXPECTED_0001_APP_TABLES, context="swapped")


def test_historical_0001_fixture_identity_matches_commit_06d2184() -> None:
    import subprocess

    digest = verify_historical_0001_fixture(HISTORICAL_0001_FIXTURE)
    assert digest == HISTORICAL_0001_SHA256
    assert b"_PHASE20_TABLES" in HISTORICAL_0001_FIXTURE.read_bytes()
    assert b"_INITIAL_40_TABLES" not in HISTORICAL_0001_FIXTURE.read_bytes()

    # Cross-check against git object when full history is present (e.g., local dev repo)
    import shutil

    git_exe = shutil.which("git")
    if git_exe is not None:
        proc = subprocess.run(  # noqa: S603
            [
                git_exe,
                "show",
                f"{HISTORICAL_0001_COMMIT}:services/api/alembic/versions/"
                "20261222_0001_initial_geobal_schema.py",
            ],
            capture_output=True,
            check=False,
        )
        if proc.returncode == 0:
            assert HISTORICAL_0001_FIXTURE.read_bytes() == proc.stdout


def test_historical_06d2184_fixture_upgrade_downgrade_reupgrade_sqlite(tmp_path: Path) -> None:
    """Execute verbatim 06d2184 historical 0001 -> current 0002 -> 0001 -> 0002 on SQLite."""
    import uuid
    from datetime import UTC, datetime

    import sqlalchemy as sa
    from alembic import command
    from app.db.session import create_db_engine

    db_url = f"sqlite:///{(tmp_path / 'hist_06d2184.db').as_posix()}"
    hist_alembic_dir = build_historical_alembic_dir(tmp_path / "hist_mig")
    hist_cfg = _make_alembic_cfg(db_url, script_location=hist_alembic_dir)
    current_cfg = _make_alembic_cfg(db_url)

    # 1. Initialize using verbatim 06d2184 historical 0001
    with historical_metadata_scope():
        command.upgrade(hist_cfg, "20261222_0001")
    engine = create_db_engine(db_url)
    now = datetime.now(UTC).isoformat()
    uid, oid, rid = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    mid, fid, fld_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    obs_id, img_id = str(uuid.uuid4()), str(uuid.uuid4())

    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO users (id, email, full_name, password_hash, preferred_language, "
                "mfa_enabled, status, is_simulated, created_at, updated_at) "
                "VALUES (:id, 'h@example.invalid', 'H', 'pw', 'en', 0, 'ACTIVE', 1, :ts, :ts)"
            ),
            {"id": uid, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO organizations (id, name, slug, org_type, country_code, timezone, "
                "status, is_simulated, created_at, updated_at) "
                "VALUES (:id, 'O', 'o-h', 'COOPERATIVE', 'NG', 'UTC', 'ACTIVE', 1, :ts, :ts)"
            ),
            {"id": oid, "ts": now},
        )
        conn.execute(
            sa.text("INSERT INTO roles (id, name, description) VALUES (:id, 'FARMER', 'd')"),
            {"id": rid},
        )
        conn.execute(
            sa.text(
                "INSERT INTO memberships "
                "(id, user_id, organization_id, role_id, status, joined_at) "
                "VALUES (:id, :u, :o, :r, 'ACTIVE', :ts)"
            ),
            {"id": mid, "u": uid, "o": oid, "r": rid, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO farms (id, organization_id, owner_user_id, name, country_code, "
                "admin_region, is_simulated, created_at, updated_at) "
                "VALUES (:id, :o, :u, 'F', 'NG', 'Kano', 1, :ts, :ts)"
            ),
            {"id": fid, "o": oid, "u": uid, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO fields (id, organization_id, farm_id, name, is_simulated, "
                "created_at, updated_at) VALUES (:id, :o, :f, 'P', 1, :ts, :ts)"
            ),
            {"id": fld_id, "o": oid, "f": fid, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO observations (id, organization_id, farm_id, field_id, submitted_by, "
                "observed_at, notes, sync_source, is_simulated, created_at, updated_at) "
                "VALUES (:id, :o, :f, :fld, :u, :ts, 'n', 'ONLINE', 1, :ts, :ts)"
            ),
            {"id": obs_id, "o": oid, "f": fid, "fld": fld_id, "u": uid, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO crop_images (id, organization_id, observation_id, object_key, "
                "sha256_hash, mime_type, width_px, height_px, size_bytes, quality_status, "
                "captured_at, is_simulated) "
                "VALUES (:id, :o, :obs, 'k/1.png', 'sha', 'image/png', 64, 64, 128, "
                "'PENDING', :ts, 1)"
            ),
            {"id": img_id, "o": oid, "obs": obs_id, "ts": now},
        )
        snap_0001 = capture_snapshot(conn)
    assert_expected_app_tables(snap_0001["tables"], EXPECTED_0001_APP_TABLES, context="hist_0001")

    # 2. Upgrade to current 0002
    command.upgrade(current_cfg, "20261223_0002")
    with engine.connect() as conn:
        snap_0002 = capture_snapshot(conn)
    assert_expected_app_tables(snap_0002["tables"], EXPECTED_0002_APP_TABLES, context="up_0002")
    assert compare_snapshots(snap_0001, snap_0002) == []

    # 3. Downgrade to 0001 (drops ONLY Phase 20 tables)
    command.downgrade(current_cfg, "20261222_0001")
    with engine.connect() as conn:
        snap_down = capture_snapshot(conn)
    assert_expected_app_tables(snap_down["tables"], EXPECTED_0001_APP_TABLES, context="down_0001")
    assert compare_snapshots(snap_0001, snap_down) == []
    assert set(snap_0002["tables"]) - set(snap_down["tables"]) == PHASE_20_TABLES

    # 4. Re-upgrade to 0002
    command.upgrade(current_cfg, "20261223_0002")
    with engine.connect() as conn:
        snap_reup = capture_snapshot(conn)
    assert_expected_app_tables(snap_reup["tables"], EXPECTED_0002_APP_TABLES, context="reup_0002")
    assert compare_snapshots(snap_0001, snap_reup) == []
    engine.dispose()
