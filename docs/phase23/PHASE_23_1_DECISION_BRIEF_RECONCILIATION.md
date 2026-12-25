# Phase 23.1 — Decision Brief Reconciliation

**Project:** GEOBAL INTELLIGENCE
**Date:** `2026-12-25`
**Rule:** Historical Phase 23 brief options and recommendations are **preserved intact** (NOT overwritten). Actual owner selections govern via traceable addenda.

---

## Reconciliation Table Across All 8 Review-Ready Briefs

| Decision ID | Brief Document | Historical Brief Recommendation (`PROPOSED`) | Actual Owner Selection (`2026-12-25`) | Option-Letter / Strategy Reconciliation Note |
| --- | --- | --- | --- | --- |
| **`LEG-001`** | [PHASE_23_LEG_001_DECISION_BRIEF.md](./PHASE_23_LEG_001_DECISION_BRIEF.md) | Option B (planning for qualified NG legal review) | **Option B** — Qualified legal review planning | **Exact match.** Zero engagement/spend/compliance claim authorized. |
| **`INF-001`** | [PHASE_23_INF_001_DECISION_BRIEF.md](./PHASE_23_INF_001_DECISION_BRIEF.md) | Cloudflare R2 pilot candidate (hybrid w/ local dev/CI & RustFS option) | **Option A** — Cloudflare R2-first hybrid architecture | **Matches candidate direction.** Formalizes R2-first hybrid planning under label Option A; zero account/bucket/Compose changes authorized. |
| **`SEC-001`** | [PHASE_23_SEC_001_DECISION_BRIEF.md](./PHASE_23_SEC_001_DECISION_BRIEF.md) | **Historical:** Option B (time-limited conditional risk acceptance) or Option A | **Option A** — Security-first operational hold | **SUPERSEDES historical Option B recommendation.** Formal vulnerability risk acceptance is **`NOT_AUTHORIZED`**; Risk Acceptance Record stays **`UNSIGNED`**. |
| **`AI-004`** | [PHASE_23_AI_004_DECISION_BRIEF.md](./PHASE_23_AI_004_DECISION_BRIEF.md) | Option C (phased independent dual-agronomist → NARS planning) | **Option C** — Phased academic & independent expert validation planning | **Exact match.** Zero outreach, appointments, fees, or endorsements. |
| **`DR-001`** | [PHASE_23_DR_001_DECISION_BRIEF.md](./PHASE_23_DR_001_DECISION_BRIEF.md) | `<= 24h` RPO / `<= 4h` RTO *(labeled Option A in brief table)* | **Option B** — Balanced controlled-pilot targets (`RPO <= 24h`, `RTO <= 4h`) | **Option-letter addendum:** Historical brief numbered `<=24h/<=4h` as Option A and `<=1h/<=1h` as Option B. Owner's explicit Option B selection **unambiguously defines `PILOT_RPO_HOURS = 24`, `PILOT_RTO_HOURS = 4` as design targets only** (not achieved performance). |
| **`DR-004`** | [PHASE_23_DR_004_DECISION_BRIEF.md](./PHASE_23_DR_004_DECISION_BRIEF.md) | Managed/AOF + PG sweep *(Options A–E listed)* | **Option F** — Phased hybrid durability strategy | **Owner-added alternative:** Appended as Option F via traceable addendum (ephemeral Redis for dev/CI only; AOF or verified managed persistence + PG critical-job reconciliation planned for pilot). Historical Options A–E preserved unchanged. |
| **`DR-005`** | [PHASE_23_DR_005_DECISION_BRIEF.md](./PHASE_23_DR_005_DECISION_BRIEF.md) | Option A (dual-person internal model w/ SoD) | **Option A** — Dual-person recovery governance | **Exact match.** Execution & independent verification kept separate; zero confirmed personnel or 24/7 coverage. |
| **`AI-001`** | [PHASE_23_AI_001_DECISION_BRIEF.md](./PHASE_23_AI_001_DECISION_BRIEF.md) | Human-in-the-loop first + Maize-only research *(labeled Option B in brief)* | **Option C** — Human-in-the-loop first, followed by maize-first AI research & evidence-driven crop expansion | **Option-letter addendum:** Historical brief labeled simultaneous 3-crop AI as Option C. Owner's explicit Option C strategy **is NOT simultaneous 3-crop AI** — it retains maize, rice, and sorghum in the research portfolio, adopts human-in-the-loop first, sets **maize** as first AI research crop, and keeps rice/sorghum expansion evidence-dependent (`0` prod classes). |
