# Phase 23 — Owner Decision Session Guide

**Project:** GEOBAL INTELLIGENCE
**Phase:** 23 — Preparation Stage
**Date:** `2026-12-25`
**Session State:** **`PREPARED — AWAITING OWNER DELIBERATION (STOPPED AT LEG-001)`**

---

## 1. Session Governance Rules

1. **One decision at a time:** The owner reviews and responds to each decision individually. Approving one decision **never** approves another.
2. **Five supported outcomes:**
   - `APPROVE` — Owner explicitly approves a named option without open prerequisites.
   - `APPROVE_WITH_CONDITIONS` — Owner approves a named option subject to explicit conditions; **dependent execution remains blocked until every condition is satisfied and verified.**
   - `REJECT` — Owner explicitly declines the proposal / option.
   - `DEFER` — Owner postpones the decision to a future date/phase.
   - `REQUEST_MORE_EVIDENCE` — Owner pauses decision pending specified missing evidence.
3. **15 mandatory fields per recorded owner decision:** Decision ID, Selected option, Explicit owner response, Decision outcome, Approved scope, Conditions, Rationale, Budget limit (if applicable), Effective date, Expiry or review date (if applicable), Accountable owner, Execution permissions, Explicit exclusions, Required prerequisites, Evidence references.
4. **No fabrication & ambiguity hold:** Never fabricate signatures, names, timestamps, or approvals. If an owner reply is ambiguous, request clarification before recording any approval.
5. **No automatic execution:** Even after a decision is recorded, execution permissions derive strictly from [PHASE_23_CONTROLLED_AUTHORIZATION_MATRIX.md](./PHASE_23_CONTROLLED_AUTHORIZATION_MATRIX.md) — separate explicit approval is required for spending, outreach, account creation, push, deployment, and pilot launch.

## 2. Proposed 8-Decision Review Sequence

*(Only the 8 `READY_FOR_OWNER_REVIEW` decisions are scheduled in Session 1; the other 8 remain blocked on external review, live evidence, or upstream dependencies.)*

| Order | Decision ID | Brief Document | Why This Order |
| --- | --- | --- | --- |
| **1** | **`LEG-001`** | [PHASE_23_LEG_001_DECISION_BRIEF.md](./PHASE_23_LEG_001_DECISION_BRIEF.md) | Unblocks `DR-003`, `LEG-002`, `AI-002`, and constrains `INF-001` residency |
| **2** | **`INF-001`** | [PHASE_23_INF_001_DECISION_BRIEF.md](./PHASE_23_INF_001_DECISION_BRIEF.md) | Unblocks live S3 smoke tests, off-host backups, `DR-001`, and Compose fix |
| **3** | **`SEC-001`** | [PHASE_23_SEC_001_DECISION_BRIEF.md](./PHASE_23_SEC_001_DECISION_BRIEF.md) | Resolves deployment hold on unfixed `pillow==13.0.0` advisory |
| **4** | **`AI-004`** | [PHASE_23_AI_004_DECISION_BRIEF.md](./PHASE_23_AI_004_DECISION_BRIEF.md) | Unblocks agronomic validation & NARS/expert outreach planning |
| **5** | **`DR-001`** | [PHASE_23_DR_001_DECISION_BRIEF.md](./PHASE_23_DR_001_DECISION_BRIEF.md) | Sets proposed pilot RPO/RTO target for live restore drills |
| **6** | **`DR-004`** | [PHASE_23_DR_004_DECISION_BRIEF.md](./PHASE_23_DR_004_DECISION_BRIEF.md) | Defines Redis persistence/eviction/outbox approach |
| **7** | **`DR-005`** | [PHASE_23_DR_005_DECISION_BRIEF.md](./PHASE_23_DR_005_DECISION_BRIEF.md) | Establishes accountable recovery RACI & key-custody separation |
| **8** | **`AI-001`** | [PHASE_23_AI_001_DECISION_BRIEF.md](./PHASE_23_AI_001_DECISION_BRIEF.md) | Confirms pilot operating mode (`human-in-the-loop`) & crop shortlist |

## 3. Mandatory Stop Gate

Preparation stops after presenting **Decision #1 (`LEG-001`)**. Post-deliberation documents (`PHASE_23_OWNER_DECISION_SESSION_RECORD.md`, `PHASE_23_READINESS_REASSESSMENT.md`, `PHASE_23_CLOSURE_REPORT.md`) are **not** created until actual owner responses are received.
