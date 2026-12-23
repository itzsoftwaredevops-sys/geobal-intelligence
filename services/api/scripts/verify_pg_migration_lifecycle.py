"""Disposable-only live PostgreSQL/PostGIS migration lifecycle verifier (Phase 21 Workstream A).

Executes TWO strictly separated verification paths against uniquely named local disposable DBs:
  1. Historical populated 0001 -> 0002 -> 0001 -> 0002 (simulating pre-Phase-20.1 deployed DB)
  2. Fresh installation base -> head

Safety guard: refuses any non-local / non-disposable PostgreSQL host unless localhost/127.0.0.1.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

_ALLOWED_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})
_HISTORICAL_DATA_TABLES: tuple[str, ...] = (
    "users",
    "organizations",
    "roles",
    "memberships",
    "farms",
    "fields",
    "observations",
    "crop_images",
)
_SPATIAL_CHECKS: tuple[tuple[str, str, int], ...] = (
    ("farms", "centroid", 4326),
    ("fields", "boundary", 4326),
    ("observations", "location", 4326),
)


def validate_disposable_pg_url(url: str) -> str:
    """Reject non-PostgreSQL or non-local hosts to prevent accidental shared/prod access."""
    parsed = urlsplit(url)
    if not parsed.scheme.startswith("postgresql"):
        raise ValueError(f"Expected postgresql:// URL, got scheme {parsed.scheme!r}")
    host = (parsed.hostname or "").lower()
    if host not in _ALLOWED_HOSTS:
        raise ValueError(
            f"Refusing non-local PostgreSQL host {host!r}; allowed: {sorted(_ALLOWED_HOSTS)}"
        )
    return url


def _swap_db_name(admin_url: str, db_name: str) -> str:
    parsed = urlsplit(admin_url)
    return urlunsplit((parsed.scheme, parsed.netloc, f"/{db_name}", parsed.query, parsed.fragment))


def _make_alembic_cfg(db_url: str) -> Config:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def capture_snapshot(conn: sa.Connection) -> dict[str, Any]:
    """Capture table list, row counts, PK sets, spatial SRIDs/WKT, and GiST indexes."""
    inspector = sa.inspect(conn)
    tables = sorted(t for t in inspector.get_table_names() if t != "alembic_version")
    alembic_rev = conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()

    row_counts: dict[str, int] = {}
    pk_sets: dict[str, list[str]] = {}
    for tbl in _HISTORICAL_DATA_TABLES:
        if tbl in tables:
            count_val = conn.execute(
                sa.select(sa.func.count()).select_from(sa.table(tbl))
            ).scalar_one()
            row_counts[tbl] = int(count_val)
            pk_rows = conn.execute(
                sa.select(sa.column("id")).select_from(sa.table(tbl))
            ).scalars().all()
            pk_sets[tbl] = sorted(str(v) for v in pk_rows)

    spatial_values: dict[str, list[dict[str, Any]]] = {}
    for tbl, col, _expected_srid in _SPATIAL_CHECKS:
        if tbl not in tables:
            continue
        rows = conn.execute(
            sa.text(
                f"SELECT id::text, ST_SRID({col}) AS srid, ST_AsText({col}) AS wkt "  # noqa: S608
                f"FROM {tbl} WHERE {col} IS NOT NULL ORDER BY id"
            )
        ).fetchall()
        spatial_values[f"{tbl}.{col}"] = [
            {"id": str(r[0]), "srid": int(r[1]), "wkt": str(r[2])} for r in rows
        ]

    gist_indexes = sorted(
        str(r[0])
        for r in conn.execute(
            sa.text("SELECT indexname FROM pg_indexes WHERE indexdef ILIKE '%USING gist%'")
        ).fetchall()
    )
    extensions = sorted(
        str(r[0])
        for r in conn.execute(
            sa.text("SELECT extname FROM pg_extension WHERE extname IN ('postgis', 'pgcrypto')")
        ).fetchall()
    )
    return {
        "alembic_version": str(alembic_rev),
        "table_count": len(tables),
        "tables": tables,
        "row_counts": row_counts,
        "pk_sets": pk_sets,
        "spatial_values": spatial_values,
        "gist_indexes": gist_indexes,
        "extensions": extensions,
    }


def compare_snapshots(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """Compare historical data integrity across migration transitions; returns list of drifts."""
    drifts: list[str] = []
    for tbl, count_before in before.get("row_counts", {}).items():
        if after.get("row_counts", {}).get(tbl) != count_before:
            drifts.append(
                f"row_count drift on {tbl}: before={count_before} "
                f"after={after.get('row_counts', {}).get(tbl)}"
            )
    for tbl, pks_before in before.get("pk_sets", {}).items():
        if after.get("pk_sets", {}).get(tbl) != pks_before:
            drifts.append(f"primary_key set drift on {tbl}")
    for key, vals_before in before.get("spatial_values", {}).items():
        if after.get("spatial_values", {}).get(key) != vals_before:
            drifts.append(f"spatial geometry/SRID drift on {key}")
    if after.get("gist_indexes") != before.get("gist_indexes"):
        drifts.append("GiST spatial index drift")
    if after.get("extensions") != before.get("extensions"):
        drifts.append("PostgreSQL extension drift")
    return drifts


def _seed_historical_records(conn: sa.Connection) -> dict[str, str]:
    now = datetime.now(UTC)
    ids = {
        "user": str(uuid.uuid4()),
        "org": str(uuid.uuid4()),
        "role": str(uuid.uuid4()),
        "membership": str(uuid.uuid4()),
        "farm": str(uuid.uuid4()),
        "field": str(uuid.uuid4()),
        "obs": str(uuid.uuid4()),
        "img": str(uuid.uuid4()),
    }
    conn.execute(
        sa.text(
            "INSERT INTO users (id, email, full_name, password_hash, preferred_language, "
            "mfa_enabled, status, is_simulated, created_at, updated_at) "
            "VALUES (:id, 'p21-hist@example.invalid', 'Synthetic Farmer', 'argon2-placeholder', "
            "'en', false, 'ACTIVE', true, :ts, :ts)"
        ),
        {"id": ids["user"], "ts": now},
    )
    conn.execute(
        sa.text(
            "INSERT INTO organizations (id, name, slug, org_type, country_code, timezone, "
            "status, is_simulated, created_at, updated_at) "
            "VALUES (:id, 'Synthetic Coop', 'p21-synth-coop', 'COOPERATIVE', 'NG', 'UTC', "
            "'ACTIVE', true, :ts, :ts)"
        ),
        {"id": ids["org"], "ts": now},
    )
    conn.execute(
        sa.text(
            "INSERT INTO roles (id, name, description) "
            "VALUES (:id, 'FARMER', 'Synthetic farmer role')"
        ),
        {"id": ids["role"]},
    )
    conn.execute(
        sa.text(
            "INSERT INTO memberships (id, user_id, organization_id, role_id, status, joined_at) "
            "VALUES (:id, :u, :o, :r, 'ACTIVE', :ts)"
        ),
        {"id": ids["membership"], "u": ids["user"], "o": ids["org"], "r": ids["role"], "ts": now},
    )
    conn.execute(
        sa.text(
            "INSERT INTO farms (id, organization_id, owner_user_id, name, country_code, "
            "admin_region, centroid, is_simulated, created_at, updated_at) "
            "VALUES (:id, :o, :u, 'Synthetic Farm', 'NG', 'Kano', "
            "ST_GeomFromEWKT('SRID=4326;POINT(8.52 12.0)'), true, :ts, :ts)"
        ),
        {"id": ids["farm"], "o": ids["org"], "u": ids["user"], "ts": now},
    )
    conn.execute(
        sa.text(
            "INSERT INTO fields (id, organization_id, farm_id, name, boundary, is_simulated, "
            "created_at, updated_at) "
            "VALUES (:id, :o, :f, 'Synthetic Plot', "
            "ST_GeomFromEWKT("
            "'SRID=4326;POLYGON((8.5 12.0,8.51 12.0,8.51 12.01,8.5 12.01,8.5 12.0))'), "
            "true, :ts, :ts)"
        ),
        {"id": ids["field"], "o": ids["org"], "f": ids["farm"], "ts": now},
    )
    conn.execute(
        sa.text(
            "INSERT INTO observations (id, organization_id, farm_id, field_id, submitted_by, "
            "observed_at, location, notes, sync_source, is_simulated, created_at, updated_at) "
            "VALUES (:id, :o, :f, :fld, :u, :ts, "
            "ST_GeomFromEWKT('SRID=4326;POINT(8.505 12.005)'), 'Synthetic note', 'ONLINE', "
            "true, :ts, :ts)"
        ),
        {
            "id": ids["obs"],
            "o": ids["org"],
            "f": ids["farm"],
            "fld": ids["field"],
            "u": ids["user"],
            "ts": now,
        },
    )
    conn.execute(
        sa.text(
            "INSERT INTO crop_images (id, organization_id, observation_id, object_key, "
            "sha256_hash, mime_type, width_px, height_px, size_bytes, quality_status, "
            "captured_at, is_simulated) "
            "VALUES (:id, :o, :obs, 'orgs/synth/p21.png', 'deadbeef', 'image/png', "
            "64, 64, 256, 'PENDING', :ts, true)"
        ),
        {"id": ids["img"], "o": ids["org"], "obs": ids["obs"], "ts": now},
    )
    return ids


def run_live_verification(admin_url: str) -> dict[str, Any]:
    validate_disposable_pg_url(admin_url)
    suffix = uuid.uuid4().hex[:8]
    hist_db = f"geobal_p21_hist_{suffix}"
    fresh_db = f"geobal_p21_fresh_{suffix}"

    admin_engine = sa.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            conn.execute(sa.text(f'CREATE DATABASE "{hist_db}"'))
            conn.execute(sa.text(f'CREATE DATABASE "{fresh_db}"'))

        # Path 1: Historical populated 0001 -> 0002 -> 0001 -> 0002
        hist_url = _swap_db_name(admin_url, hist_db)
        hist_cfg = _make_alembic_cfg(hist_url)
        command.upgrade(hist_cfg, "20261222_0001")

        hist_engine = sa.create_engine(hist_url)
        try:
            with hist_engine.begin() as conn:
                ids = _seed_historical_records(conn)
                snap_0001 = capture_snapshot(conn)
            assert snap_0001["alembic_version"] == "20261222_0001"
            assert snap_0001["table_count"] == 40
            assert "postgis" in snap_0001["extensions"]
            assert len(snap_0001["gist_indexes"]) == 8

            # Upgrade populated 0001 -> 0002
            command.upgrade(hist_cfg, "20261223_0002")
            with hist_engine.begin() as conn:
                snap_0002_up = capture_snapshot(conn)
                drifts_up = compare_snapshots(snap_0001, snap_0002_up)
                assert not drifts_up, f"Upgrade drifts: {drifts_up}"
                assert snap_0002_up["table_count"] == 42
                assert "account_deletion_requests" in snap_0002_up["tables"]
                assert "idempotency_records" in snap_0002_up["tables"]
                now = datetime.now(UTC)
                conn.execute(
                    sa.text(
                        "INSERT INTO idempotency_records (id, idempotency_key, user_id, "
                        "tenant_scope, http_method, route_path, request_fingerprint, state, "
                        "expires_at, created_at, updated_at) "
                        "VALUES (:id, 'p21-k', :u, 'GLOBAL', 'POST', '/api/v1/farms/', "
                        "'fp', 'COMPLETED', :ts, :ts, :ts)"
                    ),
                    {"id": str(uuid.uuid4()), "u": ids["user"], "ts": now},
                )

            # Downgrade 0002 -> 0001 (Phase 20 tables intentionally dropped)
            command.downgrade(hist_cfg, "20261222_0001")
            with hist_engine.connect() as conn:
                snap_0001_down = capture_snapshot(conn)
                drifts_down = compare_snapshots(snap_0001, snap_0001_down)
                assert not drifts_down, f"Downgrade drifts: {drifts_down}"
                assert snap_0001_down["table_count"] == 40
                assert "account_deletion_requests" not in snap_0001_down["tables"]
                assert "idempotency_records" not in snap_0001_down["tables"]

            # Re-upgrade 0001 -> 0002
            command.upgrade(hist_cfg, "20261223_0002")
            with hist_engine.connect() as conn:
                snap_0002_reup = capture_snapshot(conn)
                drifts_reup = compare_snapshots(snap_0001, snap_0002_reup)
                assert not drifts_reup, f"Re-upgrade drifts: {drifts_reup}"
                assert snap_0002_reup["table_count"] == 42
        finally:
            hist_engine.dispose()

        # Path 2: Separate fresh installation base -> head
        fresh_url = _swap_db_name(admin_url, fresh_db)
        fresh_cfg = _make_alembic_cfg(fresh_url)
        command.upgrade(fresh_cfg, "head")
        fresh_engine = sa.create_engine(fresh_url)
        try:
            with fresh_engine.connect() as conn:
                snap_fresh = capture_snapshot(conn)
            assert snap_fresh["alembic_version"] == "20261223_0002"
            assert snap_fresh["table_count"] == 42
            assert len(snap_fresh["gist_indexes"]) == 8
            assert "postgis" in snap_fresh["extensions"]
            assert "pgcrypto" in snap_fresh["extensions"]
        finally:
            fresh_engine.dispose()

        return {
            "status": "PASS",
            "historical_0001_tables": snap_0001["table_count"],
            "historical_0002_tables": snap_0002_up["table_count"],
            "downgraded_tables": snap_0001_down["table_count"],
            "reupgraded_tables": snap_0002_reup["table_count"],
            "fresh_install_tables": snap_fresh["table_count"],
            "gist_indexes": len(snap_fresh["gist_indexes"]),
            "extensions": snap_fresh["extensions"],
            "phase20_tables_dropped_on_downgrade": [
                "account_deletion_requests",
                "idempotency_records",
            ],
        }
    finally:
        with admin_engine.connect() as conn:
            conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{hist_db}" WITH (FORCE)'))
            conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{fresh_db}" WITH (FORCE)'))
        admin_engine.dispose()


def main() -> int:
    import os

    admin_url = os.getenv(
        "GEOBAL_PG_ADMIN_URL",
        "postgresql+psycopg://geobal_ci:ci_only_password@localhost:5432/postgres",
    )
    report = run_live_verification(admin_url)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
