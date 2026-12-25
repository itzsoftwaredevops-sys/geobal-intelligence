# Phase 23 Decision Brief — `DR-001`: Controlled Pilot RPO / RTO

**Review Sequence:** **`#5 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `DR-001`
- **Decision title:** Controlled Pilot Recovery Point Objective (RPO) & Recovery Time Objective (RTO)
- **Executive summary:** Select proposed pilot RPO/RTO targets for authoritative PostgreSQL/PostGIS data, uploaded media, Redis queues, and application recovery. **Targets remain `PROPOSED — NOT APPROVED`.**
- **Business justification:** Bounds maximum acceptable observation/audit loss and outage duration for a future controlled pilot and sizes required backup infrastructure (`INF-001`).
- **Current implementation state:** Encrypted `backup.sh` / `restore.sh` (`AES-256-CBC` PBKDF2, `.sha256`, `.meta.json` w/ `"off_host_uploaded": false`); **no WAL/PITR**, **no live off-host upload**, **no `ADR-002` erasure replay ledger**, volatile Compose Redis (`--save "" --appendonly no`).
- **Verified technical evidence:** CI Runs `#32` (`51574741109`) & `#34` (`51591942311`) encrypted PG 16 drill (`127,536` B, `restore_seconds=1`, `8` GiST indexes, `fk_join=1`); [DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md](../phase22/DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md).
- **Evidence limitations:** **Do NOT treat the `1s` synthetic 6-row CI restore as a production or pilot RTO guarantee.** Zero live cloud-provider restore evidence; zero production-scale timing; zero `ADR-002` replay test.
- **Dependencies:** Depends on `INF-001` (off-host bucket), `DR-003` (retention), `DR-004` (Redis), and `DR-005` (operators); gates `DR-002` & `PILOT-003` (Gate 4/5).
- **Available alternatives (`PROPOSED — NOT APPROVED`):**

| Option | Max Data Loss (RPO) | Max Outage (RTO) | Backup Frequency | Recovery Infra | Staffing | Cost Category | Test Required | `INF-001`/`DR-004` Dep. | Currently Achievable? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A — Low-Cost Pilot** | `<= 24h` | `<= 4h` | Daily encrypted `pg_dump` off-host | Off-host bucket (`INF-001`) + standby host/container | Assigned Primary/Secondary (`DR-005`) | Low (`COST_NOT_VERIFIED`) | Timed off-host restore drill | Yes (`INF-001`, `DR-004`) | **No** (no live off-host bucket yet) |
| **B — Tighter Pilot** | `<= 1h` | `<= 1h` | Managed PG WAL/PITR | Managed PG PITR + AOF Redis + versioned S3 | Active IC + DB operator | Medium–High (`COST_NOT_VERIFIED`) | Live PITR + failover drill | Yes (PITR + `INF-001` + `DR-004`) | **No** (no PITR implemented) |
| **C — Manual Local Only** | Unbounded | Unbounded | Ad-hoc local dump | Single host | Ad-hoc | `\$0` extra | None | N/A | Unsafe (single-host loss) |

- **Benefits and disadvantages:** **Option A** fits low-cost bounded pilot (up to 24h observation loss acceptable only if farmers re-submit or keep offline copies); **Option B** reduces loss window at higher managed DB cost; **Option C** violates off-host durability.
- **Financial implications:** Storage + optional managed DB PITR + drill labor (*no fabricated quotes; `COST_NOT_VERIFIED`*).
- **Security implications:** Requires `ADR-001` AEAD v2 decision, strict key custody (`DR-005`), and tamper checksum verification before restore.
- **Privacy implications:** Restores older than `DELETE /me` require `ADR-002` erasure replay before reopening traffic (`DR-003`).
- **Operational implications:** Requires timed isolated restore drill and `RECOVERY_RUNBOOKS.md` execution prior to pilot.
- **Agricultural safety implications:** Prevents prolonged outage during peak pest/disease scouting windows.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option A** (`<= 24h` RPO / `<= 4h` RTO) strictly for bounded controlled pilot **once `INF-001` off-host bucket is verified live**.
- **Justification:** Proportionate to a `<= 50`-farmer human-in-the-loop pilot where devices also keep local offline drafts.
- **Residual risks:** Up to 24h data loss on catastrophic primary DB loss; unverified restore timing until real-sized staging drill completes.
- **Conditions precedent:** `INF-001`, `DR-003`, `DR-004`, `DR-005`, live off-host encrypted restore drill.
- **Required verification gates:** Timed isolated PG 16 restore from approved off-host bucket + post-restore parity check (`PILOT_AUTHORIZATION_MATRIX.md` Gate 5).
- **Reversibility:** High (upgrade to Option B anytime before expanding cohort).
- **Rollback strategy:** Keep `PILOT = BLOCKED` if live drill fails target RTO.
- **Consequences of deferral:** Gate 4 stays `BLOCKED`; no backup SLO exists for pilot sizing.
- **Consequences of rejection:** Cannot satisfy pilot durability gate (`PILOT-003`).
- **Authorization boundaries:** **Does NOT** authorize provisioning DBs, modifying `backup.sh`, running live restore, or committing spend.
- **Expiry or reassessment conditions:** Reassess upon cohort expansion beyond pilot cap or transition toward `v1.0.0 GA` (`DR-002`).
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: DR-001`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option B`** — Balanced controlled-pilot recovery objectives (**`RPO <= 24 hours`**, **`RTO <= 4 hours`** design targets only).
- **Option-Letter Reconciliation:** Historical brief table above labeled `<= 24h / <= 4h` as Option A and `<= 1h / <= 1h` as Option B; preserved historically without rewriting. The owner's explicit **Option B** selection governs strictly as **`PILOT_RPO_HOURS = 24`, `PILOT_RTO_HOURS = 4` design targets only** (NOT achieved performance or service guarantees).
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** No provisioning, DB/Redis config edits, external uploads, destructive drills, or Windows PG 19 changes authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
