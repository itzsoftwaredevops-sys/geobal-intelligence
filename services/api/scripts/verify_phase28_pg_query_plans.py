"""Phase 28 read-only PostgreSQL/PostGIS query-plan & metadata verifier (disposable CI DB only).

Verifies:
  - Target DB host is strictly local/disposable CI (never production).
  - Alembic head 20261226_0003, 43 application tables, 8 GiST indexes preserved.
  - Bounded read-only EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT queries with
    SET LOCAL statement_timeout = '3000ms' on synthetic rows rolled back at exit.
  - Honestly reports planner choice (seq scan is expected on tiny synthetic datasets).
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import sqlalchemy as sa
from sqlalchemy.orm import Session

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

_ALLOWED_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})
_POSTGIS_EXT_TABLES: frozenset[str] = frozenset(
    {
        "spatial_ref_sys",
        "geometry_columns",
        "geography_columns",
        "raster_columns",
        "raster_overviews",
    }
)


def _assert_disposable_url(db_url: str) -> None:
    parsed = urlsplit(db_url)
    host = (parsed.hostname or "").lower()
    if host not in _ALLOWED_HOSTS:
        raise RuntimeError(f"Refusing non-disposable PostgreSQL host: {host!r}")
    if "prod" in (parsed.path or "").lower():
        raise RuntimeError(f"Refusing potential production DB path: {parsed.path!r}")


def _explain_select(
    conn: sa.Connection, query_id: str, sql: str, params: dict[str, Any]
) -> dict[str, Any]:
    rows = conn.execute(
        sa.text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"), params
    ).scalar_one()
    plan_doc = rows[0] if isinstance(rows, list) else rows
    plan = plan_doc["Plan"]
    return {
        "query_id": query_id,
        "node_type": plan.get("Node Type"),
        "estimated_rows": plan.get("Plan Rows"),
        "actual_rows": plan.get("Actual Rows"),
        "execution_time_ms": plan_doc.get("Execution Time"),
        "planning_time_ms": plan_doc.get("Planning Time"),
        "shared_hit_blocks": plan.get("Shared Hit Blocks"),
        "shared_read_blocks": plan.get("Shared Read Blocks"),
    }


def main() -> int:
    db_url = os.environ.get("DATABASE_URL", "")
    if not db_url.startswith("postgresql"):
        print("SKIP: DATABASE_URL is not a disposable PostgreSQL instance.")
        return 1
    _assert_disposable_url(db_url)

    engine = sa.create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as meta_conn:
            rev = meta_conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
            assert rev == "20261226_0003", f"Unexpected Alembic head: {rev}"

            tables = [
                r[0]
                for r in meta_conn.execute(
                    sa.text(
                        "SELECT tablename FROM pg_tables "
                        "WHERE schemaname='public' AND tablename <> 'alembic_version'"
                    )
                ).fetchall()
            ]
            app_tables = [t for t in tables if t not in _POSTGIS_EXT_TABLES]
            assert len(app_tables) == 43, f"Expected 43 app tables, got {len(app_tables)}"

            gist_count = int(
                meta_conn.execute(
                    sa.text(
                        "SELECT COUNT(*) FROM pg_indexes "
                        "WHERE schemaname='public' AND indexdef ILIKE '%USING gist%'"
                    )
                ).scalar_one()
            )
            assert gist_count == 8, f"Expected 8 GiST indexes, got {gist_count}"
            meta_conn.rollback()

        with engine.connect() as conn:
            # Seed tiny synthetic rows inside a rolled-back transaction (zero persistent mutation).
            trans = conn.begin()
            try:
                conn.execute(sa.text("SET LOCAL statement_timeout = '3000ms'"))
                from app.db.models import Farm, Organization, User

                user_id = uuid.uuid4()
                org_id = uuid.uuid4()
                farm_id = uuid.uuid4()
                with Session(bind=conn) as s:
                    s.add(
                        User(
                            id=user_id,
                            email=f"p28_pg_{uuid.uuid4().hex[:8]}@example.invalid",
                            full_name="Synthetic PG",
                            password_hash="synthetic-disabled-hash-placeholder",  # noqa: S106
                        )
                    )
                    s.add(
                        Organization(
                            id=org_id,
                            name="Synthetic PG Org",
                            slug=f"p28-pg-{uuid.uuid4().hex[:8]}",
                            country_code="NG",
                        )
                    )
                    s.flush()
                    s.add(
                        Farm(
                            id=farm_id,
                            organization_id=org_id,
                            owner_user_id=user_id,
                            name="Synthetic Kano Farm",
                            country_code="NG",
                            admin_region="Kano",
                            centroid="SRID=4326;POINT(8.5167 12.0022)",
                        )
                    )
                    s.flush()

                plans = [
                    _explain_select(
                        conn,
                        "tenant_farms_paginated",
                        "SELECT id, name, admin_region FROM farms "
                        "WHERE organization_id = :org_id AND deleted_at IS NULL "
                        "ORDER BY created_at DESC LIMIT 25 OFFSET 0",
                        {"org_id": org_id},
                    ),
                    _explain_select(
                        conn,
                        "tenant_observations_joined",
                        "SELECT o.id, o.observed_at FROM observations o "
                        "JOIN farms f ON o.farm_id = f.id "
                        "WHERE f.organization_id = :org_id AND f.deleted_at IS NULL "
                        "ORDER BY o.observed_at DESC LIMIT 25 OFFSET 0",
                        {"org_id": org_id},
                    ),
                    _explain_select(
                        conn,
                        "postgis_farms_bbox",
                        "SELECT id, name FROM farms "
                        "WHERE centroid IS NOT NULL AND ST_Intersects("
                        "centroid, ST_MakeEnvelope(8.0, 11.5, 9.0, 12.5, 4326))",
                        {},
                    ),
                    _explain_select(
                        conn,
                        "review_queue_diagnoses",
                        "SELECT d.id, d.severity_level FROM diagnoses d "
                        "JOIN observations o ON d.observation_id = o.id "
                        "JOIN farms f ON o.farm_id = f.id "
                        "WHERE d.organization_id = :org_id AND f.deleted_at IS NULL "
                        "LIMIT 25",
                        {"org_id": org_id},
                    ),
                ]
            finally:
                trans.rollback()

        summary = {
            "status": "PASS",
            "alembic_head": rev,
            "app_table_count": len(app_tables),
            "gist_index_count": gist_count,
            "statement_timeout_ms": 3000,
            "note": (
                "Tiny synthetic dataset rolled back cleanly; planner may reasonably select "
                "Seq Scan instead of GiST/B-tree Index Scan at n=1."
            ),
            "plans": plans,
        }
        print(json.dumps(summary, indent=2))
        print("PHASE28_PG_QUERY_ASSESSMENT_VERIFIED=true")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
