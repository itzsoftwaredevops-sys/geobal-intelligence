# Phase 23 — Owner Decision Session Record

**Project:** GEOBAL INTELLIGENCE
**Session Date:** `2026-12-25`
**Consolidation Phase:** Phase 23.1
**Accountable Owner Role:** `Project Owner` *(no personal name, cryptographic signature, signed legal document, or exact submission timestamp is fabricated)*
**Source Provenance:** Explicit owner decisions supplied through the Phase 23 owner deliberation conversation.
**Common Budget Ceiling:** **`$0 — no spend authorized`** (`USD 0.00`)
**Common Explicit Owner Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*

---

## 1. Decision Summary Table (8 Conditional Planning Approvals)

| Decision ID | Option | Selected Strategy | `OWNER_DECISION_OUTCOME` | `PLANNING_AUTHORIZATION` | `IMPLEMENTATION_AUTHORIZATION` | `OPERATIONAL_VERIFICATION` | `OPERATIONAL_BLOCKER` | `DECISION_RECORD_STATUS` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`LEG-001`** | **B** | Qualified legal review planning | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`INF-001`** | **A** | Cloudflare R2-first hybrid architecture | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`SEC-001`** | **A** | Security-first operational hold | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`AI-004`** | **C** | Phased academic & independent expert validation planning | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`DR-001`** | **B** | Balanced controlled-pilot recovery objectives (`RPO <= 24h`, `RTO <= 4h` design targets) | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`DR-004`** | **F** | Phased hybrid durability strategy *(owner-selected additional alternative)* | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`DR-005`** | **A** | Dual-person recovery governance | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |
| **`AI-001`** | **C** | Human-in-the-loop first, followed by maize-first AI research & evidence-driven crop expansion | `APPROVE_WITH_CONDITIONS` | `AUTHORIZED_WITH_CONDITIONS` | `NOT_AUTHORIZED` | `NOT_VERIFIED` | **`OPEN`** | `RECORDED` |

---

## 2. Full Individual Decision Records

### 2.1 `LEG-001` — Legal and Privacy Review
- **Selected option:** `B` | **Strategy:** Qualified legal review planning.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only planning. No external engagement, legal fees, real participant data processing, deployment or legal compliance claims. Separate explicit authorization required for all external activities.
- **Review requirement:** Before any external legal engagement or controlled pilot authorization.
- **Governance interpretation:** Planning approved; actual legal engagement NOT authorized; legal compliance NOT established; no legal opinion obtained; operational blocker remains **`OPEN`**.

### 2.2 `INF-001` — Storage Infrastructure
- **Selected option:** `A` | **Strategy:** Cloudflare R2-first hybrid architecture.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only provider selection and architecture planning. No cloud account creation, bucket creation, credentials, real uploads, paid services, infrastructure configuration changes or deployment. Separate explicit authorization required for provider activation.
- **Review requirement:** Before provider activation, verify current pricing, legal and data residency requirements, S3 compatibility, security controls and off-host backup recovery requirements.
- **Governance interpretation:** Cloudflare R2 is the conditionally selected preferred candidate; local filesystem dev/CI remains permissible; RustFS may remain a future evaluation candidate; no activation authorized; pricing/terms, live S3 compatibility, and live off-host backup/restore remain **`NOT_VERIFIED`**; operational blocker remains **`OPEN`**.

### 2.3 `SEC-001` — Security Risk Disposition
- **Selected option:** `A` | **Strategy:** Security-first operational hold.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only security assessment and remediation planning. Preserve all existing compensating controls and advisory visibility. No formal acceptance of the vulnerability for external operations. No dependency changes, unverified patches, public exposure of affected image-processing operations, real farmer image processing or deployment without separate explicit authorization.
- **Review requirement:** Reassess upon a verified patched release, advisory status change, new exploit evidence, image-processing dependency changes, or before any proposed external exposure or controlled pilot authorization.
- **Governance interpretation:** Formal vulnerability risk acceptance is **`NOT_AUTHORIZED`**; prior Phase 23 brief recommendation favoring Option B is **superseded**; `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`, historical evidence — not re-verified live in Phase 23.1) remains unwaived in CI audit reporting; do NOT suppress `pip-audit`/Trivy or claim remediation; operational blocker remains **`OPEN`**.

### 2.4 `AI-004` — Agricultural Expert Validation
- **Selected option:** `C` | **Strategy:** Phased academic and independent expert validation planning.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only agricultural expert validation and collaboration planning. Prepare qualification criteria, conflict-of-interest requirements, scientific validation protocols and proposed engagement documents. No external outreach, institutional commitments, expert engagement, consultation fees, dataset acquisition, model training, farmer recruitment, field validation, scientific endorsement claims or deployment. Separate explicit authorization required for all external activities.
- **Review requirement:** Before any academic or expert engagement, dataset annotation activity, independent model validation, field assessment or controlled pilot authorization. Verify qualifications, independence, scope, legal requirements and any proposed budget.
- **Governance interpretation:** Internal planning approved; zero institutions/experts engaged; zero partnerships or endorsements established; operational blocker remains **`OPEN`**.

