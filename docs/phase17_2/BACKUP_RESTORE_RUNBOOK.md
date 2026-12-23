# GEOBAL INTELLIGENCE — Backup & Restore Runbook

**Phase:** Phase 17.2 — Workstream D
**Date:** 2026-12-23
**Safety Rule:** **NEVER** run destructive restore commands against a live production database without written owner authorization and a verified pre-restore snapshot.

---

## 1. PostgreSQL 16 + PostGIS 3.4 Backup Procedure

```bash
# Requires PostgreSQL 16 client tools (pg_dump) and DATABASE_URL env var (never commit secrets).
export DATABASE_URL="postgresql://<user>:<password>@<host>:5432/<db>"
./infrastructure/database/backup.sh /secure/backups/geobal
```

Outputs:
- `geobal_<UTC_TIMESTAMP>.dump` (custom-format, `--compress=9`, `--no-owner --no-acl`)
- `geobal_<UTC_TIMESTAMP>.dump.sha256` (SHA-256 integrity manifest)

Verify backup archive readability (non-destructive):
```bash
sha256sum -c /secure/backups/geobal/geobal_<UTC_TIMESTAMP>.dump.sha256
pg_restore --list /secure/backups/geobal/geobal_<UTC_TIMESTAMP>.dump | head -n 40
```

---

## 2. PostgreSQL 16 + PostGIS 3.4 Isolated Restore Procedure

```bash
# ALWAYS restore into a disposable target database first.
export TARGET_DATABASE_URL="postgresql://<user>:<password>@<disposable-host>:5432/geobal_restore_test"

# Step 1: Dry check (refuses destructive restore without --confirm-restore; verifies SHA-256 first).
./infrastructure/database/restore.sh /secure/backups/geobal/geobal_<UTC_TIMESTAMP>.dump

# Step 2: Authorized restore into disposable target.
./infrastructure/database/restore.sh /secure/backups/geobal/geobal_<UTC_TIMESTAMP>.dump --confirm-restore
```

### Mandatory Post-Restore Verification
```bash
# 1. Confirm PostGIS extension & schema revision
psql "$TARGET_DATABASE_URL" -c "SELECT PostGIS_Version();"
cd services/api && DATABASE_URL="$TARGET_DATABASE_URL" alembic current

# 2. Confirm core table row counts & spatial geometry validity
psql "$TARGET_DATABASE_URL" -c "SELECT count(*) AS farms FROM farms; SELECT count(*) AS fields FROM fields; SELECT count(*) AS observations FROM observations;"

# 3. Verify API readiness against restored DB
curl -sf http://<target-api>/health/ready
```

---

## 3. Isolated Local SQLite Parity Drill (Non-Destructive)

Validates the backup, SHA-256 manifest, tampered-backup rejection, restore, and 40-table row-count parity logic implemented in `services/api/app/services/backup_drill.py`:

```powershell
Push-Location services/api
.\.venv\Scripts\python.exe -m pytest -v tests/test_production_hardening.py -k backup_and_restore
Pop-Location
```

*(Note: This validates application-level snapshot/checksum/parity logic only and does **not** substitute for a live PostgreSQL 16 + PostGIS 3.4 `pg_dump`/`pg_restore` drill.)*

---

## 4. Redis Recovery Procedure

- **Current ephemeral config (`--save "" --appendonly no`):** Restarting Redis flushes all cache keys, rate-limit counters, and any unconsumed jobs in `geobal:jobs` / `geobal:dlq`.
- **Post-restart steps:**
  1. Confirm `redis-cli PING` returns `PONG`.
  2. Check `/health/ready` shows `"cache": {"status": "healthy"}`.
  3. Manually inspect pending report/export records in PostgreSQL (`reports` table) and re-enqueue any stuck jobs.

---

## 5. Object Storage Recovery Procedure (Pending Provider Approval)

Once Workstream B selects a provider:
1. Restore accidentally deleted/overwritten objects from version history or cross-region replica.
2. Verify restored object SHA-256 against `crop_images.sha256_hash` in PostgreSQL.
3. Document provider-specific CLI commands (AWS CLI / `rclone`) in an approved infrastructure addendum.
