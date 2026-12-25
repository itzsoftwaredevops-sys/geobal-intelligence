# Phase 22 Track B6 — Operational Recovery Runbooks (`A`–`N`)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6
**Date:** `2026-12-25`
**Safety Rule:** Never run destructive database, Redis, or object-storage commands against an unidentified or shared host. **Zero credentials or real URLs in runbook logs.**

---

## Runbook A — PostgreSQL Backup Failure
- **Trigger:** `backup.sh` exits non-zero or missing daily `.dump.enc` / `.sha256` / `.meta.json`.
- **Severity:** High (degrades recoverability window).
- **Preconditions:** Access to backup host & secret manager; PostgreSQL healthy.
- **Authorization:** Database Recovery Operator.
- **Procedure:** (1) Check exit code (`1` = missing tool/server/version mismatch, `2` = missing encryption key); (2) Run `check_pg_compat.py --expected-major 16` (redacted); (3) Verify free disk space (`>= 3×` DB size); (4) Confirm encryption key file non-empty (`0600`); (5) Re-run `backup.sh` into isolated backup dir; (6) Confirm `.meta.json` has `encrypted: true`, `encryption_algorithm`, `sha256`, `size_bytes`.
- **Verification:** `sha256sum -c <file>.sha256` passes; zero plaintext `.dump` left behind.
- **Stop Condition:** Stop immediately if server version != client major, disk < 2× DB size, or encryption key missing.
- **Evidence:** Timestamp, sanitized stderr, exit code, `.meta.json` (no secrets).
- **Escalation:** Incident Commander if unresolved > 1 backup cycle.
- **Must NOT Do:** Never bypass encryption or delete prior valid backups.

## Runbook B — PostgreSQL Restore (Isolated First)
- **Trigger:** Database loss, corruption, or scheduled DR drill.
- **Severity:** Critical.
- **Preconditions:** Target database is **newly provisioned & isolated**; matching PG 16 client; decryption key available; approved `sha256`.
- **Authorization:** **Written Incident Commander + System Owner approval** before any production cutover.
- **Procedure:** (1) Verify `sha256sum -c <dump.enc>.sha256`; (2) Provision `postgis` & `pgcrypto` as DBA on empty target DB; (3) Confirm `TARGET_DATABASE_URL` points to **isolated target** (double-check hostname/DB name); (4) Run `bash infrastructure/database/restore.sh <dump.enc> --confirm-restore`; (5) Reapply `least_privilege_roles.sql` Sections 8 & 2–7 (substituting placeholders); (6) Verify `alembic current`, `PostGIS_Full_Version()`, GiST indexes (`8`), row counts, FK joins, and Section 9 privilege checks; (7) Re-apply post-snapshot privacy-deletion tombstones (`DR-EX-11`) before reopening traffic.
- **Verification:** Isolated app smoke test + `/health/ready` returns `200`.
- **Stop Condition:** Checksum mismatch, PG major mismatch, unexpected errors under `--exit-on-error`, or missing erasure tombstone log.
- **Evidence:** Measure wall-clock restore duration, PG client/server versions, Alembic rev, row-count parity, `restore_verified` log.
- **Escalation:** System Owner + Security/Privacy Reviewer before cutover.
- **Must NOT Do:** Never run `--confirm-restore` against an active production primary; never leave restored DB owned by runtime superuser.

## Runbook C — Backup Checksum Mismatch
- **Trigger:** `sha256sum -c` fails locally or remotely.
- **Severity:** Critical (suspected corruption or tampering).
- **Preconditions:** Preserve offending artifact & manifest read-only for forensics.
- **Authorization:** Database Recovery Operator + Security/Privacy Reviewer.
- **Procedure:** (1) Halt restore immediately; (2) Quarantine corrupted file (do NOT overwrite); (3) Compare against off-host replica / manifest; (4) Check next-oldest verified snapshot; (5) Notify Security/Privacy Reviewer to rule out tampering.
- **Verification:** Alternate snapshot passes `sha256sum -c` and `pg_restore --list`.
- **Stop Condition:** Do NOT force-skip checksum check.
- **Evidence:** Expected vs actual SHA-256, timestamp, object version ID.
- **Escalation:** Incident Commander + Security/Privacy Reviewer.
- **Must NOT Do:** Never regenerate `.sha256` over a suspect artifact to "make it pass".

