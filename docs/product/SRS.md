# Software Requirements Specification (SRS)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Standard Alignment:** IEEE 830 / ISO/IEC/IEEE 29148 concepts (concise traceable specification)
**Last Updated:** 2026-12-22

---

## 1. Document Purpose & Conventions

This specification defines traceable Functional Requirements (`FR-*`) and Non-Functional Requirements (`NFR-*`) derived from the [PRD](PRD.md). Requirement priority uses:
- **P0:** Mandatory foundation / safety / security / release blocker.
- **P1:** Core v1.0 capability.
- **P2:** Post-core enhancement within roadmap or v1.x.

---

## 2. Functional Requirements

### 2.1 Identity, Access & Organizations (`FR-AUTH`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-AUTH-01` | P0 | The system shall support user registration, login, logout, password recovery, and session revocation using secure Argon2id password hashing and short-lived tokens. | Phase 3 |
| `FR-AUTH-02` | P0 | The system shall enforce the 8 RBAC roles (`FARMER`, `FARM_MANAGER`, `EXTENSION_OFFICER`, `AGRONOMIST`, `RESEARCHER`, `ORGANIZATION_ADMIN`, `COUNTRY_ADMIN`, `GLOBAL_ADMIN`) strictly on the backend. | Phase 3 |
| `FR-AUTH-03` | P0 | The system shall enforce organization-level tenant isolation on every API query so users cannot read/modify another organization's private data by changing resource UUIDs. | Phase 3 |
| `FR-AUTH-04` | P0 | The system shall require TOTP MFA for privileged roles (`ORGANIZATION_ADMIN`, `COUNTRY_ADMIN`, `GLOBAL_ADMIN`). | Phase 3 |
| `FR-AUTH-05` | P0 | The system shall record immutable `audit_logs` for auth events, role changes, exports, data access grants, expert reviews, and model promotions. | Phase 3 |
| `FR-AUTH-06` | P1 | Organizations shall manage memberships, invitations, and explicit `data_access_grants` with expiration timestamps. | Phase 3 |

### 2.2 Farm, Field & Crop Management (`FR-FARM`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-FARM-01` | P0 | Authorized users shall register, view, update, and archive farms associated with an organization and owner/manager memberships. | Phase 4 |
| `FR-FARM-02` | P0 | Users shall register multiple fields per farm using point coordinates or GeoJSON polygons validated by PostGIS (`EPSG:4326`). | Phase 4 |
| `FR-FARM-03` | P0 | Users shall register crop varieties (initially Maize, Rice, Sorghum), planting dates, and crop cycles linked to specific fields. | Phase 4 |
| `FR-FARM-04` | P1 | The system shall provide configurable country/crop calendars and track field activities (planting, weeding, irrigation, scouting, harvest). | Phase 4 |
| `FR-FARM-05` | P0 | Farmers shall submit multimodal field observations with optional compressed photographs, free-text notes, and offline client-generated UUIDs. | Phase 4 |

### 2.3 CropVision AI (`FR-CV`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-CV-01` | P0 | The inference service shall expose a versioned prediction interface returning status (`PREDICTED`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, `NOT_TRAINED`, `MODEL_UNAVAILABLE`), `model_version`, confidence, and timestamp. | Phase 5 |
| `FR-CV-02` | P0 | When no validated trained model artifact is registered/loaded, the API **shall** return `NOT_TRAINED` or `MODEL_UNAVAILABLE` rather than mocked predictions. | Phase 5 |
| `FR-CV-03` | P0 | The pipeline shall perform image-quality checks (blur, brightness, resolution, format) prior to inference and return actionable recapture guidance on poor-quality inputs. | Phase 5 |
| `FR-CV-04` | P1 | Predictions below calibrated confidence thresholds or flagged out-of-distribution shall return `UNCERTAIN_HUMAN_REVIEW_REQUIRED` and enqueue an expert review item. | Phase 5 |
| `FR-CV-05` | P1 | Every inference request shall be persisted in `inference_records` linked to the uploaded image, model version, latency, and outcome. | Phase 5 |
| `FR-CV-06` | P2 | Support severity estimation and object-detection bounding boxes when validated datasets/models exist. | Phase 5+ |

