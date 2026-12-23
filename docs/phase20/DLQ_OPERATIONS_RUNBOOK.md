# GEOBAL INTELLIGENCE — DLQ Operations Runbook (Phase 20)

**CLI Tool:** [cli_dlq.py](../../services/api/app/cli_dlq.py) (`python -m app.cli_dlq`)
**Queue Keys:** `geobal:jobs` (ready), `geobal:processing` (in-flight), `geobal:processing:meta` (claim timestamps), `geobal:dlq` (dead-letter queue)

## 1. Safety Rules
- Unbounded replay is **prohibited and enforced in code** (`1 <= --limit <= 100`).
- `inspect` prints **sanitized metadata only** (`job_id`, `task_name`, `attempts`, `max_attempts`, `correlation_id`, `dlq_reason_code`, truncated `error_summary`, `enqueued_at`) — **never raw payloads, PII, emails, GPS, or tokens**.
- Malformed entries (`task_name == "__malformed__"` or non-empty `raw_payload`) are **never replayed** automatically; they are skipped and counted in `skipped_malformed`.

## 2. Operational Commands
```bash
# Check queue, processing, and DLQ depths
python -m app.cli_dlq count

# Inspect up to 20 sanitized DLQ entries
python -m app.cli_dlq inspect --limit 20

# Replay one specific job after root-cause fix
python -m app.cli_dlq replay-one --job-id <uuid>

# Replay a strictly bounded batch (1..100)
python -m app.cli_dlq replay --limit 10
```

## 3. Standard Triage Procedure
1. Run `count` and verify whether `processing_depth` is stuck (worker crash) or `dlq_count` is elevated.
2. Run `inspect --limit 20` and group failures by `dlq_reason_code`:
   - `UNKNOWN_TASK`: Deployment mismatch; deploy compatible worker version before replaying.
   - `MAX_RETRIES_EXCEEDED`: Confirm downstream outage/bug is resolved before replay.
   - `ABANDONED_MAX_ATTEMPTS`: Investigate worker OOM/timeout/kill events first.
   - `MALFORMED_PAYLOAD`: Do not replay; inspect producer serialization bug and purge manually only under incident authorization.
3. Replay **one** job first (`replay-one`) and confirm `job_completed` log + `dlq_count` decrease.
4. Replay remaining entries in bounded batches (`replay --limit 10..25`), monitoring error rates and `geobal_worker_jobs_total`.
5. Record incident summary, replayed job IDs, and root-cause ticket without pasting raw payload data.
