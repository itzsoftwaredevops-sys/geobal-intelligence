# Phase 22 Track B7 — Privacy Threat Model

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Section 15
**Date:** `2026-12-25`
**Scope:** Data-export, account-deletion, storage, Redis, backup, audit, and AI-training privacy threats.

---

| # | Threat | Affected Assets | Likelihood / Impact | Current Mitigation | Verification Status | Remaining Gap / Owner Action |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | Cross-user / cross-org export IDOR | `users`, `farms`, `fields`, `observations`, `advisory_sessions` | Low / Critical | `/me/export` bound strictly to `auth.user`; org RBAC on `/reports` | `VERIFIED` (local B7 tests) | Live staging pen-test pending |
| T2 | Browser/proxy caching of exported PII | Inline JSON response from `GET /me/export` | Medium / High | **Added in B7:** `Cache-Control: no-store` header | `VERIFIED` (local B7 test) | Verify CDN/reverse-proxy honors header in staging |
| T3 | Premature `ERASED` status with orphaned S3 blobs | `crop_images`, private S3 bucket | Medium / High | `PENDING_DELETION` until `pending_object_keys` empty; `PARTIAL_FAILURE` retry | `VERIFIED` (local/mock) | Live S3 deletion & version purge pending `INF-001` |
| T4 | Redis outage turns `DELETE /me` into HTTP `500` or loses deletion intent | `account_deletion_requests`, Redis queue | Medium / High | **Fixed in B7:** `queue.enqueue()` guarded; authoritative PG state persists | `VERIFIED` (local B7 test) | Add scheduled PG sweep for stranded `PARTIAL_FAILURE` rows (`DR-004`) |
| T5 | Historical backup restore reintroduces erased accounts | Encrypted PG dumps (`backup.sh`) | Medium / Critical | Documented in Runbook B & `ADR-002` | `NOT IMPLEMENTED` | Approve & build external tombstone ledger (`DR-003`, `DR-005`, `LEG-001`) |
| T6 | Unredacted PII / GPS / presigned URLs in logs or audit rows | Structured JSON logs, `audit_logs`, DLQ errors | Medium / High | `redact_presigned_urls()`, `httpx`/`httpcore` `WARNING`, `_redact()` in `audit.py` | `VERIFIED` (local tests) | Audit external log sink & reverse-proxy logs |
| T7 | Unconsented reuse of farmer photos for AI training | `crop_images`, `datasets` | High (if unchecked) / Critical | `CropVision` is `NOT_TRAINED`; zero prod datasets acquired | Policy gate (`BLOCKED`) | Implement separate consent opt-in (`LEG-002`, `AI-002`) |
| T8 | Re-identification via sparse regional aggregates | `reports` (`REGIONAL_FOOD_SECURITY`) | Low–Medium / High | `k`-anonymity threshold (`default 10`, `5..1000`), coarse `0.5°` grid snap | Unit/API tested | Counsel confirmation (`LEG-001`) |
| T9 | Unauthorized deletion via missing confirmation header | `DELETE /me` | Low / Medium | Rejects wrong `X-Confirm-Deletion` (`400`) | `VERIFIED` | Decide if missing header should also return `400` |
| T10 | Expired export presigned link reused | `/reports` presigned downloads | Low / Medium | TTL bounded `60..900s` (default `300s`); SigV4 expiry enforced | `VERIFIED` (loopback mock) | Live provider TTL check (`INF-001`) |
| T11 | Cross-border transfer violation | Hosting / object storage | High / Critical | Zero prod hosting selected | `BLOCKED` | Counsel review (`LEG-001`) + `INF-001` |
| T12 | Historical `idempotency_records` leaking erased response bodies | `idempotency_records` | Low / High | Deleted explicitly inside `_scrub_user_database_records()` | `VERIFIED` (local test) | Check retention expiry job for active users (`DR-003`) |