### 2.4 PlantHealth (`FR-PH`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-PH-01` | P0 | Plant-health assessments shall explicitly differentiate `possible_symptom` / `ai_screening` from `expert_confirmed` diagnoses. | Phase 6 |
| `FR-PH-02` | P0 | Agronomists/extension officers shall inspect observations in a review queue and record `expert_reviews` (confirm, reclassify, reject, request more photos). | Phase 6 |
| `FR-PH-03` | P1 | Assessments shall associate crop growth stage, severity level, and candidate nutrient-deficiency indicators alongside visual findings. | Phase 6 |
| `FR-PH-04` | P1 | Every farm/field shall preserve a chronological history of plant-health records and linked guidance. | Phase 6 |

### 2.5 AgroClimate (`FR-CLIM`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-CLIM-01` | P0 | Weather integrations shall be implemented behind a provider interface (Open-Meteo default; pluggable national/commercial providers). | Phase 7 |
| `FR-CLIM-02` | P1 | The system shall store and serve historical and forecast temperature, rainfall, humidity, heat-risk, drought indicators, and soil moisture (where available). | Phase 7 |
| `FR-CLIM-03` | P0 | Responses shall include provider attribution, retrieval timestamp, and `is_cached` / `is_stale` flags. | Phase 7 |
| `FR-CLIM-04` | P1 | Weather adapters shall implement explicit timeouts, bounded retries, caching, and graceful fallback when upstream services fail. | Phase 7 |

### 2.6 GeoAgro (`FR-GEO`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-GEO-01` | P0 | All uploaded field polygons shall pass PostGIS validity checks and compute geodesically accurate area (hectares). | Phase 8 |
| `FR-GEO-02` | P1 | Satellite ingestion shall use a provider adapter prioritizing Copernicus Sentinel-2 (STAC) and FAO WaPOR. | Phase 8 |
| `FR-GEO-03` | P0 | Vegetation indices (NDVI, EVI, NDWI) shall apply cloud masking (`SCL`) and record cloud-cover percentage & quality flags before storage. | Phase 8 |
| `FR-GEO-04` | P0 | Vegetation anomaly responses shall carry an explicit disclaimer stating anomalies are non-specific stress indicators and **never** independently confirm crop disease. | Phase 8 |
| `FR-GEO-05` | P1 | Support historical vegetation trend comparisons across crop cycles and authorized field comparisons. | Phase 8 |

### 2.7 PestRisk (`FR-PEST`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-PEST-01` | P1 | Users shall log structured pest occurrence reports linked to fields, crops, growth stages, and optional images. | Phase 9 |
| `FR-PEST-02` | P1 | Risk assessments shall combine weather conditions, crop stage, and historical pest observations, explicitly returning model provenance, confidence, and limitations. | Phase 9 |
| `FR-PEST-03` | P1 | Trigger regional pest alerts when validated risk thresholds are exceeded within a geographic area. | Phase 9 |

### 2.8 CropGrowth (`FR-GROW`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-GROW-01` | P1 | Track expected vs observed crop development stages (BBCH or simplified agronomic stage mapping per crop). | Phase 10 |
| `FR-GROW-02` | P1 | Combine field growth observations with vegetation index timelines to flag potential growth anomalies for review. | Phase 10 |

### 2.9 AgroAdvisor (`FR-ADV`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-ADV-01` | P0 | Advisory engine shall follow a hybrid pipeline: validated agronomic rules → curated knowledge retrieval → predictive outputs → optional LLM explanation/translation → human expert referral. | Phase 11 |
| `FR-ADV-02` | P0 | System guardrails shall prohibit LLMs from inventing pesticide dosages, unapproved chemical mixes, or definitive diagnoses. Chemical guidance may only quote expert-validated regulatory entries. | Phase 11 |
| `FR-ADV-03` | P1 | Support multilingual responses (`en`, `ha`, `yo`, `ig`, `fr`) and an offline curated knowledge library accessible without connectivity. | Phase 11 |
| `FR-ADV-04` | P2 | Support browser voice input/output where device/browser APIs permit, with graceful text fallback. | Phase 11 |

