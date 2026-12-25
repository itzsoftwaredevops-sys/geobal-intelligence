# Phase 22 Track B7 — Erasure Reconciliation, Audit Minimization & B6 Finding Analysis

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stages 5, 6 & 7
**Date:** `2026-12-25`

---

## 1. Classification of B6 Finding: "No Automated Post-Restore Erasure Replay Log"

Direct repository inspection confirms this is **BOTH**:
1. **A missing implementation:** No independent, external, append-only erasure ledger survives a PostgreSQL snapshot rollback to an earlier point in time (current `account_deletion_requests` and `audit_logs` live **inside** the same PostgreSQL database being restored).
2. **A pending owner/legal policy decision:** Replay scope, tombstone identifier format, retention period, and legal exceptions depend on **`DR-003`**, **`DR-005`**, **`LEG-001`**, and **`LEG-002`**.

Proposed architecture is documented (design only — **not deployed**) in [ADR_002_POST_RESTORE_ERASURE_REPLAY.md](./ADR_002_POST_RESTORE_ERASURE_REPLAY.md).

## 2. Object Storage Erasure Reconciliation

- **Key derivation:** Safe validated keys (`validate_object_key()` blocks traversal/control chars).
- **Idempotency:** `S3ObjectStorageAdapter.delete()` treats HTTP `200`, `204`, and `404` as clean success.
- **Partial failure honesty:** DB row (`CropImage`) is deleted **only after** `storage.delete(key)` succeeds; failed keys remain in `pending_object_keys`.
- **Versioning / WORM caveat:** Once `INF-001` selects a provider, deleting the active key may leave **prior object versions** in a versioned bucket unless lifecycle expiry or permanent version delete rules are aligned with `DR-003` and `LEG-001`.
- **Status:** Live cloud object deletion, orphan detection, and version-purge behavior remain **`NOT VERIFIED`** pending `INF-001`.

## 3. Redis Erasure Reconciliation

- **Data that may hold IDs/metadata:** `geobal:jobs`, `geobal:processing`, `geobal:processing:meta`, `geobal:dlq` (e.g., `deletion_request_id` for `privacy.process_account_deletion` — **not** raw user emails/names/GPS in deletion jobs).
- **Worker error redaction:** B5 applied `redact_presigned_urls()` to failed job errors before storing in Redis/DLQ; `cli_dlq inspect` strips raw payloads.
- **Redis loss safety (hardened in B7):** Authoritative deletion state lives in PostgreSQL `account_deletion_requests`. If Redis loses all keys or is down during `PARTIAL_FAILURE` enqueue, PostgreSQL preserves the request (`HTTP 202`, not `500`), awaiting reconciliation sweep.
- **Status:** Live Redis 7 erasure inspection remains **`NOT VERIFIED`** locally (no Redis 7 host).

## 4. Audit Trail & Data Minimization Assessment

| Audit Element | Current State | Assessment |
| --- | --- | --- |
| `record_audit_event()` | Calls `_redact(metadata or {})` defensively before DB insert ([audit.py](../../services/api/app/services/audit.py)) | `VERIFIED` (local) |
| `users.export_self` | Records only `page`, `page_size`, `schema_version` (zero export content, zero email/GPS) | `VERIFIED` (local) |
| `users.erased` / `users.erasure_partial` | Records `deletion_request_id`, counts, `error_type`, `attempts` (zero `object_key`s, zero PII) | `VERIFIED` (local) |
| `audit_logs.actor_user_id` / `ip_hash` | Retained append-only; `ip_hash` excluded from user export | Counsel review needed (`LEG-001`, `DR-003`) |
| Historical backup erasure | Explicitly recorded as `"Pending DR-003 backup retention approval"` | **`OWNER DECISION REQUIRED`** |

- Audit records were **not** deleted or modified, and no claim is made that audit logs are legally exempt from privacy law.
