# Phase 22 Track B8 — AI and Pilot Owner Decision Packages

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.8
**Date:** `2026-12-25`
**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md) *(this document supplements the 5 B8 decision records without duplicating or altering any approval status).*

> **Governance Rule:** **ALL 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION` (`0` approved).** Recommendations below are advisory engineering inputs only — never approvals.

---

## 1. Decision Package — `AI-001` (Initial Crop & Disease-Class Scope)

1. **Decision required:** Approve the initial controlled-pilot AI mode and candidate crop/disease shortlist for expert confirmation (`AI-004`).
2. **Why the decision matters:** Prevents premature multi-crop sprawl and protects farmers from unvalidated automated diagnosis claims (`CropVision` is currently `NOT_TRAINED`).
3. **Available evidence:** [INITIAL_CROP_AND_DISEASE_SCOPE.md](./INITIAL_CROP_AND_DISEASE_SCOPE.md), [AI_PILOT_READINESS_PLAN.md](../phase18/AI_PILOT_READINESS_PLAN.md), verified `NOT_TRAINED` backend/UI defaults.
4. **Missing evidence:** Zero cleared datasets (Group B = `0`), zero expert-labeled field images (Group C = `0`), no NARS taxonomy confirmation.
5. **Options:** (1) Human-in-the-loop operational pilot first (`0` automated AI classes) + Maize-first narrow ML track later; (2) Maize-only narrow track immediately after data clearance; (3) Simultaneous 3-crop AI track (Maize, Rice, Sorghum).
6. **Benefits & risks:** Option 1 minimizes false-confidence harm and avoids wasted GPU spend; defers automated diagnosis headline. Option 3 maximizes breadth but carries severe Sorghum/Rice data scarcity and high lookalike/OOD failure risk.
7. **Dependencies:** Upstream for `AI-002`, `AI-004`, `PILOT-001`; coordinated with `PILOT-002`.
8. **Recommended decision:** **Option 1** — launch initial controlled pilot in **human-in-the-loop mode (`CropVision = NOT_TRAINED`)**, prioritizing **Maize** (`healthy`, `fall_armyworm_damage`, `northern_leaf_blight`, `maize_streak_virus`, `unknown_or_ood`) as the first candidate ML track once consented data exists.
9. **Conditions that must be met:** Written NARS/agronomist confirmation of final class definitions and lookalike exclusions (`AI-004`) before any dataset acquisition.
10. **Explicit owner approval field:** `OWNER SIGNATURE / DATE: _______________________ (PENDING / UNSIGNED)`
11. **Decision status:** **`PENDING_OWNER_DECISION`**

---

## 2. Decision Package — `AI-002` (Dataset Provenance, Licensing & Acquisition Budget)

1. **Decision required:** Approve dataset licensing clearance rules, commercial-use legal gate, storage destination, and acquisition/annotation budget cap.
2. **Why the decision matters:** Zero datasets exist in the repository (`0 B`). Training on unverified public mirrors (`PlantVillage` mirror variance, `PlantDoc` web-scraped third-party copyrights) creates severe legal and domain-shift risks.
3. **Available evidence:** [DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md](./DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md) (12-item acceptance checklist), `ml/datasets/splitting.py` (exact SHA-256 + grouped-split enforcement added in B8), `ml/training/train_cropvision.py` (blocks `license_verified=False`).
4. **Missing evidence:** Canonical archive checksums/counts, counsel copyright memo on candidate public datasets, field-collection logistics quotes, annotation stipends, `INF-001` storage cost.
5. **Options:** (1) Defer dataset acquisition until human-in-the-loop pilot validates image quality, then fund consented Nigeria field collection; (2) Fund immediate legal audit of canonical `CC BY 4.0` public releases for pre-training/benchmarking only; (3) Combined pre-audit + pilot field collection budget ceiling.
6. **Benefits & risks:** Option 1 guarantees Nigerian smallholder domain fidelity and clean consent chain; takes longer. Public-only datasets exhibit severe lab-to-field domain shift and copyright risk.
7. **Dependencies:** Requires `AI-001`, `AI-004`, `INF-001`, `LEG-001`, `LEG-002`; gates `AI-003`.
8. **Recommended decision:** **Option 1** (defer bulk acquisition/spend until `LEG-001`/`LEG-002` & `AI-004` are approved), paired with enforcing the 12-item checklist before any dataset enters storage.
9. **Conditions that must be met:** Written license clearance, zero `is_simulated=True` contamination, private encrypted storage (`INF-001`), and owner budget ceiling.
10. **Explicit owner approval field:** `OWNER SIGNATURE / DATE: _______________________ (PENDING / UNSIGNED)`
11. **Decision status:** **`PENDING_OWNER_DECISION`**

---

## 3. Decision Package — `AI-004` (Agricultural Expert Validation Engagement)

1. **Decision required:** Authorize outreach, NDA/review packets, qualification verification, and honoraria/budget for certified Nigerian agronomists / plant pathologists / NARS partners.
2. **Why the decision matters:** All draft agronomic calendars (`seed.py`), height envelopes (`crop_growth.py`), 6-pest rules (`pest_risk.py`), 12 KB articles (`agro_advisor.py`), and candidate disease taxonomies remain **`DRAFT_PENDING_NARS_VALIDATION`**.
3. **Available evidence:** [AGRICULTURAL_VALIDATION_FRAMEWORK.md](./AGRICULTURAL_VALIDATION_FRAMEWORK.md) (5-role matrix & qualification criteria), [EXPERT_VALIDATION_CHECKLIST.md](../research/EXPERT_VALIDATION_CHECKLIST.md), [AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md](../phase17_2/AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md).
4. **Missing evidence:** Verified expert CVs/credentials, COI disclosures, honoraria quotations, institutional MOUs, native-speaker review quotes (`ha`/`yo`/`ig`/`fr`), inter-rater kappa results.
5. **Options:** (1) Engage independent certified Nigerian agronomists (dual review) for pilot advisory safety; (2) Pursue formal NARS institutional partnership (IAR / NCRI / IITA domain scope); (3) Phased — independent agronomists for Wave 1 pilot review + NARS partnership for GA model validation.
6. **Benefits & risks:** Option 3 balances turnaround speed with institutional rigor; requires clear scope boundaries and modest staged budget. No outreach has been executed.
7. **Dependencies:** Blocks `AI-001` final class sign-off, `AI-002` ground-truth labeling, `PILOT-003` Gate 12, and all `PRODUCTION` model promotions.
8. **Recommended decision:** **Option 3** (phased independent dual-agronomist review first, followed by formal NARS partnership).
9. **Conditions that must be met:** Verified credentials + COI disclosure + signed confidentiality/review agreement + zero unverified chemical-dosage sign-off rule.
10. **Explicit owner approval field:** `OWNER SIGNATURE / DATE: _______________________ (PENDING / UNSIGNED)`
11. **Decision status:** **`PENDING_OWNER_DECISION`**

---

## 4. Decision Package — `PILOT-001` (Pilot Geography & Partner Selection)

1. **Decision required:** Select target Nigerian state/LGA corridor and authorize due-diligence/MoU discussions with one vetted agricultural cooperative partner.
2. **Why the decision matters:** Determines agroecological crop alignment, seasonal planting window, rural connectivity, local languages (`LEG-002`), extension staffing, and participant safety obligations.
3. **Available evidence:** [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](./NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md) (3-corridor comparison matrix: Kaduna/Kano, Niger/Nasarawa, Oyo/Ogun; public mandates for IAR, NCRI, IITA — zero partnerships claimed).
4. **Missing evidence:** Live LGA-level security/road-access screening, rural 2G/3G signal survey, cooperative legal due diligence, Android device baseline, planting-date alignment.
5. **Options:** (1) Single-state, single-cooperative controlled corridor aligned with Wave 1 anchor crop; (2) Multi-state 2–3 zone pilot (broader generalization, higher operational/safety/translation cost).
6. **Benefits & risks:** Option 1 limits operational risk and logistics cost while exposing regional overrepresentation risk (must be disclosed and mitigated in Wave 2).
7. **Dependencies:** Informed by `AI-001`; drives `LEG-002` languages/DPAs and `PILOT-002` field support logistics; blocks `PILOT-003` Gate 15.
8. **Recommended decision:** **Option 1** — authorize non-binding site/safety/connectivity due diligence on one candidate corridor aligned with the chosen `AI-001` crop before committing to an MoU.
9. **Conditions that must be met:** Live LGA safety clearance, cooperative governance verification, signed non-coercive MoU, and localized consent/language readiness (`LEG-002`).
10. **Explicit owner approval field:** `OWNER SIGNATURE / DATE: _______________________ (PENDING / UNSIGNED)`
11. **Decision status:** **`PENDING_OWNER_DECISION`**

---

## 5. Decision Package — `PILOT-002` (Pilot Participant Limits & Rollback Triggers)

1. **Decision required:** Approve hard numeric caps on pilot farmers, extension officers, agronomists, fields, daily upload/storage volume, and mandatory pause/rollback triggers.
2. **Why the decision matters:** Caps blast radius, human agronomist review backlog, cloud storage spend (`INF-001`), and staging load-test targets.
3. **Available evidence:** [FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md](./FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md) (Stages 0–4), [PILOT_MEASUREMENT_FRAMEWORK.md](./PILOT_MEASUREMENT_FRAMEWORK.md), [NIGERIA_CONTROLLED_PILOT_PLAN.md](../phase18/NIGERIA_CONTROLLED_PILOT_PLAN.md).
4. **Missing evidence:** Agronomist hourly review capacity quote, cooperative membership roster size, approved `INF-001` storage quota, staging load-test results at chosen scale.
5. **Options:** (1) Tight controlled cohort (`<= 50` farmers, `<= 5` extension officers, `<= 2` agronomists, `<= 100` fields — discussion anchor, **not approved**); (2) Medium cohort (`100–250` farmers).
6. **Benefits & risks:** Option 1 keeps manual triage feasible and exposure bounded; smaller statistical sample for subgroup ML evaluation.
7. **Dependencies:** Depends on `PILOT-001`, `AI-004`, `DR-001`–`DR-005`, `INF-001`; feeds `PILOT-003`.
8. **Recommended decision:** **Option 1** with written pause/rollback thresholds mirrored into monitoring alerts before onboarding.
9. **Conditions that must be met:** Agreed numeric caps + written SLA for `ExpertReview` + verified rollback switch (`MODEL_UNAVAILABLE` / onboarding pause).
10. **Explicit owner approval field:** `OWNER SIGNATURE / DATE: _______________________ (PENDING / UNSIGNED)`
11. **Decision status:** **`PENDING_OWNER_DECISION`**

---

## 6. Cross-Decision Dependency Map (All 16 Register Decisions)

| Decision ID | Relationship to Phase 22 Track B8 | Current Status |
| --- | --- | --- |
| **`AI-001`**, **`AI-002`**, **`AI-004`**, **`PILOT-001`**, **`PILOT-002`** | Directly packaged above (Sections 1–5) | `PENDING_OWNER_DECISION` |
| **`AI-003`** (GPU training budget) | Blocked downstream of `AI-001`, `AI-002`, and `AI-004` (never spend before cleared dataset exists) | `PENDING_OWNER_DECISION` |
| **`PILOT-003`** (Final pilot Go/No-Go) | Final hard gate requiring all preceding decisions + Gates 1–16 `PASS` | `PENDING_OWNER_DECISION` |
| **`LEG-001`** (NDPA 2023 / GDPR counsel) | Gates real data, dataset licensing (`AI-002`), research ethics/IRB, age-gating, and `ADR-002` retention | `PENDING_OWNER_DECISION` |
| **`LEG-002`** (Consent forms & DPAs) | Gates all farmer onboarding, cooperative MoUs, image usage rights, and ML opt-in | `PENDING_OWNER_DECISION` |
| **`SEC-001`** (Pillow `GHSA-rr9w-vmjp-9cg9`) | Unfixed upstream in `pillow==13.0.0`; image uploads (`media.py`, `quality.py`) depend on risk acceptance or patch | `PENDING_OWNER_DECISION` |
| **`INF-001`** (Object storage provider) | Gates dataset storage (`AI-002`), live pilot media storage, Compose MinIO replacement, and off-host backups | `PENDING_OWNER_DECISION` |
| **`DR-001`–`DR-005`** (RPO/RTO, retention, Redis durability, ownership) | Gates `PILOT-003` reliability, `ADR-002` erasure tombstone retention (`DR-003`), worker queue durability (`DR-004`), and Incident Commander / rollback authority (`DR-005`) | `PENDING_OWNER_DECISION` |
