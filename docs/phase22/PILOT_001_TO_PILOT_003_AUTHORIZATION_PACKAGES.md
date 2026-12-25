# Decision Packages — `PILOT-001` Through `PILOT-003`: Geography, Capacity & Authorization

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.7
**Date:** `2026-12-25`

> **Hard Non-Launch Rule:** **Zero sites visited, zero cooperatives contacted, zero farmers recruited, zero deployment authorized.** `PILOT = BLOCKED`, `CONTROLLED PILOT AUTHORIZATION = DENIED`, `v1.0.0 GA = NO-GO`.

---

## Package 1 — `PILOT-001`: Pilot Geography & Partner Selection

1. **Decision statement:** Authorize non-binding site/safety/connectivity due diligence on **one** candidate Nigerian corridor and partner cooperative MoU negotiation. **Does NOT select a final pilot geography.**
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_EVIDENCE` — no live LGA security screening, connectivity survey, or cooperative due diligence exists)*.
3. **Evidence:** [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](./NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md) (`EXTERNAL_DOCUMENTED` public AEZ & IAR/NCRI/IITA mandate background only — **zero partnerships**).
4. **Missing evidence:** **Current authoritative LGA-level security/travel screening** (*never infer from old docs*), rural 2G/3G signal survey, Android device baseline, planting-calendar match, cooperative legal registration & non-coercion due diligence.
5. **Options — 3 Candidate Corridors (9 Criteria Summary; No Selection Made):**

| Criterion | **Kaduna / Kano** | **Niger / Nasarawa** | **Oyo / Ogun** |
| --- | --- | --- | --- |
| Agroecological relevance | Northern Guinea + Sudan Savanna | Southern Guinea + *Fadama* wetlands | Derived Savanna + Humid Forest edge |
| Target crop concentration | Maize & Sorghum (high) | Rice & Maize (high) | Maize (bimodal) & Rice pockets |
| Research capacity *(mandate only)* | IAR (Zaria), IITA (Kano) | NCRI (Badeggi) | IITA (Ibadan), universities |
| Extension accessibility | Verify state ADP/coop locally | Verify state ADP/coop locally | Verify state ADP/coop locally |
| Security & logistics | **Live LGA check mandatory** | **Flooding + live LGA check mandatory** | **Live LGA check mandatory** |
| Connectivity | Rural survey required | Rural/*fadama* survey required | Rural survey required |
| Language fit vs draft KB | **Hausa** / EN *(Pidgin missing)* | EN / Hausa / Nupe / Gbagyi *(translation gaps!)* | **Yoruba** / EN *(Pidgin missing)* |
| Seasonal conditions | Unimodal wet + Harmattan | Unimodal + dry-season *fadama* | Bimodal (high cloud cover) |
| Partnership feasibility | Zero outreach executed | Zero outreach executed | Zero outreach executed |

6. **Benefits:** Narrow single-corridor pilot minimizes cost & logistics complexity while exposing regional bias (Plan Wave 2 in contrasting zone).
7. **Risks:** Selecting a site solely because a crop grows there risks safety incidents, off-season failure, unlocalized languages, or poor connectivity.
8. **Costs / resource categories:** Site survey travel, cooperative onboarding, training materials, connectivity/airtime support (`COST_NOT_VERIFIED`).
9. **Dependencies:** Informed by `AI-001` (anchor crop); drives `LEG-002` (local languages/DPA) and `PILOT-002` logistics; blocks `PILOT-003` (Gate 15).
10. **Reversibility:** High prior to MoU execution.
11. **Recommended option:** Authorize **non-binding evidence gathering** for one corridor matching chosen `AI-001` crop before signing any MoU.
12. **Conditions:** Current authoritative safety clearance, non-coercive cooperative MoU, localized consent/language readiness.
13. **Owner approval field:** `OWNER SIGNATURE / CORRIDOR DUE-DILIGENCE AUTH: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](./NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 2 — `PILOT-002`: Pilot Participant Limits & Capacity Model

1. **Decision statement:** Approve hard numeric caps on pilot participants, farms, extension staff, review capacity, daily uploads, and pause/rollback triggers. **No limit is invented or approved here.**
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_DEPENDENCY` — depends on `PILOT-001`, `AI-004` reviewer hours, and `INF-001` storage quotas)*.
3. **Evidence:** [FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md](./FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md), [PILOT_MEASUREMENT_FRAMEWORK.md](./PILOT_MEASUREMENT_FRAMEWORK.md).
4. **Missing evidence:** Agreed agronomist review hours/week, cooperative roster size, budget for support desk, staging load-test sizing (`scripts/load_test.py`).
5. **Options — `PROPOSED` Capacity Model Scenarios *(Illustrative Calculations Only — NOT Approved)*:**

| Parameter | **Scenario A — Micro Dry-Run** | **Scenario B — Tight Controlled Pilot** | **Scenario C — Moderate Cohort** |
| --- | --- | --- | --- |
| Farmers (`PROPOSED`) | `10–20` | `25–50` | `100–250` |
| Farms / Fields (assume `~2` fields/farmer) | `20–40` | `50–100` | `200–500` |
| Extension officers (target `~1:10`–`1:25`) | `1–2` | `2–5` | `5–10` |
| Est. weekly cases (assume `~1–2` obs/farmer/wk) | `10–40` | `25–100` | `100–500` |
| Agronomist review load (assume `~3 min/case` review + notes) | `~0.5–2 hrs/wk` | `~1.25–5 hrs/wk` | **`~5–25 hrs/wk`** *(backlog risk!)* |
| Support / complaint / incident handling | Single facilitator | Shared desk + backup | Dedicated shift roster (`DR-005`) |
| Connectivity & device QA | All devices pre-checked | Sampled budget Android | Wide uncontrolled device variance |

6. **Benefits:** Scenario A/B keep manual `ExpertReview` SLAs achievable and limit privacy/storage blast radius.
7. **Risks:** Over-enrolling farmers collapses agronomist triage queues, leaving urgent cases unanswered and destroying farmer trust.
8. **Costs / resource categories:** Extension stipends, agronomist review hours, support line, cloud storage/bandwidth (`COST_NOT_VERIFIED`).
9. **Dependencies:** **`PILOT-001`**, **`AI-004`**, **`DR-001`–`DR-005`**, **`INF-001`**; feeds **`PILOT-003`**.
10. **Reversibility:** High (expand cohort only after Stage 3 audit).
11. **Recommended option:** Start with **Scenario A** (internal/extension Stage 2), then **Scenario B** max cap (`<= 50` farmers) only after SLAs prove sustainable.
12. **Conditions:** Written pause/rollback triggers configured in monitoring alerts before onboarding.
13. **Owner approval field:** `OWNER SIGNATURE / NUMERIC CAPS & TRIGGERS: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md](./FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md); Status: **`PENDING_OWNER_DECISION`**.

