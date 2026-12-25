# Phase 22 Track B7 — Privacy Deletion & DSR State Machine Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stage 4 & Section 14
**Date:** `2026-12-25`
**Implementation:** [users.py](../../services/api/app/api/users.py), [privacy.py](../../services/api/app/services/privacy.py), [operations.py](../../services/api/app/db/models/operations.py) (`AccountDeletionRequest`)
**Status:** Locally verified (with documented gaps; live S3 cleanup pending `INF-001`).

---

## 1. Actual `AccountDeletionRequest` State Machine

Implemented states (matching exact code — no unimplemented states invented):

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: DELETE /me (PII scrubbed + sessions revoked + DB committed)
    PROCESSING --> COMPLETED: pending_object_keys empty (user.status = ERASED)
    PROCESSING --> PARTIAL_FAILURE: storage delete error & attempts < max_attempts (5)
    PARTIAL_FAILURE --> PROCESSING: worker retry or repeat DELETE /me
    PROCESSING --> FAILED: attempts >= max_attempts (5) or USER_NOT_FOUND
```

- **Authoritative store:** PostgreSQL `account_deletion_requests` table (Redis is strictly a retry trigger — never authoritative).
- **Never falsely completes:** `user.status` stays `PENDING_DELETION` (blocking login, token refresh, reads, and uploads) while **any** `pending_object_keys` entry remains undeleted.
- **Idempotency:** Repeat `process_account_deletion()` calls on a `COMPLETED` request return immediately without mutating state.
- **Redis-outage fix (added in B7):** `process_account_deletion()` now catches exceptions around retry `queue.enqueue(...)` after committing `PARTIAL_FAILURE`, logging a safe `privacy_deletion_enqueue_failed` warning instead of returning HTTP `500` over an already-committed HTTP `202` durable deletion state.

## 2. Database, Media & Shared-Resource Behavior

- **Immediate scrub:** `email` → `deleted-<id>@anonymized.invalid`, `full_name` → `""`, `phone_number` → `None`, `mfa_enabled` → `False`, `mfa_secret_encrypted` → `None`, `password_hash` → `"ERASED_ACCOUNT"`, active `sessions` revoked.
- **Related records:** `observations.notes` & `location` nulled; `advisory_sessions.messages` cleared; `notifications` deleted; `idempotency_records` deleted.
- **Shared-farm rule:** Solo farms/fields are anonymized (`centroid`/`boundary` nulled, `deleted_at` stamped); farms with another `FarmMembership` user are preserved intact (`shared_farms_retained_for_org_integrity`).
- **Storage cleanup:** Deletes `CropImage.object_key` one by one and removes the DB row only after `storage.delete(key)` succeeds; failed keys remain in `pending_object_keys` and `failed_object_keys`.

## 3. Verified Implementation Gaps (Not Altered Without Approval)

1. **`X-Confirm-Deletion` header is optional if omitted:** `users.py` rejects wrong header values (`400`) but allows omitting the header entirely. Confirm with product/UX whether it should become mandatory before pilot.
2. **No post-revocation deletion-status polling endpoint:** Once `user.status = PENDING_DELETION` revokes all sessions, the user has no unauthenticated/token-scoped status URL to check retry progress (`PARTIAL_FAILURE` → `COMPLETED`).
3. **`Membership.status` remains `"ACTIVE"`:** Login and API access are blocked by `User.status`, but org member listings should be audited for whether erased users should transition `Membership.status`.
4. **No automated sweep for stranded `PARTIAL_FAILURE` rows:** If Redis drops a retry job (see B7 fix), a scheduled PostgreSQL sweep is needed to re-enqueue `status = 'PARTIAL_FAILURE'` rows (aligns with `DR-004` outbox).
5. **No live S3 provider deletion test:** Verified only against `LocalFilesystemStorageAdapter` and mocks pending `INF-001`.
