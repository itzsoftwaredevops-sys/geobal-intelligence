# GEOBAL INTELLIGENCE — Operational Observability & Log Safety (Phase 20, Workstream G)

**Implementation:** [logging.py](../../services/api/app/core/logging.py), [observability.py](../../services/api/app/core/observability.py), [worker.py](../../services/api/app/worker.py), [health.py](../../services/api/app/api/health.py)

## 1. Sensitive-Field Log Redaction
`sanitize_log_fields()` and `JsonLogFormatter` automatically redact (`"[REDACTED]"`) sensitive keys recursively across nested dicts/lists:
- Credentials & tokens: `password`, `password_hash`, `secret`, `secret_key`, `s3_secret_access_key`, `authorization`, `cookie`, `set-cookie`, `token`, `access_token`, `refresh_token`, `mfa_secret`, `mfa_secret_encrypted`
- Storage & payloads: `presigned_url`, `object_key`, `pending_object_keys`, `failed_object_keys`, `raw_payload`, `payload`
- Personal & geospatial data: `email`, `phone_number`, `latitude`, `longitude`, `gps`, `location`, `centroid`, `boundary`

## 2. Prometheus Metrics Added (No Heavy Stack Added)
Exported on token-gated `GET /metrics` (blocked `403` externally by Nginx):
- `geobal_idempotency_conflicts_total{route,reason}` (`payload_mismatch`, `in_progress`, `invalid_state`)
- `geobal_idempotency_replays_total{route}`
- `geobal_privacy_deletions_total{status}` (`COMPLETED`, `PARTIAL_FAILURE`, `FAILED`)
- `geobal_worker_jobs_total{task_name,outcome}` (`completed`, `retried`, `dlq_max_retries`, `dlq_unknown_task`, `released_shutdown`)
- `geobal_backup_verifications_total{status}`

Route labels are normalized via `normalize_metric_path()` to replace UUIDs with `{id}`, preventing high-cardinality explosion.

## 3. Structured Worker Lifecycle Events
- `worker_shutdown_requested`, `worker_recovered_abandoned_jobs`
- `job_completed` (`job_id`, `correlation_id`, `task_name`, `attempts`, `max_attempts`, `duration_ms`)
- `job_retried` (`job_id`, `correlation_id`, `task_name`, `attempts`, `max_attempts`, `backoff_seconds`, `error_type`)
- `job_sent_to_dlq` / `job_unknown_task` (with explicit `dlq_reason_code`)

## 4. Health Probes
- `GET /health/live`: process event-loop liveness only (never checks external deps).
- `GET /health/ready`: probes database, Redis/cache, and object storage; returns HTTP `503` if any required dependency is unavailable. S3 probe errors never leak presigned URLs.

## 5. Remaining Gaps
- Worker-specific HTTP heartbeat endpoint & live Alertmanager routing remain pending staging deployment.
- `sentry-sdk` and OpenTelemetry exporter packages remain uninstalled (reported honestly via `get_telemetry_status()`).
