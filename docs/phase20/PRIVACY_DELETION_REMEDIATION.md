# GEOBAL INTELLIGENCE — Privacy Deletion & Object Cleanup Remediation (Phase 20, Workstream B)

**Endpoint:** `DELETE /api/v1/users/me`
**Optional Confirmation Header:** `X-Confirm-Deletion: ERASE_MY_ACCOUNT` (rejects invalid header value with HTTP `400`; keeps existing callers compatible when omitted)
**Implementation:** [privacy.py](../../services/api/app/services/privacy.py), [operations.py](../../services/api/app/db/models/operations.py) (`AccountDeletionRequest`), [20261223_0002_phase20_privacy_and_idempotency.py](../../services/api/alembic/versions/20261223_0002_phase20_privacy_and_idempotency.py)

> **Legal Disclaimer:** Technical erasure workflow does **NOT** certify NDPA 2023 or GDPR compliance. Full erasure vs backup expiration remains governed by `LEG-001` and `DR-003`.

## 1. Remediated Gap
Phase 19 identified that `DELETE /api/v1/users/me` anonymized `users` rows and revoked sessions without deleting stored `CropImage` blobs, scrubbing personal notes/GPS, or tracking partial object-storage failures.

## 2. Durable Deletion Lifecycle
Because a PostgreSQL transaction cannot atomically delete an S3 object, deletion uses a durable DB state machine (`account_deletion_requests`):
1. **Access Lockout (Immediate Commit):** Revoke all active `sessions`, set `users.status = "PENDING_DELETION"`, persist `pending_object_keys` from `crop_images` belonging to observations submitted by `user.id`. `PENDING_DELETION` accounts are rejected (`401`) on API requests, logins, token refreshes, and uploads.
2. **Database PII Scrubbing (`db_scrubbed = true`):**
   - `users`: anonymized email (`deleted-<id>@anonymized.invalid`), empty `full_name`, `phone_number = None`, `mfa_enabled = False`, `mfa_secret_encrypted = None`, `password_hash = "ERASED_ACCOUNT"`.
   - `observations` (`submitted_by == user.id`): `notes = None`, `location = None`.
   - `advisory_sessions` (`user_id == user.id`): `messages = []`.
   - `notifications` (`user_id == user.id`): deleted.
   - `farms` / `fields` owned **solely** by user (no other `farm_memberships` rows): `name` anonymized, `centroid`/`boundary`/`location_point` cleared, `deleted_at` stamped.
   - `farms` shared with other members: retained for organization integrity and explicitly reported in `retention_summary.shared_farms_retained_for_org_integrity`.
   - `audit_logs`: retained in anonymized form for security/integrity auditability.
3. **Object-Storage Cleanup:** Deletes each key in `pending_object_keys` via `storage.delete(key)` and removes the corresponding `crop_images` row only after storage deletion succeeds.
4. **Honest Completion State:**
   - All keys deleted (`pending == 0`) -> HTTP `200`, `req.status = "COMPLETED"`, `users.status = "ERASED"`, audit event `users.erased`.
   - Any storage failure (`pending > 0`) -> HTTP `202 Accepted`, `req.status = "PARTIAL_FAILURE"` (or `"FAILED"` at `attempts >= max_attempts`), `users.status` remains **`PENDING_DELETION`** (never falsely marked `ERASED`), failed keys preserved for retry, and retry job `privacy.process_account_deletion` enqueued on the worker queue.

## 3. Idempotency & Failure Recovery
- Repeated deletion calls on a `COMPLETED` request return cleanly with zero duplicate side effects.
- Failed keys are never logged in plaintext; only `deletion_request_id` and `error_type` are logged.
- Background worker handler `privacy.process_account_deletion` retries pending DB requests idempotently.

## 4. What Cannot Yet Be Erased Automatically
- Historical encrypted database/storage backups until retention expiration (`DR-003` pending owner decision).
- Shared organization farms/fields with other active `farm_memberships` (documented in `retention_summary`).
- Off-host Redis queue payloads if Redis persistence is later enabled (`DR-004`).
- External third-party API logs outside GEOBAL control.
