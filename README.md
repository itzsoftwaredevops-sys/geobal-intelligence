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
| **Phase 1–15** | Application, Infrastructure, AI, Geospatial, Offline, Hardening & Pilot | **PLANNED** | No application code, trained models, or downloaded datasets exist yet. See [Development Roadmap](docs/product/ROADMAP.md). |

> **Scientific & Data Honesty Notice:** No machine learning models have been trained yet (all CropVision inference contracts default to explicit `NOT_TRAINED` / `MODEL_UNAVAILABLE` states), no external datasets have been downloaded, and no production statistics exist. Any future demonstration environments must visibly label synthetic records with `is_simulated = true`.

---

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

Phase 0 deliberately contains only root governance files and architecture documentation — **no empty application directories are created** ahead of their implementation phases.

### Created in Phase 0

```text
geobal-intelligence/
├── .github/
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/
│   ├── architecture/
│   │   ├── API_ARCHITECTURE.md
│   │   ├── DATABASE_ARCHITECTURE.md
│   │   ├── GEOSPATIAL_ARCHITECTURE.md
│   │   ├── INFRASTRUCTURE_SPECIFICATION.md
│   │   └── SYSTEM_ARCHITECTURE.md
│   ├── phases/
│   │   └── PHASE_0_CLOSURE_REPORT.md
│   ├── product/
│   │   ├── PRD.md
│   │   ├── ROADMAP.md
│   │   ├── SRS.md
│   │   └── UX_SPECIFICATION.md
│   ├── releases/
│   │   └── RELEASE_POLICY.md
│   ├── research/
│   │   ├── DATASET_DOCUMENTATION.md
│   │   ├── ML_STRATEGY.md
│   │   └── MODEL_EVALUATION.md
│   └── security/
│       ├── PRIVACY_POLICY_REQUIREMENTS.md
│       ├── RISK_REGISTER.md
│       └── SECURITY_ARCHITECTURE.md
├── .editorconfig
├── .gitattributes
├── .gitignore
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
└── SECURITY.md
```

### Planned in Phases 1–15

- `apps/` (`farmer-web`, `operations-dashboard`, `institutional-console`, `research-workspace`)
- `services/` (`api`, `cropvision`, `planthealth`, `agroclimate`, `geoagro`, `pestrisk`, `cropgrowth`, `agroadvisor`, `foodsecurity`)
- `packages/` (`shared-types`, `api-contracts`, `ui`, `design-system`, `localization`)
- `ml/` (`datasets`, `training`, `evaluation`, `inference`, `model-registry`, `experiments`)
- `infrastructure/` (`docker`, `database`, `deployment`, `monitoring`, `security`)
- `scripts/` and `tests/`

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

---

## Local Development Prerequisites (Before Phases 1–2)

As documented in [Infrastructure Specification](docs/architecture/INFRASTRUCTURE_SPECIFICATION.md) and [Phase 0 Closure Report](docs/phases/PHASE_0_CLOSURE_REPORT.md), local application engineering requires:
- Node.js 20+ (LTS) and `pnpm` (already installed: Node v24.19.0, pnpm 12.8.1)
- Python 3.12 recommended for ML/geospatial compatibility (host currently has Python 3.14.5)
- Docker / PostgreSQL 16 + PostGIS 3.4 / Redis 7 (or approved lightweight remote dev instances)
- Sufficient free disk space (current host `C:\` has ~1.41 GB free — must be expanded before installing dependencies or container images)

---

## License

Drafted under the [Apache License 2.0](LICENSE) (pending explicit repository owner confirmation prior to any public release). Trademarks `GEOBAL INTELLIGENCE` and `GEOBAL` are not granted for unauthorized endorsement use.
