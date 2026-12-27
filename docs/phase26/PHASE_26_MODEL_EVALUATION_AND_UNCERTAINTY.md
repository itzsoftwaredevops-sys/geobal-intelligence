# GEOBAL INTELLIGENCE — Phase 26 Evaluation, Calibration & Uncertainty (`26E`)

**Implementation:** `ml/evaluation/metrics.py`, `ml/evaluation/calibration.py`
**Metric Classification:** `SYNTHETIC_METRIC_ONLY` (NOT real-world crop disease accuracy).

## 1. Scientific Metrics & Input Validation

- `compute_classification_metrics()` preserves backward compatibility and strictly rejects `NaN`/`Inf` probabilities, values outside `[0, 1]`, or probability rows deviating from sum `1.0` beyond `1e-2`.
- `compute_scientific_evaluation_report()` documents:
  - `accuracy`, `balanced_accuracy`, `macro_f1`, `weighted_f1`, per-class precision/recall/F1/support, confusion matrix.
  - `ece_convention = "uniform_10_bins_l1"` and `brier_convention = "multiclass_sum_squared_error"`.
  - 10-bin reliability diagram data, `imbalance_ratio`, `abstention_rate`, `selective_coverage`, and `selective_error`.
  - `production_promotion_eligible = False`.

## 2. Calibration & Fail-Closed Uncertainty

- `fit_temperature_scaling()` searches a deterministic grid `T in [0.25, 5.0]` minimizing NLL on the calibration partition and **refuses `independent_test` / `test`** (`SPLIT-08`).
- `UncertaintyThresholds` defaults to `None` so missing production thresholds **fail closed** to `UNCERTAIN_HUMAN_REVIEW_REQUIRED` (`THRESHOLDS_NOT_CONFIGURED`).
- `evaluate_uncertainty_policy()` supports `PREDICTED`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, `UNSUPPORTED_CROP_OR_LABEL`, and `PREDICTION_UNAVAILABLE`.
- Explicitly notes confidence and normalized entropy alone do **NOT** constitute comprehensive OOD detection, and never falsely sets `human_reviewer_available=True`.
