# Model Evaluation Protocol

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Last Updated:** 2026-12-22

---

## 1. Current Model Status Registry

| Engine | Crop / Scope | Model Version | Lifecycle Stage | Independent Eval | Verified Metrics |
| --- | --- | --- | --- | --- | --- |
| **CropVision** | Maize | `none` | `NOT_TRAINED` | Not yet executed | N/A — API must return `NOT_TRAINED` |
| **CropVision** | Rice | `none` | `NOT_TRAINED` | Not yet executed | N/A — API must return `NOT_TRAINED` |
| **CropVision** | Sorghum | `none` | `NOT_TRAINED` | Not yet executed | N/A — API must return `NOT_TRAINED` |
| **PestRisk** | Regional risk | `none` (ML) / `pestrisk-heuristic-v1.0` (rules) | `NOT_TRAINED` (ML) | Fixture backtest harness only | Deterministic weather + crop-stage + occurrence heuristic (`MODEL_ESTIMATE`, confidence capped `0.75`); **no trained ML model** |

> **Honesty Rule:** No benchmark scores, accuracy percentages, or latency numbers exist yet. Zero fabricated evaluation numbers may appear in docs, UI mockups, or pitch views.

> **Phase 5 Harness Status (2026-12-22):** The deterministic evaluation harness (`ml/evaluation/metrics.py`), anti-leakage grouped split generator (`ml/datasets/splitting.py`), confidence/OOD rejection policy, promotion gate enforcement (`POST /api/v1/ml/models/{id}/promote`), and image quality gate (`ml/inference/quality.py`) are implemented and unit/API-tested with synthetic fixtures. No licensed dataset has been downloaded (`0 B`) and no real model has been trained or evaluated; every CropVision baseline row above remains honestly **`NOT_TRAINED`**.

---

## 2. Mandatory Evaluation Metrics

Every candidate model submitted to `evaluation_runs` must report:

| Metric | Purpose |
| --- | --- |
| **Overall Accuracy** | Baseline summary (never used alone due to class imbalance). |
| **Per-Class Precision & Recall** | Exposes missed high-impact diseases (false negatives) and alarm fatigue (false positives). |
| **Macro F1 Score** | Primary classification gate ensuring rare diseases carry equal weight. |
| **Confusion Matrix** | Reveals systematic misclassifications (e.g., nutrient deficiency vs fungal blight). |
| **Calibration (ECE / Brier Score)** | Verifies predicted probabilities reflect real-world correctness before setting confidence thresholds. |
| **Unknown / OOD Rejection Rate** | Measures ability to reject non-crop images, blurry shots, or unseen diseases. |
| **External Field Validation** | Performance strictly on out-of-geography / real-field photographs absent from training. |
| **Inference Latency & Size** | CPU p50/p95 latency (ms) and ONNX artifact size (MB) for resource-constrained deployment. |

---

## 3. Subgroup & Bias Checks

Where metadata permits, slice evaluation across:
- Smartphone camera tier / lighting conditions (bright sun vs shade vs overcast).
- Crop growth stage (seedling vs vegetative vs reproductive).
- Geographic region / agro-ecological zone / soil background.
- Healthy vs stressed non-disease distractors (water stress, nitrogen deficiency).

---

## 4. Promotion Gates (Model Registry)

| Transition | Mandatory Evidence & Approval |
| --- | --- |
| `EXPERIMENT` → `CANDIDATE` | Reproducible MLflow run, commit SHA, SHA-256 artifact hash, leak-free split manifest verified. |
| `CANDIDATE` → `STAGING` (Shadow) | Internal validation + independent test report complete; calibration & OOD thresholds set; CPU latency measured. |
| `STAGING` → `PRODUCTION` | External real-field validation documented, acceptable subgroup performance, **written agronomist sign-off**, and explicit `GLOBAL_ADMIN` MFA-protected approval + owner approval. |

Models failing production drift checks or generating unsafe field false negatives must support instant rollback to the previous verified version (or safe fallback to `MODEL_UNAVAILABLE` + human review queue).
