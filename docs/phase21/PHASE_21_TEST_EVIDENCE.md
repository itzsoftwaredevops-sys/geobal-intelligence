# GEOBAL INTELLIGENCE — Phase 21 Test & Verification Evidence

**Date:** 2026-12-23
**Baseline Commit:** `73c9bec1c83a53555c0eda62f97bedae4fe0feb4`
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), `pytest 9.2.0`, `ruff 0.17.6`, `mypy 2.5.0`, Git Bash, `~1.26 GiB` free disk on `C:\`.

## 1. Exact Local Verification Commands & Results
| Command | Environment | Result | Exit Code | Status | Evidence / Limitation |
| --- | --- | --- | --- | --- | --- |
| `python -m ruff check services/api` | Windows venv | `All checks passed!` (after fixing 2 nits: import sort & line wrap) | `0` | **PASS** | Full API lint + scripts + tests |
| `python -m mypy services/api/app` | Windows venv | `Success: no issues found in 76 source files` | `0` | **PASS** | Strict typing |
| `python -m pytest services/api/tests -q` | Windows venv | `102 passed, 1 skipped, 1 warning in 116.12s` | `0` | **PASS** | +5 passed vs `97`; 1 live-Redis test skipped locally |
| `python scripts/security_audit.py` | Windows venv | `SECURITY_AUDIT_SCANNED_FILES=224 FINDINGS=0` | `0` | **PASS** | Static security rules |
| `bash -n infrastructure/database/backup.sh infrastructure/database/restore.sh infrastructure/database/run_backup_restore_drill.sh` | Git Bash | Valid bash syntax | `0` | **PASS** | Syntax only (not live PG exec) |
| `git diff --check` | Git | Clean | `0` | **PASS** | Zero whitespace defects |

## 2. Prior Verified CI Evidence (`73c9bec`)
- GitHub Actions Run [51381919575](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51381919575): `3/3` jobs `SUCCESS` (`Backend` `1m22s`, `Supply-Chain Security` `4m6s`, `Frontend` `1m40s`).

## 3. Tests Skipped / NOT VERIFIED Locally (Exact Reasons)
- `test_live_redis_blmove_ack_recovery_and_dlq_cli`: **NOT VERIFIED** locally (`GEOBAL_LIVE_REDIS_URL` unset; no local Redis daemon — wired in CI).
- `verify_pg_migration_lifecycle.py` live execution: **NOT VERIFIED** locally (no local PostgreSQL/PostGIS — wired in CI).
- `run_backup_restore_drill.sh` live execution: **NOT VERIFIED** locally (no local PostgreSQL/PostGIS — wired in CI).
- `yaml.safe_load('.github/workflows/ci.yml')`: **NOT VERIFIED** via PyYAML (not installed in venv; zero installs policy).
- External S3 provider integration: **BLOCKED** (`INF-001` pending).
- Frontend checks: **NOT APPLICABLE** (zero frontend files modified in Phase 21).
