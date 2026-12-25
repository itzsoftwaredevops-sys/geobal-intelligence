# Decision Packages — `DR-001` Through `DR-005`: Disaster Recovery & Ownership

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.4
**Date:** `2026-12-25`

> **Scale Warning:** CI Runs `#32`/`#34` measured `restore_seconds=1` on a **tiny synthetic 6-row DB (`127,536` bytes encrypted)**. Zero production-scale recovery evidence exists. All proposed RPO/RTO values are **`PROPOSED — NOT APPROVED`**.

---

## Package 1 — `DR-001`: Controlled Pilot RPO / RTO

1. **Decision statement:** Approve target Recovery Point Objective (RPO) and Recovery Time Objective (RTO) tiers for the **controlled pilot** only.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW`)*.
3. **Evidence:** [DR_RPO_RTO_OWNER_DECISIONS.md](./DR_RPO_RTO_OWNER_DECISIONS.md), [DR_ASSESSMENT.md](./DR_ASSESSMENT.md), CI `#32`/`#34` synthetic encrypted dump drill.
4. **Missing evidence:** Live pilot-sized off-host restore drill (`INF-001`), live object-storage versioning check, live Redis 7 AOF test.
5. **Options (9-system scope — all values `PROPOSED — NOT APPROVED`):**

| System Component | Option 1 (Low-Cost Pilot) | Option 2 (Tighter Pilot) | Option 3 (Manual Local — Unsafe) |
| --- | --- | --- | --- |
| **PostgreSQL authoritative data** (incl. **audit**, **consent**, **deletion requests**) | Daily encrypted off-host `pg_dump` (RPO `<= 24h`, RTO `<= 4h`) | Managed PITR/WAL (RPO `<= 1h`, RTO `<= 1h`) | Manual local snapshot (unbounded loss) |
| **Redis queues** | Rebuild/sweep from PG (`DR-004`) | AOF `everysec` + PG outbox | Ephemeral loss (`--save ""`) |
| **Cache** | Best-effort rebuild (RPO N/A) | Same | Same |
| **Uploaded images / External object store** | Managed bucket durability (`INF-001`) | Bucket versioning + cross-region backup | Single-host disk |
| **Model artifacts** | Git/registry rebuild (`CropVision` = `NOT_TRAINED`) | Immutable versioned bucket | Local only |

