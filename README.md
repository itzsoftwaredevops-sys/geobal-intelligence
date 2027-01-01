# GEOBAL INTELLIGENCE

> **"Intelligence for Every Farm. Security for Every Harvest."**
>
> *From Crop Detection to Global Agricultural Intelligence.*

GEOBAL INTELLIGENCE is a globally deployable, research-backed Agricultural Intelligence and Food Security platform. It integrates computer vision, plant health diagnostics, weather and climate analytics, satellite Earth observation, pest-risk modeling, crop-growth monitoring, hybrid agricultural advisory, and regional food-security intelligence into a single modular ecosystem with strict privacy, multi-tenant governance, and offline-first accessibility.

---

## Current Project Status

| Phase | Name | Status | Notes |
| --- | --- | --- | --- |
| **Phase 0** | Product Foundation & Architecture Specification | **COMPLETE** | Governance files, PRD, SRS, UX, Roadmap, System/DB/API/Geospatial/Infra Architecture, ML/Dataset/Evaluation, Security/Privacy/Risk, Release Policy, and Closure Report. |
| **Phase 1** | Design System, Localization & Application UX Shells | **CONDITIONALLY VERIFIED** | Shared packages (`shared-types`, `design-system`, `localization`, `ui`) and all 4 Next.js 15 app shells built and verified via typecheck, lint, tests, build, and HTTP SSR smoke checks. Manual browser viewport inspection (`360×740`, `1280×720`) and `SEC-P1-01` (`next>postcss` override) remain open. See [Phase 1 Closure Report](docs/phases/PHASE_1_CLOSURE_REPORT.md). |
| **Phase 2** | Backend Core & Infrastructure | **CONDITIONALLY VERIFIED** | FastAPI modular monolith (`services/api`), 39 domain entities (+ join = 40 tables), Alembic initial migration, PostGIS GiST DDL, Redis/S3/queue adapters, worker runtime, Docker Compose, Nginx, and GitHub Actions CI implemented and verified via `ruff`, `mypy`, `pytest` (18/18), and PG `--sql` DDL. Live Docker/PostGIS/Redis execution pending container environment/CI. See [Phase 2 Closure Report](docs/phases/PHASE_2_CLOSURE_REPORT.md). |
| **Phase 3** | Identity, RBAC, MFA & Organizations | **CONDITIONALLY VERIFIED** | Argon2id auth, JWT + rotating refresh (reuse revocation), encrypted TOTP MFA, rate limiting (`429 Retry-After`), 8-role permission seeds, `/auth`, `/users` (privacy export/erasure), `/organizations`, `data_access_grants`, immutable `audit_logs`, and strict `404` cross-tenant IDOR protection verified via `ruff`, `mypy`, `pytest` (26/26), and static security scan. Live PG/Redis execution pending Docker/CI. See [Phase 3 Closure Report](docs/phases/PHASE_3_CLOSURE_REPORT.md). |
| **Phase 4** | Farm, Field, Crop & Secure Observation Uploads | **CONDITIONALLY VERIFIED** | `/farms`, `/fields` (EPSG:4326 validation + geodesic area), `/crops` (localized catalog, draft `NG` calendars, cycles, activities), `/crop-health` (`Idempotency-Key` replay, 7-step magic-byte/EXIF-stripping image upload, presigned URLs, honest `NOT_TRAINED` `/analyze`), and farm-level RBAC/IDOR checks verified via `ruff`, `mypy`, `pytest` (33/33). Live PostGIS/MinIO execution pending Docker/CI. See [Phase 4 Closure Report](docs/phases/PHASE_4_CLOSURE_REPORT.md). |
| **Phase 5** | CropVision AI Infrastructure, Governance & Inference | **CONDITIONALLY VERIFIED** | `ml/` package (anti-leakage grouped splitting, evaluation/calibration metrics, promotion gate, Pillow blur/brightness/resolution quality gate, replaceable `NotTrained`/`ONNX`/`HTTP` inference backends, license-gated training blueprint), standalone `services/cropvision` microservice + Dockerfile/Compose (`ml` profile), and `/api/v1/ml` governance APIs wired to `/crop-health` persistence. Default remains honest `NOT_TRAINED`; `0` datasets downloaded, `0` models trained. See [Phase 5 Closure Report](docs/phases/PHASE_5_CLOSURE_REPORT.md). |
| **Phase 6** | PlantHealth Diagnostics & Expert Review | **CONDITIONALLY VERIFIED** | `/api/v1/diagnoses` (strict `POSSIBLE_SYMPTOM`/`AI_SCREENING`/`UNCERTAIN` vs `EXPERT_CONFIRMED`/`REJECTED` separation, severity-prioritized `/review-queue`, immutable `/expert-reviews`) and `/api/v1/plant-health` (field summary, timeline history, crop-calendar growth-stage context, nutrient-deficiency candidates, field reports, safety-gated IPM recommendations rejecting banned WHO Class Ia/Ib chemicals & unverified dosages) verified via `ruff`, `mypy` (48 files), `pytest` (45/45), static security scan (78 files), and Phase 1 `pnpm test` (10/10). Live PG/PostGIS/Redis/MinIO pending Docker/CI. See [Phase 6 Closure Report](docs/phases/PHASE_6_CLOSURE_REPORT.md). |
| **Phase 7** | AgroClimate Weather Provider Abstraction & Risk Indicators | **CONDITIONALLY VERIFIED** | Replaceable `OpenMeteoWeatherAdapter` & `SecondaryHttpWeatherAdapter` (`app/adapters/weather.py`) with coordinate rounding, physical-bounds sanitization, timeouts/retries, attribution, and CC BY 4.0 license notes; cache → live → stale cache → persisted DB fallback (`503` honest outage); `/api/v1/climate` (`/forecast`, `/history`, `/indicators`, `/fields/{id}/summary`, `/observations/ingest`) with crop heat thresholds, drought/rainfall/humidity/soil-moisture indicators, and safety-checked guidance verified offline via `ruff`, `mypy` (52 files), `pytest` (50/50), security scan (84 files), and `pnpm test` (10/10). Live Open-Meteo/PG/Redis/Docker pending container host/network validation. See [Phase 7 Closure Report](docs/phases/PHASE_7_CLOSURE_REPORT.md). |
| **Phase 8** | GeoAgro Satellite Adapters, SCL Masking & Vegetation Indices | **CONDITIONALLY VERIFIED** | Replaceable `CopernicusSentinel2Adapter` & `FaoWaporAdapter` (`app/adapters/satellite.py`, honest `PROVIDER_UNAVAILABLE` `503` when unconfigured), pure-Python SCL cloud masking (`< 40%` cloud, `>= 70%` valid pixels), `NDVI`/`EVI`/`NDWI` zonal stats & temporal anomaly detection (`ANOMALY_NOT_DISEASE_CONFIRMATION`), RDP bbox simplification, and `/api/v1/geo` (`/fields/compare`, `/satellite-observations`, `/vegetation-indices`, `/sync`, `/ingest-scene`, `/layers/ndvi`) verified offline via `ruff`, `mypy` (56 files), `pytest` (57/57), security scan (90 files), and `pnpm test` (10/10). Live Copernicus/WaPOR/GDAL/Rasterio/PostGIS/Docker pending credentials & Python 3.12 containers. See [Phase 8 Closure Report](docs/phases/PHASE_8_CLOSURE_REPORT.md). |
| **Phase 9** | PestRisk Heuristic Scoring & Outbreak Alerting | **CONDITIONALLY VERIFIED** | Curated 6-pest catalog across Maize/Rice/Sorghum, deterministic weather + crop-stage + occurrence heuristic engine (`pestrisk-heuristic-v1.0`, ML baseline remains `NOT_TRAINED`), backtest harness, `/api/v1/pest-risk` (`Idempotency-Key` reports, agronomist-only `/verify`, `/assess`, `/risk-assessments`, `/regional-risk`), and `/api/v1/alerts` (`GET /`, `PATCH /{id}/acknowledge`) verified via `ruff`, `mypy` (60 files), `pytest` (61/61), security scan (96 files), and `pnpm test` (10/10). Live PG/Redis/Docker & NARS validation pending. See [Phase 9 Closure Report](docs/phases/PHASE_9_CLOSURE_REPORT.md). |
| **Phase 10** | CropGrowth Phenology Timelines & Anomaly Detection | **CONDITIONALLY VERIFIED** | `/api/v1/crop-growth` (`growth-records` with `Idempotency-Key` replay, `cycles/{id}/harvest` computing `yield_t_per_ha`, unified `cycles/{id}/timeline` separating `FIELD_OBSERVED`/`OBSERVED` vs `SATELLITE_PROXY`/`MODEL_ESTIMATE` and excluding cloud-masked scenes, and `cycles/{id}/anomalies` covering stage delay, draft height range, satellite drop/low vigor with `ANOMALY_NOT_DISEASE_CONFIRMATION`, and overdue harvest) verified via `ruff`, `mypy` (63 files), `pytest` (64/64), security scan (101 files), and `pnpm test` (10/10). Draft height/calendar envelopes pending NARS calibration; live PG/Redis/Docker pending. See [Phase 10 Closure Report](docs/phases/PHASE_10_CLOSURE_REPORT.md). |
| **Phase 11** | AgroAdvisor Hybrid Advisory & Offline Knowledge Base | **CONDITIONALLY VERIFIED** | `/api/v1/advisor` (12-article `en`/`ha`/`yo`/`ig`/`fr` offline KB & `ETag` pack, honest `NOT_CONFIGURED` default LLM adapter + pluggable `OpenAICompatibleExplanationAdapter`, two-stage chemical/POP/dosage/unconfirmed-claim safety guardrails, multi-engine chat with `VOICE_TRANSCRIPT` & `Idempotency-Key`, `ADVISORY_ESCALATION` alerts/notifications, contextual recommendations) verified via `ruff`, `mypy` (67 files), `pytest` (71/71 incl. red-team tests), security scan (107 files), and `pnpm test` (10/10). Full localized technical bodies pending NARS review; live PG/Redis/Docker/LLM provider pending. See [Phase 11 Closure Report](docs/phases/PHASE_11_CLOSURE_REPORT.md). |
| **Phase 12** | FoodSecurity, Institutional Intelligence & Report Exports | **CONDITIONALLY VERIFIED** | `/api/v1/institutions` (`/overview`, `/regional-indicators`, `/vulnerability-map`, `/data-access-grants`) & `/api/v1/reports` (`/generate`, `/`, `/{id}/status`, `/{id}/download`) completing all **18/18** API domains & **8/8** engines with `k=10` farm anonymity, `0.5°` coarse gridding, simulated-data isolation, provenance tagging, CSV-injection neutralization, zero-PII `CSV`/`JSON`/`GEOJSON` exports, and worker audit task — verified via `ruff`, `mypy` (71 files), `pytest` (74/74), security scan (113 files), and `pnpm test` (10/10). Heuristic `foodsecurity-composite-v1.0` only; live PG/Redis/MinIO/Docker pending. See [Phase 12 Closure Report](docs/phases/PHASE_12_CLOSURE_REPORT.md). |
| **Phase 13** | Offline & Mobile Farmer PWA | **CONDITIONALLY VERIFIED** | Service Worker (`sw.js`, honest `503` for offline weather/satellite, Background Sync), native IndexedDB (`geobal-farmer-offline`, 5 stores) + memory fallback, client-side Canvas JPEG compression & EXIF stripping, `Idempotency-Key` sync queue with `409` conflict resolution UI (`KEEP_SERVER`/`KEEP_CLIENT_RETRY`/`DISCARD_LOCAL`), bundled 5-locale offline KB pack, and honest `NOT_TRAINED` on-device ONNX gate wired across all 5 `farmer-web` routes — verified via `pnpm typecheck`, `pnpm lint`, `pnpm test` (16/16), 4-app Next.js 15 build, and backend regression (`74/74 pytest`). Physical Android/Chrome SW install & viewport checks pending. See [Phase 13 Closure Report](docs/phases/PHASE_13_CLOSURE_REPORT.md). |
| **Phase 14** | Production Hardening & Observability | **CONDITIONALLY VERIFIED** | Atomic Redis Lua `INCR`+`EXPIRE` rate limiter, Prometheus `/metrics` (`X-Metrics-Token`), CSP/HSTS/`no-store` headers, hardened Nginx, alert rules, `backup.sh`/`restore.sh` + automated 40-table parity/tamper drill, OWASP static scanner (`0` findings across 206 files, wired into CI), in-process load harness (`0.0%` errors), WCAG 2.1 AA tests (`18/18 pnpm test`), operational runbook, and pytest warnings reduced `40 → 1` (`78/78` passed). Open upstream `pnpm audit --prod` findings (`pnpm < 12.10.0`, `postcss <= 8.5.22`) explicitly disclosed. See [Phase 14 Closure Report](docs/phases/PHASE_14_CLOSURE_REPORT.md). |
| **Phase 15** | Pilot & Production Release Readiness | **CONDITIONALLY VERIFIED** | Fixed `GeoGeometry.load_dialect_impl(None)`, added `verify_demo_seed.py`, `release_readiness_check.py`, pilot plan, validation protocols, and Go/No-Go checklist (`v1.0.0 GA = NO-GO`). See [Phase 15 Closure Report](docs/phases/PHASE_15_CLOSURE_REPORT.md). |
| **Phase 16–23.4** | Supply-Chain, DR, Privacy & Owner Governance | **CONDITIONALLY VERIFIED** | `pnpm@12.30.1` + PostCSS/Vitest/JS remediation, 4 Python lockfiles, CycloneDX SBOMs, PG16/PostGIS backup/restore & tamper drills, live Redis 7 verification, privacy erasure/export reconciliation, owner decision consolidation (`16/16` blockers `OPEN`, `SEC-001` active), and MyPy remediation (`da2ef79` ancestor chain). |
| **Phase 24–24F** | Defense-in-Depth Security & Resource Protection | **CONDITIONALLY VERIFIED** | Image validation hardening, CropVision service authentication, atomic Redis Lua inference rate limiting/quota enforcement, complete unwaived 4-lockfile audit orchestration (`AUDIT_SUMMARY`), and exact-commit CI (`da2ef79`). |
| **Phase 25** | Infrastructure & Operational Engineering | **CONDITIONALLY VERIFIED** | Bounded upload/storage processing, durable job reconciliation, health/readiness probes, graceful shutdown, Nginx proxy CI verification, and resilience controls (`43943b8`). |
| **Phase 26** | AI/ML Engineering & Scientific Governance | **CONDITIONALLY VERIFIED** | Reproducible CPU ML smoke & Torch/ONNX parity verification (`max_abs_diff = 3e-08`), fail-closed `NOT_TRAINED` inference contracts, dataset/evaluation governance (`828169b`). Zero real-world models trained. |
| **Phase 27** | End-to-End Product Engineering | **CONDITIONALLY VERIFIED** | Shared `GeobalApiClient`, memory-only session store, wired routes across all 4 Next.js 15 apps, honest error/empty/offline/loading states, and product workflow regression suite (`b8ba5f3`). |
| **Phase 28–28.1** | System Integration, Performance & Browser Acceptance | **CONDITIONALLY VERIFIED** | Fixed `fetch` receiver-binding defect (`globalThis.fetch`), `420/420` synthetic benchmark, `43`-table / `8`-GiST PostGIS query-plan checks, and `12/12` headless Chrome CDP scenarios verified in CI Run `#66` (`dc56cd3`). |
| **Phase 29** | Release Candidate Engineering & Final Assurance | **IN FINAL ASSURANCE** | Extended browser acceptance (`BROWSER-13`–`15`), reconciled README/SECURITY, consolidated 16 assurance docs under `docs/phase29/`, and prepared draft release notes + Phase 30 owner decision package. **`v1.0.0 GA = NO-GO`**, **`16/16` blockers `OPEN`**, **`SEC-001` active**, **`NOT_TRAINED`**. |

