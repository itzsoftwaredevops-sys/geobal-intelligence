# Phase 22 Track B9 — Decision Dependency Graph

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B9 — Workstream B9.8
**Date:** `2026-12-25`
**Governance Note:** **ALL 16 decisions shown below remain `PENDING_OWNER_DECISION` (`0` approved).** Arrows indicate prerequisite/constraint dependencies — **not** approvals or completed transitions.

---

## 1. Visual Dependency Graph (Non-Linear)

```mermaid
flowchart TD
    SEC001["SEC-001: Pillow Advisory (PENDING)"]
    INF001["INF-001: Object Storage (PENDING)"]
    DR004["DR-004: Redis Durability (PENDING)"]
    DR005["DR-005: Recovery Ownership (PENDING)"]
    LEG001["LEG-001: Legal / Privacy Review (PENDING)"]
    AI001["AI-001: Crop & Class Scope (PENDING)"]
    AI004["AI-004: Expert Validation (PENDING)"]

    DR003["DR-003: Backup Retention (PENDING)"]
    DR001["DR-001: Pilot RPO/RTO (PENDING)"]
    DR002["DR-002: Production RPO/RTO (PENDING)"]
    LEG002["LEG-002: Consent & DPAs (PENDING)"]
    AI002["AI-002: Dataset Provenance & Budget (PENDING)"]
    AI003["AI-003: GPU Training Budget (PENDING)"]
    PILOT001["PILOT-001: Geography & Partner (PENDING)"]
    PILOT002["PILOT-002: Participant Limits (PENDING)"]
    PILOT003["PILOT-003: Pilot Authorization (DENIED / PENDING)"]
    GA["v1.0.0 GA Release (NO-GO)"]

    LEG001 --> DR003
    LEG001 --> LEG002
    LEG001 --> INF001
    LEG001 --> AI002

    INF001 --> DR001
    INF001 --> DR003
    INF001 --> AI002
    INF001 --> LEG002

    DR004 --> DR001
    DR005 --> DR001
    DR005 --> DR003
    DR005 --> DR002
    DR003 --> DR001
    DR001 --> DR002

    AI001 --> AI004
    AI001 --> PILOT001
    AI001 --> AI002
    AI004 --> AI002
    AI004 --> PILOT002
    AI002 --> AI003

    PILOT001 --> LEG002
    PILOT001 --> PILOT002

    SEC001 --> PILOT003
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

    PILOT003 --> GA
    DR002 --> GA
    AI002 --> GA
    AI003 --> GA
```

---

## 2. Six-Track Non-Linear Classification

| Track | Decisions Included | Operational Meaning |
| --- | --- | --- |
| **1. Can be reviewed/prepared in parallel right now** | `SEC-001`, `INF-001`, `DR-001`, `DR-004`, `DR-005`, `AI-001`, `AI-004`, `LEG-001` | Zero blocking predecessor decisions; owner can evaluate independently and authorize next steps. |
| **2. Requires external live/empirical evidence** | `INF-001` (live S3 smoke), `DR-001` (off-host drill), `DR-002` (prod-scale PITR/failover), `DR-004` (live Redis 7 AOF restart), `PILOT-001` (live LGA safety/connectivity/coop survey) | Cannot close solely via repo docs or local SQLite/mocks. |
| **3. Requires qualified legal or agronomic expert review** | `LEG-001`, `LEG-002`, `DR-003` (retention vs erasure memo), `AI-004`, `AI-001` (class confirmation), `AI-002` (copyright/license audit) | Engineering must **not** self-certify legal compliance or agronomic validity. |
| **4. Requires explicit owner budget approval** | `INF-001`, `DR-001`/`DR-002`/`DR-003`, `DR-004`, `DR-005` (if SRE contracted), `AI-002`, `AI-003`, `AI-004`, `LEG-001`/`LEG-002`, `PILOT-001`/`PILOT-002` | Zero spend authorized without written budget cap. |
| **5. Blocks Controlled Pilot (`PILOT-003`)** | `SEC-001`, `INF-001`, `DR-001`, `DR-003`, `DR-004`, `DR-005`, `AI-001`, `AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`, `PILOT-002` *(12 upstream + `PILOT-003` itself)* | Note: `AI-002` & `AI-003` do **not** block a human-in-the-loop pilot (`CropVision = NOT_TRAINED`). |
| **6. Blocks Production `v1.0.0 GA`** | **All 16 decisions** (specifically adds `DR-002`, `AI-002`, and `AI-003` for production resilience & validated AI claims) | Controlled pilot success never automatically approves `v1.0.0 GA`. |
