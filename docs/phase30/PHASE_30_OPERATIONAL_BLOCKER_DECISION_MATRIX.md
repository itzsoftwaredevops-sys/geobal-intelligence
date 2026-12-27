# Phase 30 — Operational Blocker Decision Matrix (16/16 OPEN)

Authoritative definitions reconciled strictly to `docs/phase23/PHASE_23_*_DECISION_BRIEF.md`, `PHASE_23_DECISION_DEPENDENCY_MATRIX.md`, `PHASE_23_1_BLOCKER_STATUS_RECONCILIATION.md`, and `PHASE_23_1_REMAINING_DECISION_REGISTER.md`.  
**Total Unique Blockers:** **`16`** (`12` direct upstream pilot + `1` final pilot auth + `2` conditional AI-track + `1` strictly GA-only) | **Closed:** **`0`** | **Circular Dependencies:** **`0`** (strict DAG).

---

## 1. Prioritized Dependency DAG

```mermaid
flowchart TD
    LEG001["LEG-001"] --> DR003["DR-003"]
    LEG001 --> LEG002["LEG-002"]
    LEG001 --> INF001["INF-001"]
    LEG001 --> AI002["AI-002 (AI track)"]
    INF001 --> DR001["DR-001"]
    INF001 --> DR003
    INF001 --> LEG002
    INF001 --> AI002
    DR004["DR-004"] --> DR001
    DR005["DR-005"] --> DR001
    DR005 --> DR003
    DR005 --> DR002["DR-002 (GA only)"]
    DR003 --> DR001
    DR001 --> DR002
    AI001["AI-001"] --> AI004["AI-004"]
    AI001 --> PILOT001["PILOT-001"]
    AI001 --> AI002
    AI004 --> AI002
    AI004 --> PILOT002["PILOT-002"]
    AI002 --> AI003["AI-003 (AI track)"]
    PILOT001 --> LEG002
    PILOT001 --> PILOT002
    SEC001["SEC-001 (HOLD ACTIVE)"] --> PILOT003["PILOT-003 (DENIED)"]
    INF001 --> PILOT003
    DR001 --> PILOT003
    DR003 --> PILOT003
    DR004 --> PILOT003
    DR005 --> PILOT003
    AI001 --> PILOT003
    AI004 --> PILOT003
    LEG001 --> PILOT003
    LEG002 --> PILOT003
    PILOT001 --> PILOT003
    PILOT002 --> PILOT003
    PILOT003 --> GA["v1.0.0 GA (NO-GO)"]
    DR002 --> GA
    AI002 --> GA
    AI003 --> GA
```

## 2. Complete 16-Blocker Matrix