6. **Benefits:** Option 1 minimizes pilot spend; Option 2 protects intra-day farmer observations.
7. **Risks:** Option 1 can lose up to 24h of non-replayed observations; Option 3 fails single-host loss.
8. **Costs / resource categories:** Managed DB tier / WAL storage / backup bucket storage / operator drill time (`COST_NOT_VERIFIED`).
9. **Dependencies:** `INF-001`, `DR-003`, `DR-004`, `DR-005`, `PILOT-003`.
10. **Reversibility:** High (upgrade backup frequency before onboarding more farmers).
11. **Recommended option:** Option 1 **with mandatory off-host encrypted backup & tested restore** (upgrade to Option 2 if pilot volume justifies WAL/PITR).
12. **Conditions:** Complete live isolated off-host restore drill before `PILOT-003`.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [DR_RPO_RTO_OWNER_DECISIONS.md](./DR_RPO_RTO_OWNER_DECISIONS.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 2 — `DR-002`: Production (`v1.0.0 GA`) RPO / RTO

1. **Decision statement:** Define production recovery objectives separately from controlled pilot requirements.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_EVIDENCE` — no staging PITR/multi-AZ drill exists)*.
3. **Evidence:** [DR_ASSESSMENT.md](./DR_ASSESSMENT.md), [RECOVERY_DEPENDENCY_GRAPH.md](./RECOVERY_DEPENDENCY_GRAPH.md) (no WAL/PITR implemented today).
4. **Missing evidence:** Live staging DB size benchmarks, WAL/PITR restore timing, multi-AZ failover timing, object-store CRR latency, key-escrow recovery timing, cross-system consistency verification.
5. **Options (`PROPOSED — NOT APPROVED`):** (1) Managed PG PITR + multi-AZ (e.g., RPO `<= 15m`, RTO `<= 1h`); (2) Cross-region read replica/DR (e.g., RPO `<= 5m`, RTO `<= 30m`); (3) Reuse pilot daily dump profile (inadequate for high-stakes GA).
6. **Benefits:** Option 1/2 dramatically reduce outage impact and farmer observation loss during regional failures.
7. **Risks:** Claiming production RPO/RTO without live drills creates false assurance; Option 2 adds multi-region sync & compliance (`LEG-001`) complexity.
8. **Costs / resource categories:** Managed multi-AZ DB, WAL archive storage, cross-region replication, SRE on-call hours (`COST_NOT_VERIFIED`).
9. **Dependencies:** `DR-001`, `DR-003`, `DR-005`, `INF-001`, `LEG-001`; gates `v1.0.0 GA` (not controlled pilot).
10. **Reversibility:** Medium (architecture/terraform change).
11. **Recommended option:** Defer approval until post-pilot sizing data exists, targeting **Option 1** baseline for `v1.0.0 GA`.
12. **Conditions:** Pass live production-scale PITR + failover + key-availability + object-store consistency drill.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [DR_ASSESSMENT.md](./DR_ASSESSMENT.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 3 — `DR-003`: Backup Retention & Erasure Policy

1. **Decision statement:** Approve retention windows, key rotation, legal holds, expiry automation, and post-restore erasure replay alignment (`ADR-002`).
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_EXTERNAL_REVIEW` — requires `LEG-001` statutory/privacy retention memo)*.
3. **Evidence:** [BACKUP_RETENTION_ASSESSMENT.md](./BACKUP_RETENTION_ASSESSMENT.md), [ADR_002_POST_RESTORE_ERASURE_REPLAY.md](./ADR_002_POST_RESTORE_ERASURE_REPLAY.md), B7 privacy audit (**deleting primary DB records does NOT erase historical encrypted backups**).
4. **Missing evidence:** `LEG-001` counsel memo on NDPA 2023 statutory retention vs erasure exceptions, `INF-001` lifecycle/WORM rules, key-retention schedule (`ADR_001`).
5. **Options (`PROPOSED — NOT APPROVED`):** (1) Pilot 30d daily / Prod 90d daily + 12m monthly; (2) Shorter 14d/30d (minimizes backup PII lifetime); (3) Extended 3–7y compliance archive (conflicts strongly with erasure expectations unless legally mandated).
6. **Benefits:** Shorter windows lower storage cost and limit stale erased-user exposure; longer windows protect against slow-detected corruption/ransomware.
7. **Risks:** Without `ADR-002` external erasure replay ledger, restoring an older backup **silently revives erased accounts**; losing rotated decryption keys renders historical backups permanently unreadable.
8. **Costs / resource categories:** Time-series storage bills (`INF-001`), Object Lock WORM, KMS key storage, `ADR-002` ledger build effort (`COST_NOT_VERIFIED`).
9. **Dependencies:** **`LEG-001`** (mandatory), `INF-001`, `DR-001`, `DR-002`, `DR-005`.
10. **Reversibility:** Medium (WORM locks cannot be shortened retroactively before expiry).
11. **Recommended option:** Select **Option 1** (or **Option 2** if counsel advises) **only after** `LEG-001` signs off retention bounds and `ADR-002` tombstone retention (`>= max backup retention`).
12. **Conditions:** Automated expiry lifecycle rule, annual key rotation with old-key archive, legal-hold SOP, `ADR-002` traffic gate before reopening restored DB.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [BACKUP_RETENTION_ASSESSMENT.md](./BACKUP_RETENTION_ASSESSMENT.md), [ADR_002_POST_RESTORE_ERASURE_REPLAY.md](./ADR_002_POST_RESTORE_ERASURE_REPLAY.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 4 — `DR-004`: Redis Durability & Queue Reliability

1. **Decision statement:** Approve durability configuration and reconciliation architecture for Redis 7 queues, processing lists, DLQ, and cache.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW`; Compose left unmodified)*.
3. **Evidence:** Direct check `docker-compose.yml:28,32` → `redis:7.4.12-alpine` with `["redis-server", "--save", "", "--appendonly", "no"]` (RDB OFF, AOF OFF); [PHASE_22_B5_CLOSURE_REPORT.md](./PHASE_22_B5_CLOSURE_REPORT.md); `BLMOVE` + processing recovery + DLQ + at-least-once delivery; `AccountDeletionRequest` authoritative in PostgreSQL (hardened B7).
4. **Missing evidence:** Live Redis 7 AOF `everysec` restart drill (local test skipped without Redis server), memory/eviction (`noeviction`) & TLS/auth config in target hosting environment, scheduled PG sweep implementation for stranded `PARTIAL_FAILURE` deletion rows.
5. **Options:** (1) Enable **AOF `everysec` + `noeviction` + TLS/auth + PG job outbox/sweep**; (2) AOF `everysec` + `noeviction` only (smaller pilot change); (3) Keep ephemeral Redis + move all durable retries into PG-backed tables.
6. **Benefits:** Option 1 eliminates silent loss of queued non-deletion jobs on restart while preserving PG as ultimate authority; Option 3 removes Redis persistence ops entirely.
7. **Risks:** Current Compose config loses **100% of queued/DLQ/rate-limit/cache keys** on crash/restart; at-least-once delivery requires idempotent job handlers; memory eviction (`allkeys-lru`) can drop active jobs silently unless set to `noeviction` (or separate queue/cache instances).
8. **Costs / resource categories:** Managed Redis persistence/replication/TLS tier fee + small backend engineering effort for PG sweep (`COST_NOT_VERIFIED`).
9. **Dependencies:** Upstream for `DR-001`, `PILOT-003`; interacts with B7 `PARTIAL_FAILURE` deletion sweep.
10. **Reversibility:** High (infra flag + additive PG sweep).
11. **Recommended option:** **Option 1** (AOF `everysec` + `noeviction` + TLS/auth + PG reconciliation sweep for durable workflows).
12. **Conditions:** Verify `INFO persistence` + controlled restart test on target Redis 7 instance + separate cache vs queue eviction policy.
13. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [PHASE_22_B5_CLOSURE_REPORT.md](./PHASE_22_B5_CLOSURE_REPORT.md), [PHASE_22_B5_REDIS_DURABILITY_ASSESSMENT.md](./PHASE_22_B5_REDIS_DURABILITY_ASSESSMENT.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 5 — `DR-005`: Recovery Ownership, Escalation & Key Custody

1. **Decision statement:** Designate accountable human roles, escalation SLAs, separation of duties, and backup encryption key governance (`ADR-001` AEAD v2 migration decision).
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW`; zero named individuals assigned; zero on-call coverage claimed)*.
3. **Evidence:** [DR_RPO_RTO_OWNER_DECISIONS.md](./DR_RPO_RTO_OWNER_DECISIONS.md), [RECOVERY_RUNBOOKS.md](./RECOVERY_RUNBOOKS.md), [ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md](./ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md), [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql).
4. **Missing evidence:** Named primary/secondary roster in private operational vault (never in Git), signed break-glass procedure, external SRE quote (if Option 2), live PG 16 execution of `least_privilege_roles.sql`.
5. **Required 7 roles (placeholders only):** Recovery Incident Commander, Database Recovery Operator, Storage Recovery Operator, Security / Key Custodian, Application Validation Owner, Privacy / Erasure Verification Owner, Communications Approver.
6. **Options:** (1) Internal Primary + Secondary + IC with separation of duties (key custodian ≠ DB operator) + KMS/AEAD v2 roadmap; (2) External managed SRE/DevOps contract; (3) Single owner (high bus-factor risk — unsuitable beyond internal dry-runs).
7. **Benefits:** Clear accountability, faster RTO, prevented informal credential sharing and unauthorized `--confirm-restore` runs.
8. **Risks:** Unassigned incidents risk exceeding RTO, losing decryption keys, or leaking recovery secrets; Option 3 creates single-point-of-failure.
9. **Costs / resource categories:** Internal staff allocation / on-call stipend or external SRE retainer + KMS fee (`COST_NOT_VERIFIED`).
10. **Dependencies:** Gates `DR-001`, `DR-002`, `DR-003`, `ADR-001`, `ADR-002`, `PILOT-003` (Gate 16).
11. **Reversibility:** High (update roster & rotate keys on offboarding).
12. **Recommended option:** **Option 1** (at least 2 distinct individuals covering IC, backup/key custody separation, and escalation before external onboarding).
13. **Conditions:** Contacts stored outside Git; quarterly tabletop walkthrough; immediate key revocation upon offboarding.
14. **Owner approval field:** `OWNER SIGNATURE / SELECTED OPTION: _______________________ (PENDING / UNSIGNED)`
15. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
16. **Decision evidence reference:** [DR_RPO_RTO_OWNER_DECISIONS.md](./DR_RPO_RTO_OWNER_DECISIONS.md), [ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md](./ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md); Status: **`PENDING_OWNER_DECISION`**.
