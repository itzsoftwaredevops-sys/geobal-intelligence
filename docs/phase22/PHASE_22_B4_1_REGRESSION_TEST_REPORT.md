# Phase 22 Track B4.1 — Regression Test Report

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4.1 — Workstreams C & D
**Date:** `2026-12-24`
**Starting Commit:** `aed2224fb8156a192275cd9c7f4fd519515b1c89` (`aed2224`)

---

## 1. Quality Gate Summary & Baseline Comparison

| Gate | Command | B4 Baseline | B4.1 Result | Duration | Exit Code |
| --- | --- | --- | --- | --- | --- |
| Ruff Lint | `services/api/.venv/Scripts/python.exe -m ruff check services/api` | Passed | `All checks passed!` | `<1s` | `0` |
| MyPy Type Check | `services/api/.venv/Scripts/python.exe -m mypy services/api/app` | `77` source files, 0 issues | `Success: no issues found in 77 source files` | `<10s` | `0` |
| Static Security Audit | `services/api/.venv/Scripts/python.exe scripts/security_audit.py` | `233` files, `0` findings | `SECURITY_AUDIT_SCANNED_FILES=234 FINDINGS=0` | `<10s` | `0` |
| Targeted Storage & Health Pytest | 6 test modules (see below) | `20 passed` (4 files) | **`43 passed, 1 warning`** | `20.68s` | `0` |
| Full Backend Pytest | `services/api/.venv/Scripts/python.exe -m pytest services/api/tests -q` | `139 passed, 1 skipped` | **`157 passed, 1 skipped, 1 warning`** | `66.99s` | `0` |

- **Count delta explanation:** `+18` new test items from [test_storage_logging_and_health_remediation.py](../../services/api/tests/test_storage_logging_and_health_remediation.py) (`139 + 18 = 157` passed); `+1` scanned Python file in `scripts/security_audit.py` (`233 + 1 = 234`).
- **Skipped test:** `services/api/tests/test_redis_worker_reliability.py:177` — `GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI`. **Do NOT count live Redis as passed locally.**
- **Warning:** Pre-existing `StarletteDeprecationWarning` from `fastapi/testclient.py:1`.

## 2. Targeted Storage & Health Suite (6 Modules, `43 passed`)

Command:
```powershell
services/api/.venv/Scripts/python.exe -m pytest `
  services/api/tests/test_storage_logging_and_health_remediation.py `
  services/api/tests/test_storage_compatibility_and_offhost_backup.py `
  services/api/tests/test_object_storage_verification.py `
  services/api/tests/test_storage_and_backup_hardening.py `
  services/api/tests/test_storage_and_worker.py `
  services/api/tests/test_health.py -v
```

Coverage verified:
- **Workstream A (Presigned URL Logging & Redaction):** Runtime `httpx`/`httpcore` `WARNING` threshold (and preservation of stricter `ERROR` threshold), live loopback presigned `GET`/`PUT`, transient `503` retry, `403`/`404` failure, and `ReadTimeout` JSON stdout log checks confirming synthetic `AKIA`, secret key, and signature values never appear while operational `storage_operation_failed` warnings remain visible; `redact_presigned_urls()` case variations, `%3D`/`%26` encoding, `Authorization` headers, malformed URLs, traceback redaction in `JsonLogFormatter`, and reuse from `offhost_backup.redact_storage_secrets()`.
- **Workstream B (Health-Check Semantics):** Path-style and virtual-hosted-style valid `HeadBucket` (`200` -> `HEALTHY`, `endpoint_available=True`, `bucket_ready=True`), missing object isolation (`head_object -> None`, `get_bytes -> HTTP_404`, bucket remains `HEALTHY`), `404` (`bucket_not_found`), `401` (`authentication_failed`), `403` (`access_denied`), `500`/`503` (`server_error`), `400`/`405` (`unexpected_client_error`), `307`/`204` (`unexpected_response`), `ReadTimeout`/`ConnectTimeout` (`endpoint_timeout`), `ConnectError` (`endpoint_unreachable`), `RemoteProtocolError` (`malformed_response`), FastAPI `/health/ready` (`503` on missing bucket, `200` on valid bucket), and `OffHostBackupCoordinator` staying `FAILED` on missing bucket.
- **Workstream C (Preserved B4 Functionality):** All 24 loopback S3 contract items, multipart upload/abort cleanup, metadata validation, SHA-256 verification, retries, 16 off-host backup failure/recovery scenarios, retention boundaries, D1–D18 storage verification, and existing `/health/*` routes remained intact and green.

## 3. Root-Cause Defect Caught During Full-Suite Execution

- **Finding:** During the first full-suite run, `test_runtime_httpx_and_httpcore_logger_levels` and `test_live_presigned_get_put_fail_retry_timeout_logs_never_leak_secrets` passed in isolation (`43/43`) but failed inside the full session (`155/157`).
- **Root cause:** `services/api/alembic/env.py:15` calls `logging.config.fileConfig(config.config_file_name)` with default `disable_existing_loggers=True`. When migration tests ran earlier in the same Python process, `fileConfig()` set `logger.disabled = True` on previously instantiated `httpx`, `httpcore`, and `geobal.*` loggers.
- **Fix (without modifying `alembic/env.py`):** Re-enabled `http_logger.disabled = False` in `ensure_safe_http_client_logging()` and re-enabled `geobal` / `geobal.*` loggers in `configure_logging()` (`services/api/app/core/logging.py`).
- **Result after fix:** Full suite passed cleanly (`157 passed, 1 skipped, 1 warning in 66.99s`).

## 4. Explicit Verification Boundaries

- Real cloud providers (R2 / S3 / B2 / RustFS / Garage): **`NOT VERIFIED`**
- Live off-host backup upload, download, and isolated PostgreSQL 16 restore: **`NOT VERIFIED`**
- Live Redis 7 test (`test_redis_worker_reliability.py:177`): **`SKIPPED` locally**
- Production runtime/proxy logging: **`NOT VERIFIED`**
- GitHub Actions CI on the B4.1 commit: **`NOT RUN`** (push not authorized)