> **Scientific & Data Honesty Notice:** No machine learning models have been trained yet (all CropVision inference contracts default to explicit `NOT_TRAINED` / `MODEL_UNAVAILABLE` states), no external datasets have been downloaded, and no production statistics exist. Any future demonstration environments must visibly label synthetic records with `is_simulated = true`.

---

[Project overview · GEOBAL INTELLIGENCE and crop health](https://abdulganiyyu-dev.web.app/projects/geobal-intelligence)

## Vision & Mission

- **Vision:** Establish a globally accessible agricultural intelligence network that empowers farmers, agricultural institutions, researchers, governments, and food-security organizations with reliable, data-driven intelligence.
- **Mission:** Make advanced agricultural intelligence accessible to every farmer, regardless of geographical location, language, farm size, or internet connectivity.

---

## Product Ecosystem (4 Interconnected Applications)

| Application | Target Users | Purpose |
| --- | --- | --- |
| **GEOBAL FARMER** | Smallholder & commercial farmers, farm managers | Mobile-first offline-capable PWA for farm/field/crop registration, crop scanning, plant-health reports, weather alerts, crop calendar, advisory, and farm history. |
| **GEOBAL OPERATIONS** | Cooperatives, agronomists, extension officers, org admins | Operational dashboard for farmer/farm registries, disease surveillance, expert verification, pest-risk monitoring, weather/satellite views, and org reporting. |
| **GEOBAL COMMAND** | Governments, food-security agencies, country/global admins | Geospatial console for country/regional risk maps, vulnerability indicators, aggregated vegetation & disease trends, and authorized exports with privacy controls. |
| **GEOBAL RESEARCH** | Agricultural & data scientists, approved researchers | Controlled workspace for dataset provenance, training experiments, model versions, evaluation metrics (confusion matrix, precision, recall, Macro F1), and expert annotations. |

---

## The Eight Intelligence Engines

| Engine | Domain | Core Responsibility |
| --- | --- | --- |
| **01 — CropVision** | Computer Vision | Versioned crop/disease classification, image quality checks, severity estimation, unknown-class rejection, explicit `NOT_TRAINED` / `MODEL_UNAVAILABLE` states. |
| **02 — PlantHealth** | Diagnostics | Symptom interpretation, severity tracking, growth-stage context, nutrient-deficiency candidates, expert review, distinguishing symptoms from confirmed diagnoses. |
| **03 — AgroClimate** | Weather & Climate | Provider-abstracted weather forecasts, historical climate, rainfall, heat/drought indicators, soil moisture, and weather-aware recommendations. |
| **04 — GeoAgro** | Geospatial & EO | PostGIS field polygons, Sentinel-2 / WaPOR ingestion, cloud masking, NDVI/EVI/NDWI trends, anomaly detection (never treated as standalone disease confirmation). |
| **05 — PestRisk** | Risk Modeling | Pest occurrence records, environmental/crop-stage risk indicators, historical trends, regional alerts with provenance and limitations. |
| **06 — CropGrowth** | Phenology | Crop calendars, planting/harvest records, growth stages, monitoring timelines, vegetation comparisons, growth anomaly detection. |
| **07 — AgroAdvisor** | Hybrid Advisory | Multilingual (`en`, `ha`, `yo`, `ig`, `fr`) rule + retrieval + model + LLM explanation assistant with expert referral and strict pesticide-safety guardrails. |
| **08 — FoodSecurity** | Regional Intelligence | Aggregated risk, vulnerability, crop-health, and vegetation indicators clearly separating observed, estimated, and forecast values. |

---

## Target Technology Stack

| Layer | Planned Stack |
| --- | --- |
| **Frontend** | Next.js, React, TypeScript (strict), Tailwind CSS, MapLibre GL JS, PWA (Service Worker + IndexedDB) |
| **Backend** | Python 3.12 (target runtime), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, background workers |
| **AI / ML** | PyTorch, TorchVision, OpenCV, scikit-learn, ONNX Runtime, MLflow |
| **Data & Storage** | PostgreSQL 16 + PostGIS 3.4, Redis 7, S3-compatible object storage (MinIO in dev) |
| **Geospatial** | GDAL, Rasterio, GeoPandas, Shapely |
| **DevOps & Observability** | Docker, Docker Compose, GitHub Actions, Nginx, Sentry, OpenTelemetry |

---

## Repository Structure

All 4 frontend applications, 4 shared packages, FastAPI modular monolith (`43` application tables, `8` PostGIS GiST indexes, Alembic head `20261226_0003`), standalone CropVision microservice, `ml/` engineering scaffolding, supply-chain SBOMs, infrastructure scripts, and Phase 0–29 governance documentation exist in this repository.

```text
geobal-intelligence/
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml          # 6-job CI: BE, FE, DR, Live Redis, Migrations, Supply-Chain
├── apps/
│   ├── farmer-web/               # GEOBAL FARMER PWA (port 3001)
│   ├── institutional-console/    # GEOBAL COMMAND console (port 3003)
│   ├── operations-dashboard/     # GEOBAL OPERATIONS dashboard (port 3002)
│   └── research-workspace/       # GEOBAL RESEARCH ML workspace (port 3004)
├── infrastructure/
│   ├── database/                 # PG16/PostGIS backup, restore, drill & init SQL
│   └── docker/                   # api/worker/cropvision Dockerfiles + nginx.conf
├── ml/
│   ├── datasets/                 # Anti-leakage grouped split manifests (SHA-256)
│   ├── evaluation/               # Classification, calibration, OOD & promotion gates
│   ├── inference/                # Image quality gate & replaceable inference backends
│   ├── training/                 # License-gated training blueprint (NOT_TRAINED)
│   └── requirements-train.lock   # Pinned Python training deps
├── packages/
│   ├── design-system/            # Brand tokens, light/dark themes, WCAG AA contrast tests
│   ├── localization/             # en, ha, yo, ig, fr dictionaries & React LocaleProvider
│   ├── shared-types/             # Shared strict TypeScript contracts & GeobalApiClient
│   └── ui/                       # Accessible component library, shells, state banners & charts
├── scripts/                      # Security audit, browser acceptance & verification harnesses
├── services/
│   ├── api/                      # FastAPI modular monolith (18 API domains, 43 app tables, Alembic 20261226_0003)
│   └── cropvision/               # Standalone authenticated CropVision inference service (:8001)
├── docs/
│   ├── architecture/
│   ├── phase23/ ... phase29/     # Governance, remediation, integration & RC assurance docs
│   ├── phases/                   # Historical phase closure reports
│   ├── product/
│   ├── releases/
│   ├── research/
│   └── security/                 # Security policy, audits & 4 committed CycloneDX SBOMs
├── .env.example
├── docker-compose.yml            # Profiles: core, edge (+nginx), ml (+cropvision)
└── ...root configs & governance files
```

### Current Governance & Release State

- **Version baseline:** `0.1.0-alpha.1` (pre-release; no tags or GitHub Releases published)
- **Production GA decision:** **`NO-GO`** (`V1_0_0_RELEASE_ELIGIBLE = FALSE`)
- **Controlled Pilot:** **`BLOCKED (DENIED)`**
- **Operational blockers:** **`16 / 16 OPEN`** (`0` closed)
- **Security hold:** **`SEC-001` ACTIVE**
- **CropVision model status:** **`NOT_TRAINED`** (zero production models trained or promoted)

---

## Backend & Infrastructure Commands

```bash
# Local API quality gates (using services/api/.venv)
cd services/api
ruff check app tests scripts
mypy --python-executable .venv/bin/python app tests scripts
python -m pytest -q tests
alembic upgrade head --sql    # Offline PostgreSQL + PostGIS DDL verification

# Repository static security audit (from repo root)
python scripts/security_audit.py

# Full container stack (requires Docker Desktop + configured .env)
docker compose --profile core up --build
```

## Frontend Workspace Commands

```bash
pnpm install --frozen-lockfile  # Install pinned workspace dependencies
pnpm typecheck                  # Strict TypeScript check across all packages & apps
pnpm lint                       # ESLint 9 + react-hooks + jsx-a11y check
pnpm test                       # Vitest (WCAG contrast, 5-locale parity, API client & UI tests)
pnpm build                      # Build all 4 Next.js 15 applications

# Headless Chrome/Edge browser acceptance (requires built apps)
node scripts/verify_phase28_browser_acceptance.mjs

pnpm dev:farmer                 # http://localhost:3001
pnpm dev:operations             # http://localhost:3002
pnpm dev:command                # http://localhost:3003
pnpm dev:research               # http://localhost:3004
```

---

## Documentation Index

### Product & Design
- [Product Requirements Document (PRD)](docs/product/PRD.md)
- [Software Requirements Specification (SRS)](docs/product/SRS.md)
- [UX & Design System Specification](docs/product/UX_SPECIFICATION.md)
- [16-Phase Development Roadmap](docs/product/ROADMAP.md)

### Architecture & Infrastructure
- [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Database Architecture (PostgreSQL + PostGIS)](docs/architecture/DATABASE_ARCHITECTURE.md)
- [API Architecture (`/api/v1`)](docs/architecture/API_ARCHITECTURE.md)
- [Geospatial Architecture](docs/architecture/GEOSPATIAL_ARCHITECTURE.md)
- [Infrastructure Specification](docs/architecture/INFRASTRUCTURE_SPECIFICATION.md)

### AI/ML & Scientific Governance
- [ML Strategy](docs/research/ML_STRATEGY.md)
- [Dataset Documentation](docs/research/DATASET_DOCUMENTATION.md)
- [Model Evaluation Protocol](docs/research/MODEL_EVALUATION.md)

### Security, Privacy, Risk & Releases
- [Security Architecture](docs/security/SECURITY_ARCHITECTURE.md)
- [Privacy Policy Requirements](docs/security/PRIVACY_POLICY_REQUIREMENTS.md)
- [Risk Register](docs/security/RISK_REGISTER.md)
- [Release Policy & Approval Boundaries](docs/releases/RELEASE_POLICY.md)

### Governance & Phase Reports
- [Contributing Guidelines](CONTRIBUTING.md)
- [Security Disclosure Policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Phase 0 Closure Report](docs/phases/PHASE_0_CLOSURE_REPORT.md)
- [Phase 4 Closure Report](docs/phases/PHASE_4_CLOSURE_REPORT.md)
- [Phase 5 Closure Report](docs/phases/PHASE_5_CLOSURE_REPORT.md)
- [Phase 6 Closure Report](docs/phases/PHASE_6_CLOSURE_REPORT.md)
- [Phase 7 Closure Report](docs/phases/PHASE_7_CLOSURE_REPORT.md)
- [Phase 8 Closure Report](docs/phases/PHASE_8_CLOSURE_REPORT.md)
- [Phase 9 Closure Report](docs/phases/PHASE_9_CLOSURE_REPORT.md)
- [Phase 10 Closure Report](docs/phases/PHASE_10_CLOSURE_REPORT.md)
- [Phase 29 Release Candidate Readiness](docs/phase29/PHASE_29_RELEASE_CANDIDATE_READINESS.md)
- [Phase 29 Operational Blocker Matrix](docs/phase29/PHASE_29_OPERATIONAL_BLOCKER_MATRIX.md)
- [Phase 30 Owner Decision Package (Planning Only)](docs/phase29/PHASE_30_OWNER_DECISION_PACKAGE.md)

---

## Local Development Prerequisites

As documented in [Infrastructure Specification](docs/architecture/INFRASTRUCTURE_SPECIFICATION.md) and [Phase 29 Operational Configuration Readiness](docs/phase29/PHASE_29_OPERATIONAL_CONFIGURATION_READINESS.md):
- Node.js 20+ (LTS) and `pnpm@12.30.1` (exact pinned package manager)
- Python 3.12 recommended for containerized ML/geospatial parity (local Windows verification also runs on Python 3.14.5)
- Docker / PostgreSQL 16 + PostGIS 3.4 / Redis 7 (executed in CI on ephemeral runners)
- Adequate free disk space and RAM for full Next.js multi-app builds and container images

---

## License

Licensed under the [Apache License 2.0](LICENSE) (pending explicit repository owner confirmation prior to any public release or external distribution). Trademarks `GEOBAL INTELLIGENCE` and `GEOBAL` are not granted for unauthorized endorsement use.
