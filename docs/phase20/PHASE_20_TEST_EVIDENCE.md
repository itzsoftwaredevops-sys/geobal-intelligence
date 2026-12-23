# GEOBAL INTELLIGENCE — Phase 20 Test & Verification Evidence

**Date:** 2026-12-23
**Baseline Commit:** `cfba9f714b46af6fefa13ea1d0da0dcaf7083df0`
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), `pytest 9.2.0`, `ruff 0.17.6`, `mypy 2.5.0`, Git Bash, `~1.16 GiB` free disk on `C:\`.

## 1. Executed Local Verification Commands

| Command | Result | Exit Code |
| --- | --- | --- |
| `services/api/.venv/Scripts/python.exe -m ruff check services/api` | `All checks passed!` | `0` |
| `services/api/.venv/Scripts/python.exe -m mypy services/api/app` | `Success: no issues found in 76 source files` | `0` |
| `services/api/.venv/Scripts/python.exe -m pytest services/api/tests -q` | `95 passed, 1 warning in 83.57s` (+13 new Phase 20 tests vs prior 82 baseline) | `0` |
| `services/api/.venv/Scripts/python.exe scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=220 FINDINGS=0` | `0` |
| `bash -n infrastructure/database/backup.sh infrastructure/database/restore.sh` | Valid bash syntax (no errors) | `0` |
| `git diff --check` | Zero whitespace/conflict-marker issues | `0` |

*Single pytest warning is pre-existing `StarletteDeprecationWarning` for `httpx` with `starlette.testclient`.*

## 2. New Phase 20 Test Suites
1. `services/api/tests/test_privacy_export_and_deletion.py` (2 comprehensive integration tests covering A9 & B10: empty/populated export, pagination, cross-user/org isolation, redaction, confirmation header check, transient S3 failure -> `PARTIAL_FAILURE` + `PENDING_DELETION`, retry -> `COMPLETED` + `ERASED`, shared-farm retention, idempotent repeat).
2. `services/api/tests/test_idempotency.py` (2 tests covering C6: invalid key 400, farm/field/advisor/observation/image replay 200 vs conflict 409, cross-user/org isolation, `IN_PROGRESS` conflict, failure cleanup, expiry reuse, metrics).
3. `services/api/tests/test_worker_reliability_and_dlq.py` (3 tests covering D7: Redis `BLMOVE`/`ACK`, abandoned crash recovery, malformed JSON quarantine, duplicate at-least-once execution, exponential retry backoff, DLQ reason codes, `SIGTERM`/shutdown stop, DLQ CLI inspect/replay-one/bounded/unbounded-rejection).
4. `services/api/tests/test_storage_and_backup_hardening.py` (6 tests covering E/F/G: object key & bucket validation, deterministic SigV4 path/virtual vectors, bad TTL/method, `health_check()` presigned URL redaction, staging HTTPS/TLS enforcement, log redaction, Prometheus metrics, backup/restore script hardening invariants).

## 3. Real Bugs Caught & Fixed During Verification
- `S3ObjectStorageAdapter.health_check()` previously passed `".healthprobe"` which failed hardened `validate_object_key()` (leading dot rejected) — fixed to `"healthprobe"`.
- `test_config_security.py::test_production_accepts_strong_secret_and_s3_creds` relied on default `http://localhost:9000` — updated test to pass `s3_endpoint_url="https://s3.example.test"` to honor new staging/prod HTTPS invariant.
- `test_observations_and_uploads.py` previously sent a *different* payload on retry expecting `200` — updated to assert identical replay returns `200` and conflicting payload returns `409 Conflict`.

## 4. Checks NOT RUN Locally (Exact Reasons)
- **Live PostgreSQL 16 / PostGIS 3.4 migration `20261223_0002` & live `backup.sh`/`restore.sh` drill:** No local PostgreSQL/Docker runtime (`~1.16 GiB` free disk). Run in GitHub Actions / staging after push approval.
- **Live Redis `BLMOVE` / restart / persistence test:** No local Redis daemon.
- **Live object-storage provider integration test (R2 / AWS S3):** Blocked on owner decision `INF-001`.
- **Docker builds, Hadolint, Trivy, container SBOMs, ML CPU Linux smoke test:** Require Linux/Docker CI runners (not run locally).
- **Frontend typecheck / lint / Vitest / Next.js builds:** No frontend source files modified in Phase 20; disk constrained (`~1.16 GiB` free).
- **Physical Android Chrome `360×740` QA:** Requires target hardware (Gate 9).
