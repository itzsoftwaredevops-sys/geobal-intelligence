# Phase 22 Track B6 — Recovery Dependency Graph & Cross-System Consistency

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6
**Date:** `2026-12-25`

---

## 1. Recovery Dependency Graph

```mermaid
flowchart TD
    INFRA["1. Infrastructure, DNS, TLS & Secret Manager"] --> PG["2. PostgreSQL 16 + PostGIS 3.4\n(Restore, Roles, Alembic, Integrity)"]
    INFRA --> OBJ["3. Object Storage\n(Endpoint + Private Bucket HeadBucket)"]
    INFRA --> REDIS["4. Redis 7\n(Persistence & noeviction Check)"]
    PG --> API["5. Backend API\n(services/api)"]
    OBJ --> API
    REDIS --> API
    API --> AUTH["6. Auth, RBAC & /health/ready"]
    PG --> WORKER["7. Background Workers\n(services/api worker)"]
    OBJ --> WORKER
    REDIS --> WORKER
    AUTH --> RECON["8. Queue & DB Reconciliation"]
    WORKER --> RECON
    OBJ --> AI["9. CropVision / Model Artifacts\n(NOT_TRAINED default)"]
    API --> FE["10. Frontend Apps\n(apps/*)"]
    RECON --> EXT["11. External Providers\n(Open-Meteo, Copernicus)"]
    AI --> SMOKE["12. End-to-End Smoke Verification\n& Return-to-Service Approval"]
    FE --> SMOKE
    EXT --> SMOKE
```

## 2. Justified 12-Step Recovery Order

1. **Infrastructure, network, TLS & secrets:** Without verified DNS, TLS certificates, and secret-manager access (DB credentials, backup decryption keys, S3 keys, `SECRET_KEY`), no downstream component can authenticate safely.
2. **PostgreSQL 16 + PostGIS 3.4:** System of record for identity, RBAC, farms/fields, spatial geometry, `crop_images.sha256_hash`, audit logs, and `account_deletion_requests`. Must be restored, verified (`alembic current`, FK join, GiST indexes, SRID `4326`), and re-granted least-privilege roles **before** API or workers accept writes.
3. **Object storage readiness:** Verify both `endpoint_available=true` and `bucket_ready=true` via S3 `HeadBucket` (not mere TCP reachability) so uploads and `DELETE /me` cleanup cannot silently target a missing bucket.
4. **Redis 7 startup & config check:** Confirm auth, TLS (`rediss://` in staging/prod), persistence mode (`DR-004`), and memory/eviction policy before starting producers/consumers.
5. **Backend API startup:** Start with traffic paused/gated until health checks pass.
6. **Authentication & authorization checks:** Verify token signing, RBAC denial, CORS allowlist, and `/health/ready` (`200`).
7. **Background worker startup:** Only after PostgreSQL, object storage, and Redis are healthy so recovered jobs do not immediately exhaust retries into DLQ.
8. **Queue & DB reconciliation:** Sweep PostgreSQL-authoritative pending workflows (e.g., `account_deletion_requests` in `PARTIAL_FAILURE`/`PENDING_DELETION`) and run `requeue_abandoned()` conservatively.
9. **AI model & artifact availability:** Confirm CropVision responds honestly (`NOT_TRAINED` until independently evaluated models exist under `AI-001`–`AI-004`).
10. **Frontend readiness:** Bring up web/PWA portals only after API and auth checks pass.
11. **External provider connectivity:** Verify Open-Meteo / Copernicus availability last (degraded external feeds must not block core farm/field recovery).
12. **End-to-end smoke verification & return to service:** Run non-destructive read/write smoke checks and require Incident Commander approval before reopening user traffic.

## 3. Cross-System Consistency Hazards & Mitigations

| Hazard | Current Behavior / Risk | Required Reconciliation / Mitigation |
| --- | --- | --- |
| PG committed, Redis enqueue failed | Pending work exists in DB without a Redis queue entry | Authoritative sweep for `account_deletion_requests`; extend outbox pattern if `DR-004` approves Hybrid Option 1 |
| Redis job exists, PG state missing | Worker runs against stale/deleted DB record (e.g., post-restore rollback) | Handlers check authoritative PG state and exit/quarantine cleanly rather than recreating deleted records |
| Redis `ACK` failed after handler succeeded | Fixed in B5: logged `ack_failed`, job stays in `processing` for recovery | Requires idempotent handlers so replay is safe |
| Worker retry after partial completion | Handler may repeat storage delete or DB step | Privacy deletion deletes one-by-one and treats `404` as success; keep new handlers idempotent |
| Duplicate job delivery | Guaranteed possible under at-least-once `BLMOVE` | Enforced via DB state checks (`COMPLETED`/`ERASED`) and idempotency keys |
| Object uploaded, DB metadata missing | Orphaned blob consumes storage & evades `DELETE /me` | Periodic orphan-object inventory reconciliation (post-`INF-001`) |
| DB references missing object | Broken crop photo read / failed export | Reconcile `crop_images.object_key` + `sha256_hash` against bucket `HEAD`/`GET` (post-`INF-001`) |
| DB restored earlier than object storage | Objects created after backup point become unreferenced in DB | Treat DB snapshot timestamp as cutover anchor; quarantine/reconcile post-snapshot blobs before pruning |
| Redis restored with stale queue state | Old jobs from prior point-in-time replay | Pause workers during restore; inspect `geobal:jobs`/`geobal:dlq` timestamps and verify against PG before resuming |
| Privacy deletion vs historical backup restore | Restoring an older backup **reintroduces erased user records** | Maintain an append-only erased-user/deletion tombstone log **outside** the restored snapshot window (or re-apply deletions immediately before reopening traffic; policy pending `DR-003` & `LEG-001`) |
