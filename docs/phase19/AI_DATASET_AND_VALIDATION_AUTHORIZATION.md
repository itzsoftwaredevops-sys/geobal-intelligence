# GEOBAL INTELLIGENCE — AI, Dataset & Agronomic Validation Authorization (Phase 19)

**Governing Decision IDs:** `AI-001`, `AI-002`, `AI-003`, `AI-004`, `LEG-002` (all `PENDING_OWNER_DECISION`)
**Honesty Rule:** **Zero fabricated accuracy, precision, recall, F1, calibration, or field-performance metrics.** Passing ML CPU smoke tests in CI (`ML_CPU_SMOKE_OK`) verifies Python packaging/imports only — **it does NOT prove a model is trained or agronomically valid.**

---

## 1. Eight Intelligence Engines — Honest Current Status

| # | Engine | Software Implementation | Rule-Based Functionality | ML Runtime Availability | Dataset Availability | Model Training | Independent Evaluation | Agronomic Validation | Production Readiness |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **CropVision** | Implemented (API + worker interface + `NOT_TRAINED` backend) | Quality gate only (format, pixel cap, blur/exposure heuristics) | **VERIFIED** (`ML_CPU_SMOKE_OK` CPU-only CI Run `51302817337`) | None licensed/curated | **`NOT_TRAINED`** | Not performed | Not performed | **NOT READY** |
| 2 | **PlantHealth** | Implemented (API + assessment schema) | Rule/symptom guidance templates | N/A (rule/hybrid) | N/A | N/A | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 3 | **AgroClimate** | Implemented (Open-Meteo provider adapter + cache) | Weather thresholds & advisory rules | N/A | External API (live smoke pending Gate 10) | N/A | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 4 | **GeoAgro** | Implemented (PostGIS polygons + Copernicus STAC adapter) | Cloud-cover/valid-pixel checks; NDVI schema | Geospatial lock verified in CI (`requirements-geo.lock`) | External STAC creds pending | N/A | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 5 | **PestRisk** | Implemented (occurrence records + risk API) | Environmental/stage heuristic scoring | N/A | No verified regional pest baseline | Not trained | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 6 | **CropGrowth** | Implemented (calendars, planting/harvest records) | Stage calendar rules | N/A | Regional cultivar calendars unverified | N/A | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 7 | **AgroAdvisor** | Implemented (hybrid rules/knowledge retrieval + LLM adapter) | Static/template advisory rules | External LLM unconfigured / optional | Knowledge base unverified | N/A | Not performed | **Pending (`AI-004`)** | **NOT READY** |
| 8 | **FoodSecurity** | Implemented (aggregated dashboards + `is_simulated` isolation) | Indicator rollups | N/A | Demo/simulated data only | N/A | Not performed | Not performed | **NOT READY** |

---

## 2. Candidate Crop Scope (*Proposals Only — Pending `AI-001` & `AI-004`*)

All disease classes below are **unconfirmed engineering proposals**. No class list is finalized until certified agronomists / NARS partners validate regional relevance, visual diagnosability, and differential look-alikes.

- **Maize *(Zea mays)* — Proposed classes pending expert confirmation:** Healthy, Fall Armyworm damage *(pest)*, Maize Streak Virus *(candidate)*, Northern Corn Leaf Blight *(candidate)*, Grey Leaf Spot *(candidate)*, Unknown / Out-of-Distribution / Low-Quality.
- **Rice *(Oryza sativa)* — Proposed classes pending expert confirmation:** Healthy, Rice Blast *(candidate)*, Bacterial Leaf Blight *(candidate)*, Brown Spot *(candidate)*, Unknown / Out-of-Distribution / Low-Quality.
- **Sorghum *(Sorghum bicolor)* — Proposed classes pending expert confirmation:** Healthy, Anthracnose *(candidate)*, Leaf Blight *(candidate)*, Covered/Loose Smut *(candidate)*, Unknown / Out-of-Distribution / Low-Quality.

---

## 3. Dataset Acquisition Authorization Checklist (`AI-002`)

Before downloading, copying, or purchasing any dataset:
- [ ] Written owner budget and storage approval (`AI-002`).
- [ ] Explicit commercial-use license clearance (no viral/NC restrictions incompatible with global deployment).
- [ ] Target crop/disease classes confirmed by engaged agronomists (`AI-004`).
- [ ] Geographic/agro-ecological representation plan (prioritizing West African / Nigerian field imagery alongside lab datasets).
- [ ] Dedicated encrypted dataset storage bucket provisioned (no datasets on `1.25 GB` local dev drive).
- [ ] Dataset card drafted prior to ingestion (source, collector, date range, camera specs, known biases).

## 4. Dataset Provenance Requirements

