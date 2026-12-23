# GEOBAL INTELLIGENCE — Backup & Recovery Hardening (Phase 20, Workstream E)

**Hardened Scripts:** [backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh)
**Syntax Check:** Git Bash `bash -n` (verified locally; **live PostgreSQL/PostGIS restore drill remains `NOT VERIFIED`**)

## 1. Classification — Do Not Conflate Backup Types
| Concept | Status in GEOBAL Repository |
| --- | --- |
| **Logical backup** (`pg_dump --format=custom`) | Implemented & hardened in `backup.sh` (`off_host_uploaded: false`, `restore_verified: false`). |
| **Physical backup** (filesystem/block snapshot) | Not implemented (managed infra / `DR-001`/`DR-002` decision). |
| **Encrypted backup** | **Supported optionally** via externally supplied `BACKUP_ENCRYPTION_KEY_FILE` or `BACKUP_ENCRYPTION_PASSPHRASE` (`openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt`). No secret embedded. |
| **Off-host backup** | **Not implemented** — requires approved storage provider (`INF-001`). |
| **Verified live PostgreSQL/PostGIS restore** | **`NOT VERIFIED`** — requires disposable PG 16 / PostGIS 3.4 environment (staging or CI). SQLite drill logic ≠ PostgreSQL readiness. |
| **Point-in-time recovery (PITR / WAL)** | Not configured — governed by `DR-002` (Production RPO/RTO). |

## 2. Hardening Applied
- `umask 077` and `chmod 600` on final artifacts, checksums, and `.meta.json` manifests (`chmod 700` on output dir).
- Secure `mktemp -d` temporary workspace with `trap cleanup EXIT` to remove temporary plaintext dumps on both success and failure.
- Extracts password into `PGPASSWORD` env var (unset immediately after invocation) so credentials do not appear in `pg_dump`/`pg_restore` CLI arguments or logs.
- Validates archive table of contents (`pg_restore --list`) both during backup creation and before destructive restore.
- Requires SHA-256 verification (`sha256sum -c`) **before** decrypting or restoring, and enforces explicit `--confirm-restore` (exit `2` otherwise).
- Emits `<artifact>.meta.json` recording `backup_type`, `artifact`, `timestamp_utc`, `encrypted`, `sha256`, `size_bytes`, `off_host_uploaded: false`, and `restore_verified: false`.

## 3. Reproducible Disposable Restore Drill Procedure (For Staging / CI)
1. Provision a **brand-new disposable** PostgreSQL 16 + PostGIS 3.4 database (never staging-active or production).
2. Run `DATABASE_URL=... BACKUP_ENCRYPTION_KEY_FILE=... ./infrastructure/database/backup.sh /tmp/geobal-drill`.
3. Verify `.sha256` and `.meta.json` (`encrypted: true`).
4. Mutate 1 byte of a copied dump and confirm `restore.sh` aborts non-zero.
5. Run `TARGET_DATABASE_URL=<disposable> BACKUP_ENCRYPTION_KEY_FILE=... ./infrastructure/database/restore.sh <artifact> --confirm-restore`.
6. Verify `SELECT PostGIS_Full_Version();`, `USING gist` spatial indexes, per-table `COUNT(*)` parity, `alembic current`, and `/health/ready`.
7. Measure total elapsed time against approved pilot RTO (`DR-001`).
