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
