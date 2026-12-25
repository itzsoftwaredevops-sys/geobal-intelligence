# Phase 23 Decision Brief — `LEG-001`: Legal and Privacy Review

**Review Sequence:** **`#1 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `LEG-001`
- **Decision title:** Legal and Privacy Review Planning (NDPA 2023, NDPC, GDPR & Advisory Liability)
- **Executive summary:** Decide whether to authorize **planning** (NOT retention or spend yet) for a qualified Nigerian data-protection and legal review covering 15 statutory/regulatory areas before any non-synthetic data or pilot activity occurs.
- **Business justification:** Unblocks downstream privacy, retention (`DR-003`), consent/DPA (`LEG-002`), hosting residency (`INF-001`), and dataset licensing (`AI-002`) decisions while preventing illegal processing of real farmer data.
- **Current implementation state:** Export v2.0 (`Cache-Control: no-store`) and `DELETE /me` (Redis-outage-safe `PARTIAL_FAILURE`) are implemented locally; **missing:** `consent_records`, withdrawal ledger, DPAs, age-gate, complaint tracker, post-revocation status endpoint, and `ADR-002` replay ledger. **Zero legal compliance is claimed.**
- **Verified technical evidence:** [LEG_001_LEG_002_LEGAL_PRIVACY_REVIEW_PACKAGE.md](../phase22/LEG_001_LEG_002_LEGAL_PRIVACY_REVIEW_PACKAGE.md), [PRIVACY_DATA_INVENTORY.md](../phase22/PRIVACY_DATA_INVENTORY.md) (17 categories / 42 ORM tables), [PHASE_22_B7_CLOSURE_REPORT.md](../phase22/PHASE_22_B7_CLOSURE_REPORT.md).
- **Evidence limitations:** Zero qualified legal opinions obtained; NDPA 2023 / NDPC guidance requires counsel verification; **do NOT assume consent is the appropriate lawful basis for every processing activity**.
- **Dependencies:** Upstream for `DR-003`, `LEG-002`, `INF-001` (residency constraint), `AI-002`, and `PILOT-003` (Gate 13). Also recommended to clarify external Open-Meteo/Copernicus commercial API terms noted in `PILOT_AUTHORIZATION_MATRIX.md` Gate 11.
- **15 Legal/Privacy Areas Requiring Qualified Review:** (1) NDPA 2023 scope, (2) NDPC registration/DPO requirements, (3) lawful basis per activity, (4) controller vs processor roles, (5) privacy notices, (6) DPIA triggers, (7) cross-border transfers, (8) data residency, (9) participant rights, (10) retention windows & backup disclosure, (11) research & AI-training data use, (12) children's data & age safeguards, (13) incident/breach notification obligations, (14) agricultural advisory liability, (15) third-party DPAs.
- **Available alternatives:**
  - **Option A:** Prepare internal legal-readiness materials only and defer external review.
  - **Option B:** Authorize **planning** for qualified Nigerian data-protection and legal review (scope/RFP drafting; actual engagement & fee require separate owner approval + budget cap).
  - **Option C:** Defer the decision entirely.
- **Benefits and disadvantages:** **Option B** prepares an actionable counsel brief without spending money prematurely; **Option A** leaves all external legal gates permanently blocked; **Option C** stalls the entire downstream roadmap.
- **Financial implications:** **\$0** for Option A/B planning only; external law-firm fees require **separate budget authorization** (*no quotation exists*).
- **Security implications:** Aligns breach notification timelines, encryption expectations, and vendor safeguards with statutory rules.
- **Privacy implications:** Determines lawful basis, data minimization, GPS/EXIF sufficiency, backup erasure disclosures, and age-gating.
- **Operational implications:** Defines DPO/escalation duties, cooperative DPA template scope, and Open-Meteo/Copernicus API licensing clearance.
- **Agricultural safety implications:** Evaluates liability boundaries around advisory disclaimers, human review, and unvalidated rules (`DRAFT_PENDING_NARS_VALIDATION`).
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option B** — authorize internal preparation/planning for qualified Nigerian privacy counsel review, with zero external contact or spend until a separate budget/engagement approval is signed.
- **Justification:** Moves critical downstream dependencies (`DR-003`, `LEG-002`, `INF-001`, `AI-002`) forward safely while maintaining strict zero-spend governance.
- **Residual risks:** Regulatory ambiguity remains unresolved until qualified counsel completes written review; launching with real farmer data remains illegal/unacceptable risk.
- **Conditions precedent:** Explicit written owner approval defining whether external law-firm outreach is permitted (default: **NOT permitted** without separate directive) and approved fee ceiling before retention.
- **Required verification gates:** Signed counsel memo + DPIA + lawful-basis matrix + API/DPA review before `LEG-001` can exit `BLOCKED`.
- **Reversibility:** High (planning decision only).
- **Rollback strategy:** Pause/cancel RFP drafting immediately; retain existing synthetic-only restriction.
- **Consequences of deferral:** `DR-003`, `LEG-002`, `AI-002`, `PILOT-003`, and all real farmer onboarding remain blocked.
- **Consequences of rejection:** Platform remains strictly limited to synthetic/internal demonstrations (`NO-GO` for pilot & GA).
- **Authorization boundaries:** **Does NOT authorize** contacting or retaining counsel, issuing legal opinions, spending money, claiming NDPA compliance, creating `consent_records` migrations, or onboarding farmers.
- **Expiry or reassessment conditions:** Reassess when owner approves counsel budget or if target jurisdictions expand beyond Nigeria.
- **Explicit owner response template:** See [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: LEG-001`, `Selected option: A / B / C`, `Outcome: APPROVE | APPROVE_WITH_CONDITIONS | REJECT | DEFER | REQUEST_MORE_EVIDENCE`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option B`** — Qualified legal review planning *(exact match with brief)*.
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Internal planning approved only; external legal engagement, fees, compliance claims, and real participant data processing remain **`NOT_AUTHORIZED`**. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
