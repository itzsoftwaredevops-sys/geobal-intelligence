# Phase 22 Track B6 — RPO/RTO Evidence, Owner Decisions & Recovery Ownership

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6
**Date:** `2026-12-25`
**Governance Rule:** **NO RPO, RTO, retention, Redis durability, or named-owner decisions are approved here.** All `DR-001`–`DR-005` remain strictly **`PENDING_OWNER_DECISION`**.

---

## 1. Seven-System RPO/RTO Evidence Table

> **Scale Warning:** CI Run `#32`/`#34` measured `restore_seconds=1` against a **tiny synthetic 6-row database (`127,536` bytes encrypted)**. That experimental observation **cannot** be extrapolated to production-scale RTO.

| System | Current Recovery Capability | Measured Evidence | Unknowns | RPO Decision | RTO Decision |
| --- | --- | --- | --- | --- | --- |
| **PostgreSQL 16 + PostGIS 3.4** | Encrypted custom `pg_dump` + `.sha256` + `.meta.json` (`--no-owner --no-acl`); no WAL/PITR; no automated off-host upload | CI `#32`/`#34`: `restore_seconds=1`, `fk_join=1`, `gist_indexes=8`, `src_unchanged=true` (tiny synthetic DB) | Production DB size, network download speed, live role-reapply time, WAL/PITR cost | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) |
| **Object Storage** | Adapter + 7-state off-host verifier built; **no live bucket** (`INF-001` pending) | Loopback SigV4 mock tests only (`NOT VERIFIED` live) | Provider SLA, versioning, WORM, cross-region replication cost | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) |
| **Redis 7** | Non-persistent Compose (`--save "" --appendonly no`) & ephemeral CI; DB backs critical `AccountDeletionRequest` | Deterministic fake-Redis recovery tests; live Redis 7 `lindex` pending CI | Managed Redis AOF/failover tier, memory/eviction config (`noeviction`) | `DR-004` (`PENDING_OWNER_DECISION`) | `DR-004` (`PENDING_OWNER_DECISION`) |
| **Backend API** | Stateless container; `/health/live`, `/health/ready` (`HeadBucket` aware) | Verified locally via FastAPI `TestClient` | Prod container orchestration, multi-AZ pull/start latency | Stateless (tracks DB/Storage) | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) |
| **AI / Background Workers** | At-least-once `BLMOVE` + recovery + DLQ + `SIGTERM`; `CropVision` is `NOT_TRAINED` | Deterministic recovery tests; CPU ML lock smoke in CI | Real model artifact size & GPU/CPU cold-start time | Tracks Redis + PG (`DR-004`) | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) |
| **Frontend Apps (`apps/*`)** | Static/SSR Next.js build artifacts (4 apps) | CI Frontend builds pass | CDN/hosting rollback speed, DNS TTL | Git/artifact registry | `DR-001` / `DR-002` (`PENDING_OWNER_DECISION`) |
| **External Integrations** | Open-Meteo / Copernicus optional; mock-safe contract tests | 15/15 mock-safe tests (`NOT VERIFIED` live) | Provider SLA, rate limits, fallback cache TTL | External (best-effort) | Degraded-mode acceptable (`PENDING_OWNER_DECISION`) |

## 2. Pending DR Owner Decision Packages (`DR-001`–`DR-005`)

