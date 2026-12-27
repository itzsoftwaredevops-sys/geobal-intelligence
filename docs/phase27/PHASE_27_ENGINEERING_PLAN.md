# GEOBAL INTELLIGENCE — Phase 27 Engineering Plan

**Phase:** 27 — End-to-End Product Engineering, Application Completeness, Workflow Integration & Functional Readiness (`27A`–`27J`)
**Protocol:** Accelerated Milestone Execution Protocol (`AMEP`)
**Authorized Budget:** `USD 0.00` (strict zero-spend)
**Baseline Commit:** `828169bbb25beb07ec5c0d437293281a49d98708` (`main`, Phase 26 Run `#61` / `52073921636`)

## 1. Workstreams (`27A`–`27J`)

| Workstream | Objective | Primary Artifacts |
| --- | --- | --- |
| `27A` | Product architecture, route inventory & honesty audit | `productRoutesAndHonesty.test.ts`, stale-copy fixes |
| `27B` | Farmer application workflows & account/privacy lifecycle card | `apps/farmer-web/src/app/{scan,more}/page.tsx` |
| `27C` | Operations dashboard honesty & aria-pressed semantics | `apps/operations-dashboard/src/app/{page,monitoring,surveillance,reports}/page.tsx` |
| `27D` | Geospatial & agricultural intelligence validation helpers | `packages/shared-types/src/apiClient.ts` |
| `27E` | Crop-health availability classification & NOT_TRAINED honesty | `packages/shared-types/src/apiClient.ts`, `scan/page.tsx` |
| `27F` | Accessibility & deterministic localization fallback/review status | `packages/localization/src/index.tsx` |
| `27G` | Notification & account lifecycle contracts (`CONFIRM_DELETE_ACCOUNT`) | `packages/shared-types/src/apiClient.ts`, `test_phase27_product_workflows.py` |
| `27H` | Service worker `/api/` bypass, auth-guarded sync & timeouts | `apps/farmer-web/public/sw.js`, `syncEngine.ts` |
| `27I` | Typed `GeobalApiClient`, in-memory session store, CropVision URL guard | `packages/shared-types/src/apiClient.ts`, `index.ts` |
| `27J` | Synthetic E2E API journeys (`E2E-01`–`E2E-08`) & regression tests | `services/api/tests/test_phase27_product_workflows.py` |

## 2. Explicit Scope Boundaries

- Zero comprehensive visual redesign, new branding, landing page redesign, domain purchase, or hosting/deployment.
- Zero external provider activations (weather/satellite/maps/SMS/email/WhatsApp) and zero real participant data.
- Zero dependency/lockfile changes, zero database migrations, zero version bumps, zero tags/releases.
- `16/16` operational blockers remain `OPEN`; `SEC-001` hold `ACTIVE`; `CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED`; `CONTROLLED_PILOT = BLOCKED`; `PRODUCTION_GA = NO_GO`; `v1_0_0_release_eligible = false`.
