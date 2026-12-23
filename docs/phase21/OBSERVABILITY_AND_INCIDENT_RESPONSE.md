# GEOBAL INTELLIGENCE — Observability & Incident Response (Phase 21, Workstream E)

**Status:** **PASS** *(code & local tests; live alerting/APM infrastructure remains `NOT VERIFIED`)*
**Full Runbook:** [OPERATIONAL_RUNBOOK.md](../operations/OPERATIONAL_RUNBOOK.md) | [DLQ_OPERATIONS_RUNBOOK.md](../phase20/DLQ_OPERATIONS_RUNBOOK.md)

## 1. Failure Observability Coverage
- **Added in Phase 21:** `geobal_storage_errors_total{operation,error_type}`, `geobal_dependency_health_failures_total{component}`, structured warning logs `health_dependency_unavailable` (`/health/ready`) and `storage_operation_failed` (`storage.py`).
- **Existing (verified):** `geobal_http_errors_total`, `geobal_idempotency_conflicts_total`, `geobal_idempotency_replays_total`, `geobal_privacy_deletions_total`, `geobal_worker_jobs_total`, `geobal_backup_verifications_total`.
- **Redaction verified:** `JsonLogFormatter` + `sanitize_log_fields()` redact credentials, tokens, presigned URLs, object keys, emails, phone numbers, and GPS/geometry fields while preserving `request_id`/`correlation_id`.

## 2. Seven Concise Incident Response Procedures
1. **Database unavailable:** Confirm `geobal_dependency_health_failures_total{component="database"}` and `/health/ready` (`503`); verify DB host reachability, connection pool exhaustion, and credentials; do **not** run destructive restarts or migrations during outage.
2. **Migration failed:** Halt rollout immediately; inspect `alembic current` and transaction error log (never paste DSNs); roll back app binary if additive migration partially aborted; restore from verified pre-migration backup only on explicit approval.
3. **Backup corrupted:** Quarantine failing `.dump`/`.enc` + `.sha256` artifact; do **not** attempt `--confirm-restore`; trigger fresh logical backup and verify `pg_restore --list` + `sha256sum -c`.
4. **Restore failed:** Keep source DB untouched; inspect exit code (`2` = missing `--confirm-restore`, checksum mismatch, wrong key, or PG target error); wipe only the **disposable** target DB and retry with verified artifact.
5. **Redis queue backlog:** Run `python -m app.cli_dlq count` and `inspect --limit 20`; check `processing_depth` vs `queue_depth`; verify worker health and downstream dependencies before scaling workers or replaying bounded batches (`1..100`).
6. **Worker crash:** Inspect container exit code / OOM events; confirm restarted worker executes `requeue_abandoned()`; verify DB-backed `account_deletion_requests` remain intact; check `geobal_worker_jobs_total{outcome="dlq_*"}`.
7. **Storage unavailable:** Confirm `geobal_storage_errors_total` and `/health/ready` (`storage: unavailable`); expect `DELETE /api/v1/users/me` to honestly return HTTP `202` (`PARTIAL_FAILURE` / `PENDING_DELETION`); retry failed cleanup once storage recovers.
