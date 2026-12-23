"""Initial GEOBAL INTELLIGENCE schema (39 domain entities + role_permissions join = 40 tables).

Revision ID: 20261222_0001
Revises: None
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.db import models  # noqa: F401
from app.db.base import Base
from sqlalchemy.schema import CreateIndex, CreateTable, DropTable

revision: str = "20261222_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GIST_INDEXES: list[tuple[str, str, str]] = [
    ("ix_farms_centroid_gist", "farms", "centroid"),
    ("ix_fields_boundary_gist", "fields", "boundary"),
    ("ix_fields_location_point_gist", "fields", "location_point"),
    ("ix_observations_location_gist", "observations", "location"),
    ("ix_weather_observations_location_gist", "weather_observations", "location"),
    ("ix_satellite_observations_bbox_gist", "satellite_observations", "bbox"),
    ("ix_alerts_target_area_gist", "alerts", "target_area"),
    ("ix_pest_reports_location_gist", "pest_reports", "location"),
]


_INITIAL_40_TABLES: frozenset[str] = frozenset(
    {
        # Identity (6 + role_permissions join)
        "users",
        "roles",
        "permissions",
        "role_permissions",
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
)


def upgrade() -> None:
    ctx = op.get_context()
    dialect = ctx.dialect
    dialect_name = dialect.name
    is_offline = ctx.as_sql

    if dialect_name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    initial_tables = [t for t in Base.metadata.sorted_tables if t.name in _INITIAL_40_TABLES]

    if is_offline:
        for table in initial_tables:
            op.execute(str(CreateTable(table).compile(dialect=dialect)))
            for idx in table.indexes:
                op.execute(str(CreateIndex(idx).compile(dialect=dialect)))
    else:
        bind = op.get_bind()
        Base.metadata.create_all(bind=bind, tables=initial_tables, checkfirst=True)

    if dialect_name == "postgresql":
        for idx_name, table_name, column_name in _GIST_INDEXES:
            op.execute(
                f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table_name} USING gist ({column_name})"
            )


def downgrade() -> None:
    ctx = op.get_context()
    dialect = ctx.dialect
    dialect_name = dialect.name
    is_offline = ctx.as_sql

    if dialect_name == "postgresql":
        for idx_name, _, _ in reversed(_GIST_INDEXES):
            op.execute(f"DROP INDEX IF EXISTS {idx_name}")

    initial_tables = [t for t in Base.metadata.sorted_tables if t.name in _INITIAL_40_TABLES]

    if is_offline:
        for table in reversed(initial_tables):
            op.execute(str(DropTable(table, if_exists=True).compile(dialect=dialect)))
    else:
        bind = op.get_bind()
        Base.metadata.drop_all(bind=bind, tables=initial_tables, checkfirst=True)
