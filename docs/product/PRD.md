# Product Requirements Document (PRD)

**Product:** GEOBAL INTELLIGENCE
**Tagline:** *"Intelligence for Every Farm. Security for Every Harvest."*
**Alternative Message:** *"From Crop Detection to Global Agricultural Intelligence."*
**Version:** 0.1.0 (Phase 0 Baseline)
**Status:** Draft Baseline — Ready for Owner Review
**Last Updated:** 2026-12-22

---

## 1. Vision, Mission & Product Philosophy

### 1.1 Vision
Establish a globally accessible agricultural intelligence network that empowers farmers, agricultural institutions, researchers, governments, and food-security organizations with reliable, data-driven intelligence.

### 1.2 Mission
Make advanced agricultural intelligence accessible to every farmer, regardless of geographical location, language, farm size, or internet connectivity.

### 1.3 Core Product Philosophy
GEOBAL INTELLIGENCE must **not** become merely another single-purpose plant photo classifier. Its defining differentiation is the synthesis of multiple complementary intelligence sources — field observations, computer vision, plant-health records, weather/climate data, satellite vegetation trends, crop-stage calendars, pest-risk indicators, and expert-reviewed advisory — while enforcing strict privacy, scientific honesty, and multi-tenant data governance.

Every farm observation connects upward into authorized institutional intelligence without exposing individual farmer identities or exact coordinates to unauthorized parties.

---

## 2. Target Crops (Initial Release Scope)

Initial supported crops for Phase 4–15 engineering and scientific validation:

1. **Maize** (*Zea mays*)
2. **Rice** (*Oryza sativa* / *Oryza glaberrima*)
3. **Sorghum** (*Sorghum bicolor*)

Disease and pest categories for each crop are **strictly gated** on verified dataset availability, licensing approval, and agronomic expert review. Additional crops will be added through configurable country crop profiles.

---

## 3. User Personas & Role Taxonomy

The platform enforces eight backend-verified RBAC roles:

| Role | Primary App | Persona & Responsibilities | Data Scope |
| --- | --- | --- | --- |
| `FARMER` | GEOBAL FARMER | Smallholder or commercial grower registering farms/fields, uploading crop photos, reading weather/advisory, recording activities. | Own farms, fields, observations, and advisory sessions. |
| `FARM_MANAGER` | GEOBAL FARMER | Oversees multiple fields or hired labor on behalf of a farm operation. | Explicitly assigned farms via `farm_memberships`. |
| `EXTENSION_OFFICER` | GEOBAL OPERATIONS | Field agent supporting clusters of farmers, collecting verified field reports, triaging alerts. | Assigned organization & participating farmers (consented). |
| `AGRONOMIST` | GEOBAL OPERATIONS | Certified specialist reviewing uncertain AI outputs, validating diagnoses, approving recommendations. | Assigned organization cases & expert review queue. |
| `RESEARCHER` | GEOBAL RESEARCH | Agricultural or data scientist managing datasets, annotations, experiments, and model evaluations. | Approved de-identified datasets & ML experiment records. |
| `ORGANIZATION_ADMIN` | GEOBAL OPERATIONS | Cooperative, NGO, or enterprise administrator managing memberships, farms, exports, and org policies. | Single organization tenant (strict isolation). |
| `COUNTRY_ADMIN` | GEOBAL COMMAND | National ministry or country program lead reviewing anonymized regional risk indicators and reports. | Country-level aggregated intelligence + authorized grants. |
| `GLOBAL_ADMIN` | GEOBAL COMMAND | Platform operator managing global configuration, organizations, audit oversight, and model promotion gates. | Global administrative scope with mandatory MFA and audit logging. |

---

## 4. Product Ecosystem (Four Interconnected Applications)

