"""Disposable-only live PostgreSQL/PostGIS migration lifecycle verifier (Phase 21.1).

Executes TWO strictly separated verification paths against uniquely named local disposable DBs:
  1. Verbatim historical 0001 (commit 06d2184) -> current 0002 -> downgrade 0001 -> current 0002
  2. Fresh installation base -> head (current Alembic directory)

Explicitly distinguishes application tables from PostGIS/extension-owned relations (such as
spatial_ref_sys) and asserts the exact expected application table SET at every transition.

Safety guard: refuses any non-local / non-disposable PostgreSQL host unless localhost/127.0.0.1.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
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

HISTORICAL_0001_COMMIT = "06d2184e384e3e1a988c10f12434d9d95a244136"
HISTORICAL_0001_SHA256 = "9c04820bf126dcd8df1aadc211a3ca001ef415d58013e62525e0f8f93a318dc3"
HISTORICAL_0001_FIXTURE = API_ROOT / "tests" / "fixtures" / "historical_0001_06d2184.py"

_ALLOWED_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1", "postgres"})

POSTGIS_EXTENSION_TABLES: frozenset[str] = frozenset(
    {
        "spatial_ref_sys",
        "geometry_columns",
        "geography_columns",
        "raster_columns",
        "raster_overviews",
    }
)

EXPECTED_0001_APP_TABLES: frozenset[str] = frozenset(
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

PHASE_20_TABLES: frozenset[str] = frozenset({"account_deletion_requests", "idempotency_records"})
PHASE_25_TABLES: frozenset[str] = frozenset({"durable_jobs"})
EXPECTED_0002_APP_TABLES: frozenset[str] = EXPECTED_0001_APP_TABLES | PHASE_20_TABLES
EXPECTED_0003_APP_TABLES: frozenset[str] = EXPECTED_0002_APP_TABLES | PHASE_25_TABLES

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


def partition_tables(
    all_tables: list[str] | set[str],
    *,
    extension_owned: set[str] | frozenset[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Split DB relations into (application_tables, extension_tables), excluding alembic_version."""
    extra_ext = frozenset(extension_owned) if extension_owned else frozenset()
    ext_names = POSTGIS_EXTENSION_TABLES | extra_ext
    app_tables: list[str] = []
    ext_tables: list[str] = []
    for name in sorted(set(all_tables)):
        if name == "alembic_version":
            continue
        if name in ext_names:
            ext_tables.append(name)
        else:
            app_tables.append(name)
    return app_tables, ext_tables


def assert_expected_app_tables(
    actual_app_tables: list[str] | set[str] | frozenset[str],
    expected: frozenset[str],
    *,
    context: str,
) -> None:
    """Assert exact application table set — never rely solely on an integer count."""
    actual = frozenset(actual_app_tables)
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing or unexpected:
        raise AssertionError(
            f"Application table set mismatch ({context}): "
            f"missing={missing} unexpected={unexpected}"
        )


def verify_historical_0001_fixture(fixture_path: Path = HISTORICAL_0001_FIXTURE) -> str:
    """Verify the preserved 06d2184 historical migration fixture matches its exact SHA-256."""
    if not fixture_path.exists():
        raise FileNotFoundError(f"Historical migration fixture missing: {fixture_path}")
    raw = fixture_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != HISTORICAL_0001_SHA256:
        raise ValueError(
            f"Historical 0001 fixture SHA-256 mismatch: got={digest} "
            f"expected={HISTORICAL_0001_SHA256}"
        )
    if b"_PHASE20_TABLES" not in raw:
        raise ValueError("Historical 0001 fixture does not match commit 06d2184 contents")
    return digest


@contextmanager
def historical_metadata_scope() -> Iterator[None]:
    """Hide post-Phase-20 tables from Base.metadata while running verbatim 06d2184 fixture."""
    from app.db import models  # noqa: F401  (ensure models register before stashing)
    from app.db.base import Base

    stashed: list[sa.Table] = []
    for name in sorted(PHASE_25_TABLES):
        tbl = Base.metadata.tables.get(name)
        if tbl is not None:
            stashed.append(tbl)
            Base.metadata.remove(tbl)
    try:
        yield
    finally:
        for tbl in stashed:
            Base.metadata._add_table(tbl.name, tbl.schema, tbl)


