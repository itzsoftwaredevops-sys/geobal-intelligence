# Phase 22 Track B8 — Independent Model Evaluation Protocol

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.4
**Date:** `2026-12-25`
**Evidence Status:** `PARTIALLY_VERIFIED` (evaluation harness implemented & unit-tested with synthetic fixtures; **zero** trained models and **zero** real-world evaluations exist). `AI-003` & `AI-004` = **`PENDING_OWNER_DECISION`**.

> **Cross-References:** Extends [MODEL_EVALUATION.md](../research/MODEL_EVALUATION.md) and [AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md](../phase17_2/AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md).

---

## 1. Existing Codebase Inspection & Gap Matrix

Direct inspection of `ml/`, `services/cropvision/`, and `services/api/` on `2026-12-25`:

| Capability | Actual Code Location | Implemented Status | B8 Enhancement / Remaining Gap |
| --- | --- | --- | --- |
| **Honest `NOT_TRAINED` default** | `ml/inference/engine.py`, `services/cropvision/app/main.py`, `services/api/app/api/ml.py` | **`VERIFIED`** | Returns `status="NOT_TRAINED"`, `predicted_label=None`, `confidence=None`. |
| **ONNX SHA-256 integrity wrapper** | `ml/inference/engine.py` (`OnnxRuntimeInferenceBackend`) | **`PARTIALLY_VERIFIED`** | Verifies SHA-256; tensor preprocessing profile still pending (`PREPROCESSING_PROFILE_PENDING`). |
| **Image-quality rejection** | `ml/inference/quality.py` (`assess_image_quality`) | **`VERIFIED`** *(code)* | Resolution/brightness/blur checks + Pillow `MAX_IMAGE_PIXELS` + magic-byte allowlist; thresholds uncalibrated on field data. |
| **EXIF / GPS stripping** | `services/api/app/services/media.py` (`sanitize_uploaded_image`) | **`VERIFIED`** | Re-encodes pure pixels via `Image.frombytes`, removing EXIF/GPS/XMP/polyglots. |
| **Grouped anti-leakage splits** | `ml/datasets/splitting.py` (`build_grouped_splits`) | **`VERIFIED`** *(enhanced in B8)* | Rejects `RANDOM` & `is_simulated=True`; **B8 added cross-split exact `content_sha256` leakage check**. **Gap:** perceptual near-duplicate (pHash/dHash/embedding) & temporal-split helpers not yet built. |
| **Classification & calibration metrics** | `ml/evaluation/metrics.py` (`compute_classification_metrics`) | **`VERIFIED`** *(enhanced in B8)* | Computes accuracy, per-class precision/recall/F1/support, `macro_f1`, confusion matrix, ECE, Brier; **B8 added `weighted_f1` & `balanced_accuracy`**. **Gap:** bootstrap/Wilson confidence intervals & reliability-diagram export not yet built. |
| **Abstention & OOD gating** | `ml/evaluation/metrics.py` (`apply_confidence_policy`) | **`VERIFIED`** *(policy)* | Returns `UNCERTAIN_HUMAN_REVIEW_REQUIRED` on `LOW_CONFIDENCE` or `HIGH_ENTROPY_OOD`. **Gap:** dedicated OOD/unknown-disease test dataset & temperature-scaling fitting script not yet built. |
| **Promotion gate enforcement** | `ml/evaluation/metrics.py` (`validate_promotion_gate`), `services/api/app/api/ml.py` | **`VERIFIED`** | Blocks `CANDIDATE` without SHA-256, `STAGING` without `INDEPENDENT_TEST`, `PRODUCTION` without `INDEPENDENT_TEST` + `EXTERNAL_OOD` + `agronomist_signoff` + `GLOBAL_ADMIN` MFA. |
| **Expert adjudication & human review** | `services/api/app/api/diagnoses.py` (`ExpertReview`), `services/api/app/services/agro_advisor.py` | **`VERIFIED`** *(workflow)* | Queue, `ExpertReview` records, dosage/banned-chemical refusal, escalation alerts. **Gap:** dual-blinded inter-rater agreement (Cohen's/Fleiss' kappa) automation not yet built. |
| **Dataset & model provenance** | `services/api/app/db/models/ml.py` | **`VERIFIED`** *(schema)* | 6 tables (`datasets`, `dataset_versions`, `training_experiments`, `model_versions`, `evaluation_runs`, `inference_records`). |
| **License & training pre-flight** | `ml/training/train_cropvision.py` (`run_training_preflight`) | **`VERIFIED`** | Refuses training unless `license_verified=True` and `assert_zero_leakage()` passes. Dataset loader intentionally unimplemented pending `AI-002`. |

