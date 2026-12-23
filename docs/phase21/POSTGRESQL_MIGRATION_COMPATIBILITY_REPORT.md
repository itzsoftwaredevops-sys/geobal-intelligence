# GEOBAL INTELLIGENCE — PostgreSQL/PostGIS Migration Compatibility Report (Phase 21, Workstream A)

**Live Historical Populated PG/PostGIS Status:** **NOT VERIFIED** *(harness implemented & wired into CI; awaits authorized push/CI run on `ubuntu-latest` `postgis/postgis:16-3.4`)*

## 1. Historical vs Frozen `0001` Comparison
- At `06d2184`: `20261222_0001_initial_geobal_schema.py` filtered `Base.metadata.sorted_tables` using `_PHASE20_TABLES` denylist.
- At `73c9bec`: replaced with frozen `_INITIAL_40_TABLES` allowlist (exact 40 tables from `50d83b5` + PostGIS/`pgcrypto` + 8 GiST indexes).
- Result: Identical schema for revision `20261222_0001`, future-proof against Phase 22+ tables.

## 2. Live Verification Harness Created
- Script: [verify_pg_migration_lifecycle.py](../../services/api/scripts/verify_pg_migration_lifecycle.py)
- Safety guard: `validate_disposable_pg_url()` refuses non-PostgreSQL and non-local hosts (`localhost`, `127.0.0.1`, `::1`, `postgres`).
- **Path 1 (Historical Populated DB):** Creates disposable `geobal_p21_hist_<id>`, runs `20261222_0001`, seeds synthetic relational + SRID 4326 spatial records (`users`, `organizations`, `roles`, `memberships`, `farms` POINT, `fields` POLYGON, `observations` POINT, `crop_images`), captures snapshot (counts, PK sets, `ST_SRID`/`ST_AsText`, GiST indexes, extensions), runs `0001 -> 0002 -> 0001 -> 0002`, asserts zero drifts.
- **Path 2 (Fresh Install):** Separate disposable `geobal_p21_fresh_<id>`, runs `alembic upgrade head`, asserts 42 tables, 8 GiST indexes, `postgis`, `pgcrypto`.
- **CI Integration:** Wired into `.github/workflows/ci.yml` `backend` job.

## 3. Destructive Downgrade Disclosure
Downgrading `20261223_0002 -> 20261222_0001` **intentionally drops** `account_deletion_requests` and `idempotency_records` (and their rows) while preserving all 40 historical tables. Never describe downgrade as lossless for Phase 20 tables.

## 4. Verification Matrix
| Check | Status | Evidence / Limitation |
| --- | --- | --- |
| Harness safety guards & snapshot diff logic | **PASS** | `test_observability_and_drill_harness.py` (local Python). |
| Empty live PG `head -> base -> head` (`73c9bec`) | **PASS** | CI Run `51381919575` (`Backend` `1m22s`). |
| Populated SQLite `0001 -> 0002 -> 0001 -> 0002` | **PASS** *(not PG)* | `test_migrations.py` (`SQLite != PostgreSQL/PostGIS`). |
| Live populated PG `0001 -> 0002 -> 0001 -> 0002` (A1–A15) | **NOT VERIFIED** | Requires live `postgis/postgis:16-3.4` in CI after push approval. |
