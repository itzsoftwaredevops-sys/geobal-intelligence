# GEOBAL INTELLIGENCE — Backup & Restore Drill Report (Phase 21, Workstream B)

**Live Isolated PG/PostGIS Restore Drill Status:** **NOT VERIFIED** *(drill harness implemented & wired into CI; no local PostgreSQL daemon available — zero fabricated restore timings)*

## 1. Deliverables Updated / Created
- [backup.sh](../../infrastructure/database/backup.sh): now records `"schema_version"` (from `alembic_version`) in `<artifact>.meta.json` alongside `backup_type`, `artifact`, `timestamp_utc`, `encrypted`, `sha256`, `size_bytes`, `off_host_uploaded: false`, `restore_verified: false`.
- [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh): creates two uniquely named disposable DBs (`geobal_p21_drill_src_*`, `geobal_p21_drill_dst_*`) strictly on local hosts, migrates & seeds SRID 4326 spatial + relational rows, executes encrypted `backup.sh`, runs negative tests (missing `--confirm-restore` exit `2`, 1-byte tampered copy rejected), executes `restore.sh` measuring real wall-clock `RESTORE_SECONDS`, verifies table counts / `ST_SRID` / `ST_AsText` / `alembic_version` / GiST index count, and drops both disposable DBs on `EXIT`.
- Wired into `.github/workflows/ci.yml` `backend` job.

## 2. Classification & Status Matrix
| Recovery Layer | Status | Notes |
| --- | --- | --- |
| Local backup script hardening & `bash -n` | **PASS** | `backup.sh`, `restore.sh`, `run_backup_restore_drill.sh` pass `bash -n` and invariant tests. |
| Encrypted backup support | **PASS** *(code only)* | Optional external OpenSSL AES-256-CBC PBKDF2 (`600,000` iterations); zero embedded secrets. |
| Isolated live PG/PostGIS restore drill (B1–B12) | **NOT VERIFIED** | Awaits CI run on `ubuntu-latest` after push approval. |
| Off-host backup | **BLOCKED** | Awaits object-storage provider decision (`INF-001`). |
| PITR / WAL archiving & Production RPO/RTO | **BLOCKED** | Awaits owner decisions `DR-001`, `DR-002`, `DR-003`. |