## Runbook D — Encryption / Key Unavailability
- **Trigger:** Missing/empty `BACKUP_ENCRYPTION_KEY_FILE` or OpenSSL decryption failure.
- **Severity:** Critical (backups unreadable).
- **Preconditions:** Access to secondary offline/vault key escrow (when configured under `DR-005`).
- **Authorization:** System Owner + Security/Privacy Reviewer.
- **Procedure:** (1) Verify key path, permissions (`0600`), and secret-manager version; (2) Retrieve escrowed key **without printing/logging it**; (3) Test decryption into temp `0700` dir against a copy of the latest backup; (4) Clean temp dir immediately via `trap`.
- **Verification:** `pg_restore --list` succeeds on decrypted temp dump.
- **Stop Condition:** Do NOT repeatedly guess keys on production files or paste keys into shell history/tickets.
- **Evidence:** Key version ID (never key material), error type, recovery timestamp.
- **Escalation:** System Owner immediately.
- **Must NOT Do:** Never downgrade to plaintext backups.

## Runbook E — Off-Host Storage Outage
- **Trigger:** `storage.health_check()` reports `endpoint_available=false` or `put_bytes` fails (`5xx`/timeout).
- **Severity:** High.
- **Preconditions:** Local encrypted backup still retained safely.
- **Authorization:** Storage Recovery Operator.
- **Procedure:** (1) Inspect `/health/ready` `components.storage` (`endpoint_available`, `bucket_ready`, `reason`); (2) Check vendor status page; (3) Retain local encrypted backups (do NOT prune); (4) Retry `OffHostBackupCoordinator.execute_offhost_backup()` once healthy (duplicate-safe).
- **Verification:** `state == REMOTE_OBJECT_VERIFIED` (not merely HTTP `200`).
- **Stop Condition:** Do NOT mark `off_host_uploaded: true` or delete local copy while remote fails.
- **Evidence:** Sanitized error types, timestamps, local retention list.
- **Escalation:** Incident Commander if outage > 24h.
- **Must NOT Do:** Never fall back to public buckets or disable TLS verification (`S3_VERIFY_TLS`).

## Runbook F — Remote Object Verification Failure
- **Trigger:** `OffHostBackupCoordinator` enters `FAILED` after `REMOTE_UPLOAD_COMPLETE` (missing object/manifest, metadata/SHA-256 mismatch).
- **Severity:** High.
- **Preconditions:** Local encrypted artifact preserved.
- **Authorization:** Storage Recovery Operator + Security/Privacy Reviewer.
- **Procedure:** (1) Inspect `OffHostBackupResult.error_summary` (redacted); (2) Check `head_object` for both artifact & `.meta.json`; (3) Re-upload to a **fresh versioned key** if corrupted; (4) Re-run full download SHA-256 verification.
- **Verification:** `remote_verified == True` AND `remote_sha256 == local_sha256`.
- **Stop Condition:** Stop pruning until verified remote copy exists.
- **Evidence:** Redacted `OffHostBackupResult`, object version IDs.
- **Escalation:** Security/Privacy Reviewer if unexplained tampering suspected.
- **Must NOT Do:** Never promote `REMOTE_UPLOAD_COMPLETE` to `RESTORE_VERIFIED`.

## Runbook G — Redis Outage
- **Trigger:** `/health/ready` `cache` = `unavailable` or `worker_observability_refresh_failed` warnings.
- **Severity:** High (API stays readable for non-cached routes; rate-limit/worker impacted).
- **Preconditions:** PostgreSQL status verified separately.
- **Authorization:** Application Operator.
- **Procedure:** (1) Verify Redis process/network/TLS/AUTH; (2) Confirm PostgreSQL health unaffected; (3) Restore Redis availability; (4) Watch `geobal_worker_heartbeat_timestamp_seconds` and `queue_depth`.
- **Verification:** `PING` succeeds; `/health/ready` returns `200`.
- **Stop Condition:** Do NOT flush keys to "clear" connection errors.
- **Evidence:** `error_type` logs, outage window, queue depth before/after.
- **Escalation:** Incident Commander if outage > 15m.
- **Must NOT Do:** Never log full `REDIS_URL` with password; never run `FLUSHALL`/`FLUSHDB`.