### 2.10 FoodSecurity (`FR-FS`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-FS-01` | P1 | Aggregate authorized observations, risk assessments, and vegetation trends into country/regional indicators while preserving k-anonymity thresholds. | Phase 12 |
| `FR-FS-02` | P0 | Every indicator and exported report shall tag its data provenance class: `OBSERVED`, `MODEL_ESTIMATE`, `FORECAST`, or `SIMULATED`. | Phase 12 |
| `FR-FS-03` | P1 | Provide authorized institutional export endpoints (CSV/GeoJSON/PDF summary) controlled by `data_access_grants` and logged in `audit_logs`. | Phase 12 |

### 2.11 Offline & Mobile (`FR-OFF`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-OFF-01` | P0 | Farmer PWA shall install cleanly and load its cached app shell, farm records, and offline advisory library without network connectivity. | Phase 13 |
| `FR-OFF-02` | P0 | Offline observations and compressed images shall persist in IndexedDB and synchronize idempotently via `Idempotency-Key` when connectivity returns. | Phase 13 |
| `FR-OFF-03` | P1 | Conflict detection shall preserve conflicting edits rather than silently overwriting farmer data. | Phase 13 |
| `FR-OFF-04` | P2 | Enable optional lightweight on-device ONNX inference only when a validated compact model passes accuracy/latency gates. | Phase 13 |

### 2.12 Research & Governance (`FR-GOV`)

| ID | Priority | Requirement | Target Phase |
| --- | --- | --- | --- |
| `FR-GOV-01` | P0 | Dataset registry shall store license verification status, provenance, split methodology, and version hashes before any dataset enters training. | Phase 5 |
| `FR-GOV-02` | P0 | Model promotion to staging or production shall require recorded evaluation metrics (including external validation) and human sign-off. | Phase 5 / 15 |
| `FR-GOV-03` | P0 | All synthetic/demo rows shall set `is_simulated = true` and remain excluded from production metrics by default. | Phase 2 |

---

## 3. Non-Functional Requirements

| ID | Category | Requirement | Target / Metric |
| --- | --- | --- | --- |
| `NFR-PERF-01` | Mobile Bandwidth | Farmer PWA initial JS bundle & assets shall optimize for 3G/intermittent Android networks. | Target < 250 KB gzipped critical shell JS; client-side image compression before upload (target ≤ 500 KB default). |
| `NFR-PERF-02` | API Latency | Standard CRUD REST endpoints shall respond rapidly under nominal load. | p95 ≤ 300 ms (excluding external weather/satellite/ML calls). |
| `NFR-PERF-03` | Inference Latency | CPU-compatible ONNX inference shall remain viable without GPU dependency in dev/edge pilots. | Target ≤ 2.0 s per image on reference CPU container (to be benchmarked in Phase 5; not yet measured). |
| `NFR-SEC-01` | Auth & Isolation | OWASP ASVS Level 2 target for auth, session, access control, and tenant isolation. | 0 unresolved critical/high IDOR or auth findings. |
| `NFR-SEC-02` | Upload Safety | Enforce MIME magic-byte inspection, pixel limits, EXIF stripping, size caps (e.g., 10 MB raw max), and private object storage. | Verified via negative upload security tests in Phase 4/5. |
| `NFR-SEC-03` | Encryption | TLS 1.2+ in transit; encrypted storage volumes and secrets management at rest. | Zero plaintext secrets in repo/logs. |
| `NFR-OFF-01` | Resilience | Farmer workflows must gracefully degrade offline without data loss or false "live data" indicators. | Offline queue survives page reload and browser restart. |
| `NFR-A11Y-01` | Accessibility | Meet WCAG 2.1 Level AA contrast, keyboard navigation, focus states, and touch target sizing. | ≥ 4.5:1 text contrast; ≥ 48×48 px mobile touch targets. |
| `NFR-SCI-01` | Scientific Integrity | All AI/risk outputs carry provenance, confidence, model version, and explicit uncertainty/unavailable states. | 100% schema enforcement via Pydantic contracts. |
| `NFR-I18N-01` | Localization | Zero hardcoded UI strings in application components; locale keys extracted for `en`, `ha`, `yo`, `ig`, `fr`. | Lint/check enforcement starting Phase 1. |
| `NFR-OBS-01` | Observability | Structured JSON logs with `request_id`, OpenTelemetry tracing hooks, Sentry error capture, and liveness/readiness probes. | Operational by Phase 2 / hardened Phase 14. |
| `NFR-REC-01` | Recovery | Automated database backups and object-storage versioning with verified restore procedure. | Restore drill executed and documented in Phase 14. |