### 4.1 GEOBAL FARMER (Mobile-First PWA)
- **Objective:** Intuitive, low-bandwidth, offline-capable agricultural companion for farmers, including users with limited technical experience.
- **Core Capabilities:** Registration & login, personal dashboard, farm & multi-field registration, crop registration, crop scanner (photo capture + client-side compression), disease analysis (with clear uncertainty/unavailable states), plant-health reports, weather forecasts & warnings, crop-specific advisory, crop calendar, crop-growth monitoring, pest alerts, farm history, notifications, offline queue & sync status, language switching (`en`, `ha`, `yo`, `ig`, `fr`).

### 4.2 GEOBAL OPERATIONS (Institutional Dashboard)
- **Objective:** Daily operational command center for cooperatives, extension teams, and agronomists.
- **Core Capabilities:** Organizational overview, farmer & membership management, farm/field registry, disease surveillance queue, crop-health monitoring, pest-risk tracking, weather analytics, satellite vegetation views, field observations, **human expert verification workflow**, institutional reports & CSV/GeoJSON exports, organization administration.

### 4.3 GEOBAL COMMAND (Geospatial Intelligence Console)
- **Objective:** High-level decision-support console for governments, research bodies, and food-security organizations.
- **Core Capabilities:** Global & country-level agricultural overview, regional risk maps (MapLibre GL JS), agricultural vulnerability indicators, aggregated disease observation distribution, crop-health trends, environmental monitoring, satellite vegetation analytics, food-production risk indicators, geographic filtering, institutional reports, authorized data exports via `data_access_grants`.
- **Governance Rule:** Never fabricate real-world global statistics. Demo/pilot simulated data must carry a persistent, unmistakable simulated-data label.

### 4.4 GEOBAL RESEARCH (Controlled ML & Science Workspace)
- **Objective:** Auditable scientific workspace for reproducible AI development and expert annotation.
- **Core Capabilities:** Dataset registry & provenance tracking, license verification records, model version registry, training experiment tracking (MLflow-compatible), confusion matrices, precision/recall/Macro F1 evaluation views, independent external validation results, model deployment history, research documentation, expert annotation workflows.

---

## 5. The Eight Intelligence Engines

| Engine | Name | Core Capabilities | Mandatory Scientific / Safety Guardrails |
| --- | --- | --- | --- |
| 01 | **CropVision** | Crop/disease classification, healthy vs unhealthy screening, symptom recognition, object detection, image-quality assessment, severity estimation, confidence scores, unknown-class rejection, inference history. | Replaceable, versioned inference service. Never fabricate predictions. Must return explicit `NOT_TRAINED` or `MODEL_UNAVAILABLE` if no validated model is loaded. |
| 02 | **PlantHealth** | Plant-health assessments, symptom interpretation, severity tracking, growth-stage context, possible nutrient-deficiency flags, historical records, expert review, treatment/prevention guidance. | Always distinguish *possible symptoms* from *confirmed diagnoses*. Confirmed status requires qualified expert review. |
| 03 | **AgroClimate** | Weather forecasts, historical weather, rainfall analysis, temperature monitoring, humidity, heat-risk & drought indicators, soil moisture (when available), weather-aware recommendations. | Provider abstraction (`Open-Meteo` default, pluggable national/commercial providers). Clearly mark stale cached data when offline. |
| 04 | **GeoAgro** | Farm boundary registration, coordinates/polygons (PostGIS), Sentinel-2 & FAO WaPOR ingestion, cloud masking, NDVI/EVI/NDWI trends, land-use notes, field comparisons, vegetation anomaly detection. | Apply cloud masking & quality checks. **Never claim vegetation anomalies independently confirm crop disease.** |
| 05 | **PestRisk** | Pest occurrence records, environmental risk indicators, crop-stage context, weather-driven risk scores, historical observations, regional risk analysis, outbreak alerts. | Every risk output must include model provenance, confidence, and explicit limitations. |
| 06 | **CropGrowth** | Crop calendars, development stages, planting/harvest records, growth observations, field monitoring timelines, vegetation comparisons, growth anomaly detection. | Clearly distinguish farmer-logged stage observations from satellite-derived phenology proxies. |
| 07 | **AgroAdvisor** | Conversational advisory, context-aware guidance, multilingual responses, voice input/output where supported, offline knowledge library, crop-specific & weather-aware advice, expert referral. | Hybrid stack: validated rules → knowledge retrieval → model outputs → LLM for explanation/translation → human review. **LLMs must never invent pesticide dosages, disease diagnoses, or unsafe treatment instructions.** |
| 08 | **FoodSecurity** | Regional agricultural risk, crop-health aggregation, environmental vulnerability indicators, disease distribution, vegetation trends, reporting, authorized institutional APIs. | Clearly distinguish *observed measurements*, *model-derived estimates*, and *forecasts*. Apply k-anonymity before sharing regional views. |