| ID | Authoritative Title (Phase 23) | Bucket | Status / Owner State | Available Engineering Evidence | Remaining Evidence / Reviewer / Resource / Budget | Deps | Pilot / GA | Objective Closure Criterion |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `SEC-001` | Pillow Vulnerability Disposition | Upstream pilot | `OPEN` (`HOLD ACTIVE`) / Cond. plan (`A`) | Compensating controls, `ISO-28`, unwaived `4/4` audit (`aggregate_exit_code=1`) | Upstream Pillow fix or formal risk review; ext. security reviewer | None | Both | Clean unwaived audit or signed formal disposition + ext. review |
| `INF-001` | Storage Infrastructure Provider | Upstream pilot | `OPEN` / Cond. plan (`A`: R2-first candidate) | Provider-neutral S3 adapter, local FS CI | Live S3 compat/multipart test, DPA, vendor budget, Compose update | `LEG-001` | Both | Contracted provider, live off-host upload/restore proof, TLS/IAM |
| `DR-001` | Controlled Pilot RPO / RTO | Upstream pilot | `OPEN` / Cond. plan (`B`: `24h`/`4h` target) | HMAC `v2.0` CI backup/restore (`1s` tiny DB) | Pilot-sized live off-host restore drill, ops engineer | `INF-001`, `DR-003`, `DR-004`, `DR-005` | Both | Measured off-host restore meeting approved pilot RPO/RTO |
| `DR-003` | Backup retention policy | Upstream pilot | `OPEN` / `PENDING_OWNER_DECISION` | `ADR-002` design notes only | Written NDPA retention memo (counsel), `ADR-002` impl. & purge test | `LEG-001`, `INF-001`, `DR-005` | Both | Approved legal memo + verified retention/erasure automation |
| `DR-004` | Redis Durability Strategy | Upstream pilot | `OPEN` / Cond. plan (`F`: AOF + PG recon) | CI Redis `7.4.12` graceful AOF restart + `DRJ` | Live managed/persistent Redis config, abrupt crash test, PG sweep | None | Both | Verified durable Redis config & reconciliation under pilot crash test |
| `DR-005` | Recovery Ownership & RACI Matrix | Upstream pilot | `OPEN` / Cond. plan (`A`: dual-person) | Runbook & RACI templates | Named personnel roster, on-call SLA, live PG role SQL test, tabletop | None | Both | Confirmed named owners + passed tabletop & access drill |
| `AI-001` | Initial Crop & Disease Classification Scope | Upstream pilot | `OPEN` / Cond. plan (`C`: maize first, HITL) | Phase 26 taxonomy & `NOT_TRAINED` gates | Qualified agronomist confirmation of initial scope & calendars | None | Both | Signed agronomic scope confirmation |
| `AI-004` | Agricultural Expert Validation Engagement | Upstream pilot | `OPEN` / Cond. plan (`C`: phased) | Review queue UI (`BROWSER-14`/`15`) | Verified credentials, COI checks, outreach/SLA budget | `AI-001` | Both | Engaged, COI-cleared expert reviewer panel |
| `LEG-001` | Legal and Privacy Review | Upstream pilot | `OPEN` / Cond. plan (`B`) | Apache-2.0, `4` SBOMs, CC BY 4.0 notes | Paid counsel memo, DPIA, API/dataset terms audit | None | Both | Signed legal memo clearing software, API & privacy posture |
| `LEG-002` | Consent forms, DPAs & participant data governance | Upstream pilot | `OPEN` / `PENDING_OWNER_DECISION` | Export/erasure APIs, `k=10` exports | Multilingual consents, `consent_records` impl., vendor DPAs | `LEG-001`, `PILOT-001`, `INF-001` | Both | Approved consents/DPAs & verified consent persistence |
| `PILOT-001` | Pilot geography & partner selection | Upstream pilot | `OPEN` / `PENDING_OWNER_DECISION` | Draft protocol docs | LGA security, 2G/3G, Android & cooperative due diligence + budget | `AI-001` | Both | Selected site, signed partner MOU & field survey |
| `PILOT-002` | Pilot participant limits & rollback triggers | Upstream pilot | `OPEN` / `PENDING_OWNER_DECISION` | Synthetic benchmark (`420/420`) | Load-test sizing, confirmed reviewer SLA, halt/rollback thresholds | `PILOT-001`, `AI-004`, `DR-001`–`005`, `INF-001` | Both | Approved participant cap, SLA & tested rollback triggers |
| `PILOT-003` | Controlled pilot deployment authorization | Final pilot gate | `OPEN (DENIED)` / `PENDING_OWNER_DECISION` | None (upstream blocked) | Explicit Project Owner sign-off after all 12 upstream close | All 12 upstream | Both | Written owner pilot authorization with `0` open upstream blockers |
| `AI-002` | Dataset licensing & acquisition budget | Cond. AI track | `OPEN` / `PENDING_OWNER_DECISION` | Datasheet & anti-leakage code | License audit, budget, curated Maize/Rice/Sorghum dataset | `AI-001`, `AI-004`, `INF-001`, `LEG-001`, `LEG-002` | AI-pilot / GA | Legally cleared, provenance-verified dataset acquired |
| `AI-003` | GPU & model training budget | Cond. AI track | `OPEN` / `PENDING_OWNER_DECISION` | Training scaffold & CPU ONNX parity | Live GPU quotes, budget, independent eval & promotion gate pass | `AI-001`, `AI-002`, `AI-004`, `INF-001` | AI-pilot / GA | Promoted, calibrated model passing independent evaluation |
| `DR-002` | Production (`v1.0.0 GA`) RPO/RTO | GA-only | `OPEN` / `PENDING_OWNER_DECISION` | None (CI is single-node) | Live PITR + multi-AZ failover drill, load test, HA budget | `DR-001`, `DR-003`, `DR-005`, `INF-001` | **GA only** | Verified multi-AZ failover & production RPO/RTO sign-off |

*Why every blocker remains open:* Phase 30 is strictly zero-spend (`USD 0.00`), local/ephemeral-CI only, with zero counsel, cloud provisioning, field trials, datasets, or model training authorized.
