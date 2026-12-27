# GEOBAL INTELLIGENCE — Phase 27 Requirement Traceability (80 Scenarios)

> **Evidence Note:** All tests below are synthetic unit/component/API integration checks. Live browser E2E (`Playwright`/`Cypress`) is **`DEFERRED_BY_AUTHORIZATION`** (not installed; zero new dependencies authorized).

| Scenario Range | Workstream | Primary Verification | Status |
| --- | --- | --- | --- |
| `PA-01`–`PA-08` | `27A` | `productRoutesAndHonesty.test.ts`, `apiClient.test.ts`, UI pages | Mapped (Vitest + static) |
| `FA-01`–`FA-08` | `27B` | `apiClient.test.ts`, `test_phase27_product_workflows.py` | Mapped (Vitest + FastAPI TestClient) |
| `OD-01`–`OD-08` | `27C` | `productRoutesAndHonesty.test.ts`, `test_phase27_product_workflows.py`, Ops pages | Mapped (Vitest + FastAPI TestClient) |
| `GEO-01`–`GEO-08` | `27D` | `apiClient.test.ts` (`validateCoordinates`/`validateGeoJsonGeometry`), `test_phase27_product_workflows.py` | Mapped (Vitest + FastAPI TestClient) |
| `CH-01`–`CH-08` | `27E` | `apiClient.test.ts` (`classifyCropHealthState`), `test_phase27_product_workflows.py`, `test_ml_pipeline.py` | Mapped (Vitest + FastAPI TestClient) |
| `UX-01`–`UX-08` | `27F` | `localization.test.ts`, `a11yAudit.test.tsx`, `contrast.test.ts`, ARIA updates | Mapped (Vitest; real AT untested) |
| `NA-01`–`NA-08` | `27G` | `test_phase27_product_workflows.py`, `apiClient.test.ts`, `more/page.tsx` | Mapped (Vitest + FastAPI TestClient) |
| `NET-01`–`NET-08` | `27H` | `offline.test.ts`, `apiClient.test.ts`, `productRoutesAndHonesty.test.ts` (`sw.js`) | Mapped (Vitest + static) |
| `INT-01`–`INT-08` | `27I` | `apiClient.test.ts`, `productRoutesAndHonesty.test.ts`, `test_phase27_product_workflows.py`, standalone check | Mapped (Vitest + FastAPI TestClient) |
| `E2E-01`–`E2E-08` | `27J` | `test_phase27_product_workflows.py` (API E2E); browser E2E `DEFERRED_BY_AUTHORIZATION` | API `PASS` / Browser `DEFERRED` |

> Final exact-commit CI status is reported exclusively in the IDE closure report after publication; this file makes no premature claim of final Phase 27 CI success.
