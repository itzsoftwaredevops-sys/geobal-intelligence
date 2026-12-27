# Phase 30 — Owner Decision Package (PLANNING ONLY)

> **STATUS:** `PHASE_30_STARTED = FALSE`.  
> This document is a **planning-only decision outline** prepared at the close of Phase 29. It authorizes **zero** spending, infrastructure provisioning, dataset ingestion, model training, tagging, release publication, or pilot launch.

---

## 1. Decision Sequence for the Project Owner

### Step 1 — Authorize Governance & Legal Reviews (Zero/Low-Cost Planning)
- Review and resolve licensing/API commercial terms (`LEG-001`: Apache-2.0 confirmation, SBOM licenses, Open-Meteo/Copernicus/WaPOR terms).
- Commission qualified NDPA/GDPR legal opinion, DPIA, and participant consent framework (`LEG-002`).

### Step 2 — Resolve Security & Infrastructure Selections (`SEC-001`, `INF-001`)
- Evaluate upstream patch availability vs. formally documented compensating controls for Python advisories including Pillow `13.0.0` (`SEC-001`).
- Select cloud host, managed PostgreSQL 16 + PostGIS 3.4, Redis 7, secret manager, TLS/WAF, and S3-compatible object storage provider replacing deprecated MinIO community image tags (`INF-001`).
- Approve pilot budget ceiling (moving beyond current `USD 0.00` engineering ceiling).

### Step 3 — Operational Reliability & Incident Ownership (`DR-001`, `DR-003`, `DR-004`, `DR-005`)
- Designate on-call owner, alerting channels, retention/purge schedule, and off-host encrypted backup target.
- Authorize live staging deployment and realistic multi-GB restore + tabletop incident drills.

### Step 4 — Scientific & Pilot Track Selection (`AI-001`–`AI-004`, `PILOT-001`–`PILOT-003`)
- Choose between **Human-in-the-Loop Pilot** (requires `AI-001`, `AI-004`, no ML training) vs. **AI-Assisted Pilot** (additionally requires `AI-002` dataset licensing and `AI-003` model training/evaluation).
- Authorize NARS/agronomist advisory review (`AI-001`), native `ha`/`yo`/`ig`/`fr` review & manual mobile/a11y testing (`PILOT-002`), and pilot site/cohort (`PILOT-001`).
- Only after Steps 1–4 close: explicitly decide **`PILOT-003`** (currently **`DENIED`**).

### Step 5 — Future `v1.0.0` GA Eligibility Gate (`DR-002`)
- Define GA RTO/RPO, multi-region HA targets, real-load capacity thresholds, external penetration test, and independent billing verification.
- Evaluate **`V1_0_0_RELEASE_ELIGIBLE`** only after all `16/16` blockers have verifiable closure evidence.

## 2. Explicit Non-Authorizations Retained

- Do **not** tag `v0.9.0-rc.1` or `v1.0.0`.
- Do **not** bump `package.json` version from `0.1.0-alpha.1`.
- Do **not** lift `SEC-001` hold or promote any CropVision model.
- Do **not** ingest real farmer data or activate paid third-party services.