## Runbook H — Redis Data Loss
- **Trigger:** Restart/crash under non-persistent config (`--save "" --appendonly no`) or lost AOF volume.
- **Severity:** High (all in-RAM queues, DLQ, cache, rate limits lost).
- **Preconditions:** Redis healthy & empty.
- **Authorization:** Incident Commander + Database Recovery Operator.
- **Procedure:** (1) Confirm persistence state (`INFO persistence` — redacted); (2) Immediately switch to **Runbook I** (Queue Reconciliation); (3) Check PostgreSQL `account_deletion_requests` for `PENDING_DELETION`/`PARTIAL_FAILURE`; (4) Audit structured logs for lost transient jobs; (5) Notify System Owner to prioritize `DR-004`.
- **Verification:** All DB-authoritative pending workflows re-enqueued and drained cleanly.
- **Stop Condition:** Do NOT resume assuming un-tracked in-RAM jobs survived.
- **Evidence:** Loss window, count of reconciled DB records, log audit summary.
- **Escalation:** System Owner + Incident Commander.
- **Must NOT Do:** Never report "zero jobs lost" without DB reconciliation proof.

## Runbook I — Queue Reconciliation
- **Trigger:** Post-Redis loss, post-DB restore, or prolonged worker outage.
- **Severity:** Medium–High.
- **Preconditions:** PG, Redis, and Object Storage healthy.
- **Authorization:** Application Operator (Database Recovery Operator for PG reads).
- **Procedure:** (1) Query `account_deletion_requests` in PG for `status IN ('PENDING_DELETION','PARTIAL_FAILURE')`; (2) Confirm workers are running and healthy; (3) Re-enqueue missing durable tasks idempotently; (4) Run `requeue_abandoned(visibility_timeout_seconds=300)` conservatively; (5) Verify `geobal_worker_queue_depth` and `oldest_queued_job_age_seconds` trend down.
- **Verification:** Zero stuck `PARTIAL_FAILURE` records older than SLA; `oldest_age` healthy (not `NaN`).
- **Stop Condition:** Halt re-enqueueing if duplicate-safety/idempotency of a task type is unconfirmed.
- **Evidence:** Count re-enqueued, DLQ count, queue age metrics.
- **Escalation:** Incident Commander if DLQ grows unexpectedly.
- **Must NOT Do:** Never re-enqueue non-idempotent tasks blindly.

## Runbook J — Worker Crash
- **Trigger:** Stale `geobal_worker_heartbeat_timestamp_seconds` or rising `active_processing` / `oldest_queued_job_age_seconds`.
- **Severity:** Medium–High.
- **Preconditions:** Verify worker container/process exit code and logs (redacted).
- **Authorization:** Application Operator.
- **Procedure:** (1) Inspect redacted crash logs (`OOM`, exception, `SIGTERM`); (2) Fix underlying crash before scaling replicas; (3) Restart worker; (4) Allow periodic `requeue_abandoned()` to recover expired `processing` entries; (5) Monitor `ack_failed` / `job_retried` / `dlq_depth`.
- **Verification:** Heartbeat advancing; `processing_depth` stabilizes; jobs complete.
- **Stop Condition:** Stop restart loop if crash recurs on same poison job (inspect via Runbook K).
- **Evidence:** Crash stack trace (redacted), recovered count.
- **Escalation:** Application Operator → Incident Commander.
- **Must NOT Do:** Never delete `geobal:processing` manually.

