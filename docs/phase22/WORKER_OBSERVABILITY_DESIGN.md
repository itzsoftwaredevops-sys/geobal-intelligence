# Worker Observability Design (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-B`
**Date:** 2026-12-24
**Modified Modules:** [queue.py](../../services/api/app/adapters/queue.py), [observability.py](../../services/api/app/core/observability.py), [worker.py](../../services/api/app/worker.py), [main.py](../../services/api/app/main.py)

---

## 1. Added Low-Cardinality Prometheus Metrics

All metrics are exported through the existing token-gated `/metrics` endpoint using `MetricsRegistry`. Zero new monitoring services were introduced.

| Metric Name | Type | Labels | Purpose |
| --- | --- | --- | --- |
| `geobal_worker_heartbeat_timestamp_seconds` | gauge | *(none)* | Epoch seconds of last worker loop/processing tick |
| `geobal_worker_queue_depth` | gauge | *(none)* | Current items waiting in `geobal:jobs` |
| `geobal_worker_oldest_queued_job_age_seconds` | gauge | *(none)* | Age of oldest queued job (`lindex(..., -1)` / `items[0]`) |
| `geobal_worker_active_processing` | gauge | *(none)* | Current items claimed in `geobal:processing` |
| `geobal_worker_dlq_depth` | gauge | *(none)* | Current items in `geobal:dlq` |
| `geobal_worker_recoveries_total` | counter | *(none)* | Total abandoned jobs recovered/requeued |
| `geobal_worker_job_failures_total` | counter | `task_name`, `reason` | Failed job attempts (`RETRY`, `MAX_RETRIES_EXCEEDED`, `UNKNOWN_TASK`) |
| `geobal_worker_job_duration_seconds` | histogram | `task_name` | Processing duration distribution (`0.01s..10.0s, +Inf`) |

Existing counter `geobal_worker_jobs_total{task_name,outcome}` is preserved unchanged.

## 2. Cardinality & Privacy Controls

- **Never labeled with:** `user_id`, `organization_id`, `tenant_id`, `job_id`, `request_id`, GPS coordinates, emails, credentials, or job payloads.
- Queue inspection (`oldest_queued_age_seconds`) parses only `enqueued_at` and returns `0.0` on empty/malformed entries without logging raw payloads.
- `/metrics` gauge refresh catches transient queue errors gracefully (`logger.debug("metrics_queue_gauge_refresh_skipped")`) so scraping does not emit 500 errors or expose connection credentials.

## 3. Process-Boundary Limitation

Because the API and standalone worker run in separate OS processes, queue-level gauges (`queue_depth`, `oldest_queued_job_age_seconds`, `active_processing`, `dlq_depth`) are refreshed live from the shared Redis queue during `/metrics` scrapes, while worker-local counters/histograms and `geobal_worker_heartbeat_timestamp_seconds` reflect the registry attached to the worker instance (future multi-node deployment may expose a dedicated worker scrape port or Redis heartbeat key if approved).

## 4. Verification Status

- Deterministic unit tests (in-memory queue & `WorkerRunner`): **`PASS`**.
- Live Redis 7 runtime verification of new `lindex` peek: **`NOT VERIFIED`** locally (no local Redis daemon); executes via CI `redis-worker-reliability` on next authorized push.
