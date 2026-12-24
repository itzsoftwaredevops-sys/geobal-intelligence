# Worker Health & Alerting Guide (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-B`
**Date:** 2026-12-24
**Status:** Configurable threshold guidance — **NOT** approved production SLOs (`DR-001`–`DR-005`, `PILOT-002` remain `PENDING_OWNER_DECISION`).

---

## 1. Health Signal Semantics

| Signal | Endpoint / Metric | Healthy Meaning | Must NOT Trigger When |
| --- | --- | --- | --- |
| **Liveness** | `GET /health/live` | API event loop responds | Queue backlog exists or worker is idle |
| **Readiness** | `GET /health/ready` | Database (`SELECT 1`), cache (`ping`), and storage probe healthy (`503` otherwise) | **Worker is idle** (zero jobs queued or processing) |
| **Worker heartbeat** | `geobal_worker_heartbeat_timestamp_seconds` | Worker process loop ticked recently | Worker is idle (heartbeat still updates during poll ticks) |
| **Queue health** | `geobal_worker_queue_depth`, `geobal_worker_oldest_queued_job_age_seconds`, `geobal_worker_dlq_depth` | Jobs drain smoothly with empty DLQ | Single transient retry resolves cleanly |
| **Dependency health** | `geobal_dependency_health_failures_total{component}` | Zero recurring probe failures | One-off client 4xx errors |

## 2. Proposed Configurable Alert Thresholds (Owner-Tunable)

| Alert Candidate | Example Expression | Suggested Tuning Window | Severity |
| --- | --- | --- | --- |
| Dead-letter queue non-empty | `geobal_worker_dlq_depth > 0` | `5m` | Warning (`P2`) |
| Oldest queued job aging | `geobal_worker_oldest_queued_job_age_seconds > <THRESHOLD_S>` | e.g., `300s` pilot / owner-set | Warning (`P2`) |
| Worker heartbeat stale | `time() - geobal_worker_heartbeat_timestamp_seconds > <TIMEOUT_S>` | e.g., `120s` (only on worker scraper) | Critical (`P1`) |
| Abandoned recoveries spiking | `increase(geobal_worker_recoveries_total[15m]) > 0` | `15m` | Warning (`P2`) |
| High job failure rate | `rate(geobal_worker_job_failures_total[5m]) > 0` | `5m` | Warning (`P2`) |

> **Governance Note:** Thresholds above are illustrative starting values for future staging calibration and do **not** establish production SLOs or paging commitments.
