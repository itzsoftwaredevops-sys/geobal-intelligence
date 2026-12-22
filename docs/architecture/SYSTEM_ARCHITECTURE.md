# System Architecture

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Architecture Style:** Modular Monolith Core + Independently Deployable AI & Background Workers
**Last Updated:** 2026-12-22

---

## 1. Architectural Strategy

GEOBAL INTELLIGENCE deliberately avoids premature microservices. The initial platform is structured as a **modular monolith** (`services/api`) enforcing strict internal domain boundaries, paired with **independently deployable** workers for CPU/GPU-bound tasks (`cropvision-inference`, background geospatial/weather/notification worker).

Benefits:
- Simple local development and single transactional PostgreSQL boundary across farms, observations, diagnoses, and audit logs.
- Low operational cost during pilot and early global rollout.
- Clean extraction seams so any intelligence engine (especially `CropVision` or `GeoAgro` raster processing) can scale independently when real traffic warrants it.

---

## 2. Platform Architecture Diagram

```mermaid
flowchart TB
    subgraph Apps["Client Applications"]
        FA["GEOBAL FARMER (Mobile-First PWA)"]
        OP["GEOBAL OPERATIONS (Cooperative Dashboard)"]
        CM["GEOBAL COMMAND (Geospatial Console)"]
        RS["GEOBAL RESEARCH (ML Workspace)"]
    end

    subgraph Gateway["API Gateway / Edge (Nginx + FastAPI /api/v1)"]
        GW["TLS Termination, Rate Limiting, CORS, Auth, RBAC, Validation, Request-ID"]
    end

    subgraph Core["Modular Monolith Core (services/api)"]
        direction LR
        CD["Core Domains: Identity, Orgs, Farms, Fields, Crops, Observations, Recommendations, Alerts, Reports"]
        IE["Intelligence Engines: PlantHealth, AgroClimate, GeoAgro, PestRisk, CropGrowth, AgroAdvisor, FoodSecurity"]
    end

    subgraph Workers["Independently Deployable Workers"]
        CV["CropVision Inference Service (ONNX Runtime / PyTorch)"]
        BG["Background Task Worker (Ingest, Alerts, Exports, Raster Jobs)"]
    end

    subgraph Data["Data Infrastructure"]
        PG["PostgreSQL 16 + PostGIS 3.4"]
        RD["Redis 7 (Cache, Queues, Rate Limits, Revocation)"]
        S3["S3-Compatible Object Storage (MinIO / S3)"]
        MR["Model Registry (MLflow + Artifact Store)"]
    end

    subgraph Ext["External Integrations (Adapter Pattern)"]
        SAT["Satellite: Sentinel-2 / FAO WaPOR"]
        WX["Weather: Open-Meteo / National Met"]
        KB["Agricultural Knowledge Sources (FAO / NARS)"]
        MSG["Messaging Providers (SMS / Push / Email)"]
    end

    FA --> GW
    OP --> GW
    CM --> GW
    RS --> GW

    GW --> CD
    GW --> IE
    CD <--> IE

    IE --> CV
    CD --> BG
    IE --> BG

    CD --> PG
    IE --> PG
    CD --> RD
    BG --> RD
    CD --> S3
    CV --> S3
    CV --> MR
    BG --> S3

    IE --> SAT
    IE --> WX
    IE --> KB
    BG --> MSG
```

---

## 3. Offline-First Sync & CropVision Inference Sequence

```mermaid
sequenceDiagram
    participant F as Farmer PWA (Browser + IndexedDB)
    participant API as FastAPI /api/v1
    participant S3 as Object Storage (Private)
    participant DB as PostgreSQL + PostGIS
    participant CV as CropVision Service

    F->>F: Compress photo locally & store draft in IndexedDB
    alt Device is Offline
        F->>F: Queue mutation with UUID Idempotency-Key
        F-->>F: Show Pending Upload badge (stale data warning on weather)
    else Connectivity Restored / Online
        F->>API: POST /api/v1/observations (Idempotency-Key, metadata, image)
        API->>API: Validate JWT, RBAC, org scope, MIME magic bytes, strip EXIF
        API->>S3: Upload sanitized image to private tenant prefix
        API->>DB: Insert observation + crop_images (atomic)
        API->>CV: Request inference (image key, crop context, model version)
        alt No Trained Model Registered
            CV-->>API: status = NOT_TRAINED (no fake score)
        else Service Unreachable / Timeout
            CV-->>API: status = MODEL_UNAVAILABLE
        else Validated Model Available
            CV-->>API: status = PREDICTED or UNCERTAIN_HUMAN_REVIEW_REQUIRED
        end
        API->>DB: Persist inference_records & plant-health draft
        API-->>F: 201 Created (observation + honest inference status)
    end
```

---

## 4. Internal Domain Boundaries

Every domain module inside `services/api` follows a strict four-layer separation:

