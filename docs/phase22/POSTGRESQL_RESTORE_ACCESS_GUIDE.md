# PostgreSQL Restore Access Guide (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-C`
**Date:** 2026-12-24
**Related Script:** [restore.sh](../../infrastructure/database/restore.sh) | **Template:** [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql)

---

## 1. Why Post-Restore Re-Granting Is Mandatory

`backup.sh` and `restore.sh` intentionally pass `--no-owner --no-acl` so logical custom-format dumps restore cleanly into disposable CI, staging, and DR databases with distinct roles. Consequently, a freshly restored database has **no least-privilege ownership or ACLs** until role provisioning runs.

## 2. Recovery Procedure (Staging / Production — After Approval)

1. **Provision extensions as DBA (once per target DB):** `postgis` and `pgcrypto` must exist before restoring application objects (do **not** transfer extension ownership away from DBA).
2. **Execute privileged restore:** Run `bash infrastructure/database/restore.sh <artifact.enc> --confirm-restore` using a temporary DBA/restore role inside an isolated target database.
3. **Reassign non-extension application ownership:** Uncomment and run Section 8 of `least_privilege_roles.sql` (filters `pg_depend.deptype = 'e'` so PostGIS-owned objects such as `spatial_ref_sys` are skipped).
4. **Re-apply least-privilege grants & default privileges:** Run Sections 2–7 of `least_privilege_roles.sql` with all `__PLACEHOLDER__` identifiers explicitly substituted.
5. **Validate permissions (Section 9):**
   - Confirm `api_can_create_public = false`
   - Confirm `ro_can_insert_users = false`
   - Confirm `backup_can_delete_users = false`
   - Confirm `api_can_read_srid = true`
   - Confirm `rolsuper = false` across all 6 roles.
6. **Verify application health:** Confirm `alembic current`, `PostGIS_Full_Version()`, GiST indexes (`8`), row counts, and `/health/ready` (`200`).

## 3. Verification Status

- Static template security tests: **`PASS`** (`test_pg_role_template_security.py`).
- Live execution against PostgreSQL 16: **`NOT VERIFIED`** (prohibited in Phase 22 Track A; requires authorized staging/CI run).
