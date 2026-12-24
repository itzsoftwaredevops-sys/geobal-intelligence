# REGRESSION TEST EVIDENCE

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1
**Date:** 2026-12-24
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), Git Bash, `~1.32 GiB` free on `C:`

## 1. Full Local Quality Gate Results

| Command | Exit Code | Output | Status |
| --- | --- | --- | --- |
| `ruff check services/api` | `0` | `All checks passed!` | `PASS` |
| `mypy services/api/app` | `0` | `Success: no issues found in 76 source files` | `PASS` |
| `python scripts/security_audit.py` | `0` | `SECURITY_AUDIT_SCANNED_FILES=227 FINDINGS=0` | `PASS` |
| `bash -n infrastructure/database/{backup,restore,run_backup_restore_drill,install_pg16_clients}.sh` | `0` | Zero syntax errors | `PASS` |
| `git diff --check` | `0` | Zero whitespace/conflict-marker issues | `PASS` |
| `pytest services/api/tests -q` | `0` | `116 passed, 1 skipped, 1 warning in 91.84s (0:01:31)` | `PASS` |

## 2. Workstream C Coverage ([test_pg_backup_compatibility.py](../../services/api/tests/test_pg_backup_compatibility.py))

All 10 tests executed and passed in the full suite:

1. `test_parse_pg_versions_and_accept_matching_pg16` — `PASS`
2. `test_major_version_mismatch_and_incompatible_restore_client_rejected` — `PASS`
3. `test_missing_pg_dump_and_pg_restore_fail_explicitly` — `PASS`
4. `test_sanitize_pg_uri_and_live_report_redact_secrets` — `PASS`
5. `test_scripts_enforce_explicit_bash_encryption_metadata_and_no_suppression` — `PASS`
6. `test_backup_sh_refuses_missing_encryption_key_live` — `PASS`
7. `test_ci_workflow_pins_pg16_and_preserves_six_independent_jobs` — `PASS`
8. `test_install_pg16_script_noninteractive_gpg_and_security_invariants` — `PASS`
9. `test_install_pg16_pgdg_failure_falls_back_to_verified_docker_wrappers` — `PASS` (live Git Bash mocked run; confirms `PGPASSWORD` env forwarding without value leakage)
10. `test_install_pg16_rejects_pg17_and_fails_explicitly_without_docker` — `PASS` (live Git Bash mocked run; confirms exit `1` and empty `GITHUB_PATH`)

## 3. Skipped Tests & Warnings

- **`SKIPPED` (not counted as passed locally):** `services/api/tests/test_redis_worker_reliability.py:177` (`GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI`). Verified `PASS` in CI Run `51567424989` (Job `159377451074`).
- **Pre-existing warning:** `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).
- **Live PostgreSQL 16 backup/restore drill:** `NOT VERIFIED` locally (no local PostgreSQL/Docker daemon) and `NOT VERIFIED` in CI until authorized push.