| ID | Decision Required | Options (from Phase 18/19) | Engineering / Security / Cost / Ops Implications | Evidence Required Before Approval | Status |
| --- | --- | --- | --- | --- | --- |
| **`DR-001`** | Controlled Pilot RPO/RTO | (1) `<=24h / <=4h` daily encrypted `pg_dump` off-host; (2) `<=1h / <=1h` managed PITR; (3) manual snapshots | Option 1 lowest cost/ops; Option 2 higher managed DB fee; Option 3 unsafe | Off-host restore drill against pilot-sized DB (`INF-001` + `DR-005`) | **`PENDING_OWNER_DECISION`** |
| **`DR-002`** | Production (`v1.0.0 GA`) RPO/RTO | (1) `<=15m / <=1h` WAL/PITR + multi-AZ; (2) `<=5m / <=30m` cross-region replica; (3) pilot profile | Drives managed PG tier, failover drills, and budget (`COST_NOT_VERIFIED`) | Live staging PITR + multi-AZ failover drill | **`PENDING_OWNER_DECISION`** |
| **`DR-003`** | Backup Retention Policy | (1) Pilot 30d daily / Prod 90d daily + 12m monthly; (2) 14d/30d; (3) legal archive 3–7y | Interacts with NDPA 2023/GDPR erasure, WORM lock, and storage bills | `LEG-001` counsel memo + live storage quote | **`PENDING_OWNER_DECISION`** |
| **`DR-004`** | Redis Durability Strategy | (1) AOF `everysec` + PG job outbox; (2) AOF only + `noeviction`; (3) PG-only durable jobs | Option 1 eliminates silent transient-job loss; Option 2 smallest pilot change | Live Redis 7 CI queue-age + AOF restart drill | **`PENDING_OWNER_DECISION`** |
| **`DR-005`** | Recovery Ownership & Key Governance | (1) Internal Primary/Secondary/IC + AEAD v2/KMS; (2) external SRE contract; (3) single owner | Break-glass access, key escrow, and bus-factor risk | Signed role roster + private vault contact sheet | **`PENDING_OWNER_DECISION`** |

## 3. Recovery Ownership Responsibility Matrix *(Role Placeholders Only — Zero Named People)*

| Role Placeholder | Primary Responsibility | Required Access | Required Authorization | Permitted Actions | Prohibited Actions | Evidence to Record | Escalation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **System Owner** | Final business authority for RPO/RTO, spend, cutover | Governance dashboards | Executive owner | Approve `DR-001`–`DR-005`, cutover, return to service | Informal bypassing of security gates | Signed decision records | Board / Regulators |
| **Incident Commander** | Coordinates triage, timelines, comms, stop/go | Read-only logs/metrics | Assigned by System Owner | Declare severity, gate traffic, authorize DLQ batch replay | Unilateral destructive prod DB edits | Incident timeline & sign-off | System Owner |
| **Database Recovery Operator** | PG backup/restore, Alembic, least-privilege grants | Scoped DB/restore vault | IC + System Owner for prod | Isolated restore drills, `check_pg_compat.py`, role re-apply | Running `--confirm-restore` on active prod primary | Checksums, versions, duration, parity | Incident Commander |
| **Storage Recovery Operator** | Bucket readiness, off-host verify, orphan audit | Scoped S3/backup bucket | IC for deletes | `HeadBucket`, remote verify, fresh-key re-upload | Public buckets, disabling TLS, bulk deletes | `OffHostBackupResult`, version IDs | Incident Commander |
| **Application Operator** | API/worker/Redis lifecycle, safe DLQ ops | Runtime logs, `cli_dlq` | IC for batch replay | Worker restart, `requeue_abandoned`, bounded DLQ replay | `FLUSHDB`/`FLUSHALL`, logging raw secrets | Heartbeat, queue depth, CLI JSON | Incident Commander |
| **Security / Privacy Reviewer** | Erasure compliance, key custody, tampering review | Audit logs, redacted metadata | Policy authority | Pause restore on tampering, approve tombstone replay | Approving plaintext backups | Forensics & privacy sign-off | Legal Counsel / Owner |
| **AI / ML Operations Owner** | Verify `CropVision` honest `NOT_TRAINED`/model artifacts | Model registry | `AI-001`–`AI-004` | Verify artifact checksum & honest status post-recovery | Claiming unvalidated model accuracy | Registry status check | Incident Commander |
| **Communications Approver** | External partner/farmer/regulator notices | Approved templates | System Owner | Send approved status/breach notices | Unverified root-cause or SLA claims | Timestamped notice archive | System Owner |