## Runbook K — DLQ Inspection & Replay Authorization
- **Trigger:** `geobal_worker_dlq_depth > 0` or `ABANDONED_MAX_ATTEMPTS` / `MAX_RETRIES_EXCEEDED`.
- **Severity:** Medium.
- **Preconditions:** Use sanitized CLI (`python -m app.cli_dlq`).
- **Authorization:** Application Operator for `count`/`inspect`; **Incident Commander approval required** for `replay` batches.
- **Procedure:** (1) `python -m app.cli_dlq count`; (2) `python -m app.cli_dlq inspect --limit 20` (confirm zero PII); (3) Confirm root cause is resolved; (4) Do NOT attempt to replay `MALFORMED_PAYLOAD` (blocked automatically); (5) Replay single job (`replay-one --job-id <uuid>`) first to verify, then bounded batch (`replay --limit <= 100`).
- **Verification:** Replayed jobs complete without re-entering DLQ.
- **Stop Condition:** Replayed test job fails immediately → halt batch.
- **Evidence:** CLI JSON outputs, approval record, `remaining_dlq`.
- **Escalation:** Security/Privacy Reviewer if unexpected `MALFORMED_PAYLOAD` spike suggests abuse.
- **Must NOT Do:** Never exceed bounded replay limit (`100`) or dump raw payloads containing PII.

## Runbook L — Object-Storage / Database Inconsistency
- **Trigger:** Missing photo (`404` on DB-referenced `object_key`) or orphan blob found without DB row.
- **Severity:** Medium–High.
- **Preconditions:** Read-only DB + bucket listing access (post-`INF-001`).
- **Authorization:** Database + Storage Recovery Operators; **Security/Privacy Reviewer** before deleting orphans.
- **Procedure:** (1) Compare `crop_images.object_key` + `sha256_hash` against remote `head_object` (read-only audit report); (2) For missing objects, check bucket versioning/backup replica; (3) For orphans, verify not part of active upload or pending `AccountDeletionRequest` before quarantine/expiry.
- **Verification:** Reconciliation delta report reviewed and logged.
- **Stop Condition:** Do NOT bulk-delete remote objects without explicit owner/privacy approval.
- **Evidence:** Counts of matched, missing, mismatched SHA-256, and orphan keys (no raw PII).
- **Escalation:** System Owner if data loss confirmed.
- **Must NOT Do:** Never silently delete DB rows to hide missing blobs.

## Runbook M — Full Application Recovery
- **Trigger:** Major host/region outage.
- **Severity:** Critical.
- **Preconditions:** Clean target infrastructure provisioned; secrets available.
- **Authorization:** **System Owner + Incident Commander**.
- **Procedure:** Follow exact **12-step order** in [RECOVERY_DEPENDENCY_GRAPH.md](./RECOVERY_DEPENDENCY_GRAPH.md): Infra/TLS/Secrets → PG 16 restore + roles → Object Storage `HeadBucket` → Redis 7 check → API → Auth/RBAC → Workers → Reconciliation → CropVision (`NOT_TRAINED` check) → Frontends → External providers → Smoke verification.
- **Verification:** Complete Runbook N checklist before opening public traffic.
- **Stop Condition:** Any step 1–8 fails → keep traffic gated.
- **Evidence:** Timeline of every step, measured total recovery duration.
- **Escalation:** Communications Approver for stakeholder updates.
- **Must NOT Do:** Never bypass step order or skip least-privilege role re-application.

## Runbook N — Recovery Verification & Return to Service
- **Trigger:** Completion of Runbook B, H, or M.
- **Severity:** Critical gate.
- **Preconditions:** All core services started behind traffic gate.
- **Authorization:** **Incident Commander + System Owner** (+ Security/Privacy Reviewer if privacy deletion involved).
- **Procedure:** (1) Verify `/health/live` (`200`) and `/health/ready` (`200`, `endpoint_available=true`, `bucket_ready=true`); (2) Confirm `alembic current`, `PostGIS_Full_Version()`, GiST indexes (`8`), least-privilege SQL Section 9 checks; (3) Verify auth login/logout/RBAC denial; (4) Confirm zero secret leakage in logs; (5) Confirm worker heartbeat advancing and `oldest_queued_job_age_seconds` valid (not `NaN`); (6) Confirm CropVision still reports `NOT_TRAINED` honestly; (7) Reopen traffic gradually; (8) Schedule blameless post-incident review & update measured RTO/RPO records.
- **Verification:** Signed return-to-service record.
- **Stop Condition:** Any check fails → remain in maintenance mode.
- **Evidence:** Complete checklist results, final UTC timestamps, incident ID.
- **Escalation:** System Owner holds final go/no-go.
- **Must NOT Do:** Never report recovery complete while degraded critical dependencies persist.
