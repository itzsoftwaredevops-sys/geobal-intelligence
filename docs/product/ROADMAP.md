# 16-Phase Development Roadmap

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Last Updated:** 2026-12-22

---

## 1. Phase Dependency Flow

```mermaid
flowchart LR
    P0["P0: Foundation & Specs"] --> P1["P1: Design System & UX"]
    P0 --> P2["P2: Backend & Infra"]
    P2 --> P3["P3: Identity & Orgs"]
    P3 --> P4["P4: Farms & Crops"]
    P4 --> P5["P5: CropVision AI"]
    P4 --> P6["P6: PlantHealth"]
    P5 --> P6
    P4 --> P7["P7: AgroClimate"]
    P4 --> P8["P8: GeoAgro"]
    P7 --> P9["P9: PestRisk"]
    P6 --> P9
    P4 --> P10["P10: CropGrowth"]
    P8 --> P10
    P6 --> P11["P11: AgroAdvisor"]
    P7 --> P11
    P9 --> P11
    P8 --> P12["P12: FoodSecurity"]
    P9 --> P12
    P10 --> P12
    P1 --> P13["P13: Offline & Mobile"]
    P11 --> P13
    P12 --> P14["P14: Hardening"]
    P13 --> P14
    P14 --> P15["P15: Pilot & v1.0 RC"]
```

---

## 2. Phase Matrix, Deliverables & Release Progression

