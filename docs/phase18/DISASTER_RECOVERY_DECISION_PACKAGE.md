# Disaster Recovery Decision Package

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 18 — Workstream C
**Date:** 2026-12-23
**Baseline Commit:** `abbb40c085b2fdd812a87fdeea2ee3c223bee6a1`
**Decision Status:** **`OWNER APPROVAL REQUIRED` — ZERO PRODUCTION TARGETS FINALIZED** *(No production persistence settings modified. All values below are proposed recommendations pending owner approval.)*
**Cross-References:** `docs/phase17_2/DISASTER_RECOVERY_PLAN.md`, `docs/phase17_2/BACKUP_RESTORE_RUNBOOK.md`, `docs/phase17_2/DISASTER_RECOVERY_TEST_MATRIX.md`.

---

## 1. Current Repository Database, Redis & Storage Findings

- **PostgreSQL 16 + PostGIS 3.4:** Verified `alembic upgrade head → downgrade base → upgrade head` on `postgis/postgis:16-3.4` in CI Run `51298881353`. Backup/restore scripts exist (`infrastructure/database/backup.sh` compressed custom-format `pg_dump` + `.sha256`; `restore.sh` SHA-256 check + `--confirm-restore` safety gate). **Live `pg_dump`/`pg_restore` drill has NOT yet run.**
- **Redis 7 (`docker-compose.yml`):** Currently runs with **`--save "" --appendonly no`** (persistence disabled).
  - `RedisCacheAdapter` (`services/api/app/adapters/cache.py`): disposable rate-limit counters (`rl:*`) and weather/API caches — safe to lose on restart.
  - `RedisTaskQueue` (`services/api/app/adapters/queue.py`): **`geobal:jobs` and `geobal:dlq`** — pending report/export/alert jobs and failed dead-letter jobs **would be lost on Redis crash** unless persistence or DB-backed job reconciliation is enabled.
- **Object Storage:** Blocked on Workstream B owner provider approval (`docs/phase18/OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md`). Active metadata stores `crop_images.sha256_hash` in PostgreSQL for future integrity reconciliation.
- **Automated Parity Drill Verified Locally:** `services/api/app/services/backup_drill.py` (`test_production_hardening.py`) verified online SQLite snapshot, SHA-256 manifest, tampered-backup rejection, restore, and 40-table row-count parity.

---

## 2. Three Proposed Recovery Profiles (`OWNER APPROVAL REQUIRED`)

| Parameter | Profile A — Development | Profile B — Controlled Pilot | Profile C — Production |
| --- | --- | --- | --- |
| **Target RPO** *(proposed)* | Best effort (ephemeral / seedable) | `<= 24 hours` *(proposed — OWNER APPROVAL)* | `<= 15 minutes` *(proposed — OWNER APPROVAL; requires WAL/PITR)* |
| **Target RTO** *(proposed)* | Best effort | `<= 4 hours` *(proposed — OWNER APPROVAL)* | `<= 1 hour` *(proposed — OWNER APPROVAL)* |
| **PostgreSQL/PostGIS Backup** | On-demand local dump | Daily automated compressed `pg_dump` + `.sha256` to off-host encrypted bucket | Managed automated daily snapshots + continuous WAL archiving / PITR |
| **Retention** *(proposed)* | 7 days local (optional) | 30 daily + 4 weekly backups (align w/ NDPA erasure) | 35 days PITR + 12 monthly archives (align w/ NDPA/GDPR & audit policy) |
| **Restore Verification Freq.** | Automated SQLite drill in pytest | **Before pilot launch**, then quarterly into disposable DB | Monthly automated isolated restore drill + post-migration smoke check |
| **Redis Durability Strategy** | Ephemeral (`--save "" --appendonly no`) | AOF (`appendfsync everysec`) **OR** DB-backed reconciliation sweep for `reports`/queued jobs | Managed replicated Redis with AOF + **DB-backed durable job outbox/reconciliation** |
| **Dead-Letter Queue (`geobal:dlq`)** | Manual inspect / flush | Daily alert on DLQ depth `> 0` + runbook replay script | Metric-exported DLQ depth alert, retention cap, and audited replay procedure |
| **Object Storage Recovery** | `STORAGE_BACKEND=local` | Bucket versioning + weekly encrypted off-account sync | Versioning + cross-region replication + Object Lock (if mandated) |
| **Encryption & Access Control** | Local OS permissions | AES-256/KMS at rest, TLS in transit, write-only backup IAM credentials | CMK/KMS encryption, MFA-gated delete/restore, immutable backup vault |
| **Recovery Ownership** | Individual developer | **`OWNER APPROVAL REQUIRED`** (designate primary + backup engineer) | **`OWNER APPROVAL REQUIRED`** (24/7 on-call rotation + incident commander) |

---

## 3. Mandatory Pre-Pilot Live Verification Requirements

Before enrolling any Nigeria pilot cooperative (even under Profile B):
1. Execute `backup.sh` and `restore.sh --confirm-restore` against a **disposable** PostgreSQL 16 + PostGIS 3.4 database; verify `PostGIS_Version()`, `alembic current`, GiST indexes, and 40-table row counts; record actual measured restore duration (empirical RTO).
2. Confirm `restore.sh` refuses execution without `--confirm-restore` and rejects a tampered `.sha256`.
3. Verify Redis durability approach (enable AOF or add DB reconciliation for `reports` / queued tasks) and exercise crash-restart behavior on staging.
4. Once Workstream B storage provider is approved, run an accidental-deletion restore test and reconcile `crop_images.sha256_hash`.

---

## 4. Owner Decisions Required
- [ ] Approve target RPO and RTO for **Controlled Pilot** and **Production**.
- [ ] Approve backup retention schedule aligned with NDPA/GDPR right-to-erasure obligations.
- [ ] Approve **Redis durability strategy** (AOF persistence vs DB-backed job reconciliation/outbox).
- [ ] Designate primary and backup **recovery owners** and incident escalation contacts.
- [ ] Authorize a **disposable staging PostgreSQL/PostGIS restore drill**.