Every training/validation sample must carry immutable metadata:
- Source ID (public dataset version/DOI or consented field-collection batch ID).
- Capture date, agro-ecological zone/state/LGA (coarsened where privacy requires), growth stage, crop cultivar if known.
- Device class / resolution / lighting condition (`natural_sunlight`, `overcast`, `shaded`, etc.).
- SHA-256 content hash and perceptual hash (pHash) for deduplication and auditability.
- Immutable dataset-manifest version stored alongside MLflow / experiment metadata.

## 5. Commercial-Use Licensing Checklist

- [ ] License text archived verbatim with retrieval date.
- [ ] Explicit permission for **commercial use**, **derivative ML model training**, **redistribution of trained weights**, and **SaaS inference**.
- [ ] Attribution obligations documented and tracked.
- [ ] Third-party restrictions (e.g., research-only academic grants, PlantVillage derivative terms, scraping ToS) reviewed by legal counsel (`LEG-001`) where ambiguous.
- [ ] Reject any dataset with missing, conflicting, or non-commercial (`CC-BY-NC`, `ND`) terms unless separate written vendor permission exists.

## 6. Consent Requirements for Field-Collected Images (`LEG-002`)

- [ ] Separate opt-in checkbox/record for (a) operational agronomic review vs (b) ML research/training reuse.
- [ ] Plain-language explanation in local language (`English` + pilot language(s)) covering who sees images, GPS handling, retention, and right to withdraw.
- [ ] No identifiable human faces, government IDs, or private residences included; blur/reject non-crop PII images during QA.
- [ ] Withdrawal/erasure workflow propagates to dataset manifests and excludes withdrawn images from future training runs.

## 7. Annotation Standard Operating Procedure (SOP)

1. **Dual-blind labeling:** Minimum 2 independent certified agronomists per evaluation/test image; tie-break by senior pathologist.
2. **Differential confidence:** Annotators mark `confirmed_visual`, `suspected_ambiguous`, `multi_disease`, `abiotic_nutrient`, or `unreadable`.
3. **Visual-only honesty:** Flag diseases requiring lab PCR/serology confirmation — never label ambiguous symptoms as guaranteed diagnosis.
4. **Inter-rater agreement:** Measure and publish Cohen's kappa (κ) on calibration batches before scaling annotation (target threshold proposed during `AI-004`).
5. **Format constraints:** Record bounding box/leaf mask where segmentation/detection is requested, plus image quality score.

## 8. Leakage-Resistant Evaluation Strategy

- **No random image-level splits.** Split strictly by **farm/field/collector/season/capture session** so images of the same plant or leaf never appear across train and test sets.
- **Deduplication gate:** Run exact SHA-256 and perceptual-hash near-duplicate removal *across* train/val/test boundaries before training.
- **Holdout isolation:** Keep an independent Nigeria **field-collected holdout test set** untouched during hyperparameter tuning and threshold selection.
- **OOD / Unknown test slice:** Include weeds, soil, blurred leaves, hands, nutrient deficiencies, and unlisted diseases to measure abstention behavior.

## 9. Proposed Model Acceptance Criteria (*Owner/Expert Targets — Not Achieved Metrics*)

No candidate model may be promoted from `NOT_TRAINED` to shadow/pilot without independent verification against **owner-approved, pre-registered thresholds** (illustrative proposals below require `AI-004` sign-off):
- **Per-class recall & precision** reported individually (no hiding poor minority-class performance inside accuracy).
- **Macro-F1** and full **confusion matrix** published on the independent field holdout set.
- **Calibration** (e.g., Expected Calibration Error / reliability diagram) verified before surfacing confidence scores.
- **Out-of-distribution (OOD) abstention rate** tested — model must emit `UNKNOWN` / `LOW_CONFIDENCE` instead of forced guessing.
- **Fairness/robustness slice analysis** across lighting, smartphone tier, growth stage, and agro-ecological zone.
- **Inference latency & memory budget** benchmarked on target CPU/edge hardware.
- **Written sign-off** from both certified agronomist (`AI-004`) and project owner.

## 10. Shadow-Mode Deployment Requirements

- Run candidate model strictly in **silent shadow mode** alongside human agronomist review.
- Do **not** display unvalidated AI predictions to farmers.
- Log prediction, confidence, latency, OOD flag, and human ground-truth label separately for post-hoc agreement analysis.
- Maintain explicit `MODEL_STAGE=SHADOW` metadata flag distinguishing shadow outputs from validated diagnoses.
- Minimum shadow-window duration and sample size must be set by `AI-004` prior to promotion review.

## 11. Rollback Requirements

- Versioned model artifacts with immutable SHA-256 digest and MLflow/registry provenance.
- Single environment-variable / feature-flag revert back to `NOT_TRAINED` (honest human-in-the-loop fallback) completing in `< 5 minutes` without DB schema rollback.
- Automatic pause triggers: elevated OOD/error spike, latency breach, critical disagreement rate flagged by agronomists, or any security vulnerability in serving stack (`SEC-001`).
