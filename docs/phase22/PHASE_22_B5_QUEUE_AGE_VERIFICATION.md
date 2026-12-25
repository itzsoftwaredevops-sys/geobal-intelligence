# Phase 22 Track B5 — Queue-Age Verification (`oldest_queued_age_seconds`)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B5 — Workstream B
**Date:** `2026-12-25`
**Implementation:** [queue.py](../../services/api/app/adapters/queue.py), [observability.py](../../services/api/app/core/observability.py)
**Local Verification:** Deterministic command-faithful fake Redis tests **`PASS`**.
**Live Redis 7 Verification:** **`NOT VERIFIED` locally** *(no Redis 7 binary/container available on this host; live test cases added to CI-only `test_live_redis_blmove_ack_recovery_and_dlq_cli()`).*

---

## 1. Queue Ordering & O(1) Access Proof

- `RedisTaskQueue.enqueue()` executes `LPUSH geobal:jobs <json>`.
- `RedisTaskQueue.claim()` executes `BLMOVE geobal:jobs geobal:processing <timeout> RIGHT LEFT`.
- Therefore, the **oldest FIFO-enqueued entry sits at the RIGHT tail (`index -1`)**.
- `inspect_oldest_queued_age()` calls **`LINDEX geobal:jobs -1`** — strictly **O(1)** and **non-destructive** (never calls `LRANGE`).
- **Known ordering caveat:** `nack_retry()` and DLQ replays use `LPUSH` (going to the back of the FIFO line). Under `LINDEX -1`, `oldest_queued_age_seconds()` strictly measures the age of the **next-to-be-consumed FIFO head item**, which is accurate for FIFO queues and avoids O(N) full-list retrieval on large queues.

## 2. Semantic Contract Table

| Condition | `inspect_oldest_queued_age().status` | `oldest_queued_age_seconds()` | Prometheus Gauge |
| --- | --- | --- | --- |
| Empty queue (`raw is None`) | `"empty"` | `0.0` | `0.000` |
| One valid queued message | `"ok"` | `(now - enqueued_at)` in seconds | `{val:.3f}` |
| Multiple queued messages | `"ok"` | Age of FIFO tail (`LINDEX -1`) | `{val:.3f}` |
| Malformed JSON / invalid schema | `"malformed"` | `None` | `NaN` |
| Missing or `null` `enqueued_at` | `"missing_timestamp"` | `None` | `NaN` |
| Invalid `enqueued_at` type/format | `"invalid_timestamp"` | `None` | `NaN` |
| Future `enqueued_at` (`> now`) | `"future_clamped"` | `0.0` (never negative) | `0.000` |
| Naive `enqueued_at` / naive `now` | `"ok"` / `"future_clamped"` | Normalized safely to UTC | `{val:.3f}` |
| Redis unavailable (`RedisError`) | `"unavailable"` | `None` | `NaN` |
| Redis timeout (`TimeoutError`) | `"unavailable"` | `None` | `NaN` |

## 3. Defects Fixed in B5

1. **Missing-timestamp fabrication bug:** Previously `BackgroundJob.model_validate_json()` silently filled missing `enqueued_at` with `datetime.now(UTC)`, falsely reporting `~0.0s` age. Now raw JSON is checked **before** Pydantic validation.
2. **Unknown-as-zero bug:** Previously malformed payloads and invalid timestamps returned `0.0`, indistinguishable from an empty queue. Now unknown/error states return `None`, exported as Prometheus `NaN` (standard unknown gauge value).
3. **Exception handling:** Previously Redis connection errors/timeouts inside `oldest_queued_age_seconds()` raised unhandled exceptions into `WorkerRunner.refresh_observability()`. Now `inspect_oldest_queued_age()` catches `(RedisError, OSError, TimeoutError)` and returns `status="unavailable", age_seconds=None`.

## 4. Metrics & Low-Cardinality Check

- Metric name: `geobal_worker_oldest_queued_job_age_seconds` (`gauge`, unit: seconds).
- Labels: **none** (strictly zero-label global queue gauge — zero user IDs, job IDs, emails, payloads, or object keys).
- Verified via deterministic test rendering both `0.000` (empty) and `NaN` (malformed/unknown).
