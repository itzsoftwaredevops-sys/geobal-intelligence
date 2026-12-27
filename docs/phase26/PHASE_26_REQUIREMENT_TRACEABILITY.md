# GEOBAL INTELLIGENCE — Phase 26 Requirement Traceability (76 Scenarios)

All scenarios below are **synthetic engineering tests** (`SYNTHETIC_METRIC_ONLY`). None constitute real-world scientific validation or production approval.

| Scenario Range | Workstream | Implementation Path | Test Function | Status |
| --- | --- | --- | --- | --- |
| `TAX-01`–`TAX-06` | `26A` | `ml/taxonomy.py` | `test_phase26_taxonomy_and_datasets.py::test_tax01_to_tax06_taxonomy_contracts_and_fail_closed_readiness` | Mapped (local + CI) |
| `DATA-01`–`DATA-10` | `26B` | `ml/datasets/governance.py` | `test_phase26_taxonomy_and_datasets.py::test_data01_to_data10_dataset_provenance_and_filesystem_safety` | Mapped (local + CI) |
| `SPLIT-01`–`SPLIT-08` | `26C` | `ml/datasets/splitting.py`, `ml/datasets/governance.py` | `test_phase26_taxonomy_and_datasets.py::test_split01_to_split08_and_synthetic_annotation_agreement` | Mapped (local + CI) |
| `TRAIN-01`–`TRAIN-08` | `26D` | `ml/training/train_cropvision.py` | `test_phase26_training_and_evaluation.py::test_train01_to_train08_bounded_reproducible_synthetic_smoke` | Mapped (local + CI) |
| `EVAL-01`–`EVAL-10` | `26E` | `ml/evaluation/metrics.py`, `ml/evaluation/calibration.py` | `test_phase26_training_and_evaluation.py::test_eval01_to_eval10_metrics_calibration_and_invalid_outputs` | Mapped (local + CI) |
| `UNC-01`–`UNC-06` | `26E` | `ml/evaluation/calibration.py` | `test_phase26_training_and_evaluation.py::test_unc01_to_unc06_fail_closed_uncertainty_and_human_review` | Mapped (local + CI) |
| `ROB-01`–`ROB-08` | `26F` | `ml/evaluation/calibration.py` | `test_phase26_robustness_artifacts_and_governance.py::test_rob01_to_rob08_synthetic_robustness_and_subgroup_insufficiency` | Mapped (local + CI) |
| `ART-01`–`ART-10` | `26G` | `ml/artifacts.py`, `ml/inference/engine.py` | `test_phase26_robustness_artifacts_and_governance.py::test_art01_to_art10_artifact_integrity_bounds_and_safety` | Mapped (local + CI) |
| `GOV-01`–`GOV-10` | `26I`/`26J` | `ml/governance.py` | `test_phase26_robustness_artifacts_and_governance.py::test_gov01_to_gov10_benchmark_and_isolated_e2e26_lifecycle` | Mapped (local + CI) |

## Additional CI & Benchmark Verification

- `26D`/`26G` PyTorch→ONNX→ONNX Runtime CPU parity (`max_abs_diff < 1e-4`) and synthetic artifact rejection: `scripts/verify_phase26_ml_ci.py` (executed inside `.github/workflows/ci.yml` `/tmp/ml-venv`, NO `continue-on-error`).
- `26H` bounded synthetic CPU benchmark: `run_synthetic_cpu_benchmark()` verified in `test_gov01_to_gov10_benchmark_and_isolated_e2e26_lifecycle`.
- Near-duplicate perceptual hashing: `DEFERRED_BY_AUTHORIZATION` / `NOT_IMPLEMENTED_EXACT_SHA256_ONLY` (no unauthorized image-similarity dependency).
- Real-world scientific validation, field trials, and expert annotation: `BLOCKED` / `NOT_VERIFIED` (outside Phase 26 zero-spend synthetic scope).

> Final exact-commit CI status is reported exclusively in the IDE closure report after publication; this file makes no premature claim of final Phase 26 CI success.
