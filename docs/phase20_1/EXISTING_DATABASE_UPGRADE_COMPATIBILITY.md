# GEOBAL INTELLIGENCE — Existing Database Upgrade Compatibility (Phase 20.1)

**Overall Status:** **Conditionally verified** *(disposable SQLite populated upgrade + PostgreSQL offline incremental DDL passed; live populated PostgreSQL/PostGIS upgrade remains `Not verified`)*

## 1. Test Coverage Matrix
| Test | Status | Evidence |
| --- | --- | --- |
| **Populated SQLite `0001 -> 0002` upgrade** | **Verified** *(SQLite limitations apply)* | `test_existing_0001_populated_upgrade_to_0002_and_downgrade_reupgrade` upgrades strictly to `20261222_0001` (40 tables), inserts `users`, `organizations`, `farms`, `fields`, `observations`, and `crop_images`, upgrades to `20261223_0002` (42 tables), verifies all 6 representative records intact, and verifies `idempotency_records` accepts inserts. |
| **PostgreSQL offline incremental DDL (`20261222_0001:20261223_0002`)** | **Verified** *(supplementary only)* | `test_postgresql_offline_incremental_0001_to_0002_and_downgrade_sql` confirms PostgreSQL emits `CREATE TABLE account_deletion_requests`, `CREATE TABLE idempotency_records`, `JSONB`, `TIMESTAMP WITH TIME ZONE`, `uq_idempotency_scope_key`, and `UPDATE alembic_version SET version_num='20261223_0002'`, without touching any historical tables (`farms`, etc.). |
| **Live populated PostgreSQL 16 + PostGIS 3.4 `0001 -> 0002` upgrade** | **Not verified** | No local PostgreSQL/PostGIS runtime (`~1.26 GiB` free disk, no Docker). Must be executed on disposable staging or a dedicated CI job before upgrading any real database stamped at `0001`. |

## 2. Why Existing `0001` Databases Are Safe
- `20261223_0002` is purely additive (`CREATE TABLE` + `CREATE INDEX` + `UNIQUE CONSTRAINT`).
- No historical columns, constraints, enums, or indexes are altered or dropped.
- Both new foreign keys reference `users.id` (unchanged since `50d83b5`).
- SQLite test results do **NOT** prove PostgreSQL locking, MVCC, or PostGIS behavior.
