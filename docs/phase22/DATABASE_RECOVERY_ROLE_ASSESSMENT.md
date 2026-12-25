# Phase 22 Track B6 — Database Least-Privilege & Recovery Role Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6
**Date:** `2026-12-25`
**Template Inspected:** [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql)
**Live PostgreSQL 16 Verification:** **`NOT VERIFIED`** *(no local PG 16 instance; existing `postgresql-x64-19` service is untouched and excluded)*

---

## 1. Role-Capability Matrix

| Role | Login | Superuser | CreateDB / CreateRole | Inherit | Conn Limit | DDL / Schema `CREATE` | Table DML | `spatial_ref_sys` | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DBA / Cloud Admin *(external)* | Yes | Yes / `rds_superuser` | Yes | — | — | Yes | Yes | Owner | Runs `CREATE EXTENSION postgis/pgcrypto`, initial DB/role creation, and privileged restore **only** |
| `__GEOBAL_OWNER_ROLE__` | No (`NOLOGIN`) | No | No | No | — | `CREATE` on `public` | Owns app objects | No | Target owner for app tables/views/sequences |
| `__GEOBAL_MIGRATOR_ROLE__` | Yes | No | No | No | `5` | Via explicit `SET ROLE __GEOBAL_OWNER_ROLE__` | Via `SET ROLE` | Read via grant | Alembic DDL migrations only |
| `__GEOBAL_API_ROLE__` | Yes | No | No | No | `40` | **No** | `SELECT/INSERT/UPDATE/DELETE` + seq `USAGE/SELECT` | `SELECT` | Runtime FastAPI |
| `__GEOBAL_WORKER_ROLE__` | Yes | No | No | No | `10` | **No** | `SELECT/INSERT/UPDATE/DELETE` (further table-scoping recommended) | `SELECT` | Background worker |
| `__GEOBAL_READONLY_ROLE__` | Yes | No | No | No | `5` | **No** | `SELECT` only | `SELECT` | Analytics / reporting |
| `__GEOBAL_BACKUP_ROLE__` | Yes | No | No | No | `2` | **No** | `SELECT` only | `SELECT` | Logical `pg_dump` only |
| Restore Role *(operational)* | Temporary | Required for `--clean` / `OWNER` reassign | Temporary | No | `1` | Restores schema/data | Temporary | Preserves DBA owner | Separate break-glass credential; **not** runtime API role |

## 2. SQL Statements Assuming DBA / Superuser Access

- `CREATE DATABASE __GEOBAL_DB__` (initial provisioning)
- `CREATE ROLE ...` and `REVOKE ALL ON DATABASE ... FROM PUBLIC`
- `CREATE EXTENSION IF NOT EXISTS postgis;` and `pgcrypto;` (commented in template Section 3)
- Post-restore `ALTER TABLE ... OWNER TO __GEOBAL_OWNER_ROLE__` (commented in template Section 8; correctly excludes PostGIS extension-owned objects via `LEFT JOIN pg_depend d ON d.objid = c.oid AND d.deptype = 'e' WHERE d.objid IS NULL`)
- `restore.sh` execution with `--clean --if-exists --no-owner --no-acl` requires owning/superuser privileges in the **isolated target database**.

## 3. Credential Separation & Rotation

- **Zero hardcoded passwords** exist in `least_privilege_roles.sql` (verified by both `test_pg_role_template_security.py` and `test_dr_readiness_and_tabletop.py`).
- Provision passwords strictly out-of-band via secret manager or IAM database authentication.
- Note current gap: `services/api/app/db/session.py` and `alembic/env.py` currently read a single `DATABASE_URL`; staging/production must pass distinct role URLs per workload (API vs Worker vs Migrator vs Backup).
- **Status:** Live grant/permission execution against PostgreSQL 16 + PostGIS 3.4 remains **`NOT VERIFIED`** pending an authorized CI/staging database step.