def build_historical_alembic_dir(target_root: Path) -> Path:
    """Create an isolated Alembic directory executing verbatim historical 0001 from 06d2184."""
    verify_historical_0001_fixture()
    alembic_dir = target_root / "alembic"
    versions_dir = alembic_dir / "versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(API_ROOT / "alembic" / "env.py", alembic_dir / "env.py")
    shutil.copy2(API_ROOT / "alembic" / "script.py.mako", alembic_dir / "script.py.mako")
    shutil.copy2(
        HISTORICAL_0001_FIXTURE,
        versions_dir / "20261222_0001_initial_geobal_schema.py",
    )
    return alembic_dir


def _swap_db_name(admin_url: str, db_name: str) -> str:
    parsed = urlsplit(admin_url)
    return urlunsplit((parsed.scheme, parsed.netloc, f"/{db_name}", parsed.query, parsed.fragment))


def _make_alembic_cfg(db_url: str, script_location: Path | None = None) -> Config:
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(script_location or (API_ROOT / "alembic")))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _query_pg_extension_owned_tables(conn: sa.Connection) -> frozenset[str]:
    rows = conn.execute(
        sa.text(
            "SELECT c.relname "
            "FROM pg_class c "
            "JOIN pg_depend d ON d.objid = c.oid AND d.deptype = 'e' "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = current_schema() AND c.relkind IN ('r', 'p')"
        )
    ).fetchall()
    return frozenset(str(r[0]) for r in rows)


def _verify_fk_relationships(conn: sa.Connection, ids: dict[str, str]) -> None:
    """Confirm relational join integrity across all 8 seeded historical entities."""
    joined = conn.execute(
        sa.text(
            "SELECT u.id::text, o.id::text, r.id::text, m.id::text, "
            "       f.id::text, fld.id::text, obs.id::text, ci.id::text "
            "FROM crop_images ci "
            "JOIN observations obs ON ci.observation_id = obs.id "
            "JOIN fields fld ON obs.field_id = fld.id "
            "JOIN farms f ON fld.farm_id = f.id AND obs.farm_id = f.id "
            "JOIN organizations o ON f.organization_id = o.id "
            "JOIN users u ON f.owner_user_id = u.id AND obs.submitted_by = u.id "
            "JOIN memberships m ON m.user_id = u.id AND m.organization_id = o.id "
            "JOIN roles r ON m.role_id = r.id "
            "WHERE u.id = :u AND o.id = :o AND r.id = :r AND m.id = :m "
            "  AND f.id = :f AND fld.id = :fld AND obs.id = :obs AND ci.id = :ci"
        ),
        {
            "u": ids["user"],
            "o": ids["org"],
            "r": ids["role"],
            "m": ids["membership"],
            "f": ids["farm"],
            "fld": ids["field"],
            "obs": ids["obs"],
            "ci": ids["img"],
        },
    ).fetchall()
    if len(joined) != 1:
        raise AssertionError(f"Expected 1 intact FK join row across 8 entities, got {len(joined)}")


