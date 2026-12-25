# Phase 23 — Pilot Blocker-Count Reconciliation

**Project:** GEOBAL INTELLIGENCE
**Phase:** 23 — Section 4 Discrepancy Resolution
**Date:** `2026-12-25`

---

## 1. Discrepancy Investigated

Phase 22 Track B9 stated: *"All 12 pilot-blocking decisions + `PILOT-003` remain unapproved; `DR-002`, `AI-002`, and `AI-003` additionally block `v1.0.0 GA`."* This must be reconciled strictly against the authoritative 16-decision [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md) and 17-gate [PILOT_AUTHORIZATION_MATRIX.md](../phase19/PILOT_AUTHORIZATION_MATRIX.md).

## 2. Exact Partition (Zero Double Counting)

| Classification Bucket | Count | Decision IDs | Blocks Controlled Pilot? | Blocks `v1.0.0 GA`? |
| --- | --- | --- | --- | --- |
| **1. Direct upstream controlled-pilot blockers** | **`12`** | `SEC-001`, `INF-001`, `DR-001`, `DR-003`, `DR-004`, `DR-005`, `AI-001`, `AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`, `PILOT-002` | **Yes** | **Yes** |
| **2. Operational controlled-pilot authorization gate** *(counted separately)* | **`1`** | `PILOT-003` | **Yes** (final Go/No-Go) | **Yes** |
| **3. Conditional / indirect pilot dependencies** *(AI-track only for pilot)* | **`2`** | `AI-002`, `AI-003` | **No** *(if human-in-the-loop pilot with `CropVision = NOT_TRAINED`)* — **see caveat below** | **Yes** |
| **4. Strictly GA-only blocker** | **`1`** | `DR-002` | **No** (`No (GA only)`) | **Yes** |
| **Total unique authoritative owner decisions** | **`16`** | **`12 + 1 + 2 + 1 = 16`** | **`13` Yes** (`12` + `PILOT-003`) | **`16` Yes** |

## 3. Answers to the 8 Required Reconciliation Questions

1. **Total owner decisions:** **`16`** unique decisions.
2. **Direct upstream controlled-pilot blockers:** **`12`**.
3. **Indirect / conditional controlled-pilot dependencies:** **`2`** (`AI-002`, `AI-003` — required only if a trained AI model is enabled during pilot).
4. **Strictly GA-only blockers:** **`1`** (`DR-002`).
5. **Shared pilot + GA blockers:** **`13`** (`12` upstream + `PILOT-003`).
6. **Operational authorization gates:** **`1`** decision (`PILOT-003`), backed by **`17` hard operational gates** in `PILOT_AUTHORIZATION_MATRIX.md` (which also include non-decision technical gates such as physical Android PWA QA, staging load test, live PG 16/Redis 7 drills, and live external API smoke tests).
7. **Is `PILOT-003` counted separately?** **Yes** — that explains the exact B9 wording `"12 pilot-blocking decisions + PILOT-003"` (`12 + 1 = 13`).
8. **Is any blocker counted twice?** **No** (`12 + 1 + 2 + 1 = 16` mutually exclusive sets).

## 4. Subtle Register Tension Flagged (`UNRESOLVED` Policy Note)

In [PILOT_AUTHORIZATION_MATRIX.md](../phase19/PILOT_AUTHORIZATION_MATRIX.md), **Hard Gate 11** (`Approved dataset and external API licensing`) references **`AI-002 / Legal`**. Even if ML dataset acquisition (`AI-002`) is deferred for a human-in-the-loop pilot, **Open-Meteo and Copernicus commercial/attribution terms** still require legal clearance before live external weather/satellite API calls are enabled for pilot farmers. **Resolution recommended during `LEG-001` review:** track external weather/satellite API licensing cleanly under `LEG-001` (or split Gate 11 into Gate 11a API terms vs Gate 11b ML dataset terms) without altering `OWNER_DECISION_REGISTER.md` prematurely.

---

## Phase 23.1 Post-Deliberation Addendum (`2026-12-25`)

- All 8 review-ready decisions recorded as `APPROVE_WITH_CONDITIONS` (**planning only**; `$0 — no spend authorized`).
- **Operational blockers removed by this session:** **`0`**. All `12` direct upstream pilot blockers + `PILOT-003` + `AI-002` + `AI-003` + `DR-002` remain **`OPEN`** (`16/16`). See [PHASE_23_1_BLOCKER_STATUS_RECONCILIATION.md](./PHASE_23_1_BLOCKER_STATUS_RECONCILIATION.md).
