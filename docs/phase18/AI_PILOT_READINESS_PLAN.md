# AI & Agronomic Pilot Readiness Plan (All 8 Engines)

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 18 — Workstream D
**Date:** 2026-12-23
**Baseline Commit:** `abbb40c085b2fdd812a87fdeea2ee3c223bee6a1`
**Runtime Verification Note:** GitHub Actions CI Run [`51298881353`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51298881353) verified the Python 3.12 Linux CPU ML environment (`ML_CPU_SMOKE_OK torch=2.16.0+cpu torchvision=0.29.2+cpu onnx=1.24.0 ort=1.32.0 sklearn=1.10.0 mlflow=3.19.0 pillow=13.0.0`). **A verified ML software stack does NOT mean any model is trained or agronomically validated.**

---

## 1. Honest Eight-Engine Readiness Re-Audit

| # | Engine | Implementation Status | Dataset Availability | Dataset License | Training Status | Independent Eval | Validation Status | Known Limitations | Production Suitability | Next Evidence Requirement |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **CropVision** | Complete harness (`ml/`, `services/cropvision/`, `/api/v1/ml`) | **`0 B` downloaded** | Pending verification | **`NOT_TRAINED`** | None (fixture tests only) | Not validated | No weights; API/UI strictly emit `NOT_TRAINED` | **NOT PRODUCTION READY** | Licensed dataset, farm-grouped split, GPU training, external field eval + agronomist sign-off |
| 2 | **PlantHealth** | Complete workflow (`plant_health.py`, expert review, safety checks) | N/A (rules) | N/A | Rule-based (not ML) | None | **`DRAFT_PENDING_NARS_VALIDATION`** | Guidance uncalibrated regionally | **NOT PRODUCTION READY** | Dual certified agronomist review & sign-off |
| 3 | **AgroClimate** | Provider adapter (`agro_climate.py`, Open-Meteo, fallback/cache) | Offline `MockTransport` only | Open-Meteo license check pending for commercial use | Provider + rules (not ML) | No live smoke test | Thresholds uncalibrated | Stale-cache / live outage behavior untested live | **NOT PRODUCTION READY** | Live Open-Meteo smoke test + commercial license check |
| 4 | **GeoAgro** | NDVI/SCL masking math + Copernicus adapter (`geo_agro.py`) | Offline `MockTransport` only | Copernicus terms check pending | Remote sensing (not ML) | No live scene test | Not field-calibrated | Cannot confirm disease (`ANOMALY_NOT_DISEASE_CONFIRMATION`) | **NOT PRODUCTION READY** | Live Sentinel-2 credentials + cloud-mask validation on real plots |
| 5 | **PestRisk** | Additive heuristic scorer (`pestrisk-heuristic-v1.0`, `is_ml_model=False`) | Draft 6-pest catalog only | N/A | **`NOT_TRAINED`** (ML) / rules | Fixture backtest only | **`DRAFT_PENDING_NARS_VALIDATION`** | Confidence capped `0.75`; no empirical outbreak data | **NOT PRODUCTION READY** | Empirical regional pest occurrence dataset + NARS calibration |
| 6 | **CropGrowth** | Calendar/phenology & height envelopes (`crop_growth.py`) | Draft envelopes only | N/A | Rule-based (not ML) | None | **`DRAFT_PENDING_NARS_VALIDATION`** | Height/stage windows uncalibrated per zone | **NOT PRODUCTION READY** | Regional NARS agro-ecological calendar verification |
| 7 | **AgroAdvisor** | Hybrid 5-layer pipeline + 12-article 5-locale KB + safety guardrails (`agro_advisor.py`) | Draft KB (`geobal-kb-2026.12-draft`) | N/A | LLM defaults `NOT_CONFIGURED` | Red-team safety tests pass | **`DRAFT_PENDING_NARS_VALIDATION`** | No NARS/native-speaker sign-off (`ha`/`yo`/`ig`/`fr`) | **NOT PRODUCTION READY** | Certified agronomist + native-speaker review of all 12 articles |
| 8 | **FoodSecurity** | Composite index (`foodsecurity-composite-v1.0`, `k=10`, `0.5°` grid) | No real regional dataset | N/A | Heuristic index (not ML) | None | Not validated | Weights uncalibrated against FAO/ministry baselines | **NOT PRODUCTION READY** | Institutional calibration & multi-coop real data pilot |

---

## 2. Realistic Pilot AI Strategy — Maize, Rice & Sorghum

### Operating Mode During Initial Nigeria Pilot
- **Phase A (Launch):** **Human-in-the-loop data collection mode.** CropVision remains strictly **`NOT_TRAINED`** in farmer-facing UI; extension officers & agronomists classify submitted images to build the consented, farm-grouped field dataset.
- **Phase B (Post-Training Shadow Mode):** Candidate ONNX models run silently in `STAGING` alongside agronomists without surfacing unvalidated labels to farmers.

### Narrow, Independently Verifiable Initial Class Scope *(Subject to NARS Confirmation Before Dataset Acquisition)*

| Crop | Proposed Initial Classes (3–4 + Healthy + Unknown/OOD) | Notes |
| --- | --- | --- |
| **Maize** | `Healthy`, `Fall Armyworm foliar damage`, `Northern Corn Leaf Blight`, `Maize Streak Virus`, `Unknown / OOD` | Prioritize high-impact visually distinguishable foliar conditions |
| **Rice** | `Healthy`, `Rice Blast`, `Bacterial Leaf Blight`, `Brown Spot`, `Unknown / OOD` | Avoid ambiguous early-stage look-alikes until field support >= threshold |
| **Sorghum** | `Healthy`, `Sorghum Anthracnose`, `Sorghum Leaf Blight`, `Covered Kernel Smut`, `Unknown / OOD` | Confirm regional prevalence with Northern Nigeria NARS partners |

---

## 3. End-to-End Scientific & Engineering Gates

1. **Dataset Acquisition & Licensing:** Verify commercial-use & redistribution rights (PlantVillage, PlantDoc, CGIAR/IITA/FAO, pilot-collected data) **before** download; exclude `is_simulated=true` permanently; obtain owner storage/budget approval.
2. **Provenance & Privacy:** Record source URL, license, capture environment (`LAB` vs `FIELD_SMALLHOLDER`), region, season, growth stage, lighting, SHA-256 manifest; enforce informed consent & EXIF/GPS stripping (`media.py`).
3. **Annotation SOP:** Dual certified-agronomist labeling with adjudication on disagreements; record image quality flags (`BLURRY`, `TOO_DARK`, `OVEREXPOSED`, `OCCLUDED`) and severity grade.
4. **Leakage-Resistant Splitting:** Strictly use `ml/datasets/splitting.py` with **`FARM_GROUPED`**, **`SESSION_GROUPED`**, or **`GEO_REGION_GROUPED`** splits — random splits prohibited. Seal an independent out-of-geography field test set.
5. **Mandatory Evaluation Metrics:** Report per-class **Precision & Recall**, **Macro-F1**, **Confusion Matrix**, **Calibration (ECE & Brier score)**, **OOD / Unknown rejection rate**, **subgroup slices** (lighting, phone tier, stage, region), **CPU p50/p95 latency (ms)**, and **ONNX artifact size (`<= 15 MB` for mobile gate)**.
6. **Model Versioning & Rollback:** Register every candidate in `model_versions` with Git SHA, MLflow run ID, dataset version, and artifact SHA-256. Require `GLOBAL_ADMIN` MFA + written agronomist sign-off + owner approval to promote `STAGING → PRODUCTION`. Maintain instant rollback to `MODEL_UNAVAILABLE` + human review queue.