def capture_snapshot(conn: sa.Connection) -> dict[str, Any]:
    """Capture app vs extension tables, row counts, PK sets, spatial SRIDs/WKT, and GiST indexes."""
    inspector = sa.inspect(conn)
    all_tables = inspector.get_table_names()
    ext_owned = (
        _query_pg_extension_owned_tables(conn) if conn.dialect.name == "postgresql" else frozenset()
    )
    app_tables, ext_tables = partition_tables(all_tables, extension_owned=ext_owned)
    alembic_rev = conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()

    row_counts: dict[str, int] = {}
    pk_sets: dict[str, list[str]] = {}
    for tbl in _HISTORICAL_DATA_TABLES:
        if tbl in app_tables:
            count_val = conn.execute(
                sa.select(sa.func.count()).select_from(sa.table(tbl))
            ).scalar_one()
            row_counts[tbl] = int(count_val)
            pk_rows = conn.execute(
                sa.select(sa.column("id")).select_from(sa.table(tbl))
            ).scalars().all()
            pk_sets[tbl] = sorted(str(v) for v in pk_rows)

    spatial_values: dict[str, list[dict[str, Any]]] = {}
    gist_indexes: list[str] = []
    extensions: list[str] = []
    if conn.dialect.name == "postgresql":
        for tbl, col, expected_srid in _SPATIAL_CHECKS:
            if tbl not in app_tables:
                continue
            rows = conn.execute(
                sa.text(
                    f"SELECT id::text, ST_SRID({col}) AS srid, ST_AsText({col}) AS wkt "  # noqa: S608
                    f"FROM {tbl} WHERE {col} IS NOT NULL ORDER BY id"
                )
            ).fetchall()
            parsed_rows = [
                {"id": str(r[0]), "srid": int(r[1]), "wkt": str(r[2])} for r in rows
            ]
            for item in parsed_rows:
                if item["srid"] != expected_srid:
                    raise AssertionError(
                        f"Expected SRID {expected_srid} on {tbl}.{col}, got {item['srid']}"
                    )
            spatial_values[f"{tbl}.{col}"] = parsed_rows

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
        "table_count": len(app_tables),
        "tables": app_tables,
        "extension_tables": ext_tables,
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
    fixture_sha256 = verify_historical_0001_fixture()
    suffix = uuid.uuid4().hex[:8]
    hist_db = f"geobal_p21_hist_{suffix}"
    fresh_db = f"geobal_p21_fresh_{suffix}"

    admin_engine = sa.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            conn.execute(sa.text(f'CREATE DATABASE "{hist_db}"'))
            conn.execute(sa.text(f'CREATE DATABASE "{fresh_db}"'))

        # Path 1: Verbatim historical 0001 (06d2184) -> current 0002 -> downgrade 0001 -> 0002
        hist_url = _swap_db_name(admin_url, hist_db)
        with tempfile.TemporaryDirectory(prefix="geobal_p21_hist_") as tmp:
            hist_alembic_dir = build_historical_alembic_dir(Path(tmp))
            hist_only_cfg = _make_alembic_cfg(hist_url, script_location=hist_alembic_dir)
            with historical_metadata_scope():
                command.upgrade(hist_only_cfg, "20261222_0001")

        current_hist_cfg = _make_alembic_cfg(hist_url)
        hist_engine = sa.create_engine(hist_url)
        try:
            with hist_engine.begin() as conn:
                ids = _seed_historical_records(conn)
                snap_0001 = capture_snapshot(conn)
                _verify_fk_relationships(conn, ids)
            assert snap_0001["alembic_version"] == "20261222_0001"
            assert_expected_app_tables(
                snap_0001["tables"], EXPECTED_0001_APP_TABLES, context="historical_0001"
            )
            assert snap_0001["extensions"] == ["pgcrypto", "postgis"]
            assert len(snap_0001["gist_indexes"]) == 8

            # Upgrade populated historical 0001 -> current 0002
            command.upgrade(current_hist_cfg, "20261223_0002")
            with hist_engine.begin() as conn:
                snap_0002_up = capture_snapshot(conn)
                _verify_fk_relationships(conn, ids)
                drifts_up = compare_snapshots(snap_0001, snap_0002_up)
                assert not drifts_up, f"Upgrade drifts: {drifts_up}"
                assert snap_0002_up["alembic_version"] == "20261223_0002"
                assert_expected_app_tables(
                    snap_0002_up["tables"], EXPECTED_0002_APP_TABLES, context="upgrade_0002"
                )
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
            command.downgrade(current_hist_cfg, "20261222_0001")
            with hist_engine.connect() as conn:
                snap_0001_down = capture_snapshot(conn)
                _verify_fk_relationships(conn, ids)
                drifts_down = compare_snapshots(snap_0001, snap_0001_down)
                assert not drifts_down, f"Downgrade drifts: {drifts_down}"
                assert snap_0001_down["alembic_version"] == "20261222_0001"
                assert_expected_app_tables(
                    snap_0001_down["tables"], EXPECTED_0001_APP_TABLES, context="downgrade_0001"
                )

            # Re-upgrade 0001 -> 0002
            command.upgrade(current_hist_cfg, "20261223_0002")
            with hist_engine.connect() as conn:
                snap_0002_reup = capture_snapshot(conn)
                _verify_fk_relationships(conn, ids)
                drifts_reup = compare_snapshots(snap_0001, snap_0002_reup)
                assert not drifts_reup, f"Re-upgrade drifts: {drifts_reup}"
                assert snap_0002_reup["alembic_version"] == "20261223_0002"
                assert_expected_app_tables(
                    snap_0002_reup["tables"], EXPECTED_0002_APP_TABLES, context="reupgrade_0002"
                )

            # Phase 25D: 0002 -> 0003 -> 0002 -> 0003
            command.upgrade(current_hist_cfg, "20261226_0003")
            with hist_engine.connect() as conn:
                snap_0003_up = capture_snapshot(conn)
                _verify_fk_relationships(conn, ids)
                drifts_0003 = compare_snapshots(snap_0001, snap_0003_up)
                assert not drifts_0003, f"Upgrade 0003 drifts: {drifts_0003}"
                assert snap_0003_up["alembic_version"] == "20261226_0003"
                assert_expected_app_tables(
                    snap_0003_up["tables"], EXPECTED_0003_APP_TABLES, context="upgrade_0003"
                )

            command.downgrade(current_hist_cfg, "20261223_0002")
            with hist_engine.connect() as conn:
                snap_0002_down = capture_snapshot(conn)
                assert snap_0002_down["alembic_version"] == "20261223_0002"
                assert_expected_app_tables(
                    snap_0002_down["tables"], EXPECTED_0002_APP_TABLES, context="downgrade_0002"
                )

            command.upgrade(current_hist_cfg, "20261226_0003")
            with hist_engine.connect() as conn:
                snap_0003_reup = capture_snapshot(conn)
                assert snap_0003_reup["alembic_version"] == "20261226_0003"
                assert_expected_app_tables(
                    snap_0003_reup["tables"], EXPECTED_0003_APP_TABLES, context="reupgrade_0003"
                )
        finally:
            hist_engine.dispose()

        # Path 2: Separate fresh installation base -> head (current Alembic dir)
        fresh_url = _swap_db_name(admin_url, fresh_db)
        fresh_cfg = _make_alembic_cfg(fresh_url)
        command.upgrade(fresh_cfg, "head")
        fresh_engine = sa.create_engine(fresh_url)
        try:
            with fresh_engine.connect() as conn:
                snap_fresh = capture_snapshot(conn)
            assert snap_fresh["alembic_version"] == "20261226_0003"
            assert_expected_app_tables(
                snap_fresh["tables"], EXPECTED_0003_APP_TABLES, context="fresh_install"
            )
            assert len(snap_fresh["gist_indexes"]) == 8
            assert snap_fresh["extensions"] == ["pgcrypto", "postgis"]
        finally:
            fresh_engine.dispose()

        return {
            "status": "PASS",
            "historical_0001_commit": HISTORICAL_0001_COMMIT,
            "historical_0001_sha256": fixture_sha256,
            "historical_0001_app_tables": len(snap_0001["tables"]),
            "historical_0001_extension_tables": snap_0001["extension_tables"],
            "historical_0002_app_tables": len(snap_0002_up["tables"]),
            "historical_0003_app_tables": len(snap_0003_up["tables"]),
            "downgraded_app_tables": len(snap_0001_down["tables"]),
            "reupgraded_app_tables": len(snap_0002_reup["tables"]),
            "reupgraded_0003_app_tables": len(snap_0003_reup["tables"]),
            "fresh_install_app_tables": len(snap_fresh["tables"]),
            "fresh_install_extension_tables": snap_fresh["extension_tables"],
            "gist_indexes": len(snap_fresh["gist_indexes"]),
            "extensions": snap_fresh["extensions"],
            "phase20_tables_dropped_on_downgrade": sorted(PHASE_20_TABLES),
            "phase25_tables_dropped_on_downgrade": sorted(PHASE_25_TABLES),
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
