# PostgreSQL Least-Privilege Role Architecture (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-C`
**Date:** 2026-12-24
**Template:** [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql)
**Status:** `DESIGN_AND_TEMPLATE_ONLY` — Zero production or staging ACL changes executed.

---

## 1. Current Access Audit

- [session.py](../../services/api/app/db/session.py) and [env.py](../../services/api/alembic/env.py) both read a single `DATABASE_URL`.
- [01_extensions.sql](../../infrastructure/database/init/01_extensions.sql) runs `CREATE EXTENSION IF NOT EXISTS postgis;` and `pgcrypto` during container initialization.
- In CI, `geobal_ci` acts as superuser/owner for migrations, backup, and restore drills.
- In production/staging, sharing one privileged role violates least privilege: the runtime API and worker do **not** require `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, or `SUPERUSER` privileges.

## 2. Six-Role Least-Privilege Separation

| Role Placeholder | Login? | Connection Limit | Purpose | Key Privileges |
| --- | --- | --- | --- | --- |
| `__GEOBAL_OWNER_ROLE__` | `NOLOGIN` | — | Owns all application tables, views, sequences | `CREATE` on `public` (no login) |
| `__GEOBAL_MIGRATOR_ROLE__` | `LOGIN` | `5` | Runs Alembic DDL migrations | `SET ROLE __GEOBAL_OWNER_ROLE__` only during migrations |
| `__GEOBAL_API_ROLE__` | `LOGIN` | `40` | FastAPI runtime | `USAGE` on `public`, `SELECT`/`INSERT`/`UPDATE`/`DELETE`, sequence `USAGE`/`SELECT`, `SELECT` on `spatial_ref_sys` |
| `__GEOBAL_WORKER_ROLE__` | `LOGIN` | `10` | Background worker | Same DML baseline; further restrict to operational tables after prod schema review |
| `__GEOBAL_READONLY_ROLE__` | `LOGIN` | `5` | Reporting / analytics | `SELECT` only on tables, sequences, `spatial_ref_sys` |
| `__GEOBAL_BACKUP_ROLE__` | `LOGIN` | `2` | Logical `pg_dump` | `SELECT` only on tables, sequences, `spatial_ref_sys` |

All six roles are created with `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION`. `PUBLIC` has `CREATE` revoked on schema `public`.

## 3. PostGIS & Password Rotation Rules

- **PostGIS / `pgcrypto` ownership:** Extensions remain owned by the DBA/cloud admin role (`postgres` / `rds_superuser`). Runtime, worker, read-only, and backup roles receive only `SELECT` on `public.spatial_ref_sys`.
- **Passwords:** Never committed to SQL templates. Rotate out-of-band via secret manager or dual-user cutover (`NOLOGIN` rotation role / IAM DB auth where supported).
- **Governance:** Applying this template in staging/production requires owner approval (`DR-005`, `INF-001`).
