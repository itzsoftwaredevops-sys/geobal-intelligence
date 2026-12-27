# GEOBAL INTELLIGENCE — Phase 26 Reproducible Training (`26D`)

**Implementation:** `ml/training/train_cropvision.py`
**Policy:** CPU-only, offline, deterministic, zero downloads, zero pretrained weights (`OD-ML-04`, `OD-ML-05`).

## 1. Configuration & Lineage Controls

- `validate_training_config()` enforces `device="cpu"`, `allow_network_downloads=False`, `allow_pretrained_weights=False`, bounded `epochs` (`1..50`), `batch_size` (`1..128`), `image_size_px` (`16..512`), finite positive `learning_rate`, and non-negative integer `seed`.
- `capture_training_environment()` records Python version, platform, seed, and installed package versions (reporting `NOT_INSTALLED` cleanly for optional ML packages).
- Cross-platform bit-exact reproducibility is explicitly **not claimed** (`bit_exact_cross_platform=False`).

## 2. Synthetic Smoke Training Paths

1. **Pure-Python Centroid Smoke (`run_bounded_synthetic_training_smoke`)** — runs locally and in CI with Pillow + stdlib only. Validates dataset manifest and zero-leakage partitions, checks non-finite loss/features, and returns lineage (`dataset_manifest_sha256`, `config_sha256`, `experiment_id`). Writes **zero** production weights.
2. **PyTorch → ONNX → ONNX Runtime Parity Smoke (`run_torch_onnx_synthetic_smoke`)** — runs ONLY inside the existing Python 3.12 Linux ML CPU venv in CI (`/tmp/ml-venv`, built from unchanged `ml/requirements-train.lock`). Trains a tiny synthetic `nn.Sequential` for 2 bounded epochs on CPU, exports ONNX (`opset_version=17`), and verifies `max_abs_diff < 1e-4` on `CPUExecutionProvider`.

Every synthetic run is tagged:
- `synthetic_only = True`
- `scientific_validity = "NOT_VERIFIED"`
- `production_promotion_eligible = False`
