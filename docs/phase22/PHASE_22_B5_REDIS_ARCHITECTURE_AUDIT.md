# Phase 22 Track B5 — Redis Architecture Audit

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B5 — Workstream A
**Date:** `2026-12-25`
**Starting Commit:** `9bdd9461117caddaea67519d00a0979459c0088b` (`9bdd946`)
**Environment:** Local Windows host (`redis-server`, `redis-cli`, `valkey-server`, `docker`, `podman` **not installed**; nothing listening on port `6379`).

---

## 1. Architecture Map

```mermaid
flowchart LR
    API["FastAPI API\n(services/api/app/main.py)"] --> CACHE["RedisCacheAdapter\n(PING, GET/SET/SETEX,\nLua INCR+EXPIRE)"]
    API --> Q["RedisTaskQueue\n(services/api/app/adapters/queue.py)"]
    API --> METRICS["/metrics\n(queue_depth, processing_depth,\ndlq_depth, oldest_age)"]
    WORKER["WorkerRunner\n(services/api/app/worker.py)"] --> Q
    Q --> LIST_J[("Redis List:\ngeobal:jobs\n(LPUSH -> tail -1)")]
    Q --> LIST_P[("Redis List:\ngeobal:processing\n(BLMOVE RIGHT->LEFT)")]
    Q --> HASH_M[("Redis Hash:\ngeobal:processing:meta\n(digest -> epoch)")]
    Q --> LIST_D[("Redis List:\ngeobal:dlq\n(LPUSH)")]
    WORKER --> DB[("PostgreSQL / PostGIS\n(authoritative state for\nprivacy deletion, etc.)")]
```

## 2. Exact Redis Data Structures, Keys & Commands

| Component | Source File | Key / Data Structure | Commands Used |
| --- | --- | --- | --- |
| Cache / Rate limit | [cache.py](../../services/api/app/adapters/cache.py) | Caller-supplied keys (Strings) | `PING`, `GET`, `SET`, `SETEX`, `DEL`, atomic Lua `INCR`+`EXPIRE` |
| Pending Queue | [queue.py](../../services/api/app/adapters/queue.py) | `geobal:jobs` (List, FIFO: `LPUSH` head / `RIGHT` tail) | `LPUSH`, `RPUSH` (`release`), `BLMOVE src=RIGHT dest=LEFT`, `LLEN`, `LINDEX -1` |
| Processing List | [queue.py](../../services/api/app/adapters/queue.py) | `geobal:processing` (List) | `BLMOVE`, `LREM 1`, `LRANGE 0 -1` (recovery only), `LLEN` |
| Processing Metadata | [queue.py](../../services/api/app/adapters/queue.py) | `geobal:processing:meta` (Hash: SHA-256[:32] → epoch float) | `HSET`, `HGET`, `HDEL` |
| Dead-Letter Queue | [queue.py](../../services/api/app/adapters/queue.py) | `geobal:dlq` (List) | `LPUSH`, `LLEN`, `LRANGE` (bounded inspect/replay), `LREM 1` |

- **Delivery Guarantee:** **At-least-once** with explicit `ACK`/`NACK`/`DLQ` and visibility-timeout recovery (`requeue_abandoned`, default `300s`). **NOT exactly-once.**
- **Client Timeouts:** `RedisCacheAdapter` default `socket_timeout=2.0s`, `socket_connect_timeout=2.0s`; `RedisTaskQueue` default `socket_timeout=5.0s`, `socket_connect_timeout=5.0s`; `decode_responses=True`.
- **Legacy Stub Fallback:** `RedisTaskQueue.claim()` retains a `BRPOP` fallback only if a stub lacks `blmove`.
- **Docker Compose Baseline (`docker-compose.yml` lines `27–38`):** `redis:7.4.12-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` with `command: ["redis-server", "--save", "", "--appendonly", "no"]` (bound to `127.0.0.1:6379`). **Untouched in B5.**
- **CI Baseline (`.github/workflows/ci.yml` lines `140–167`):** Service `redis:7-alpine` (`redis-cli ping` healthcheck), runs `pytest -v tests/test_redis_worker_reliability.py`. **Untouched in B5.**

## 3. Correction to Historical `OWNER_DECISION_REGISTER.md` Note

The Phase 19 `DR-004` entry still described `worker.py` as using at-most-once `BRPOP` without `SIGTERM`, DLQ CLI, or Prometheus metrics. Direct inspection confirms `BLMOVE` + processing list + visibility-timeout recovery + `SIGTERM` + `cli_dlq.py` + 8 low-cardinality worker metrics are **already implemented**; only Redis durability (`DR-004`) and live CI/staging verification remain open.

## 4. Security & Reliability Findings Remediated in B5

1. **`oldest_queued_age_seconds()` fabricated timestamps/zeros:** Malformed JSON returned `0.0`, and missing `enqueued_at` silently defaulted to `datetime.now(UTC)` (`~0.0`). Remediated via `inspect_oldest_queued_age()` returning `None` (rendered as Prometheus `NaN`) for unknown/unavailable states.
2. **Handler vs `ACK` failure conflation in `WorkerRunner.process_one()`:** A Redis outage during `ack()` after a succeeded handler entered the handler `except` block and falsely retried or sent a succeeded job to DLQ. Separated into distinct `try/except` blocks (`ack_failed` / `ACK_FAILED`, leaving entry in `processing` for recovery).
3. **Unbounded job payload enqueue:** Added `MAX_JOB_PAYLOAD_BYTES = 256 * 1024` check on `enqueue()`.
4. **Raw `str(exc)` in `RedisCacheAdapter.health_check()` & Redis URI redaction:** Replaced raw `str(exc)` with `type(exc).__name__`, extended `redact_presigned_urls()` to scrub `redis://`, `rediss://`, and `postgresql*://` credentials, and scrubbed `worker.py` `safe_error` before Redis/DLQ storage.
5. **Unprotected `refresh_observability()` calls:** Guarded against `RedisError`/`OSError`/`TimeoutError` so transient Redis failures emit a safe warning instead of crashing `process_one()` / `run_forever()`.
6. **Zero-row `LREM` warning in `ack()`:** Added safe `worker_ack_missing_processing_entry` warning when `lrem` returns `0`.