### 2.5 `DR-001` — Controlled Pilot Recovery Objectives
- **Selected option:** `B` | **Strategy:** Balanced controlled-pilot recovery objectives (`RPO <= 24 hours`, `RTO <= 4 hours` design targets).
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only recovery architecture and verification planning. Approve the selected RPO/RTO as controlled-pilot design targets only, not achieved performance or service guarantees. No infrastructure provisioning, database or Redis configuration changes, external backup uploads, destructive recovery drills, Windows PostgreSQL service modifications or deployment. Separate explicit authorization required for implementation and live recovery testing.
- **Review requirement:** Before controlled pilot authorization, verify off-host backup and restore, recovery-point integrity, Redis durability, retention policy, recovery ownership, privacy erasure reconciliation and representative end-to-end recovery performance against the approved targets.
- **Governance interpretation:** Design targets approved only (`PILOT_RPO_HOURS = 24`, `PILOT_RTO_HOURS = 4`); achievement remains **`NOT_VERIFIED`**; historical `1s` synthetic CI DB restore ≠ full app RTO; production objectives remain under `DR-002`; operational blocker remains **`OPEN`**. *(See [PHASE_23_1_DECISION_BRIEF_RECONCILIATION.md](./PHASE_23_1_DECISION_BRIEF_RECONCILIATION.md) for historical brief option-letter mapping.)*

### 2.6 `DR-004` — Redis Durability
- **Selected option:** `F` *(additional owner-selected alternative)* | **Strategy:** Phased hybrid durability strategy.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only Redis durability and critical job recovery architecture planning. Retain ephemeral Redis for disposable development and CI workloads. Plan AOF or verified managed persistence for the controlled pilot, with PostgreSQL-backed reconciliation of critical jobs. No Redis configuration changes, Docker Compose changes, application code or database schema changes, infrastructure provisioning, paid services, live restart drills, production queue operations or deployment. Separate explicit authorization required for implementation and live verification.
- **Review requirement:** Before controlled pilot authorization, verify persistence configuration, persistent storage, authentication, transport security, eviction policy, restart recovery, queue integrity, idempotency, critical job reconciliation and compatibility with approved `DR-001` recovery targets.
- **Governance interpretation:** Option F recorded via traceable addendum preserving historical Options A–E; ephemeral Redis acceptable only for dev/CI; pilot persistence & PG critical-job reconciliation are planned (NOT implemented); live restart recovery remains **`NOT_VERIFIED`**; operational blocker remains **`OPEN`**.

### 2.7 `DR-005` — Disaster Recovery Ownership
- **Selected option:** `A` | **Strategy:** Dual-person recovery governance.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only disaster recovery ownership and operational governance planning. Establish a proposed dual-person recovery governance model with separate recovery execution and independent verification responsibilities. Prepare RACI matrices, role qualification criteria, escalation procedures, recovery authorization requirements and personnel assignment templates. No unconfirmed personnel assignments, external outreach, hiring, contracting, paid services, live recovery execution, production access, credential changes, public incident communications or deployment. Separate explicit authorization required for personnel engagement and operational activation.
- **Review requirement:** Before controlled pilot authorization, verify named and qualified recovery personnel, separation of duties, operational availability, emergency contacts, escalation procedures, access controls, recovery authorization procedures, privacy and security responsibilities, and representative recovery exercises against approved `DR-001` targets.
- **Governance interpretation:** Model conditionally approved; recovery execution & independent verification must stay separate; zero confirmed personnel assignments; zero 24/7 coverage established; operational blocker remains **`OPEN`**.

### 2.8 `AI-001` — Initial Agricultural AI Scope
- **Selected option:** `C` | **Strategy:** Human-in-the-loop first, followed by maize-first AI research and evidence-driven crop expansion.
- **Outcome:** `APPROVE_WITH_CONDITIONS` | **Owner Role:** `Project Owner` | **Date:** `2026-12-25` | **Budget:** `$0 — no spend authorized`.
- **Explicit owner instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Conditions and exclusions:** Zero-spend, local-only agricultural AI research scope and validation planning. Retain maize, rice and sorghum within the proposed agricultural research portfolio. Adopt a human-in-the-loop-first strategy followed by narrowly scoped maize-first AI research and evidence-driven crop expansion. Prepare candidate disease taxonomy, dataset eligibility criteria, scientific evaluation protocols, uncertainty and abstention requirements, and agricultural safety safeguards. No dataset acquisition or downloads, annotation activities, model training, GPU provisioning, application code or configuration changes, external expert engagement, real farmer data processing, production disease classification, autonomous agricultural recommendations, verified accuracy claims or deployment. Separate explicit authorization required for implementation and all external activities.
- **Review requirement:** Before dataset acquisition, model training, independent agricultural validation or controlled pilot authorization, verify crop and disease taxonomy, dataset provenance and licensing, qualified expert involvement, approved budgets, legal and privacy requirements, leakage-resistant evaluation, uncertainty and abstention controls, agricultural safety, field generalization and applicable `AI-002`, `AI-003`, `AI-004`, `LEG-001`, `LEG-002` and pilot dependencies.
- **Governance interpretation:** `RESEARCH_PORTFOLIO = maize, rice, sorghum`; `INITIAL_AI_RESEARCH_CROP = maize`; `INITIAL_OPERATIONAL_STRATEGY = human-in-the-loop-first` (operations NOT yet authorized); `PRODUCTION_DIAGNOSTIC_CLASSES = 0`; zero datasets/training/accuracy verified; operational blocker remains **`OPEN`**. *(See [PHASE_23_1_DECISION_BRIEF_RECONCILIATION.md](./PHASE_23_1_DECISION_BRIEF_RECONCILIATION.md) for historical brief option-letter mapping.)*
