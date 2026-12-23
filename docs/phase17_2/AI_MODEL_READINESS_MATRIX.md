# GEOBAL INTELLIGENCE — AI Model Readiness Matrix (All 8 Intelligence Engines)

**Phase:** Phase 17.2 — Workstream E
**Date:** 2026-12-23
**Baseline Commit:** `7db8237678da209b8cdc6d31f1a91a634ed2baef`
**Honesty Rule:** **Zero** datasets have been downloaded (`0 B`), **zero** ML models have been trained, and **zero** field accuracy metrics exist. No engine may be marketed or presented as validated production AI.

---

| # | Engine | Code Implementation | Real ML Model Exists? | Trained? | Dataset Provenance & License | Splitting / Leakage Prevention | Independent Eval | Expert Agronomic Validation | Production Eligibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **CropVision** | `ml/inference/engine.py`, `quality.py`, `ml/training/train_cropvision.py`, `services/cropvision/` | Harness only (`NotTrainedInferenceBackend`, `OnnxRuntimeInferenceBackend` stub) | **NO (`NOT_TRAINED`)** | None downloaded (`0 B`); candidates pending license check | Anti-leakage `FARM_GROUPED` / `GEO_REGION_GROUPED` splitter implemented (`ml/datasets/splitting.py`) | **NO** (synthetic fixture unit tests only) | **NO** | **NOT TRAINED / NOT PRODUCTION READY** |
| 2 | **PlantHealth** | `services/api/app/services/plant_health.py` | No (deterministic rule/safety checks & review workflow) | N/A (rules) | Draft guidance pending NARS validation | N/A | **NO** | **NO (`DRAFT_PENDING_NARS_VALIDATION`)** | **NOT VALIDATED / NOT PRODUCTION READY** |
| 3 | **AgroClimate** | `services/api/app/services/agro_climate.py`, `adapters/weather.py` | No (external weather provider adapter + deterministic thresholds) | N/A (provider/rules) | Open-Meteo adapter tested with offline `MockTransport`; live smoke test pending | N/A | **NO** (live provider check pending) | **NO** (threshold calibration pending) | **NOT VALIDATED / NOT PRODUCTION READY** |
| 4 | **GeoAgro** | `services/api/app/services/geo_agro.py`, `geospatial.py` | No (NDVI/SCL cloud-masking math + satellite adapter) | N/A (remote sensing) | Copernicus Sentinel-2 adapter tested offline; credentials & live scene check pending | N/A | **NO** | **NO** (enforces `ANOMALY_NOT_DISEASE_CONFIRMATION`) | **NOT VALIDATED / NOT PRODUCTION READY** |
| 5 | **PestRisk** | `services/api/app/services/pest_risk.py` | **NO** (`pestrisk-heuristic-v1.0` additive rules; `is_ml_model=False`, confidence capped `0.75`) | **NO (`NOT_TRAINED`)** | 6-pest draft catalog; no empirical outbreak dataset | Backtest harness tested on fixtures only | **NO** | **NO (`DRAFT_PENDING_NARS_VALIDATION`)** | **NOT TRAINED / NOT VALIDATED / NOT PRODUCTION READY** |
| 6 | **CropGrowth** | `services/api/app/services/crop_growth.py` | No (calendar/phenology alignment & conservative height envelopes) | N/A (rules) | Draft height/stage envelopes pending regional NARS calibration | N/A | **NO** | **NO (`DRAFT_PENDING_NARS_VALIDATION`)** | **NOT VALIDATED / NOT PRODUCTION READY** |
| 7 | **AgroAdvisor** | `services/api/app/services/agro_advisor.py`, `adapters/advisor_llm.py` | Optional LLM explanation adapter defaults to `NOT_CONFIGURED` (`RuleGroundedOnlyAdapter`); **no fine-tuned model** | **NO** | 12-article 5-locale draft KB (`geobal-kb-2026.12-draft`, `DRAFT_PENDING_NARS_VALIDATION`) | N/A | Red-team safety guardrail tests pass only | **NO (`DRAFT_PENDING_NARS_VALIDATION`)** | **NOT VALIDATED / NOT PRODUCTION READY** |
| 8 | **FoodSecurity** | `services/api/app/services/food_security.py` | No (`foodsecurity-composite-v1.0` heuristic aggregator; `is_ml_model=False`, `k=10` farm anonymity, `0.5°` grid) | N/A (composite index) | Separates `OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED` provenance | N/A | **NO** (no real regional dataset) | **NO** (weights uncalibrated with ministries/FAO) | **NOT VALIDATED / NOT PRODUCTION READY** |

---

## Honesty & Safety Guardrails Verified in Code / UI
- **API:** `CropVision` defaults to `status="NOT_TRAINED"`, `predicted_label=None`, `confidence=None`. `AgroAdvisor` defaults to `NOT_CONFIGURED` LLM status and refuses pesticide dosages, banned POP/Rotterdam substances, and unconfirmed diagnoses. `GeoAgro` and `FoodSecurity` explicitly attach `ANOMALY_NOT_DISEASE_CONFIRMATION` and `SIMULATED_DATA_BANNER` where applicable.
- **Frontend:** `AiStatusBanner` (`packages/ui`) renders distinct honest states (`NOT_TRAINED`, `MODEL_UNAVAILABLE`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, `PREDICTED` with "not confirmed" caveat), verified in `ui.test.tsx`, `a11yAudit.test.tsx`, and `offlineUi.test.tsx`. On-device ONNX gate (`onnxDeviceGate.ts`) defaults strictly to `NOT_TRAINED`.
