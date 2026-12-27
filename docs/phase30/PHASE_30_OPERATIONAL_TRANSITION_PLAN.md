# Phase 30 — Operational Transition Plan & Owner Decision Package

> **PLANNING ONLY — NO SUBSEQUENT MILESTONE AUTHORIZED (`NEXT_MILESTONE_AUTHORIZATION = REQUIRED`).**

---

## 1. Dependency-Ordered Transition Milestones (A–F)

| Milestone | Scope | Prerequisite Decisions | Expenditure Needed? |
| --- | --- | --- | --- |
| **A — Product Experience & Presentation** | Branding, design system, landing page, dashboard polish, synthetic demo assets | Owner UI/UX auth | Optional / low |
| **B — Infrastructure Selection & Staging** | Domain selection, cloud/S3/DB/Redis provider choice, hosting budget, DNS/TLS, private CropVision networking, staging setup, backups, monitoring | `INF-001`, `DR-001`, `DR-004`, `DR-005` + budget | **Yes** |
| **C — Security & Legal Resolution** | `SEC-001` disposition, external security review, counsel review of Apache-2.0/SBOMs/API terms, NDPA DPIA, retention memo, consents & DPAs | `SEC-001`, `LEG-001`, `LEG-002`, `DR-003` | **Yes** |
| **D — Scientific Validation** | Agronomist engagement, scope confirmation, optional maize dataset licensing & training/eval (Option B) | `AI-001`, `AI-004` (+ `AI-002`/`003` for AI track) | **Yes** |
| **E — Controlled Pilot** | Pilot site/partner selection, participant caps, rollback triggers, named incident owners, explicit `PILOT-003` authorization | Milestones B, C, D + `PILOT-001`–`003` | **Yes** |
| **F — Production `v1.0.0` GA Release** | All `16/16` blockers closed, multi-AZ HA/PITR (`DR-002`), security/legal/scientific approvals, version bump/tag/release | Explicit owner GA auth | **Yes** |

## 2. Final Owner Decision Package (Actionable Checklist)

| Decision | Options | Key Tradeoff / Dependencies | Immediate? | Budget Auth? |
| --- | --- | --- | --- | --- |
| **1. Engineering Milestone Acceptance** | Accept Verdict B / Request rework | Closes Phases 0–30 engineering baseline | **Yes** | No |
| **2. UI/UX Enhancement Auth** | Authorize Milestone A / Defer | Visual polish & demo readiness vs focus on infra/legal | Optional | Optional |
| **3. Brand & Domain Selection** | Select available domain / Keep placeholder | Enables Milestone B DNS/TLS planning | No | **Yes** |
| **4. Hosting & Storage Provider** | R2-first hybrid vs managed cloud vs self-hosted | Cost, DPA residency, operational overhead (`INF-001`) | No | **Yes** |
| **5. Hosting & Ops Budget** | Approve staging/pilot ceiling | Gates all live cloud/backup/monitoring work | No | **Yes** |
| **6. Infrastructure Activation** | Staging demo vs pilot-ready staging | Zero real data until legal/security clear | No | **Yes** |
| **7. Backup & DR Strategy** | Confirm `24h`/`4h` pilot targets + retention (`DR-001`/`003`) | Cost vs recovery speed & NDPA erasure | No | **Yes** |
| **8. Qualified Security Review** | External pentest + `SEC-001` disposition | Required before lifting `SEC-001` hold | No | **Yes** |
| **9. Legal & Privacy Review** | Engage Nigerian/international counsel (`LEG-001`/`002`) | Unblocks `DR-003`, `INF-001`, `AI-002`, `PILOT-003` | **Recommended early** | **Yes** |
| **10. Scientific Track Selection** | Option A (HITL) vs Option B (AI-assisted) | Speed/cost vs automated screening | No | Depends |
| **11. Agronomist Participation** | Engage NARS/qualified experts (`AI-001`/`004`) | Independent validation & COI control | No | **Yes** |
| **12. Dataset & Training Auth** | Maize-first Option B / Defer | Requires `AI-002` + `AI-003` + cleared legal/storage | No | **Yes** |
| **13. Pilot Site & Cohort** | Select LGA/cooperative (`PILOT-001`/`002`) | Connectivity, safety, SLA capacity | No | **Yes** |
| **14. Pilot Operational Approval** | Authorize `PILOT-003` after 12 upstream close | Currently **`DENIED`** | Blocked | **Yes** |
| **15. Production GA Auth** | Approve `v1.0.0` GA after all 16 close | Currently **`NO_GO`** | Blocked | **Yes** |
