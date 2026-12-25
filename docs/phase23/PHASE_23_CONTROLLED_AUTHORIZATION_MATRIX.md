# Phase 23 — Controlled Authorization Matrix (17 Permission Categories)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 23 — Section 8 Permission Control Baseline
**Date:** `2026-12-25`

> **Default-Deny Rule:** Every permission below defaults strictly to **`NOT_AUTHORIZED`** unless separate, explicit written owner authorization exists. **Approving a recommendation never grants adjacent permissions** (e.g., approving a storage provider recommendation ≠ account creation; approving AI crop scope ≠ dataset download or GPU training; approving a risk disposition ≠ deployment).

**Allowed Permission States:** `NOT_AUTHORIZED` | `PROPOSED` | `AUTHORIZED_WITH_CONDITIONS` | `AUTHORIZED` | `REVOKED` | `EXPIRED`

| # | Permission Category | Current State | Granting Decision / Gate | Non-Implication Boundary |
| --- | --- | --- | --- | --- |
| 1 | **Governance approval** | **`NOT_AUTHORIZED`** | Individual owner decisions (`16/16` pending) | Approving one ID never approves another |
| 2 | **Local engineering implementation** | **`NOT_AUTHORIZED`** *(future code/infra edits)* | Separate scoped directive (Phase 23 is docs-only) | Docs prep ≠ permission to edit prod config |
| 3 | **External information gathering** | **`NOT_AUTHORIZED`** *(live site/vendor inquiries)* | `PILOT-001` / `INF-001` / `LEG-001` quotes directive | Desk research ≠ contacting external parties |
| 4 | **External professional engagement** | **`NOT_AUTHORIZED`** | `LEG-001`, `AI-004` | Defining qualifications ≠ retaining experts/counsel |
| 5 | **Financial expenditure** | **`NOT_AUTHORIZED`** (`\$0` spent) | Explicit written budget cap per decision | Recommending an option ≠ approving spend |
| 6 | **Infrastructure activation** | **`NOT_AUTHORIZED`** | `INF-001`, `DR-001`, `DR-004`, `DR-005` | Provider choice ≠ account/bucket/server creation |
| 7 | **Credential and secret management** | **`NOT_AUTHORIZED`** | `DR-005`, `INF-001` | Local `.env.example` ≠ creating live secrets |
| 8 | **Dataset acquisition** | **`NOT_AUTHORIZED`** (`0 B`) | `AI-002`, `LEG-001`, `LEG-002` | `AI-001` crop choice ≠ downloading any dataset |
| 9 | **Model training** | **`NOT_AUTHORIZED`** (`NOT_TRAINED`) | `AI-002`, `AI-003`, `AI-004` | Dataset clearance ≠ renting GPUs or training |
| 10 | **GitHub push** | **`NOT_AUTHORIZED`** | Separate explicit owner push directive | Local commit ≠ push permission |
| 11 | **GitHub release** *(tags / releases)* | **`NOT_AUTHORIZED`** | Separate explicit release directive | Push ≠ tag or release publication |
| 12 | **Non-production deployment** *(staging)* | **`NOT_AUTHORIZED`** | `SEC-001`, `INF-001`, `DR-001`/`DR-004`/`DR-005` + deploy auth | Risk disposition ≠ staging deployment |
| 13 | **Production deployment** | **`NOT_AUTHORIZED`** | `v1.0.0 GA` + all `16` decisions + live drills | Staging deploy ≠ production deploy |
| 14 | **Farmer recruitment** | **`NOT_AUTHORIZED`** | `PILOT-001`, `PILOT-002`, `LEG-002`, `PILOT-003` | Selecting a corridor ≠ contacting farmers |
| 15 | **Real participant data processing** | **`NOT_AUTHORIZED`** | `LEG-001`, `LEG-002`, `INF-001`, `PILOT-003` | App readiness ≠ collecting real farmer PII |
| 16 | **Controlled pilot launch** | **`NOT_AUTHORIZED`** (**`DENIED`**) | `PILOT-003` + `17/17` hard gates `PASS` | Pilot planning ≠ pilot launch |
| 17 | **General availability launch (`v1.0.0 GA`)** | **`NOT_AUTHORIZED`** (**`NO-GO`**) | Separate GA sign-off + `DR-002` + `AI-002`/`AI-003` | Pilot success ≠ automatic GA approval |

---

## Phase 23.1 Post-Deliberation Addendum (`2026-12-25`)

- Historical pre-session snapshot above (`17/17` `NOT_AUTHORIZED`) is preserved intact.
- Post-deliberation mapping separates **planning** (`AUTHORIZED_WITH_CONDITIONS` for the 8 decisions, `OWNER_DECISION_RECORDING: AUTHORIZED`, `LOCAL_GOVERNANCE_CONSOLIDATION: AUTHORIZED`) from **all operational/external/spend/push/tag/release/deploy/pilot/Phase-24 categories**, which remain strictly **`NOT_AUTHORIZED`** (`AUTHORIZED_EXPENDITURE_USD = 0`). See [PHASE_23_1_AUTHORIZATION_BOUNDARY_RECONCILIATION.md](./PHASE_23_1_AUTHORIZATION_BOUNDARY_RECONCILIATION.md).