---

## 2. Leakage-Resistant Data Partitioning Rules

1. **Prohibited splits:** Random image-level splitting and splitting augmented copies of the same leaf across train/val/test are **strictly forbidden** (`build_grouped_splits` raises `ValueError`).
2. **Mandatory grouping keys:** Use `FARM_GROUPED`, `GEO_GROUPED` (hold out entire LGAs/states for external generalization), `SESSION_GROUPED` (same collection visit stays together), or `PLANT_GROUPED`.
3. **Temporal holdout (where dates exist):** Hold out a subsequent planting season or late-season cohort when testing temporal robustness against seasonal/Harmattan shift.
4. **Deduplication:** Run exact SHA-256 deduplication (**now enforced in `assert_zero_leakage()`**) AND perceptual near-duplicate clustering (burst shots, slightly cropped copies, WhatsApp re-saves — pending implementation before real training).
5. **Immutable versioning:** Every partition saves `manifest_hash_sha256`, split seed, group IDs, and class counts into `dataset_versions`. Synthetic (`is_simulated=True`) rows are unconditionally rejected.

---

## 3. Mandatory Evaluation Metrics & Calibration

Every candidate `EvaluationRun` **must** report all 9 classification metrics (**accuracy alone is never acceptable**):

1. Per-class **Precision**
2. Per-class **Recall** (critical for high-impact disease false negatives)
3. Per-class **F1**
4. **Macro-F1** (primary imbalance-sensitive metric)
5. **Weighted-F1** (**added in B8**)
6. **Balanced Accuracy** (**added in B8**)
7. **Support per class** (minimum sample disclosures)
8. Full **Confusion Matrix** (exposing nutrient-deficiency / abiotic / pest lookalike swaps)
9. **Confidence Intervals** (e.g., Wilson 95% CI for per-class recall or stratified bootstrap CI for Macro-F1 — **not yet implemented in code; required before `STAGING`→`PRODUCTION`**)

### Calibration, Uncertainty & Abstention
- **Expected Calibration Error (ECE)** and **Brier score** (implemented in `ml/evaluation/metrics.py`).
- **Reliability diagrams** comparing predicted confidence bins vs empirical accuracy (pre- and post-temperature scaling).
- **Abstention & OOD rejection:** Verify `apply_confidence_policy()` routes low-confidence, high-entropy, unseen diseases, non-crop photos (soil, sky, hands, vehicles), and poor-quality captures (`POOR_QUALITY_RECAPTURE`) to **`UNCERTAIN_HUMAN_REVIEW_REQUIRED`** — never forcing a confident disease label.
- **Image-quality & subgroup slices:** Stratify results by lighting (sun/shade/overcast), camera tier/compression, growth stage, agro-ecological zone, and single-leaf vs whole-plant framing.

---

## 4. Operational Evaluation Criteria

