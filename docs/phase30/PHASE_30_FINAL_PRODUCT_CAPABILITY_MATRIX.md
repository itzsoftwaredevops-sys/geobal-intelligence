# Phase 30 — Final Product Capability Matrix

Allowed classification labels strictly follow Section 24 of the Phase 30 directive. Zero real-world usage, farmers served, institutions onboarded, or measurable agricultural impact are claimed.

## 1. Applications (`4`)

| Application | Classification | Verified Scope | Actual Limitations |
| --- | --- | --- | --- |
| **GEOBAL FARMER** (`apps/farmer-web`) | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `SYNTHETICALLY_VERIFIED` | `5` routes, offline IndexedDB/memory queue, Canvas JPEG compression & EXIF strip, `5`-locale bundled KB, `BROWSER-01`–`05`, `07`, `08`, `10`, `11`, `13`, `offline.test.ts` | Client-only upload tested in browser (`API` multipart separate); no physical device/rural 2G-3G field pilot; manual WCAG & native-language review pending |
| **GEOBAL OPERATIONS** (`apps/operations-dashboard`) | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `SYNTHETICALLY_VERIFIED` | Queue & surveillance workbench, loading/empty/error/demo states, authorized/unauthorized review submission (`BROWSER-06`, `09`, `14`, `15`) | Synthetic loopback API mock in browser suite; real agronomist workflow & staffing unverified |
| **GEOBAL COMMAND** (`apps/institutional-console`) | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `SYNTHETICALLY_VERIFIED` | Institutional dashboard shell, routes clean of stale copy (`BROWSER-12`), backed by `k=10` anonymized APIs | No institutional partner onboarding or live regional data feeds |
| **GEOBAL RESEARCH** (`apps/research-workspace`) | `INTEGRATION_SCAFFOLD` / `NOT_TRAINED` | `/`, `/datasets`, `/evaluation` routes (`BROWSER-12`), model governance views | No licensed datasets ingested, no training experiments run, no promoted models |

## 2. Intelligence Engines (`8`)

| Engine | Classification | Current Implementation | Remaining External / Scientific Gates |
| --- | --- | --- | --- |
| **01 CropVision** | `INTEGRATION_SCAFFOLD` / `NOT_TRAINED` | Authenticated microservice (`ISO-28`), Pillow quality gate, CPU ML smoke & ONNX parity (`0.0`), honest `NOT_TRAINED` default | `AI-001`–`AI-004`, `LEG-001`/`LEG-002` |
| **02 PlantHealth** | `IMPLEMENTED_AND_ENGINEERING_VERIFIED` / `REQUIRES_SCIENTIFIC_VALIDATION` | Symptom vs expert-confirmed state separation, review queue, immutable reviews, safety-gated IPM notes | Qualified NARS/agronomist validation (`AI-001`, `AI-004`) |
| **03 AgroClimate** | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `REQUIRES_EXTERNAL_PROVIDER` | Open-Meteo & secondary HTTP adapters, cache/stale/DB fallback, heat/drought indicators | Commercial/API terms (`LEG-001`) & live provider connectivity (`INF-001`) |
| **04 GeoAgro** | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `REQUIRES_EXTERNAL_PROVIDER` | Sentinel-2 / WaPOR adapters, SCL cloud masking, NDVI/EVI/NDWI anomalies with disclaimer, PostGIS GiST | Live credentials, licensing (`LEG-001`), Python 3.12 GDAL/Rasterio staging |
| **05 PestRisk** | `HEURISTIC_ONLY` / `REQUIRES_SCIENTIFIC_VALIDATION` | Curated 6-pest catalog (`pestrisk-heuristic-v1.0`), occurrence/verify APIs, alerts | NARS calibration & field validation (`AI-001`, `AI-004`) |
| **06 CropGrowth** | `HEURISTIC_ONLY` / `REQUIRES_SCIENTIFIC_VALIDATION` | Planting/harvest timelines, yield math, stage-delay/vigor anomalies | Draft `NG` crop calendars require NARS calibration (`AI-001`) |
| **07 AgroAdvisor** | `IMPLEMENTED_BUT_OPERATIONALLY_UNVERIFIED` / `REQUIRES_SCIENTIFIC_VALIDATION` | 12-article `en`/`ha`/`yo`/`ig`/`fr` offline KB, default `NOT_CONFIGURED` LLM, chemical/POP/dosage safety guardrails | Native-language & NARS review; optional LLM provider approval |
| **08 FoodSecurity** | `HEURISTIC_ONLY` / `REQUIRES_OWNER_AUTHORIZATION` | Composite formula (`foodsecurity-composite-v1.0`), `k=10` farm anonymity, `0.5°` grid, CSV/JSON/GeoJSON exports | Legal/institutional sharing governance (`LEG-001`, `LEG-002`) |
