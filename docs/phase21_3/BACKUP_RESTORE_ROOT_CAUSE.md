# BACKUP & RESTORE ROOT CAUSE ANALYSIS

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24
**Incident:** CI Run `51562208726`, Job `159359951151` (`PostgreSQL/PostGIS Encrypted Backup & Restore Drill`)

## 1. Failure Symptom

```text
pg_restore: error: could not execute query: ERROR:  unrecognized configuration parameter "transaction_timeout"
Command was: SET transaction_timeout = 0;
```

Exit code: `1` (at `2026-12-24T10:08:08.706Z`, server PID `[100]`).

## 2. Exact Execution Timeline (Job `159359951151`)

| UTC Timestamp | Step | Result |
| --- | --- | --- |
| `10:07:45.260Z` | Service container starts `PostgreSQL 16.4 (Debian 16.4-1.pgdg110+2)` | `PASS` |
| `10:08:06.430Z` | `if ! command -v pg_dump` check skips `apt-get install postgresql-client` | Defect trigger |
| `10:08:06.460Z` | Disposable DBs `geobal_p21_drill_src_20261224100806` & `dst` created | `PASS` |
| `10:08:07.797Z` | Alembic migrates `src` through `20261222_0001 -> 20261223_0002` | `PASS` |
| `10:08:07.955Z` | Synthetic relational + PostGIS records seeded (6 tables) | `PASS` |
| `10:08:08.419Z` | Encrypted backup completes (`geobal_20261224T100807Z.dump.enc`, `128864` bytes) | `PASS` |
| `10:08:08.432Z` | Negative test 1: missing `--confirm-restore` refused (exit `2`) | `PASS` |
| `10:08:08.436Z` | Negative test 2: tampered copy rejected; `dst` remained empty | `PASS` |
| `10:08:08.485Z` | Restore SHA-256 verification: `OK` | `PASS` |
| `10:08:08.653Z` | AES-256-CBC decryption and `pg_restore --list` | `PASS` |
| `10:08:08.706Z` | `pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error` | `FAIL` |

## 3. Root Cause

The workflow step used an unpinned existence guard:

```bash
if ! command -v pg_dump >/dev/null 2>&1; then
  sudo apt-get update -qq && sudo apt-get install -y --no-install-recommends postgresql-client
fi
```

Because the `ubuntu-26.04` runner image ships with a preinstalled PostgreSQL client (`>= 17`), `command -v pg_dump` succeeded immediately and no PostgreSQL 16 client was installed. The newer `pg_dump` emitted `SET transaction_timeout = 0;` (introduced in PostgreSQL 17.0), which PostgreSQL `16.4` rejects as an unrecognized configuration parameter.

## 4. What Was Deliberately NOT Done

- We did **not** strip `SET transaction_timeout = 0;` from backup archives.
- We did **not** drop `--exit-on-error` from `pg_restore`.
- We did **not** ignore or silence `pg_restore` stderr/errors.

## 5. Corrective Controls Implemented

1. Pinned PostgreSQL 16 client utilities in [.github/workflows/ci.yml](../../.github/workflows/ci.yml) (`postgresql-client-16` via official PGDG repo with `/usr/lib/postgresql/16/bin` prepended to `GITHUB_PATH`, plus deterministic `postgis/postgis:16-3.4` container-wrapper fallback if the runner OS codename lacks `postgresql-client-16`).
2. Added standalone compatibility verifier [check_pg_compat.py](../../services/api/scripts/check_pg_compat.py) invoked both as a dedicated CI step and inside `run_backup_restore_drill.sh`.
3. Added runtime major-version mismatch refusal inside both [backup.sh](../../infrastructure/database/backup.sh) and [restore.sh](../../infrastructure/database/restore.sh).
4. Added explicit regression tests in [test_pg_backup_compatibility.py](../../services/api/tests/test_pg_backup_compatibility.py) verifying that neither `backup.sh`, `restore.sh`, nor `run_backup_restore_drill.sh` contains `transaction_timeout` suppression or `sed` rewriting.

## 6. Owner/ACL Policy (`--no-owner --no-acl`)

Both `backup.sh` and `restore.sh` retain `--no-owner --no-acl` so logical archives restore cleanly across isolated CI, staging, and DR databases using different database roles. Least-privilege role ownership and GRANT ACLs must be re-applied after restore by infrastructure provisioning automation.