| Dimension | Required Measurement | Current Evidence |
| --- | --- | --- |
| **Inference latency** | CPU p50, p95, p99 ms (single-image & concurrent load) | `NOT_VERIFIED` (no model trained) |
| **Memory consumption** | Peak RSS during cold start & batch/burst inference | `NOT_VERIFIED` |
| **Image-size limits** | `<= 10 MiB` upload cap, `32–8192px`, `<= 25 MP` (`media.py`, `cropvision/main.py`) | `VERIFIED` (policy/tests) |
| **Artifact size** | ONNX file size (mobile target proposed: `<= 15 MB`) | `NOT_VERIFIED` |
| **Failure rate** | HTTP 5xx, timeout, corrupt-input rejection rate | `VERIFIED` (mock/error paths only) |
| **Mobile & offline feasibility** | Low-end Android CPU runtime & quantized bundle feasibility (`onnxDeviceGate.ts`) | `NOT_VERIFIED` |
| **Model version traceability** | `model_version`, `onnx_sha256`, `dataset_version_id`, `code_commit_sha`, `mlflow_run_id` | `VERIFIED` (schema/API) |

---

## 5. Independent Blinded Review & Custody Procedure

1. **Test-set custody:** Sealed external Nigerian field test set (`EXTERNAL_OOD`) is stored in a restricted prefix accessible only to the Independent Model Evaluator — training authors cannot inspect images or tune hyperparameters on it.
2. **Blinded evaluation:** Agronomists review images **blinded** to model predictions during ground-truth creation; model evaluators compare predictions after labels are locked with SHA-256 hash.
3. **Disagreement resolution:** Dual-reviewer mismatch triggers third senior plant pathologist adjudication or lab confirmation; unresolved cases excluded and counted in the ambiguity report.
4. **Reproducibility:** Independent rerun from clean checkout + pinned `ml/requirements-train.lock` + dataset manifest hash must reproduce reported metrics within documented numeric tolerance.
5. **Release approval:** `STAGING` → `PRODUCTION` requires written agronomist sign-off + owner authorization + `GLOBAL_ADMIN` MFA promotion, with instant rollback switch to `MODEL_UNAVAILABLE` + human review queue.

---

## 6. Evaluation Acceptance Gates *(All Numeric Thresholds Strictly `PROPOSED — NOT APPROVED`)*

| Gate | Proposed Metric / Evidence | Proposed Placeholder Threshold | Threshold Approval Status |
| --- | --- | --- | --- |
| **Data integrity** | Zero `group_id` & `content_sha256` leakage; license cleared | `0` overlaps; `license_verified=True` | Structural invariant (`VERIFIED`) |
| **Minority support** | Minimum independent field test images per supported class | *TBD (e.g., `>= 50–100` per class per zone)* | **`PROPOSED — NOT APPROVED`** |
| **Primary classification** | Macro-F1 & Balanced Accuracy on sealed `EXTERNAL_OOD` test set | *TBD by agronomist + owner risk tolerance* | **`PROPOSED — NOT APPROVED`** |
| **Safety-critical recall** | Per-class Recall on high-impact diseases (e.g., FAW, Blast) | *TBD (prioritize minimizing false negatives)* | **`PROPOSED — NOT APPROVED`** |
| **Calibration** | Post-calibration ECE on sealed test set | *TBD (e.g., `<= 0.08` candidate discussion anchor)* | **`PROPOSED — NOT APPROVED`** |
| **OOD / non-crop rejection** | Rejection rate to `UNCERTAIN_HUMAN_REVIEW_REQUIRED` on OOD suite | *TBD (e.g., `>= 90%` candidate discussion anchor)* | **`PROPOSED — NOT APPROVED`** |
| **CPU latency & size** | CPU p95 ms & ONNX size | *TBD (mobile note: `<= 15 MB` existing doc target)* | **`PROPOSED — NOT APPROVED`** |
| **Human governance** | Written dual-agronomist sign-off + `GLOBAL_ADMIN` MFA + owner Go | Mandatory (no numeric shortcut) | Policy gate (`BLOCKED`) |

---

## 7. Non-Training Confirmation

- **Models trained in B8:** **`0`** (no training executed; `AI-003` & `AI-004` remain `PENDING_OWNER_DECISION`).
- **Real agricultural accuracy metrics:** **`NONE`** (all B8 pytest numbers are pure synthetic unit-test assertions, never agricultural performance evidence).
