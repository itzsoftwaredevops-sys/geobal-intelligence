# Phase 22 Track B5 — Worker Recovery Test Report

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B5 — Workstreams C, E, G & H
**Date:** `2026-12-25`
**Starting Commit:** `9bdd9461117caddaea67519d00a0979459c0088b` (`9bdd946`)

---

## 1. Quality Gate Results

| Gate | Command | Result | Duration | Exit Code |
| --- | --- | --- | --- | --- |
| Ruff Lint | `services/api/.venv/Scripts/python.exe -m ruff check services/api` | `All checks passed!` | `<1s` | `0` |
| MyPy Type Check | `services/api/.venv/Scripts/python.exe -m mypy services/api/app` | `Success: no issues found in 77 source files` | `<10s` | `0` |
| Static Security Audit | `services/api/.venv/Scripts/python.exe scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=235 FINDINGS=0` | `<10s` | `0` |
| Targeted Redis/Worker Suite (4 files) | `pytest services/api/tests/{test_redis_durability_and_observability,test_redis_worker_reliability,test_worker_observability_and_ci,test_storage_and_worker}.py -v` | `12 passed, 1 skipped, 1 warning` | `8.11s` | `0` |
| Full Backend Suite | `services/api/.venv/Scripts/python.exe -m pytest services/api/tests -q` | **`160 passed, 1 skipped, 1 warning`** | `149.97s` | `0` |

- **Baseline delta:** B4.1 had `157 passed, 1 skipped` (`234` security-audit files). B5 added `3` comprehensive multi-scenario tests in [test_redis_durability_and_observability.py](../../services/api/tests/test_redis_durability_and_observability.py) (`157 + 3 = 160` passed; `234 + 1 = 235` audited files).
- **Skipped test:** `services/api/tests/test_redis_worker_reliability.py:177` — `GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI`. **NOT counted as passed locally.**
- **Warning:** Pre-existing `StarletteDeprecationWarning` from `fastapi/testclient.py:1`.

## 2. Message Lifecycle Verified (Deterministic Contract Tests)

1. **Enqueue:** `LPUSH geobal:jobs` with `MAX_JOB_PAYLOAD_BYTES` (`256 KiB`) rejection for oversized payloads.
2. **Claim:** Atomic `BLMOVE geobal:jobs geobal:processing <timeout> RIGHT LEFT`, plus `HSET geobal:processing:meta <sha256[:32]> <epoch>`.
3. **Malformed quarantine:** Invalid JSON/schema quarantined to `geobal:dlq` (`MALFORMED_PAYLOAD`), removed from `processing` and `meta`, blocked from `dlq_replay_one` / `dlq_replay_bounded`.
4. **Execution & ACK isolation:** Handler runs in its own `try/except`; `ack()` (`LREM 1` + `HDEL`) removes **only** the exact `raw_entry` and warns (`worker_ack_missing_processing_entry`) if `lrem == 0`.
5. **ACK failure after successful handler:** Does **not** record `"completed"`, does **not** falsely retry/DLQ a succeeded job, records `ack_failed` / `ACK_FAILED`, and leaves the entry in `processing` for abandoned-job recovery under **at-least-once + idempotency** semantics.
6. **Abandoned recovery:** `requeue_abandoned()` recovers only entries older than `visibility_timeout_seconds` without disturbing unrelated entries; abandoned entries exceeding `max_attempts` move to DLQ (`ABANDONED_MAX_ATTEMPTS`).
7. **Retry & DLQ:** Bounded exponential backoff (`2, 4, 8, ..., 60`), `MAX_RETRIES_EXCEEDED` DLQ transfer, redacted error storage (`redact_presigned_urls`), sanitized `cli_dlq inspect`, and bounded `dlq_replay_bounded(1..100)`.
8. **Graceful shutdown:** `request_shutdown()` stops claiming new jobs; `release()` uses `RPUSH` back to FIFO front without burning attempts.
9. **Observability resilience:** `refresh_observability()` catches `(RedisError, OSError, TimeoutError)` and logs `worker_observability_refresh_failed` without crashing the worker.
10. **Credential redaction:** `RedisCacheAdapter.health_check()` emits `type(exc).__name__` instead of raw `str(exc)`; `redact_presigned_urls()` scrubs `redis://`, `rediss://`, and `postgresql*://` URI credentials.

## 3. Defects Caught & Fixed During Verification

1. `test_worker_reliability_and_dlq.py` constructed `RedisTaskQueue.__new__(RedisTaskQueue)` without `__init__`; added class-level default `max_payload_bytes: int = MAX_JOB_PAYLOAD_BYTES` on `RedisTaskQueue` and `InMemoryTaskQueue`.
2. Two pre-existing Windows loopback `BaseHTTPRequestHandler` tests (`test_object_storage_verification.py`, `test_storage_compatibility_and_offhost_backup.py`) intermittently raised `ReadError` when replying `403`/`404`/`503` without draining `PUT`/`POST` bodies; drained `Content-Length` before early responses.

## 4. Verification Boundaries

- **Unit & command-faithful fake-Redis contract tests:** `PASS`
- **Live Redis 7 integration (`test_live_redis_blmove_ack_recovery_and_dlq_cli`):** **`NOT VERIFIED` locally (`SKIPPED`; enhanced for CI)**
- **Live Redis persistence / controlled restart:** **`NOT VERIFIED` locally**
- **Production Redis behavior & durability:** **`NOT VERIFIED`**
