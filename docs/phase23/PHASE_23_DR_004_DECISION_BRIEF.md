# Phase 23 Decision Brief — `DR-004`: Redis Durability Strategy

**Review Sequence:** **`#6 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `DR-004`
- **Decision title:** Redis 7 Durability, Eviction & Queue Reconciliation Strategy
- **Executive summary:** Choose the durability architecture for Redis List-based background task queues (`BLMOVE`, processing metadata, DLQ, rate limiting, cache) while keeping PostgreSQL authoritative for `AccountDeletionRequest`.
- **Business justification:** Current Compose Redis disables both RDB and AOF (`--save "" --appendonly no`), losing 100% of queued/DLQ/rate-limit/cache keys on crash or restart.
- **Current implementation state:** Redis List queue (`geobal:jobs`, `geobal:processing`, `geobal:processing:meta`, `geobal:dlq`), `BLMOVE` + visibility-timeout recovery + `ACK` separation (`ack_failed`), at-least-once delivery, O(1) `LINDEX -1` queue-age observability (`NaN` when unknown), `AccountDeletionRequest` authoritative in PG (hardened B7). Compose: `redis:7.4.12-alpine --save "" --appendonly no`.
- **Verified technical evidence:** [PHASE_22_B5_CLOSURE_REPORT.md](../phase22/PHASE_22_B5_CLOSURE_REPORT.md), [DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md](../phase22/DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md), `docker-compose.yml:28,32`.
- **Evidence limitations:** Local Redis 7 server unavailable (`test_redis_worker_reliability.py:177` skipped locally); zero live AOF restart drills run; PG scheduled sweep for stranded `PARTIAL_FAILURE` deletion rows not yet implemented.
- **Dependencies:** Upstream for `DR-001` & `PILOT-003` (Gates 6/7).
- **Available alternatives:**
  - **Option A:** Ephemeral Redis (`--save "" --appendonly no`) — **local development/CI only**.
  - **Option B:** Redis **AOF** (`appendfsync everysec`) + `noeviction` + TLS/auth.
  - **Option C:** Combined **RDB + AOF** durability + `noeviction` + TLS/auth.
  - **Option D:** **Managed Redis** with verified durability, failover, TLS, and operational controls.
  - **Option E:** **PostgreSQL-backed durable job queue/outbox** (separately scoped future alternative; Redis reduced to cache/rate-limit only).
- **9-Dimension Trade-Off Assessment:**

| Option | Data Loss Exposure | Performance | Disk Usage | Ops Complexity | Restart Behavior | Recovery Procedure | Queue Consistency | At-Least-Once / Idempotency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A (Dev only)** | **100% on restart** | Highest | Zero | Minimal | Blank state | Manual re-enqueue | Lost | Still requires idempotency |
| **B (AOF)** | `<= ~1s` (`everysec`) | High | Moderate (AOF rewrite) | Low–Medium | Replays AOF | `requeue_abandoned` + audit | High | Mandatory idempotent handlers |
| **C (RDB+AOF)** | `<= ~1s` | High | Higher (snapshot+AOF) | Medium | Faster boot + AOF tail | Same | High | Mandatory idempotent handlers |
| **D (Managed)** | Provider-SLA bounded | High | Managed | **Lowest ops** | Managed failover | Provider + `requeue_abandoned` | High | Mandatory idempotent handlers |
| **E (PG outbox)** | **Matches PG RPO** | Lower throughput | PG WAL/table | Low (single DB) | ACID intact | PG-native | **Strongest** | Mandatory idempotent handlers |

- **Benefits and disadvantages:** **Option B/D** minimize pilot risk quickly; **Option E** gives strongest consistency with zero Redis-loss hazard (higher refactor effort); **Option A** is unsafe outside dev/CI.
- **Financial implications:** Disk/managed Redis tier + optional PG-sweep engineering hours (*no fabricated quotes; `COST_NOT_VERIFIED`*).
- **Security implications:** Target pilot/prod Redis **must** enforce TLS (`rediss://`), auth (`REDIS_URL` redacted by B5 `redact_presigned_urls()`), and private networking.
- **Privacy implications:** `AccountDeletionRequest` remains authoritative in PG; worker errors scrubbed before DLQ storage.
- **Operational implications:** Separate cache vs queue eviction policies so `allkeys-lru` cannot silently evict queued jobs.
- **Agricultural safety implications:** Prevents dropped retry jobs from stalling urgent escalation alerts or deletion requests.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option D** (or **Option B** if self-hosted) paired with a lightweight **PG reconciliation sweep** for `PARTIAL_FAILURE` deletions — keeping **Option A** strictly for dev/CI.
- **Justification:** Protects queued background jobs against silent restarts without forcing a full queue rewrite pre-pilot.
- **Residual risks:** At-least-once delivery duplicates still possible unless every handler stays idempotent.
- **Conditions precedent:** Separate directive before modifying `docker-compose.yml` or running live Redis persistence restart drills.
- **Required verification gates:** Live Redis 7 `INFO persistence` + restart + mid-job kill + DLQ replay drill (`PILOT_AUTHORIZATION_MATRIX.md` Gate 7).
- **Reversibility:** High (infra config flag / additive sweep).
- **Rollback strategy:** Fall back to draining/re-enqueuing durable work from authoritative PG tables.
- **Consequences of deferral:** Gate 6/7 stay `BLOCKED`; pilot job-loss risk unresolved.
- **Consequences of rejection:** Cannot enable Redis-backed pilot queues safely.
- **Authorization boundaries:** **Does NOT** change `docker-compose.yml`, enable persistence, provision managed Redis, or run live restart drills.
- **Expiry or reassessment conditions:** Reassess if background job volume justifies full **Option E** PG outbox migration.
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: DR-004`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option F`** *(additional owner-selected alternative — historical Options A–E preserved unchanged)* — **Phased hybrid durability strategy**.
- **Option F Definition:** Retain ephemeral Redis for disposable development and CI workloads; plan AOF or verified managed persistence for the controlled pilot, paired with PostgreSQL-backed reconciliation of critical jobs.
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Planning only; no Redis/Compose/app/DB schema edits, provisioning, or live restart drills authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
