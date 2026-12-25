# Phase 22 Track B5 — Redis Durability Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B5 — Workstream D
**Date:** `2026-12-25`
**Owner Decision:** `DR-004` = **`PENDING_OWNER_DECISION`** *(No persistence config modified, no RPO/RTO approved.)*

---

## 1. Inspected Configuration (Read-Only)

| Environment | Image / Config Source | Persistence Settings | Eviction / Memory | Status |
| --- | --- | --- | --- | --- |
| Local Docker Compose (`core`/`edge`) | `redis:7.4.12-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` ([docker-compose.yml](../../docker-compose.yml)) | `--save "" --appendonly no` (**RDB OFF, AOF OFF**) | Not configured (Redis defaults) | Verified from repo file (untouched) |
| GitHub Actions CI (`redis-worker-reliability`) | `redis:7-alpine` ([ci.yml](../../.github/workflows/ci.yml)) | Default container settings (ephemeral runner) | Default | Verified from repo file (untouched) |
| Local Windows Host | None | N/A — no Redis binary, container, or service on port `6379` | N/A | **`NOT VERIFIED`** |
| Staging / Production Redis | None provisioned | Not provisioned | Not provisioned | **`NOT VERIFIED`** |

`INFO persistence`, `INFO memory`, `INFO replication`, and live controlled-restart persistence tests could **NOT** be executed locally because no Redis 7 binary or container exists on this Windows host (and installing Docker/Redis is prohibited under B5 boundaries).

## 2. Durability Concept Separation

| Layer | Current GEOBAL Status | What It Protects | What It Does NOT Protect |
| --- | --- | --- | --- |
| **In-memory queue state** | Active in Compose/CI (`--save "" --appendonly no`) | Fast transient IPC while process stays up | **Lost completely on Redis restart/crash/OOM** |
| **RDB snapshot persistence** | Disabled in Compose | Point-in-time snapshots on disk | Loses all writes between snapshots |
| **AOF persistence (`appendonly yes`)** | Disabled in Compose | Sequential append log replay on restart | Depends on `appendfsync` (`always`/`everysec`/`no`) & disk durability |
| **Replication** | Not configured | Failover read/availability | Replicates accidental deletes; not a backup |
| **Authoritative DB state (PostgreSQL)** | Active for critical workflows (e.g., `AccountDeletionRequest`) | Survives Redis loss independently | Does not re-enqueue non-DB-backed transient jobs automatically |
| **Off-host Backup / DR** | Pending `INF-001`, `DR-001`–`DR-005` | Single-host/datacenter loss | Requires owner-approved storage, encryption, retention, and drills |

## 3. Data-Loss Window Under Current Compose Config

Under `--save "" --appendonly no`, **100% of in-RAM Redis keys** (`geobal:jobs`, `geobal:processing`, `geobal:processing:meta`, `geobal:dlq`, rate-limit counters, cache entries) **are lost immediately on Redis process restart or crash**. Critical privacy workflows (`DELETE /me`) mitigate this by persisting authoritative pending state inside PostgreSQL (`account_deletion_requests`).

## 4. Eviction & Memory Policy Risk

- Because `maxmemory` and `maxmemory-policy` are not explicitly set in Compose, staging/production deployments must explicitly choose a queue-safe policy (typically **`noeviction`** on dedicated queue instances so Redis rejects writes instead of silently evicting queued jobs or DLQ entries under memory pressure).
- **Status:** Production/staging `maxmemory` policy is **`NOT VERIFIED`** and awaits `DR-004` / infrastructure provisioning.

## 5. Pending Owner Decisions (`DR-001`–`DR-005`)

No RPO/RTO target, AOF/RDB policy, or hybrid DB-outbox decision is approved in B5. `DR-001` through `DR-005` remain strictly **`PENDING_OWNER_DECISION`**.
