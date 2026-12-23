# Controlled Nigeria Agricultural Pilot Plan

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 18 — Workstream E
**Date:** 2026-12-23
**Status:** **PLAN ONLY — NO PILOT LAUNCHED, NO FARMERS/INSTITUTIONS CONTACTED, NO EXTERNAL ACCOUNTS CREATED**
**Cross-References:** `docs/releases/PILOT_DEPLOYMENT_PLAN.md`, `docs/research/FARMER_FIELD_VALIDATION_PROTOCOL.md`.

---

## 1. Pilot Scope & Stakeholder Architecture

**Model:** Invite-only, **human-in-the-loop** controlled pilot (CropVision runs strictly as **`NOT_TRAINED`** at launch; disease confirmations are made by qualified agronomists/extension officers).
**Illustrative Footprint *(subject to partner MoU)*:** 1–2 partner cooperatives across Nigeria (e.g., Northern Maize/Sorghum belt + Rice corridor), capped cohort size, explicit opt-in consent.

| Role | RBAC Role (`services/api`) | Primary Pilot Responsibilities |
| --- | --- | --- |
| **Smallholder Farmers** | `FARMER` | Register farms/fields, log planting cycles, submit crop photos offline/online, receive agronomist-reviewed guidance |
| **Extension Officers** | `EXTENSION_OFFICER` | Assist onboarding, verify field boundaries & image quality, triage escalated advisory cases |
| **Agronomists** | `AGRONOMIST` | Review submitted cases, assign confirmed/differential labels (building future field dataset), validate draft KB articles |
| **Cooperatives** | `FARM_MANAGER` / `ORGANIZATION_ADMIN` | Manage org-isolated memberships, monitor aggregate field health, coordinate consent & feedback |
| **Institutional Observers** | `RESEARCHER` / `COUNTRY_ADMIN` (via `DataAccessGrant`) | View strictly `k=10` anonymized, `0.5°` coarse-grid indicators & zero-PII reports only |

---

## 2. Evaluation of All 12 Operational Pillars

| # | Pillar | Implemented Capability | Pre-Pilot Gap / Action Required |
| --- | --- | --- | --- |
| 1 | **Farmer onboarding** | `/api/v1/auth/register`, RBAC, mobile-first `apps/farmer-web` | Facilitator onboarding guide & invite-only gating |
| 2 | **Farm & field registration** | PostGIS polygons, geodesic area, RDP simplification, org isolation | Live GPS accuracy test on budget Android phones |
| 3 | **Crop & planting records** | `crops`, `crop_cycles`, `crop_calendars`, `growth_records` | Regional NARS calibration of draft calendars |
| 4 | **Image submission** | `media.py` JPEG/PNG/WebP + EXIF strip + `quality.py` blur/brightness/glare | Live field test of recapture prompts in harsh sun/shade |
| 5 | **Weather & geospatial context** | Open-Meteo & Sentinel-2 adapters (`ANOMALY_NOT_DISEASE_CONFIRMATION`) | Live Open-Meteo smoke test + Copernicus credentials |
| 6 | **Advisory review** | `AgroAdvisor` 5-locale KB + safety guardrails + escalation alerts | Certified NARS agronomist + native-speaker review (`en`/`ha`/`yo`/`ig`/`fr`) |
| 7 | **Offline data capture** | Service Worker, 5-store IndexedDB, Canvas JPEG compression | Physical Android Chrome PWA QA (`360×740`) & airplane-mode test |
| 8 | **Synchronization** | `Idempotency-Key` replay, `409` conflict UI (`KEEP_SERVER`/`RETRY`/`DISCARD`) | Real 2G/3G intermittent connectivity soak test |
| 9 | **Consent & privacy** | `DELETE /users/me` erasure, `GET /users/me/export`, `k=10` anonymity | Legal-reviewed NDPA 2023 plain-language consent forms (5 languages) |
| 10 | **Auditability** | Immutable `audit_logs`, `request_id` structured JSON logs | Define pilot audit log retention & reviewer access SOP |
| 11 | **Field validation** | Protocol template (`FARMER_FIELD_VALIDATION_PROTOCOL.md`) | Execute cohort & populate real measured metrics (currently zero) |
| 12 | **Feedback collection** | In-app advisory escalation / field report notes | Design structured weekly SMS/extension feedback loop |

---

## 3. Mandatory Pre-Pilot Launch Gates (All Required Before First Farmer Onboards)

1. Owner approves **object storage provider** (Workstream B) and staging S3 bucket passes integration & delete-recovery checks.
2. Owner signs off **temporary Pillow risk acceptance** (`GHSA-rr9w-vmjp-9cg9`, Workstream A).
3. Owner approves **Controlled Pilot RPO/RTO & Redis durability** (Workstream C) and isolated **live PostgreSQL 16 + PostGIS 3.4 `backup.sh`/`restore.sh` drill** passes.
4. Live **Redis 7 Lua rate-limiter** check & **multi-node staging load test** (`scripts/load_test.py`) pass.
5. **Physical Android Chrome PWA QA** (`360×740`, offline reload, compression, `409` conflict resolution) passes.
6. **Legal/NDPA consent forms** (5 languages) approved & partner cooperative **MoU** executed.
7. **Owner explicitly approves staging/pilot deployment** (separate approval from this plan).

---

## 4. Non-Action Confirmation
No farmers, cooperatives, ministries, or NARS institutions have been contacted; no announcements published; no external accounts or infrastructure provisioned.
