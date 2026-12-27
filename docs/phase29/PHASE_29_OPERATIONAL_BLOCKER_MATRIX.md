# Phase 29 — Operational Blocker Matrix (16/16 OPEN)

Authoritative reconciliation derived from [Phase 23.1 Blocker Status Reconciliation](../phase23/PHASE_23_1_BLOCKER_STATUS_RECONCILIATION.md).  
**Total Unique Blockers:** **`16`** (`12` direct upstream pilot + `1` final pilot auth + `2` conditional AI-track + `1` strictly GA-only)  
**Phase 29 Closures:** **`0`** (`16/16 OPEN`)

---

| Blocker ID | Partition Bucket | Domain | Current State | Owner Decision State | Closure Prerequisite |
| --- | --- | --- | --- | --- | --- |
| `SEC-001` | Direct upstream pilot | Security / Supply Chain | **`OPEN` (Hold ACTIVE)** | Conditional planning | Upstream fix / compensating control acceptance + external security review |
| `INF-001` | Direct upstream pilot | Infrastructure / Storage | **`OPEN`** | Conditional planning | Provision staging/prod PG/PostGIS, Redis, S3-compatible storage, TLS & secrets |
| `DR-001` | Direct upstream pilot | Disaster Recovery | **`OPEN`** | Conditional planning | Off-host encrypted backup upload & isolated restore verification |
| `DR-003` | Direct upstream pilot | Incident Response | **`OPEN`** | `PENDING_OWNER_DECISION` | Named on-call ownership, alerting sinks & tabletop drill |
| `DR-004` | Direct upstream pilot | Monitoring / Logging | **`OPEN`** | Conditional planning | Live metrics/log forwarding, dashboards & alert thresholds |
| `DR-005` | Direct upstream pilot | Backup Retention / Purge | **`OPEN`** | Conditional planning | Written retention schedule & automated erasure reconciliation in backups |
| `AI-001` | Direct upstream pilot | Agronomic Validation | **`OPEN`** | Conditional planning | Qualified agronomist/NARS review of advisory rules & calendars |
| `AI-004` | Direct upstream pilot | Responsible AI / Safety | **`OPEN`** | Conditional planning | Formal safety sign-off on non-ML disclaimers & escalation thresholds |
| `LEG-001` | Direct upstream pilot | Licensing / API Terms | **`OPEN`** | Conditional planning | Legal review of Apache-2.0, SBOM licenses, Open-Meteo/Copernicus/WaPOR terms |
| `LEG-002` | Direct upstream pilot | Privacy / Compliance | **`OPEN`** | `PENDING_OWNER_DECISION` | Qualified NDPA/GDPR opinion, DPIA & participant consent package |
| `PILOT-001` | Direct upstream pilot | Field Pilot Design | **`OPEN`** | `PENDING_OWNER_DECISION` | Approved cohort, devices, partner site & safety protocol |
| `PILOT-002` | Direct upstream pilot | Localization & UX Field Check | **`OPEN`** | `PENDING_OWNER_DECISION` | Native-speaker KB review & manual mobile/a11y validation |
| `PILOT-003` | Final pilot authorization | Go/No-Go Gate | **`OPEN (DENIED)`** | `PENDING_OWNER_DECISION` | Explicit owner authorization after upstream blockers clear |
| `AI-002` | Conditional AI-track | Dataset Licensing | **`OPEN`** | `PENDING_OWNER_DECISION` | Licensed, provenance-verified Maize/Rice/Sorghum dataset |
| `AI-003` | Conditional AI-track | Model Training & Eval | **`OPEN`** | `PENDING_OWNER_DECISION` | Reproducible training, calibration, OOD & promotion gate pass |
| `DR-002` | Strictly GA-only | Multi-Region / Scale HA | **`OPEN`** | `PENDING_OWNER_DECISION` | Approved GA RTO/RPO targets, load test & regional failover drill |

## Summary Counters

- Direct upstream pilot blockers: **`12 / 12 OPEN`**
- Final operational pilot authorization: **`1 / 1 OPEN (DENIED)`**
- Conditional AI-track pilot dependencies (mandatory for AI-enabled GA): **`2 / 2 OPEN`**
- Strictly GA-only decision: **`1 / 1 OPEN`**
- **Grand Total:** **`16 / 16 OPEN`**, **`0` closed**
