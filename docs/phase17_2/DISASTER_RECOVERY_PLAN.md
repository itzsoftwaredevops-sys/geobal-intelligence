# GEOBAL INTELLIGENCE — Disaster Recovery Plan

**Phase:** Phase 17.2 — Workstream D
**Date:** 2026-12-23
**Baseline Commit:** `7db8237678da209b8cdc6d31f1a91a634ed2baef`
**Certification Status:** **PLAN DOCUMENTED — LIVE PRODUCTION DR NOT YET CERTIFIED**

---

## 1. Recovery Objectives & Governance

| Parameter | Value / Status | Reference |
| --- | --- | --- |
| **Recovery Point Objective (RPO)** | **`OWNER DECISION REQUIRED`** *(provisional pilot note in `OPERATIONAL_RUNBOOK.md`: `<= 24h`, not formally approved)* | Business/SRE sign-off required |
| **Recovery Time Objective (RTO)** | **`OWNER DECISION REQUIRED`** *(provisional pilot note in `OPERATIONAL_RUNBOOK.md`: `<= 2h`, not formally approved)* | Business/SRE sign-off required |
| **Backup Frequency** | **`OWNER DECISION REQUIRED`** (recommend daily encrypted `pg_dump` + continuous WAL/PITR before GA) | Tied to approved RPO |
| **Backup Retention** | **`OWNER DECISION REQUIRED`** (align with NDPA/GDPR deletion & audit retention policies) | Legal + Owner approval |
| **Recovery Owner & Escalation** | **`OWNER DECISION REQUIRED`** | On-call roster pending |

No RPO/RTO values are fabricated or certified as achieved until timed restoration drills are executed against staging infrastructure matching production scale.

---

## 2. Component-by-Component Recovery Strategy

### A. PostgreSQL 16 + PostGIS 3.4 (System of Record)
- **Data stored:** Identity/RBAC, farms/fields/PostGIS polygons, crop cycles, observations, image metadata + `sha256_hash`, diagnoses, advisory sessions, alerts, ML registry metadata, `audit_logs`, `data_access_grants`.
- **Backup method:** Compressed custom-format logical dump via `infrastructure/database/backup.sh` (`pg_dump --format=custom --compress=9 --no-owner --no-acl`) paired with a `.sha256` integrity manifest.
- **PITR gap:** Continuous WAL archiving / managed RDS PITR is **not yet configured** and is required if approved RPO `< 24h`.
- **Encryption & access:** Encrypt backups at rest (KMS / age / GPG — key management pending infrastructure decision), store off-host/cross-region with least-privilege write-only backup credentials and immutable/versioned retention.
- **Schema & extension verification:** After restore, verify `postgis` extension is active, `alembic current` matches expected head revision, and key table row counts reconcile.

### B. Redis 7 (Cache, Rate Limiter & Transient Job Queue)
- **CRITICAL FINDING:** `docker-compose.yml` runs Redis with `--save "" --appendonly no` (**persistence explicitly disabled**).
- **Data classification:**
  - `RedisCacheAdapter` (rate-limit counters `rl:*`, transient cache keys): **Disposable** — safely resets on restart with brief rate-limit window reset.
  - `RedisTaskQueue` (`geobal:jobs`, `geobal:dlq`): **Transient operational queue** — **pending/DLQ jobs WOULD be lost on Redis crash** with current persistence settings.
- **Recovery expectations & hardening path:**
  - Current Compose baseline treats Redis as ephemeral/non-durable.
  - Before production GA, either enable Redis AOF (`--appendonly yes --appendfsync everysec`) with volume backups OR add a periodic DB-backed reconciliation sweep for queued report exports / inference jobs / alerts.

### C. Object Storage (Crop Images & Exported Reports)
- **Current status:** **Blocked on Workstream B owner provider approval** (`docs/phase17_2/OBJECT_STORAGE_EVALUATION.md`).
- **Mandatory production controls once provider is approved:**
  - Bucket versioning enabled (protects against accidental overwrite/delete).
  - Cross-region replication or scheduled immutable off-account backup (`rclone`/native CRR).
  - Encryption at rest (SSE-S3 / SSE-KMS or provider-managed AES-256) and TLS-only transport.
  - Integrity reconciliation comparing stored objects against `crop_images.sha256_hash` in PostgreSQL.
  - Lifecycle rules aligned with approved consent/privacy deletion and retention policy (right-to-erasure requests must propagate across active objects and backups per policy).

---

## 3. Incident Escalation Flow

1. **Detection:** Prometheus alert (`ReadinessCheckFailed`, `High5xxErrorRate`) or operator report.
2. **Triage:** Inspect `/health/ready` (`database`, `cache`, `storage`) and correlate structured JSON logs by `request_id`.
3. **Contain:** Halt mutating traffic / worker consumers if data corruption is suspected.
4. **Restore (Isolated First):** Verify backup SHA-256 checksum, restore into a **disposable staging/recovery database** using `infrastructure/database/restore.sh <dump> --confirm-restore`, verify PostGIS + Alembic + table counts.
5. **Cutover & Post-Incident Audit:** Promote verified database only with owner approval, reconcile object storage and transient Redis queues, record actual measured RTO/RPO, and execute blameless post-mortem.
