# GEOBAL INTELLIGENCE — Phase 21.2 Test & Verification Evidence

**Date:** 2026-12-23
**Baseline Commit:** `97f309b1ce3b38d18c7ef39a719ae825e0906d2a`
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), `pytest 9.2.0`, `ruff 0.17.6`, `mypy 2.5.0`, Git Bash, `~1.24 GiB` free disk on `C:\`.

## 1. Local Checks Executed
| Command | Result | Exit Code | Status |
| --- | --- | --- | --- |
| `services/api/.venv/Scripts/python.exe -m ruff check services/api` | `All checks passed!` | `0` | **PASS** |
| `services/api/.venv/Scripts/python.exe -m mypy services/api/app` | `Success: no issues found in 76 source files` | `0` | **PASS** |
| `services/api/.venv/Scripts/python.exe -m pytest services/api/tests -q` | `106 passed, 1 skipped, 1 warning in 88.55s` | `0` | **PASS** |
| `services/api/.venv/Scripts/python.exe scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=225 FINDINGS=0` | `0` | **PASS** |
| `bash -n infrastructure/database/backup.sh infrastructure/database/restore.sh infrastructure/database/run_backup_restore_drill.sh` | Valid syntax | `0` | **PASS** |
| `git diff --check` | Clean | `0` | **PASS** |

## 2. Preserved Live CI Evidence (`97f309b`, Run `51393951591`)
- `Supply-Chain Security`: **PASS** (`2m56s`, ID `158795531770`)
- `Frontend`: **PASS** (`1m44s`, ID `158795532546`)
- `verify_pg_migration_lifecycle.py` (verbatim `06d2184` historical populated `0001 -> 0002 -> 0001 -> 0002` + fresh install on live `postgis/postgis:16-3.4`): **PASS** (`historical_0001_app_tables: 40`, `extension_tables: ["spatial_ref_sys"]`, `historical_0002_app_tables: 42`, `downgraded_app_tables: 40`, `reupgraded_app_tables: 42`, `fresh_install_app_tables: 42`, `gist_indexes: 8`, `extensions: ["pgcrypto", "postgis"]`).

## 3. Skipped / NOT VERIFIED Locally
- `test_live_redis_blmove_ack_recovery_and_dlq_cli`: **NOT VERIFIED** locally (`GEOBAL_LIVE_REDIS_URL` unset; isolated into CI job `redis-worker-reliability`).
- `run_backup_restore_drill.sh` live PG/PostGIS run: **NOT VERIFIED** locally (no local PG daemon; isolated into CI job `backup-restore-drill`).
- PyYAML parsing of `.github/workflows/ci.yml`: **NOT APPLICABLE** (structural assertion implemented with pure stdlib Python; zero new dependencies installed).
