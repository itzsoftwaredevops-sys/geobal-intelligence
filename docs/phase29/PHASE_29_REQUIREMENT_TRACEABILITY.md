# Phase 29 — Requirement Traceability Matrix

Traceability spans the **4** user applications, **8** intelligence engines, security/reliability engineering controls, and open operational gates.

---

## 1. Applications & Intelligence Engines

| Capability | Primary Code Location | Automated Verification | Release-Gate Status |
| --- | --- | --- | --- |
| **GEOBAL FARMER** | `apps/farmer-web/` | Vitest + Next.js build + `BROWSER-01`–`05`, `07`, `08`, `10`, `11`, `13` | Engineering complete; field/device validation `OPEN` |
| **GEOBAL OPERATIONS** | `apps/operations-dashboard/` | Vitest + Next.js build + `BROWSER-06`, `09`, `14`, `15` | Engineering complete; expert workflow pilot `OPEN` |
| **GEOBAL COMMAND** | `apps/institutional-console/` | Vitest + Next.js build + `BROWSER-12` | Engineering complete; institutional pilot `OPEN` |
| **GEOBAL RESEARCH** | `apps/research-workspace/` | Vitest + Next.js build + `BROWSER-12` | Engineering complete; trained model workflow `NOT_TRAINED` |
| **01 CropVision** | `services/cropvision/`, `ml/`, `/api/v1/ml` | `ISO-28`, `CV_R=10/10`, `ML_CPU_SMOKE_OK`, ONNX parity `3e-08`, pytest | Engineering scaffold complete; **`NOT_TRAINED`** |
| **02 PlantHealth** | `/api/v1/diagnoses`, `/api/v1/plant-health` | Backend pytest + `BROWSER-14`/`15` | Engineering complete; NARS validation `OPEN` |
| **03 AgroClimate** | `/api/v1/climate`, `app/adapters/weather.py` | Offline adapter & fallback pytest | Engineering complete; commercial API terms `OPEN` |
| **04 GeoAgro** | `/api/v1/geo`, `app/adapters/satellite.py` | SCL masking/NDVI pytest + PostGIS GiST query plans | Engineering complete; live EO credentials/terms `OPEN` |
| **05 PestRisk** | `/api/v1/pest-risk`, `/api/v1/alerts` | Heuristic & RBAC pytest | Heuristic `v1.0` only; NARS calibration `OPEN` |
| **06 CropGrowth** | `/api/v1/crop-growth` | Timeline/anomaly/harvest pytest | Engineering complete; calendar calibration `OPEN` |
| **07 AgroAdvisor** | `/api/v1/advisor` | Red-team safety guardrail pytest + 5-locale parity | Engineering complete; native-language/NARS review `OPEN` |
| **08 FoodSecurity** | `/api/v1/institutions`, `/api/v1/reports` | `k=10` anonymity, CSV-injection & export pytest | Heuristic `v1.0` only; legal/institutional review `OPEN` |

## 2. Cross-Cutting Assurance Traceability

| Requirement | Mechanism / Harness | Verification |
| --- | --- | --- |
| **Multi-tenant security & IDOR** | RBAC + org/farm scoping + `BROWSER-08`/`15` | `pytest` + browser acceptance |
| **Atomic resource protection** | Redis Lua quota + `IRP=12/12` | Live Redis 7 CI (`32/32`) |
| **Supply-chain visibility (`SC-01`)** | 4 unwaived lockfile audits + 4 CycloneDX SBOMs | Supply-Chain CI (`AUDIT_SUMMARY`) |
| **Schema & DR integrity** | Alembic `0001 -> 0002 -> 0003` + HMAC encrypted DR drill | Migrations + DR CI jobs |
| **Static hygiene & typing** | Ruff + MyPy (`M1`–`M4`) + `security_audit.py` | Local + Backend CI |
| **Production readiness (`v1.0.0`)** | 16-blocker matrix (`PHASE_29_OPERATIONAL_BLOCKER_MATRIX.md`) | **`NO-GO`** (`16/16 OPEN`) |
