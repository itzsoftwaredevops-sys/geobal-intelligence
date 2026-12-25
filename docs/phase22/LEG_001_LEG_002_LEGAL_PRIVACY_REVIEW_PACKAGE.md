# Decision Packages — `LEG-001` & `LEG-002`: Legal, Privacy, Consent & DPA Readiness

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.6
**Date:** `2026-12-25`

> **DISCLAIMER:** **This is a technical preparation package — NOT legal advice.** GEOBAL makes **ZERO** claims of NDPA 2023, GDPR, or regulatory compliance. All statutory interpretations, lawful bases, cross-border transfer mechanisms, DPAs, and ethics requirements must be reviewed and approved by **qualified legal counsel**.

---

## Package 1 — `LEG-001`: Legal & Privacy Review (NDPA 2023 / GDPR / DPIA)

1. **Decision statement:** Authorize retention of qualified external privacy counsel to review GEOBAL's personal-data architecture, NDPA 2023 / GDPR obligations, DPIA scope, retention rules, and cross-border hosting (`INF-001`).
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `READY_FOR_OWNER_REVIEW` — ready to authorize counsel engagement; **NOT** compliant or legally reviewed)*.
3. **Evidence:** [PRIVACY_LEGAL_REVIEW_PACKAGE.md](./PRIVACY_LEGAL_REVIEW_PACKAGE.md), [PRIVACY_DATA_INVENTORY.md](./PRIVACY_DATA_INVENTORY.md), [PHASE_22_B7_CLOSURE_REPORT.md](./PHASE_22_B7_CLOSURE_REPORT.md), direct code audit (`2026-12-25`).
4. **Missing evidence:** Qualified Nigerian privacy counsel opinion, DPIA sign-off, DPO registration determination, cross-border transfer adequacy/SCC memo, statutory retention schedule (`DR-003`), IRB/ethics determination.
5. **Options:** (1) Engage qualified external privacy counsel familiar with NDPA 2023 & GDPR prior to any non-synthetic data; (2) Defer counsel engagement (keeps all real farmer onboarding permanently **`BLOCKED`**).
6. **Benefits:** Option 1 identifies mandatory legal fixes before real PII enters the system, minimizing regulatory/fines risk.
7. **Risks:** Delaying counsel blocks `DR-003`, `LEG-002`, `AI-002`, and `PILOT-003`. Launching without counsel creates acute legal exposure.
8. **Costs / resource categories:** External law-firm review fee, DPIA facilitation, potential NDPC registration/compliance fees (`COST_NOT_VERIFIED`).
9. **Dependencies:** Blocks `DR-003`, `LEG-002`, `AI-002`, `PILOT-003` (Gate 13); informs `INF-001` residency choice.
10. **Reversibility:** High prior to counsel engagement.
11. **Recommended option:** **Option 1** prior to collecting any real farmer PII or launching any supervised field evaluation.
12. **Conditions:** Written counsel scope includes all 16 topics below; zero compliance claims prior to signed memo.
13. **Owner approval field:** `OWNER SIGNATURE / COUNSEL ENGAGEMENT & BUDGET: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [PRIVACY_LEGAL_REVIEW_PACKAGE.md](./PRIVACY_LEGAL_REVIEW_PACKAGE.md); Status: **`PENDING_OWNER_DECISION`**.

### 16-Topic Technical Preparation Matrix for Counsel (`LEG-001`)

| # | Subject | Technical State (`2026-12-25`) | Legal Question for Counsel | Evidence Available | Evidence Missing | Required Reviewer | Product Impact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **NDPA 2023 scope** | NoProd hosting yet; target NG users | Which NDPA 2023 & NDPC instruments apply to pilot vs GA? | `PRIVACY_DATA_INVENTORY.md` | Current statutory opinion | NG Privacy Counsel | Core legal baseline |
| 2 | **Controller / Processor roles** | Multi-tenant orgs (`organizations`, `memberships`) | Who is controller vs processor for coops vs direct farmers? | Schema & RBAC | Legal determination | NG Privacy Counsel | Determines DPA & notice terms |
| 3 | **Lawful basis** | No lawful-basis column in DB | Assign lawful basis per processing activity | Data inventory (17 categories) | Written basis table | NG Privacy Counsel | Drives `LEG-002` UX |
| 4 | **Sensitive location info** | Exact PostGIS polygons org-scoped; `k=10` / `0.5°` reports | Do farm polygons/centroids trigger heightened safeguards? | `geospatial.py`, `food_security.py` | Risk/residency opinion | Privacy Counsel | May require fuzzing/extra controls |
| 5 | **Image metadata** | `media.py` strips EXIF/GPS/XMP via `Image.frombytes` | Sufficient for de-identification before research export? | Unit tests | Legal sufficiency memo | Privacy Counsel | Gates `AI-002` |
| 6 | **Data residency** | No prod host; R2/S3 `af-south-1`/B2 all outside NG | Are local NG residency mandates applicable? | `INF_001` package | Regulatory opinion | NG Privacy Counsel | May constrain `INF-001` |
| 7 | **Cross-border transfers** | Configurable S3 region; no prod bucket | Required transfer mechanism (adequacy/SCCs/consent)? | B4/B9 docs | Transfer instrument | NG/EU Counsel | Gates `INF-001` + pilot |
| 8 | **Subprocessors** | Candidates: R2/S3/B2, Open-Meteo, Copernicus, optional LLM | Register & notice requirements? | B4 & mock-safe provider docs | Final vendor list & DPAs | Privacy Counsel | Required in privacy notice |
| 9 | **Retention** | `backup.sh` keeps local snapshots; no auto-expiry | Statutory/contractual retention ceilings? | `BACKUP_RETENTION_ASSESSMENT.md` | Retention table | Counsel (`DR-003`) | Configures lifecycle |
| 10 | **Deletion** | `DELETE /me` scrubs PII + S3 (`PARTIAL_FAILURE` retry); PG retains `account_deletion_requests` | Are shared-farm & audit retentions lawful exceptions? | B7 reports | Legal opinion | Privacy Counsel | May adjust erasure scope |
| 11 | **Research use** | `data_access_grants` org-to-org only | Secondary research & IRB/ethics rules? | Schema | Ethics/legal memo | Counsel + Ethics Board | Gates `GEOBAL RESEARCH` |
| 12 | **AI training use** | `CropVision = NOT_TRAINED`; zero datasets | Separate explicit opt-in required for training? | B8 docs | Consent wording | Privacy Counsel | Gates `AI-002` |
| 13 | **Children / vulnerable** | **No age-gate in `auth.py`** | Is `18+` age-gate mandatory? Vulnerable-grower safeguards? | Verified `auth.py` audit | Legal requirement | Privacy Counsel | May require UI/API gate |
| 14 | **Data breach handling** | Runbooks in `RECOVERY_RUNBOOKS.md` | Statutory notification triggers & timelines? | B6 runbooks | Jurisdiction playbook | Counsel + `DR-005` | Operational SLA |
| 15 | **DPIA requirements** | Precise GPS + photos + regional analytics | Is mandatory DPIA triggered prior to pilot? | B7 threat model | Executed DPIA | Counsel / DPO | Gates `PILOT-003` |
| 16 | **Historical backups** | Primary deletion does **not** erase dumps; `ADR-002` design only | Acceptable erasure disclosure & `ADR-002` replay window? | `ADR_002` | Counsel sign-off | Counsel (`DR-003`) | Gates restore compliance |

---

## Package 2 — `LEG-002`: Consent Forms, DPAs & Privacy Implementation Gaps

1. **Decision statement:** Approve counsel-drafted multilingual farmer consent notices, cooperative/vendor DPAs, and engineering implementation of missing privacy-lifecycle controls.
2. **Current state:** **`PENDING_OWNER_DECISION`** *(Readiness: `BLOCKED_BY_EXTERNAL_REVIEW` — depends on `LEG-001` counsel drafting and `PILOT-001` language selection)*.
3. **Code-Verified Current Gaps (`2026-12-25` direct audit):**
   - **No individual `consent_records` table** (`services/api/app/db/models/*.py` has 42 tables; `data_access_grants` is org-to-org only).
   - **No versioned consent notice acceptance** during `/api/v1/auth/register`.
   - **No explicit consent withdrawal ledger** (only full `DELETE /api/v1/users/me`).
   - **No executed DPAs** (cooperative, hosting, object storage, weather, or LLM vendors).
   - **No post-revocation deletion-status polling endpoint** (`users.py` revokes sessions immediately upon `PENDING_DELETION`).
   - **Missing age-gate** in `auth.py`.
   - **Missing complaint-tracking / grievance capability** in DB/API.
4. **Missing evidence:** Final counsel-approved notice texts & DPAs, native-speaker translations (`en`/`ha`/`yo`/`ig`/`fr`, plus Pidgin if required by `PILOT-001`), offline/oral consent fallback SOP, schema migration approval.
5. **Options:** (1) Counsel-drafted multilingual notices + separate AI-training opt-in + signed DPAs + additive DB tables; (2) English-only notices (**not recommended** — undermines informed consent for smallholder growers).
6. **Benefits:** Clear, auditable, revocable consent separating core app use from optional ML research; compliant processor contracts.
7. **Risks:** Without `LEG-002`, **zero farmers may be onboarded**. Draft templates must **never** be presented as legally valid agreements.
8. **Costs / resource categories:** Counsel drafting, professional agricultural-context translation, offline printing/audio materials, backend engineering sprint (`COST_NOT_VERIFIED`).
9. **Dependencies:** Strictly downstream of **`LEG-001`**, informed by **`PILOT-001`** (languages) and **`INF-001`** (storage vendor DPA); blocks **`AI-002`** (pilot data) & **`PILOT-003`** (Gate 14).
10. **Reversibility:** Medium (schema & notice versions require immutable version history).
11. **Recommended option:** **Option 1** — draft **after** `LEG-001` & `PILOT-001` define scope, then implement the 11-topic technical spec below.
12. **Conditions:** Separate, default-`false` AI/ML training opt-in; no DB migration created until counsel approves fields.
13. **Owner approval field:** `OWNER SIGNATURE / CONSENT & DPA AUTHORIZATION: _______________________ (PENDING / UNSIGNED)`
14. **Decision date field:** `DECISION DATE: PENDING — NOT YET DECIDED`
15. **Decision evidence reference:** [CONSENT_AND_DPA_ASSESSMENT.md](./CONSENT_AND_DPA_ASSESSMENT.md); Status: **`PENDING_OWNER_DECISION`**.

### 11-Topic Technical Requirements Specification *(Design Only — Zero Migration Created in B9)*

1. **Consent versioning:** Immutable `consent_notice_versions` (`notice_id`, `locale`, `version`, `sha256`, `effective_at`).
2. **Purpose limitation:** Separate rows per purpose (`core_service`, `coop_review`, `optional_research`, `optional_ml_training` — default `false`).
3. **Consent withdrawal:** Append-only withdrawal timestamp + channel (`in_app` / `assisted_extension` / `paper`), immediately halting optional processing.
4. **Processing records:** Record of Processing Activities (RoPA) linked to `datasets` & service flows.
5. **Data-subject rights:** Maintain `GET /me`, `PATCH /me`, `GET /me/export` (`no-store`), `DELETE /me`, plus scoped post-revocation status check.
6. **DPA lifecycle:** Track counterparty, scope, effective/expiry dates, renewal alerts, termination deletion clause (outside Git / secure vault).
7. **Subprocessor register:** Versioned list of active external processors (`INF-001`, weather, optional LLM) linked to notice updates.
8. **Retention & deletion:** Automated expiry aligned with `DR-003` across DB, S3 versions, and caches.
9. **Audit events:** Append-only redacted `consent.granted`, `consent.withdrawn`, `complaint.opened`, `complaint.closed`.
10. **Post-restore erasure replay:** Implement `ADR-002` external tombstone ledger + Runbook B traffic gate before reopening restored DB.
11. **Complaint handling:** Non-digital + API grievance record (`ticket_id`, category, status, SLA due date, resolution note, zero retaliation policy).