| Phase | Name | Key Deliverables | Exit Quality Gate | Target Version | Status |
| --- | --- | --- | --- | --- | --- |
| **0** | Product Foundation | Governance files, PRD, SRS, UX Spec, Roadmap, System/DB/API/Geospatial/Infra Architecture, ML/Dataset/Eval Docs, Security/Privacy/Risk, Release Policy, Closure Report. | All docs verified, links intact, clean local commit. | Pre-alpha | **COMPLETE** |
| **1** | Design System & UX | Brand tokens, typography, accessible React component library, light/dark modes, responsive layouts, Farmer/Operations/Command/Research shell interfaces, localization scaffolding (`en`/`ha`/`yo`/`ig`/`fr`). | Typecheck, lint, WCAG AA contrast check, 360px–1440px visual check. | `v0.1.0-alpha.1` | **CONDITIONALLY VERIFIED** (automated checks & SSR passed; manual browser visual check & `SEC-P1-01` pending) |
| **2** | Backend & Infrastructure | FastAPI modular monolith, PostgreSQL 16 + PostGIS 3.4, Redis 7, MinIO/S3, Alembic baseline migrations, worker skeleton, Docker Compose, `/health/live` & `/health/ready`. | Migration up/down tests, API smoke tests, lint, Compose boot. | `v0.2.0-alpha.1` | **CONDITIONALLY VERIFIED** (ruff, mypy, 18/18 pytest, SQLite migrations & PG `--sql` PostGIS DDL passed; live Docker/PostGIS/Redis containers not installed locally) |
| **3** | Identity & Organizations | Auth (Argon2id, JWT + rotating refresh, MFA for privileged roles), users, 8 RBAC roles, organizations, memberships, `data_access_grants`, `audit_logs`. | Auth, RBAC, IDOR, and cross-tenant isolation automated test suites pass. | `v0.2.0-alpha.2` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy`, 26/26 pytest incl. IDOR/MFA/reuse/rate-limit passed; live PG/Redis containers pending Docker/CI) |
| **4** | Farm & Crop Management | Farms, fields (PostGIS polygons/points), crops (Maize/Rice/Sorghum), crop cycles, crop calendars, field activities, observations, secure image upload pipeline. | Geometry validation, upload security tests, CRUD integration tests. | `v0.3.0-alpha.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy`, 33/33 pytest incl. geodesic area, self-intersection, EXIF stripping, SVG attack, `Idempotency-Key`, IDOR `404`, honest `NOT_TRAINED` passed; live PostGIS/MinIO containers pending Docker/CI) |
| **5** | CropVision AI | Dataset registry & provenance, training pipeline, ONNX CPU-compatible inference service, `NOT_TRAINED` / `MODEL_UNAVAILABLE` states, image quality gate, model registry & evaluation harness. | Contract tests pass; zero fabricated predictions; independent eval harness verified. | `v0.4.0-alpha.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` across `api`/`ml`/`cropvision`, 40/40 `pytest`, static security scan & Phase 1 `pnpm test` passed; `0` datasets downloaded & `0` models trained — baseline remains honest `NOT_TRAINED`; live Docker/`ml` profile & remote GPU training pending approval/infra) |
| **6** | PlantHealth | Plant-health assessments, symptom vs diagnosis separation, severity tracking, nutrient-deficiency flags, expert review queue in Operations, evidence-backed guidance. | Expert review RBAC & workflow integration tests pass. | `v0.4.0-alpha.2` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 48 files, 45/45 `pytest`, static security scan 78 files & Phase 1 `pnpm test` 10/10 passed; draft IPM references pending NARS validation; live PG/PostGIS/Redis/MinIO pending Docker/CI) |
| **7** | AgroClimate | Weather provider adapter (Open-Meteo default), caching, timeouts/retries, fallback handling, historical weather, drought/heat indicators, stale-data flags. | Provider contract tests, timeout/fallback tests, attribution verified. | `v0.5.0-beta.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 52 files, 50/50 `pytest` with offline `MockTransport`, static security scan 84 files & Phase 1 `pnpm test` 10/10 passed; live Open-Meteo network check & PG/Redis containers pending environment/CI) |
| **8** | GeoAgro | Copernicus Sentinel-2 / WaPOR adapter design, SCL cloud masking, NDVI/EVI/NDWI raster pipeline, historical trends, anomaly disclaimers, MapLibre integration. | Synthetic & fixture raster tests, PostGIS geodesic area checks, privacy review. | `v0.6.0-beta.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 56 files, 57/57 `pytest` offline, static security scan 90 files & Phase 1 `pnpm test` 10/10 passed; Copernicus/WaPOR credentials unconfigured, decoupled `requirements-geo.txt` & PG/PostGIS containers pending Python 3.12 container host/CI) |
| **9** | PestRisk | Pest occurrence reports, weather + crop-stage risk modeling with provenance & limitations, regional alert triggers. | Unit/integration tests for risk scoring & alert routing. | `v0.6.0-beta.2` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 60 files, 61/61 `pytest`, static security scan 96 files & Phase 1 `pnpm test` 10/10 passed; heuristic `pestrisk-heuristic-v1.0` only — ML remains `NOT_TRAINED`; NARS validation & live PG/Redis/Docker pending) |
| **10** | CropGrowth | Crop development stage tracking, planting/harvest logs, monitoring timelines, satellite + field growth anomaly comparison. | End-to-end crop cycle timeline tests pass. | `v0.7.0-beta.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 63 files, 64/64 `pytest`, static security scan 101 files & Phase 1 `pnpm test` 10/10 passed; draft height/calendar envelopes pending NARS calibration; live PG/Redis/Docker pending) |
| **11** | AgroAdvisor | Hybrid rules + retrieval + predictive + LLM explanation pipeline, pesticide-safety guardrails, multilingual responses, offline knowledge pack, voice fallback, expert referral. | Safety red-team tests (no invented dosages), i18n coverage checks. | `v0.8.0-beta.1` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 67 files, 71/71 `pytest` incl. red-team safety tests, security scan 107 files & Phase 1 `pnpm test` 10/10 passed; default LLM honest `NOT_CONFIGURED`; draft KB pending NARS validation & live PG/Redis/Docker pending) |
| **12** | FoodSecurity | Aggregated regional indicators, provenance tagging (`OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED`), k-anonymity enforcement, institutional reports & exports, Command Console integration. | Cross-tenant/privacy aggregation tests, export audit logs verified. | `v0.8.0-beta.2` | **CONDITIONALLY VERIFIED** (`ruff`, `mypy` 71 files, 74/74 `pytest`, security scan 113 files & Phase 1 `pnpm test` 10/10 passed; all 18/18 API domains & 8/8 engines implemented; live PG/Redis/MinIO/Docker & frontend Command Console live wiring pending) |
| **13** | Offline & Mobile | Service worker, IndexedDB, offline capture/queue, `Idempotency-Key` sync, conflict resolution UI, low-bandwidth profiling, optional compact on-device ONNX gate. | Offline reload/sync/conflict E2E tests on mobile viewports. | `v0.9.0-beta.1` | **CONDITIONALLY VERIFIED** (`pnpm typecheck`, `pnpm lint`, `pnpm test` 16/16, 4-app Next.js 15 build & backend regression 74/74 `pytest` passed; zero new deps; physical Android/Chrome SW & viewport checks pending) |
| **14** | Production Hardening | OWASP security audit, performance/load tests, WCAG AA audit, DB backup & restore drill, Sentry + OpenTelemetry dashboards, container/dependency scanning, runbooks. | Zero critical/high security findings; verified restore drill & SLO report. | `v0.9.0-rc.1` | **CONDITIONALLY VERIFIED** (static audit `0` hits / 206 files, `ruff`, `mypy` 73 files, `78/78 pytest` [1 warning], `pnpm typecheck`/`lint`, `18/18 pnpm test` incl. WCAG AA, in-process load baseline & SQLite parity drill passed; upstream `pnpm < 12.10.0` & `postcss <= 8.5.22` advisories + live cluster drills open) |
| **15** | Pilot & Production Release | Pilot deployment (approval required), farmer field validation, real-world model evaluation report, institutional demo, production rollout & rollback verification. | All v1.0 PRD acceptance criteria verified + explicit owner release sign-off. | `v1.0.0` | **CONDITIONALLY VERIFIED** (release-readiness pack, PostGIS `base.py` fix, demo-seed & readiness scripts verified locally; **no deployment/tag/push executed**; `v1.0.0 GA = NO-GO` pending live CI, npm advisories, pilot validation, external ML eval & legal sign-off) |

---

## 3. Environment Prerequisites Before Entering Phases 1–2

Observed on host `c:\Users\HP\geobal-intelligence` (2026-12-22):
- **Disk Space Blocker:** `C:\` currently has **1.41 GB free**. Installing Next.js/`pnpm` packages, Python venvs, or Docker images will exhaust disk space. Free ≥ 15–25 GB (or relocate workspace/stores to another drive) before Phase 1/2 installs.
- **Database/Container Gap:** `docker`, `docker-compose`, and `psql` are not currently installed. Provision Docker Desktop (if RAM/disk upgraded) or use lightweight remote/managed dev PostgreSQL + PostGIS + Redis instances.
- **Python Runtime:** Host has Python `3.14.5`. Target Python `3.12` in containers and ML/geospatial virtual environments to ensure wheel compatibility for PyTorch, ONNX Runtime, Rasterio, and GDAL.
- **GPU Constraint:** Host is CPU-only (`Intel UHD Graphics`, `7.78 GB RAM`). Keep local dev CPU-compatible; offload model training (Phase 5+) to approved remote GPU compute only after dataset license and cost approval.
