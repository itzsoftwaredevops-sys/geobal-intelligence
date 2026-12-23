# PHASE 21.1 CLOSURE REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.1 — CI Failure Correction & Historical PostgreSQL Migration Verification
**Date:** 2026-12-23
**Final Phase Verdict:** **`B — CONDITIONALLY VERIFIED`**

## 1. Commit SHAs & Git State
- **Initial baseline:** `8554d416f03fe2a8a80e2023f2e578cd71c15cf2` (synced with `origin/main`, CI Run [51390378121](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51390378121) failed at `verify_pg_migration_lifecycle.py:267`).
- **Final local corrective commit:** Pending local commit at file generation (see chat report / `git log -1` — **not pushed**).
- **Branch:** `main`.

## 2. Root Causes Identified
1. **CI Run `51390378121` failure (`verify_pg_migration_lifecycle.py:267`):** `sa.inspect(conn).get_table_names()` in PostgreSQL + PostGIS returned PostGIS's extension-owned `spatial_ref_sys` relation alongside the 40 application tables (`41 != 40`).
2. **Historical migration authenticity gap:** `verify_pg_migration_lifecycle.py` previously invoked the current `services/api/alembic/` directory (frozen `_INITIAL_40_TABLES` allowlist) to create `0001` instead of executing the exact historical `06d2184` migration source.
3. **Two lurking bugs in `run_backup_restore_drill.sh` (masked because earlier step failed):**
   - `DATABASE_URL="postgresql://..."` caused Alembic/SQLAlchemy to look for `psycopg2` instead of installed `psycopg` v3 (`postgresql+psycopg://...`).
   - Tampered negative test copied `${ENC_FILE}.sha256` verbatim to `${TAMPERED}.sha256`, verifying the untampered path instead of `${TAMPERED}`.
4. **Redis worker check:** Verified `redis.Redis.blmove` signature in `redis==5.3.1` matches `queue.py` (`first_list, second_list, timeout, src="RIGHT", dest="LEFT"`).

## 3. Fixes Applied
1. Preserved verbatim historical `0001` migration from commit `06d2184e384e3e1a988c10f12434d9d95a244136` at [historical_0001_06d2184.py](../../services/api/tests/fixtures/historical_0001_06d2184.py) (`2,911` bytes, exact SHA-256 `9c04820bf126dcd8df1aadc211a3ca001ef415d58013e62525e0f8f93a318dc3`, LF preserved via `.gitattributes`).
2. Updated [verify_pg_migration_lifecycle.py](../../services/api/scripts/verify_pg_migration_lifecycle.py):
   - Separates application tables from PostGIS/extension-owned relations (`POSTGIS_EXTENSION_TABLES` + dynamic `pg_depend` `deptype = 'e'` query) and excludes `alembic_version`.
   - Asserts exact expected application table sets (`EXPECTED_0001_APP_TABLES` / `EXPECTED_0002_APP_TABLES`) at every transition rather than arbitrary integer counts.
   - Executes verbatim `06d2184` `0001` inside an isolated temp Alembic directory for Path 1 (`0001 -> 0002 -> 0001 -> 0002`), verifying row counts, PK sets, 8-entity FK join integrity, SRID `4326` + WKT geometries, 8 GiST indexes, `postgis`/`pgcrypto`, and `alembic_version`.
   - Executes separate Path 2 fresh install (`base -> head`).
   - Preserves explicit `phase20_tables_dropped_on_downgrade: ["account_deletion_requests", "idempotency_records"]` record and strict local-only host guard.
3. Fixed both bugs in [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh) (`ALEMBIC_SRC_URL="postgresql+psycopg://..."`, rewritten `${TAMPERED}.sha256` pointing at `${TAMPERED}`, empty-DB check post-rejection, `PostGIS_Full_Version()` + `DST_GIST == 8`).
4. Added 3 regression tests in [test_observability_and_drill_harness.py](../../services/api/tests/test_observability_and_drill_harness.py) covering PostGIS table exclusion, exact set mismatch detection, verbatim `06d2184` SHA-256 & `git show` cross-check, and end-to-end historical `06d2184` fixture lifecycle on disposable SQLite.

## 4. Test Results
| Check | Result | Exit Code |
| --- | --- | --- |
| `ruff check services/api` | `All checks passed!` (after fixing 3 line wraps + `shutil.which("git")`) | `0` |
| `mypy services/api/app` | `Success: no issues found in 76 source files` | `0` |
| `pytest services/api/tests -q` | `105 passed, 1 skipped, 1 warning in 55.77s` | `0` |
| `scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=225 FINDINGS=0` | `0` |
| `bash -n backup.sh restore.sh run_backup_restore_drill.sh` | Valid syntax | `0` |

## 5. Skipped Checks & Remaining Risks
- **Skipped locally:** Live `postgis/postgis:16-3.4` migration lifecycle & encrypted backup/restore drill, live `redis:7-alpine` (`GEOBAL_LIVE_REDIS_URL` unset) — no local Docker/PG/Redis on Windows dev host; ready for GitHub Actions execution after push approval.
- **Remaining risks / governance:** Pillow `GHSA-rr9w-vmjp-9cg9` unfixed upstream (`SEC-001` unsigned); MinIO `HTTP 404` (`INF-001`); Redis volatile (`DR-004`); all 16 owner decisions `PENDING_OWNER_DECISION`; all 8 AI engines `NOT_TRAINED` / `NOT_VALIDATED` / `NOT_PRODUCTION_READY`; **Pilot `BLOCKED`**, **GA `NO-GO`**.
- **Remote actions performed:** **NONE**.