---

## Package 3 — `PILOT-003`: Explicit Deployment & Pilot Authorization

1. **Decision statement:** Final Go/No-Go owner authorization to deploy and launch a bounded controlled pilot. **Current mandatory determination: `NO-GO / HOLD / DENIED`.**
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_DEPENDENCY` — 17/17 launch prerequisites open/unverified)*.
3. **Evidence:** [PILOT_AUTHORIZATION_MATRIX.md](../phase19/PILOT_AUTHORIZATION_MATRIX.md), [V1_GO_NO_GO_CHECKLIST.md](../releases/V1_GO_NO_GO_CHECKLIST.md).
4. **Missing evidence (17-Item Mandatory Go/No-Go Authorization Matrix):**

| # | Required Authorization Criterion | Linked Decision / Artifact | Current Status |
| --- | --- | --- | --- |
| 1 | Qualified agricultural review signed off | `AI-004` | `BLOCKED` |
| 2 | Approved & license-cleared datasets *(if AI track enabled)* | `AI-002` | `BLOCKED` *(0 datasets)* |
| 3 | Independent model evaluation *(if AI track enabled)* | `AI-003` / B8 protocol | `BLOCKED` *(`NOT_TRAINED`)* |
| 4 | Legal & privacy review / DPIA | `LEG-001` | `BLOCKED` |
| 5 | Consent table, notices, DPAs, age-gate & grievance flow | `LEG-002` | `BLOCKED` |
| 6 | Object storage provider approved & live smoke-tested | `INF-001` | `BLOCKED` |
| 7 | Off-host encrypted backup live (`off_host_uploaded: true`) | `INF-001`, `DR-003` | `BLOCKED` |
| 8 | Isolated PG 16 restore + `ADR-002` erasure replay drill | `DR-001`, `DR-003` | `NOT_VERIFIED` *(prod-scale / ADR-002)* |
| 9 | Redis durability & eviction/TLS decision + live restart test | `DR-004` | `BLOCKED` |
| 10 | Security remediation / Pillow `SEC-001` + fresh CI run | `SEC-001` | `BLOCKED` |
| 11 | Production monitoring & alert thresholds active | B5/B8 metrics | `NOT_VERIFIED` |
| 12 | Named operational ownership & key custody | `DR-005` | `BLOCKED` |
| 13 | Tested incident response & rollback (`MODEL_UNAVAILABLE`) | `RECOVERY_RUNBOOKS.md` | `CONDITIONALLY_VERIFIED` *(tabletop only)* |
| 14 | Physical Android Chrome PWA QA (`360×740`, 2G/3G offline) | B8/Phase 18 plan | `NOT_VERIFIED` |
| 15 | Farmer safeguards, MoU & language readiness | `PILOT-001`, `LEG-002` | `BLOCKED` |
| 16 | Participant support desk & escalation roster staffed | `PILOT-002`, `DR-005` | `BLOCKED` |
| 17 | Explicit signed owner Go/No-Go authorization | **`PILOT-003`** | **`DENIED / PENDING`** |

5. **Options:** (1) **`HOLD / NO-GO`** (current mandatory state); (2) **`GO — AUTHORIZE CONTROLLED PILOT`** (eligible *only* when all applicable items 1–16 pass).
6. **Benefits / Risks:** Holding avoids premature real-world harm, privacy breaches, and data loss; launching early violates project governance.
7. **Costs / resource categories:** Activates live hosting, monitoring, backup, support, and field-operations spend (`COST_NOT_VERIFIED`).
8. **Dependencies:** Requires **all** pilot-blocking decisions (`SEC-001`, `INF-001`, `DR-001`, `DR-003`–`DR-005`, `AI-001`, `AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`, `PILOT-002`).
9. **Reversibility:** Pause/rollback switches must remain verified and executable at any time.
10. **Recommended option:** **`HOLD / NO-GO`** until items 1–16 close with verifiable evidence.
11. **Conditions:** Fresh green GitHub Actions CI on target release commit + written sign-off referencing completed evidence for items 1–16.
12. **Owner approval field:** `OWNER FINAL PILOT GO/NO-GO SIGNATURE: _______________________ (DENIED / PENDING)`
13. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
14. **Decision evidence reference:** [PILOT_AUTHORIZATION_MATRIX.md](../phase19/PILOT_AUTHORIZATION_MATRIX.md); Status: **`PENDING_OWNER_DECISION`** (**`DENIED`**).
15. **Governance note:** Passing CI or finishing B9 documentation **never** authorizes deployment or pilot launch.
