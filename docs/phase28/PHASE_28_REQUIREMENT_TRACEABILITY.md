# GEOBAL INTELLIGENCE — Phase 28 Requirement Traceability (`80` Scenarios)

| Scenario Range | Workstream | Primary Evidence | Level |
| --- | --- | --- | --- |
| `P28-REC-01`–`08` | `28A` | `PHASE_28_PHASE27_RECONCILIATION.md`, `productRoutesAndHonesty.test.ts`, `offlineUi.test.tsx` | Unit + Static + Reconciliation |
| `P28-INT-01`–`08` | `28B` | `test_phase28_system_integration_and_reliability.py`, `test_phase27_product_workflows.py` | In-Process API + CI Services |
| `P28-PERF-01`–`08` | `28C` | `scripts/verify_phase28_performance_benchmark.py`, `PHASE_28_SYNTHETIC_BENCHMARK_RESULTS.md` | Bounded Synthetic Local + CI |
| `P28-DB-01`–`08` | `28D` | `services/api/scripts/verify_phase28_pg_query_plans.py`, `PHASE_28_DATABASE_AND_POSTGIS_ASSESSMENT.md` | Disposable PostGIS `16-3.4` (CI) |
| `P28-BR-01`–`08` | `28E` | `scripts/verify_phase28_browser_acceptance.mjs` (`BROWSER-01`–`12`) | Headless Chrome CDP (loopback mock API, CI) |
| `P28-REL-01`–`08` | `28F` | `test_phase28_system_integration_and_reliability.py`, CI `backup-restore-drill` & `redis-worker-reliability` | Controlled Fault Injection |
| `P28-SEC-01`–`08` | `28G` | `apiClient.test.ts`, `offline.test.ts`, `productRoutesAndHonesty.test.ts`, `test_phase28_*.py`, `security_audit.py` | Unit + API + Static Audit |
| `P28-ACC-01`–`08` | `28H` | `PHASE_28_PRODUCT_ACCEPTANCE_MATRIX.md`, `offlineUi.test.tsx`, `a11yAudit.test.tsx`, `localization.test.ts`, `BROWSER-11` | Automated Checks + Honest Caveats |
| `P28-GOV-01`–`08` | `28I` | `PHASE_28_RELEASE_CANDIDATE_READINESS.md`, `PHASE_28_RESIDUAL_RISKS.md` | Governance Audit |
| `P28-E2E-01`–`08` | `28J` | Journeys A–H across `test_phase28_*.py`, `offline.test.ts`, `verify_phase28_browser_acceptance.mjs`, CI `supply-chain-security` | Mixed Synthetic (API/Unit/CDP/CI) |

> Final exact-commit CI status is reported exclusively in the IDE closure report after publication; committed docs make no premature claim of final CI completion.
