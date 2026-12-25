# Phase 23 Decision Brief — `AI-004`: Agricultural Expert Validation Engagement

**Review Sequence:** **`#4 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `AI-004`
- **Decision title:** Agricultural Expert & NARS Validation Engagement Planning
- **Executive summary:** Choose the planning path for engaging qualified agronomists, plant pathologists, and extension specialists to validate draft agronomic rules, disease taxonomies, and future ground-truth labels.
- **Business justification:** All draft calendars (`seed.py`), height envelopes (`crop_growth.py`), pest rules (`pest_risk.py`), and 12 KB articles (`agro_advisor.py`) remain `DRAFT_PENDING_NARS_VALIDATION`; farmer-facing advice cannot be validated without qualified domain experts.
- **Current implementation state:** `ExpertReview` workflow exists in `services/api/app/api/diagnoses.py`; **zero experts engaged, zero NDAs signed, zero endorsements claimed, zero outreach performed**.
- **Verified technical evidence:** [AGRICULTURAL_VALIDATION_FRAMEWORK.md](../phase22/AGRICULTURAL_VALIDATION_FRAMEWORK.md), [EXPERT_VALIDATION_CHECKLIST.md](../research/EXPERT_VALIDATION_CHECKLIST.md), [AI_001_TO_AI_004_OWNER_DECISION_PACKAGES.md](../phase22/AI_001_TO_AI_004_OWNER_DECISION_PACKAGES.md).
- **Evidence limitations:** No expert CVs, verified credentials, COI disclosures, honoraria quotes, inter-rater kappa scores, or institutional MoUs exist.
- **Dependencies:** Informed by `AI-001` scope; blocks `AI-002` expert labeling, `PILOT-002` review SLA sizing, `PILOT-003` (Gate 12), and `PRODUCTION` model promotions.
- **13 Validation Requirements Covered:** Qualified agronomists, plant pathologists, extension specialists, crop-specific expertise, regional Nigerian knowledge, COI disclosure, dataset annotation review, diagnostic reference standards (incl. lab gold standard), inter-rater agreement (Cohen's/Fleiss' kappa), independent validation, advisory escalation, farmer safety, and review accountability.
- **Available alternatives:**
  - **Option A:** Internal preparation only (no outreach planning).
  - **Option B:** Academic / NARS collaboration planning (e.g., drafting future MoU criteria — zero outreach yet).
  - **Option C:** Independent certified expert validation planning (dual-agronomist phased plan → NARS later).
  - **Option D:** Defer pending suitable resources.
- **Benefits and disadvantages:** **Option C** achieves faster, accountable pilot safety review while deferring longer institutional MoU timelines; **Option B** adds institutional credibility but takes longer; **Option A/D** leave all agronomic content unvalidated.
- **Financial implications:** **\$0** for planning; future honoraria, lab confirmations, and native-speaker translation fees require separate budget approval (*no quotations exist*).
- **Security implications:** Future reviewers receive strictly scoped `AGRONOMIST` RBAC access with NDA/COI verification.
- **Privacy implications:** Blinded review datasets must strip EXIF/GPS (`media.py`) and carry `LEG-002` consent.
- **Operational implications:** Defines pilot `ExpertReview` capacity directly feeding `PILOT-002`.
- **Agricultural safety implications:** Prevents harmful unverified guidance, chemical-dosage errors, and misdiagnosed lookalikes.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option C** (phased planning: independent dual-agronomist review first, followed by academic/NARS collaboration planning).
- **Justification:** Protects pilot timelines and farmer safety without implying institutional endorsements before MoUs exist.
- **Residual risks:** Finding vetted reviewers with Nigerian cereal field experience & local-language fluency (`ha`/`yo`/`ig`) may take time.
- **Conditions precedent:** Separate explicit authorization before contacting any person/institution or committing any fee.
- **Required verification gates:** Verified degrees/credentials + signed COI + NDA + completed `EXPERT_VALIDATION_CHECKLIST.md`.
- **Reversibility:** High during planning phase.
- **Rollback strategy:** Suspend outreach planning; keep all engines marked `DRAFT_PENDING_NARS_VALIDATION`.
- **Consequences of deferral:** Gate 12 stays `BLOCKED`; no rule/KB/taxonomy can move off draft.
- **Consequences of rejection:** Platform cannot advance past synthetic/internal demo safely.
- **Authorization boundaries:** **Does NOT authorize** contacting any expert/institution, claiming NARS/IITA/IAR/NCRI endorsement, committing fees, or granting RBAC access.
- **Expiry or reassessment conditions:** Reassess when `AI-001` scope narrows or pilot budget is set.
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: AI-004`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option C`** — Phased academic and independent expert validation planning *(exact match with brief)*.
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Internal planning only; zero outreach, academic commitments, expert appointments, fees, dataset annotation, field validation, or endorsements authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