---

## 6. Globalization, Localization & Offline-First Requirements

### 6.1 Initial Languages
- English (`en`) — default reference language.
- Hausa (`ha`).
- Yoruba (`yo`).
- Igbo (`ig`).
- French (`fr`).

Architecture must support externalized locale bundles, right-to-left readiness for future expansion, localized units (hectares/acres, mm/inches, °C/°F), country-specific crop calendars, time zones (stored internally in UTC), and country-specific agricultural regulations.

### 6.2 Offline-First Operation
- Installable Progressive Web App with service worker caching of application shell and static advisory library.
- IndexedDB persistence for local farm/field records, captured compressed images, drafts, and queued mutations.
- Background Sync (with manual retry fallback on browsers lacking Background Sync API).
- Explicit sync status indicators (`Synced`, `Pending Upload`, `Sync Failed`, `Offline — Cached Data`).
- Deterministic conflict resolution (server timestamps + client mutation UUIDs / `Idempotency-Key`, surfacing conflicts for user review when fields diverge).
- Lightweight on-device ONNX inference strictly optional and enabled only after a validated compact model passes mobile benchmarks.
- Never display stale cached weather or satellite layers as "live" or "current".

---

## 7. Demo, Simulated & Production Data Governance

- Demo and production configurations must be strictly separated via environment settings.
- All synthetic seed records (farmers, organizations, farms, fields, crop cycles, observations, weather, satellite indices, diagnoses, recommendations) carry `is_simulated = true` in the database and a visible `SIMULATED / DEMO DATA` badge in every UI surface and exported report.
- Simulated observations must never be aggregated into real-world institutional statistics without explicit isolation.

---

## 8. Non-Goals for v1.0

- Automated autonomous drone flight control or hardware IoT firmware engineering.
- Direct financial lending, crop insurance underwriting, or marketplace payment settlement.
- Fully autonomous chemical prescription without agronomic expert validation.
- Training foundation vision/language models from scratch on local developer hardware.

---

## 9. v1.0 Production Acceptance Criteria

GEOBAL v1.0 shall **not** be declared production-ready until all of the following are evidenced:

1. All released modules function end-to-end across critical user workflows.
2. Backend authentication, MFA (privileged roles), RBAC, and cross-tenant isolation pass automated tests.
3. Farmer PII, coordinates, and uploaded photos pass security and privacy verification.
4. CropVision has documented, leak-free, independent external evaluation evidence.
5. Low-confidence, unknown-class, and unavailable-model states are properly enforced.
6. Weather and satellite provider adapters handle timeouts, fallbacks, and attribution correctly.
7. Geospatial calculations (PostGIS areas, SCL cloud masking, NDVI bounds) are verified.
8. Agricultural recommendations and advisory rules carry expert agronomic validation.
9. Offline capture, queuing, sync, conflict handling, and stale-data warnings are verified on mobile viewports.
10. Database backup and restore drills succeed.
11. Monitoring, alerting, security review, pilot validation report, documentation, and rollback procedures are complete.
