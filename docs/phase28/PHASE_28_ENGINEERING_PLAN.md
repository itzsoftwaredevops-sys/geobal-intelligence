# GEOBAL INTELLIGENCE — Phase 28 Engineering Plan

**Phase:** 28 — Comprehensive System Integration, Performance Engineering, Reliability Verification & Acceptance Testing (`28A`–`28J`)
**Protocol:** Accelerated Milestone Execution Protocol (`AMEP`)
**Authorized Budget:** `USD 0.00` (strict zero-spend)
**Authorized Baseline:** `b8ba5f36a727416577c8b9bce05bde63867b196c` (`main`, Phase 27 Run `#62` / `52077641137`)

## Workstreams (`28A`–`28J`)

| Workstream | Objective | Primary Artifacts |
| --- | --- | --- |
| `28A` | Phase 27 corrective completion, actual `GeobalApiClient` adoption, SW cache isolation, offline queue ownership | `apiClient.ts`, `sw.js`, `syncEngine.ts`, `OfflineProvider.tsx`, `farms/page.tsx`, `more/page.tsx`, Ops/Command/Research pages |
| `28B` | Synthetic cross-service integration (`P28-INT-01`–`08`) | `services/api/tests/test_phase28_system_integration_and_reliability.py` |
| `28C` | Bounded synthetic performance benchmarking (`P28-PERF-01`–`08`) | `scripts/verify_phase28_performance_benchmark.py` |
| `28D` | Disposable PostgreSQL/PostGIS read-only query-plan assessment (`P28-DB-01`–`08`) | `services/api/scripts/verify_phase28_pg_query_plans.py` |
| `28E` | Headless Chrome CDP browser acceptance (`BROWSER-01`–`12`) | `scripts/verify_phase28_browser_acceptance.mjs` |
| `28F` | Controlled isolated failure injection & durable recovery (`P28-REL-01`–`08`) | `test_phase28_system_integration_and_reliability.py` |
| `28G` | Integrated security regressions & trust-boundary enforcement (`P28-SEC-01`–`08`) | `apiClient.ts`, `sw.js`, `syncEngine.ts`, `apiClient.test.ts`, `productRoutesAndHonesty.test.ts`, `offline.test.ts` |
| `28H` | Functional accessibility & product acceptance matrix | `offlineUi.test.tsx`, `PHASE_28_PRODUCT_ACCEPTANCE_MATRIX.md` |
| `28I` | Release-candidate engineering readiness & blocker preservation | `PHASE_28_RELEASE_CANDIDATE_READINESS.md`, `PHASE_28_RESIDUAL_RISKS.md` |
| `28J` | CI integration & final acceptance traceability | `.github/workflows/ci.yml`, `PHASE_28_REQUIREMENT_TRACEABILITY.md` |

## Explicit Boundaries

- Zero new dependencies, zero lockfile edits, zero database migrations, zero protected-path changes.
- Zero external provider activations, zero real participant data, zero paid services, zero version bumps/tags/releases/deployments.
- `16/16` operational blockers remain `OPEN`; `SEC-001` hold `ACTIVE`; `CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED`; `CONTROLLED_PILOT = BLOCKED`; `PRODUCTION_GA = NO_GO`; `v1_0_0_release_eligible = false`.
