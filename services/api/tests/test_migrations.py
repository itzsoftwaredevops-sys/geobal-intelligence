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
    for table_name in ("farms", "fields", "observations", "audit_logs", "model_versions"):
        assert f"CREATE TABLE {table_name}" in ddl