1. **API Router Layer (`router.py`):** HTTP concerns only — Pydantic request/response validation, dependency-injected auth/RBAC, pagination, status codes. Zero direct SQL or external SDK calls.
2. **Domain Service Layer (`service.py`):** Business rules, tenant scoping checks, workflow state transitions, audit event emission.
3. **Persistence Layer (`models.py`, `repository.py`):** SQLAlchemy 2.0 ORM models and parameterized queries scoped by `organization_id` / membership.
4. **Adapter / Port Layer (`adapters/`):** Abstract interfaces (`WeatherProvider`, `SatelliteProvider`, `InferenceClient`, `ObjectStore`, `AdvisoryLLMProvider`, `MessagingProvider`) so external vendors and ML models remain replaceable without touching domain logic.

Cross-domain calls occur through public service interfaces rather than mutating another domain's private tables directly.

---

## 5. Target Monorepo Structure

> **Phase 0 Discipline:** Only root governance files and `docs/` exist today. Code directories are created strictly inside the phases that implement them — never as empty placeholders.

```text
geobal-intelligence/
├── apps/                        # Phase 1+ (Next.js / React / TypeScript)
│   ├── farmer-web/              # GEOBAL FARMER PWA
│   ├── operations-dashboard/    # GEOBAL OPERATIONS
│   ├── institutional-console/   # GEOBAL COMMAND
│   └── research-workspace/      # GEOBAL RESEARCH
├── services/                    # Phase 2+ (Python / FastAPI / Workers)
│   ├── api/                     # Modular monolith API & core domains
│   ├── cropvision/              # Inference service boundary
│   ├── planthealth/             # Domain package (mounted in modular monolith)
│   ├── agroclimate/             # Weather adapters & analytics
│   ├── geoagro/                 # Satellite ingestion & raster worker
│   ├── pestrisk/                # Risk scoring module
│   ├── cropgrowth/              # Phenology module
│   ├── agroadvisor/             # Hybrid rules + retrieval + safety layer
│   └── foodsecurity/            # Regional aggregation & reporting
├── packages/                    # Phase 1+ shared TypeScript packages
│   ├── shared-types/
│   ├── api-contracts/           # Generated from FastAPI OpenAPI 3.1
│   ├── ui/
│   ├── design-system/
│   └── localization/            # en, ha, yo, ig, fr bundles
├── ml/                          # Phase 5+ ML workflows (large files gitignored)
│   ├── datasets/                # Provenance manifests & scripts (no raw data in git)
│   ├── training/
│   ├── evaluation/
│   ├── inference/
│   ├── model-registry/
│   └── experiments/
├── infrastructure/              # Phase 2+ Docker, DB init, monitoring, IaC
├── docs/                        # Active since Phase 0
├── scripts/                     # Phase 2+ automation helpers
└── tests/                       # Phase 2+ integration, security & E2E suites
```

---

## 6. Technology Stack & Compatibility Strategy

| Layer | Technology | Version / Runtime Policy | Rationale |
| --- | --- | --- | --- |
| **Frontend Framework** | Next.js (App Router) + React + TypeScript | Pinned LTS/stable minor verified in Phase 1; strict TS | SSR/static flexibility, PWA support, mature ecosystem. |
| **Styling & Design System** | Tailwind CSS + semantic CSS variables | Pinned stable | Clean design tokens, light/dark modes, minimal bundle overhead. |
| **Maps** | MapLibre GL JS | Pinned stable | Open-source WebGL vector tiles without proprietary vendor lock-in. |
| **Backend API** | FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic | Python **3.12** target runtime (Docker/venv) | Strong typing, OpenAPI 3.1 generation, async I/O, reliable wheels. |
| **Database** | PostgreSQL 16 + PostGIS 3.4 | Container/managed pinned minor | Mature relational integrity + industry-standard spatial indexing. |
| **Cache / Queues** | Redis 7 | Pinned minor | Rate limiting, token revocation, short-lived weather cache, job broker. |
| **Object Storage** | S3 API (MinIO local / S3-compatible prod) | Private buckets + presigned URLs | Vendor-neutral storage for crop photos, rasters, and exports. |
| **AI / ML** | PyTorch, TorchVision, OpenCV, scikit-learn, ONNX Runtime, MLflow | CPU-first dev dependencies separated from training extras | Avoids heavy GPU installs during routine API/UI development. |
| **Geospatial** | GDAL, Rasterio, GeoPandas, Shapely | Installed only in `geoagro` worker image | Keeps core API image small, secure, and fast to deploy. |
| **Observability** | OpenTelemetry + Sentry + Structured JSON logs | Added Phase 2 / hardened Phase 14 | End-to-end traceability using `request_id`. |

> **Python 3.14 Note:** The current Windows host has Python `3.14.5`. Because ML and geospatial C-extension wheels (PyTorch, GDAL/Rasterio, ONNX Runtime) frequently lag behind newly released Python minors, all containers and ML/geospatial virtual environments will pin **Python 3.12** until full wheel parity is verified.
