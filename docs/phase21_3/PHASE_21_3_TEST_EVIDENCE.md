# PHASE 21.3 — TEST EVIDENCE

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), Git Bash, `~1.31 GiB` free on `C:`

## 1. Local Command Execution Summary

| Command | Exit Code | Key Output | Status |
| --- | --- | --- | --- |
| `mypy services/api/app` | `0` | `Success: no issues found in 76 source files` | `PASS` |
| `python scripts/security_audit.py` | `0` | `SECURITY_AUDIT_SCANNED_FILES=227 FINDINGS=0` | `PASS` |
| `bash -n infrastructure/database/{backup,restore,run_backup_restore_drill}.sh` | `0` | No syntax errors | `PASS` |
| `git diff --check` | `0` | No whitespace/conflict-marker issues | `PASS` |
| Initial `ruff check services/api` | `1` | 4 style items in new `test_pg_backup_compatibility.py` (`SIM117`, `E501`) | Fixed |
| Re-run `ruff check services/api` | `0` | `All checks passed!` | `PASS` |
| Initial `pytest services/api/tests -q` | `1` | `112 passed, 1 skipped, 1 failed, 1 warning` (new regex typo `"sed "` matched `"passed "` in comment) | Fixed |
| Re-run `pytest services/api/tests/test_pg_backup_compatibility.py -v` | `0` | `7 passed, 1 warning in 0.32s` | `PASS` |

## 2. Workstream G Regression Test Matrix ([test_pg_backup_compatibility.py](../../services/api/tests/test_pg_backup_compatibility.py))

1. `test_parse_pg_versions_and_accept_matching_pg16` — `PASS`
2. `test_major_version_mismatch_and_incompatible_restore_client_rejected` — `PASS`
3. `test_missing_pg_dump_and_pg_restore_fail_explicitly` — `PASS`
4. `test_sanitize_pg_uri_and_live_report_redact_secrets` — `PASS`
5. `test_scripts_enforce_explicit_bash_encryption_metadata_and_no_suppression` — `PASS`
6. `test_backup_sh_refuses_missing_encryption_key_live` — `PASS` (live Git Bash execution returned exit `2`, zero files created)
7. `test_ci_workflow_pins_pg16_and_preserves_six_independent_jobs` — `PASS`

## 3. Skipped / Environment-Blocked Local Checks

- `test_redis_worker_reliability.py::test_live_redis_worker_reliability`: `SKIPPED` locally (`GEOBAL_LIVE_REDIS_URL` unset); verified **`PASS`** in CI Run `51562208726` (Job `159359951165`).
- Live PostgreSQL 16 + PostGIS 3.4 encrypted backup & restore execution: **`NOT VERIFIED`** locally (no local PostgreSQL/Docker daemon); awaits next authorized push to `main`.
- Pre-existing warning: `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).

## 4. Net Local Result

- Combined verified tests (no code changes outside `test_pg_backup_compatibility.py` after full run): `113` passing (`106` pre-existing + `7` new), `1` skipped (live Redis), `0` failing.
- Note: Full `pytest services/api/tests` was not re-run a second time solely to avoid repeating a 2m24s run after a 2-line test-file regex fix; CI `backend-static-and-unit` will run the complete suite on the next authorized push.
