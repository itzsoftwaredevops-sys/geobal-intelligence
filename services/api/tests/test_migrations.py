"""Alembic migration round-trip (SQLite) and PostGIS offline DDL verification (PostgreSQL)."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from app.db.session import create_db_engine

from conftest import make_alembic_config

REQUIRED_39_ENTITIES = {
    # Identity (6)
    "users",
    "roles",
    "permissions",
    "organizations",
    "memberships",
    "sessions",
    # Agriculture (6)
    "farms",
    "fields",
    "crops",
    "crop_cycles",
    "crop_calendars",
    "farm_memberships",
    # Observations (5)
    "observations",
    "crop_images",
    "diagnoses",
    "field_reports",
    "expert_reviews",
    # Intelligence (5)
    "predictions",
    "recommendations",
    "risk_assessments",
    "alerts",
    "advisory_sessions",
    # Environment (4)
    "weather_observations",
    "satellite_observations",
    "vegetation_indices",
    "environmental_records",
    # Monitoring (3)
    "growth_records",
    "pest_reports",
    "field_activities",
    # ML infrastructure (6)
    "model_versions",
    "inference_records",
    "datasets",
    "dataset_versions",
    "evaluation_runs",
    "training_experiments",
    # Operations & governance (4)
    "notifications",
    "audit_logs",
    "reports",
    "data_access_grants",
}


def test_alembic_upgrade_downgrade_round_trip(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'mig_test.db').as_posix()}"
    cfg = make_alembic_config(url)

    command.upgrade(cfg, "head")
    engine = create_db_engine(url)
    tables_after_up = set(sa.inspect(engine).get_table_names())
    assert REQUIRED_39_ENTITIES.issubset(tables_after_up)
    assert "role_permissions" in tables_after_up
    assert "account_deletion_requests" in tables_after_up
    assert "idempotency_records" in tables_after_up
    engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_db_engine(url)
    tables_after_down = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables_after_down == set()
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_db_engine(url)
    tables_after_reup = set(sa.inspect(engine).get_table_names())
    assert REQUIRED_39_ENTITIES.issubset(tables_after_reup)
    assert "account_deletion_requests" in tables_after_reup
    assert "idempotency_records" in tables_after_reup
    engine.dispose()


def test_postgresql_offline_sql_emits_postgis_geometry_and_gist_indexes() -> None:
    cfg = make_alembic_config("postgresql+psycopg://user:pass@localhost:5432/geobal")
    buf = io.StringIO()
    with redirect_stdout(buf):
        command.upgrade(cfg, "head", sql=True)
    ddl = buf.getvalue()

    assert "CREATE EXTENSION IF NOT EXISTS postgis" in ddl
    assert "CREATE EXTENSION IF NOT EXISTS pgcrypto" in ddl
    assert "geometry(POINT,4326)" in ddl
    assert "geometry(POLYGON,4326)" in ddl
    assert "geometry(MULTIPOLYGON,4326)" in ddl
    assert "USING gist" in ddl
    for table_name in (
        "farms",
        "fields",
        "observations",
        "audit_logs",
        "model_versions",
        "account_deletion_requests",
        "idempotency_records",
    ):
        assert f"CREATE TABLE {table_name}" in ddl


def test_geoalchemy2_postgresql_check_management_handles_none_dialect() -> None:
    """Regression test for live PostGIS CI runs 51201653655 and 51207177827."""
    from app.db.base import GUID, GeoGeometry, JSONType
    from app.db.models import Alert, Farm, Field
    from geoalchemy2.admin.dialects import postgresql as ga_pg
    from sqlalchemy.dialects import postgresql as sa_pg

    assert isinstance(GUID().load_dialect_impl(None), sa.types.CHAR)
    assert isinstance(JSONType().load_dialect_impl(None), sa.JSON)
    assert isinstance(GeoGeometry("POINT", 4326).load_dialect_impl(None), sa.Text)

    assert ga_pg.check_management(Farm.__table__.c.centroid) is False
    assert ga_pg.check_management(Field.__table__.c.boundary) is False
    assert ga_pg.check_management(Alert.__table__.c.target_area) is False

    class _FakePgBind:
        dialect = sa_pg.dialect()

        def execute(self, *_args: object, **_kwargs: object) -> None:
            raise AssertionError("No AddGeometryColumn/DropGeometryColumn DDL should run")

    fake_bind = _FakePgBind()
    for table in (Farm.__table__, Field.__table__, Alert.__table__):
        ga_pg.before_create(table, fake_bind)
        ga_pg.after_create(table, fake_bind)
        ga_pg.before_drop(table, fake_bind)
        ga_pg.after_drop(table, fake_bind)


def test_existing_0001_populated_upgrade_to_0002_and_downgrade_reupgrade(tmp_path: Path) -> None:
    """Simulate an existing 0001 DB with representative rows upgrading to 0002 and rolling back."""
    import uuid
    from datetime import UTC, datetime

    url = f"sqlite:///{(tmp_path / 'existing_0001.db').as_posix()}"
    cfg = make_alembic_config(url)

    # 1. Start strictly at historical revision 20261222_0001
    command.upgrade(cfg, "20261222_0001")
    engine = create_db_engine(url)
    tables_0001 = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert len(tables_0001) == 40
    assert "account_deletion_requests" not in tables_0001
    assert "idempotency_records" not in tables_0001

    now = datetime.now(UTC).isoformat()
    user_id = str(uuid.uuid4())
    org_id = str(uuid.uuid4())
    farm_id = str(uuid.uuid4())
    field_id = str(uuid.uuid4())
    obs_id = str(uuid.uuid4())
    img_id = str(uuid.uuid4())

    # 2. Populate representative pre-existing records
    with engine.begin() as conn:
        ver_before = conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
        assert ver_before == "20261222_0001"
        conn.execute(
            sa.text(
                "INSERT INTO users (id, email, full_name, password_hash, preferred_language, "
                "mfa_enabled, status, is_simulated, created_at, updated_at) "
                "VALUES (:id, :email, :name, :pw, 'en', 0, 'ACTIVE', 0, :ts, :ts)"
            ),
            {"id": user_id, "email": "hist@example.invalid", "name": "Hist", "pw": "h", "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO organizations (id, name, slug, org_type, country_code, timezone, "
                "status, is_simulated, created_at, updated_at) "
                "VALUES (:id, 'Hist Coop', 'hist-coop', 'COOPERATIVE', 'NG', 'UTC', "
                "'ACTIVE', 0, :ts, :ts)"
            ),
            {"id": org_id, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO farms (id, organization_id, owner_user_id, name, country_code, "
                "admin_region, is_simulated, created_at, updated_at) "
                "VALUES (:id, :org_id, :user_id, 'Hist Farm', 'NG', 'Kano', 0, :ts, :ts)"
            ),
            {"id": farm_id, "org_id": org_id, "user_id": user_id, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO fields (id, organization_id, farm_id, name, is_simulated, "
                "created_at, updated_at) "
                "VALUES (:id, :org_id, :farm_id, 'Hist Plot', 0, :ts, :ts)"
            ),
            {"id": field_id, "org_id": org_id, "farm_id": farm_id, "ts": now},
        )
        conn.execute(
            sa.text(
                "INSERT INTO observations (id, organization_id, farm_id, field_id, submitted_by, "
                "observed_at, notes, sync_source, is_simulated, created_at, updated_at) "
                "VALUES (:id, :org_id, :farm_id, :field_id, :user_id, :ts, 'Note', 'ONLINE', "
                "0, :ts, :ts)"
            ),
            {
                "id": obs_id,
                "org_id": org_id,
                "farm_id": farm_id,
                "field_id": field_id,
                "user_id": user_id,
                "ts": now,
            },
        )
        conn.execute(
            sa.text(
                "INSERT INTO crop_images (id, organization_id, observation_id, object_key, "
                "sha256_hash, mime_type, width_px, height_px, size_bytes, quality_status, "
                "captured_at, is_simulated) "
                "VALUES (:id, :org_id, :obs_id, 'orgs/h/img.png', 'abc', 'image/png', "
                "64, 64, 128, 'PENDING', :ts, 0)"
            ),
            {"id": img_id, "org_id": org_id, "obs_id": obs_id, "ts": now},
        )
    engine.dispose()

    # 3. Upgrade populated 0001 -> 0002 (head)
    command.upgrade(cfg, "20261223_0002")
    engine = create_db_engine(url)
    tables_0002 = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert len(tables_0002) == 42
    assert "account_deletion_requests" in tables_0002
    assert "idempotency_records" in tables_0002

    with engine.begin() as conn:
        ver_head = conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
        assert ver_head == "20261223_0002"
        for tbl in ("users", "organizations", "farms", "fields", "observations", "crop_images"):
            cnt = conn.execute(sa.select(sa.func.count()).select_from(sa.table(tbl))).scalar_one()
            assert cnt == 1
        # Verify new Phase 20 tables accept valid records
        conn.execute(
            sa.text(
                "INSERT INTO idempotency_records (id, idempotency_key, user_id, tenant_scope, "
                "http_method, route_path, request_fingerprint, state, expires_at, created_at, "
                "updated_at) "
                "VALUES (:id, 'k1', :user_id, 'GLOBAL', 'POST', '/api/v1/farms/', 'fp', "
                "'COMPLETED', :ts, :ts, :ts)"
            ),
            {"id": str(uuid.uuid4()), "user_id": user_id, "ts": now},
        )
    engine.dispose()

    # 4. Downgrade 0002 -> 0001 preserves all 40 historical tables & representative data
    command.downgrade(cfg, "20261222_0001")
    engine = create_db_engine(url)
    tables_after_down = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables_after_down == tables_0001
    with engine.connect() as conn:
        assert conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "20261222_0001"
        )
        for tbl in ("users", "organizations", "farms", "fields", "observations", "crop_images"):
            cnt = conn.execute(sa.select(sa.func.count()).select_from(sa.table(tbl))).scalar_one()
            assert cnt == 1
    engine.dispose()

    # 5. Re-upgrade 0001 -> 0002 cleanly
    command.upgrade(cfg, "20261223_0002")
    engine = create_db_engine(url)
    tables_reup = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables_reup == tables_0002
    with engine.connect() as conn:
        assert conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "20261223_0002"
        )
        for tbl in ("users", "organizations", "farms", "fields", "observations", "crop_images"):
            cnt = conn.execute(sa.select(sa.func.count()).select_from(sa.table(tbl))).scalar_one()
            assert cnt == 1
        assert (
            conn.execute(sa.text("SELECT COUNT(*) FROM idempotency_records")).scalar_one() == 0
        )
    engine.dispose()

    # 6. Phase 25D: Upgrade 0002 -> 0003 (head), downgrade 0003 -> 0002, re-upgrade 0003
    command.upgrade(cfg, "head")
    engine = create_db_engine(url)
    tables_0003 = set(sa.inspect(engine).get_table_names()) - {"alembic_version"}
    assert len(tables_0003) == 43
    assert "durable_jobs" in tables_0003
    with engine.connect() as conn:
        assert conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "20261226_0003"
        )
    engine.dispose()

    command.downgrade(cfg, "20261223_0002")
    engine = create_db_engine(url)
    assert set(sa.inspect(engine).get_table_names()) - {"alembic_version"} == tables_0002
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_db_engine(url)
    assert set(sa.inspect(engine).get_table_names()) - {"alembic_version"} == tables_0003
    engine.dispose()


def test_postgresql_offline_incremental_0001_to_0002_and_downgrade_sql() -> None:
    """Verify incremental PostgreSQL DDL strictly touches Phase 20 tables only."""
    cfg = make_alembic_config("postgresql+psycopg://user:pass@localhost:5432/geobal")

    up_buf = io.StringIO()
    with redirect_stdout(up_buf):
        command.upgrade(cfg, "20261222_0001:20261223_0002", sql=True)
    up_sql = up_buf.getvalue()

    assert "CREATE TABLE account_deletion_requests" in up_sql
    assert "CREATE TABLE idempotency_records" in up_sql
    assert "JSONB" in up_sql
    assert "TIMESTAMP WITH TIME ZONE" in up_sql
    assert "uq_idempotency_scope_key" in up_sql
    assert "CREATE TABLE farms" not in up_sql
    assert "UPDATE alembic_version SET version_num='20261223_0002'" in up_sql

    down_buf = io.StringIO()
    with redirect_stdout(down_buf):
        command.downgrade(cfg, "20261223_0002:20261222_0001", sql=True)
    down_sql = down_buf.getvalue()

    assert "DROP TABLE idempotency_records" in down_sql
    assert "DROP TABLE account_deletion_requests" in down_sql
    assert "DROP TABLE farms" not in down_sql
    assert "UPDATE alembic_version SET version_num='20261222_0001'" in down_sql
