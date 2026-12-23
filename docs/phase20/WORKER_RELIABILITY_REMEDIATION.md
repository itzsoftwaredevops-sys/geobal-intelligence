# GEOBAL INTELLIGENCE — Worker Reliability & Redis Queue Recovery (Phase 20, Workstream D)

**Implementation:** [queue.py](../../services/api/app/adapters/queue.py), [worker.py](../../services/api/app/worker.py), [cli_dlq.py](../../services/api/app/cli_dlq.py)

> **Delivery Semantics:** **At-least-once delivery with idempotent processing** (never claimed as exactly-once).
> **Redis Persistence Boundary:** Redis persistence (`AOF`/`RDB`) remains **DISABLED** in `docker-compose.yml` pending owner decision **`DR-004`**. **This phase does NOT silently enable Redis persistence and does NOT claim Redis queue durability across Redis restarts.**

## 1. Remediated Gaps
Phase 19 identified:
- Destructive `BRPOP` consumption (worker crash mid-job permanently dropped jobs).
- No processing queue or abandoned-job recovery.
- No DLQ inspection/replay CLI.
- No `SIGTERM` graceful shutdown handler.

## 2. Reliable Job Lifecycle
`Producer -> geobal:jobs -> (atomic BLMOVE) -> geobal:processing -> Handler -> ACK / NACK-Retry / DLQ`
1. **Claim:** `RedisTaskQueue.claim()` uses atomic `BLMOVE` (`RIGHT -> LEFT`) from `geobal:jobs` into `geobal:processing` and records claim timestamp in `geobal:processing:meta`.
2. **Malformed payloads:** Invalid JSON / Pydantic schema entries are quarantined straight into `geobal:dlq` (`dlq_reason_code = "MALFORMED_PAYLOAD"`) instead of crashing the worker loop.
3. **ACK:** Removed from `geobal:processing` + meta hash **only after** the handler returns successfully.
4. **NACK / Retry:** On transient exception while `attempts < max_attempts`, enqueues incremented job with bounded exponential backoff (`min(60s, 2 * 2^(attempt-1))`) **before** removing the processing entry.
5. **DLQ:** Exhausted retries (`MAX_RETRIES_EXCEEDED`), unknown task names (`UNKNOWN_TASK`), and abandoned jobs exceeding `max_attempts` (`ABANDONED_MAX_ATTEMPTS`) are moved to `geobal:dlq` with explicit `dlq_reason_code`.
6. **Abandoned-job recovery:** `requeue_abandoned(visibility_timeout_seconds=300)` runs at startup and periodically inside `run_forever()` to recover crashed-worker entries.
7. **Graceful shutdown:** `install_signal_handlers()` catches `SIGTERM` and `SIGINT`, sets `_stop_event`, stops claiming new jobs, finishes the active job, or calls `release()` if a shutdown raced with `claim()`.

## 3. Durable Authoritative State for Critical Jobs
Because Redis persistence remains off (`DR-004`), critical privacy deletion workflows (`privacy.process_account_deletion`) persist their authoritative state in PostgreSQL/relational `account_deletion_requests`. If Redis restarts and drops an enqueued retry job, the pending deletion remains intact and resumable from the database.

## 4. What Can Still Be Lost While Redis Persistence Is Disabled
- Transient, unpersisted jobs only residing in Redis RAM (`system.ping`, `reports.post_export_audit`).
- `geobal:dlq` entries stored solely in Redis RAM.
Enabling Redis AOF (`appendonly yes` / `appendfsync everysec`) and/or a full DB outbox requires owner approval under `DR-004`.
