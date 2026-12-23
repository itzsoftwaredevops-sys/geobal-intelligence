# GEOBAL INTELLIGENCE — Backup & Restore Verification Report (Phase 21.2, Workstream B)

**Local Script Hardening & Regression Checks:** **PASS**
**Live PostgreSQL/PostGIS Encrypted Drill Execution:** **NOT VERIFIED** *(fixed & isolated in CI job `backup-restore-drill`; awaits push approval — zero fabricated timings)*

## 1. Enhancements Applied (B1–B20)
In [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh):
- Explicit `bash "${BACKUP_SCRIPT}"` / `bash "${RESTORE_SCRIPT}"` invocations (eliminating exit `126`).
- Explicit `.meta.json` verification: `"encrypted": true`, `"schema_version": "20261223_0002"`, `"off_host_uploaded": false`.
- Negative tests: missing `--confirm-restore` exits `2`; 1-byte tampered copy rewritten in `${TAMPERED}.sha256` rejected non-zero; `DST_DB` confirmed empty (`0` tables) after rejection.
- Full parity checks: row counts **and** sorted primary-key sets (`string_agg(id::text, ',' ORDER BY id)`) across all 6 tables (`users`, `organizations`, `farms`, `fields`, `observations`, `crop_images`), `ST_SRID`/`ST_AsText` on **both** `farms.centroid` and `fields.boundary` (SRID `4326`), `PostGIS_Full_Version()`, `DST_GIST == 8`, `alembic_version`, and real wall-clock `RESTORE_SECONDS`.

## 2. Scope Boundary
- **NOT VERIFIED:** Off-host backup replication (`INF-001` pending), production KMS key management, and PITR/WAL (`DR-001`–`DR-003` pending).
- A local encrypted backup and isolated restore do **not** establish off-host disaster recovery.
