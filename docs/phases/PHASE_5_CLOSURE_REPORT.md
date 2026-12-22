# Phase 5 Closure Report — CropVision AI Infrastructure, Governance & Inference Contract

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 5 — CropVision AI (`v0.4.0-alpha.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across `services/api/app`, `ml`, and `services/cropvision/app`, **40/40 `pytest`**, static security scan across 72 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; `0` external datasets downloaded and `0` models trained — all CropVision inference contracts remain honestly `NOT_TRAINED` / `MODEL_UNAVAILABLE`; live Docker/`ml` profile & remote GPU training remain pending container environment/approval)*

---

## 1. Phase 5 Deliverables

- **Scientific ML Package (`ml/`):**
  - `ml/requirements-train.txt` — decoupled Python 3.12 training & ONNX export dependency manifest (`torch`, `torchvision`, `onnx`, `onnxruntime`, `scikit-learn`, `mlflow`, `numpy`, `pillow`). **NOT installed locally** to respect CPU-only host and disk constraints.
  - `ml/datasets/splitting.py` — `SplitStrategy` (`FARM_GROUPED`, `GEO_GROUPED`, `SESSION_GROUPED`, `PLANT_GROUPED`), blocking `RANDOM` splits and `is_simulated=True` rows, producing deterministic SHA-256 `SplitManifest` with `assert_zero_leakage()`.
  - `ml/evaluation/metrics.py` — `compute_classification_metrics` (accuracy, per-class precision/recall/F1, macro F1, confusion matrix, ECE calibration, Brier score), entropy-aware OOD/confidence rejection policy (`apply_confidence_policy`), and lifecycle promotion gate (`validate_promotion_gate`).
  - `ml/inference/quality.py` — deterministic Pillow image quality assessment (`assess_image_quality`: resolution, mean brightness, discrete 2D Laplacian blur variance → `PASSED` or `POOR_QUALITY_RECAPTURE`).
  - `ml/inference/engine.py` — replaceable `InferenceBackend` protocol with `NotTrainedInferenceBackend` (honest default returning `NOT_TRAINED`), `OnnxRuntimeInferenceBackend` (mandatory SHA-256 artifact integrity verification → `MODEL_UNAVAILABLE` on missing/corrupt artifact or absent runtime), and `HttpInferenceClient` (`MODEL_UNAVAILABLE` on unreachable/HTTP error).
  - `ml/training/train_cropvision.py` — MobileNetV3-small / EfficientNet-B0 training & ONNX export blueprint enforcing dataset license verification and zero-leakage split pre-flight gates (`TrainingGateError`, `TrainingDependencyError`).
- **Standalone CropVision Microservice & Deployment Boundary:**
  - `services/cropvision/app/main.py` — FastAPI inference microservice (`GET /health/live`, `GET /health/ready`, `POST /v1/infer`) defaulting to `NotTrainedInferenceBackend` with `Annotated` multipart parameters.
  - `infrastructure/docker/cropvision.Dockerfile` — Python 3.12-slim non-root container definition (port `8001`).
  - `infrastructure/docker/api.Dockerfile` — copies `ml/` into the API container image.
  - `docker-compose.yml` — adds `cropvision` service under profile `["ml"]`.
- **ML Governance & Inference API (`services/api/`):**
  - `app/api/schemas_ml.py` & `app/api/ml.py` — `/api/v1/ml` router:
    - `GET /status` (consolidates former duplicate `/api/v1/meta` ML status route; reports honest `NOT_TRAINED` baseline for Maize, Rice, Sorghum).
    - `POST /datasets`, `GET /datasets`, `POST /datasets/{dataset_id}/verify-license` (`GLOBAL_ADMIN` + MFA).
    - `POST /datasets/{dataset_id}/versions`, `GET /datasets/{dataset_id}/versions`.
    - `POST /experiments`, `GET /experiments`.
    - `POST /models`, `GET /models`, `POST /models/{model_id}/evaluations`, `GET /models/{model_id}/evaluations`, `POST /models/{model_id}/promote` (`GLOBAL_ADMIN` + MFA + scientific evidence gates).
    - `GET /inference/{record_id}` (org-scoped RBAC & strict `404` / tenant boundary).
  - `app/api/crop_health.py` & `app/api/schemas_agriculture.py` — computes and persists `quality_score` / `quality_status` / `quality_issues` on image upload; routes `/analyze` through injectable `app.state.inference_backend`, persisting both `InferenceRecord` and `Prediction`.
  - `app/core/config.py`, `app/core/schemas.py`, `app/main.py`, `pyproject.toml` — CropVision service URL/timeout settings, Phase 5 meta label, injectable inference backend wiring, and `mypy_path` / `pythonpath` for `ml/`.
- **Test Suites:**
  - `services/api/tests/test_ml_pipeline.py` — anti-leakage splits, metrics/ECE/Brier/confidence policy, promotion gates, image quality checks, `NotTrained`/`ONNX`/`HTTP` backends, isolated CropVision microservice contract, and training pre-flight license block.
  - `services/api/tests/test_ml_api.py` — `/api/v1/ml` RBAC, `GLOBAL_ADMIN` MFA license/promotion gating, scientific evidence enforcement, image quality persistence, and inference history IDOR isolation.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check --config services/api/pyproject.toml services/api/app services/api/tests services/api/alembic services/cropvision/app ml` | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 44 source files` |
| `mypy --ignore-missing-imports ml` | `0` | `Success: no issues found in 10 source files` |
| `mypy --ignore-missing-imports services/cropvision/app` | `0` | `Success: no issues found in 2 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **40 passed, 29 warnings in 23.54s** |
| Static security & scope scan (`services/`, `ml/`, 72 `.py` files) | `0` | `SECURITY_HITS=0` (`eval(`, `exec(`, `shell=True`, `pickle.load`, `hashlib.md5/sha1`, `yaml.load(`, `os.system(`); `services/` dirs: `api`, `cropvision` only (no premature Phase 6–12 dirs) |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. `test_inference_backends_and_cropvision_microservice` initially failed with `ImportError` due to `sys.modules["app"]` name collision between `services/api/app` and `services/cropvision/app`. Fixed by loading `services/cropvision/app/main.py` via `importlib.util.spec_from_file_location`.
2. Fixed `ruff` findings (`I001` import ordering, `E501` line length, `SIM102` nested `if`, `B008` FastAPI parameter defaults → `Annotated`, and documented `# noqa: S311` on deterministic non-crypto dataset shuffle seed).
3. `ruff check --fix` also sorted one import block in `services/api/tests/test_migrations.py`.

---

## 3. Scientific Honesty & Environment Disclosures

- **Model Baseline:** Maize, Rice, and Sorghum are all **`NOT_TRAINED`** (`model_version = "none"`). No accuracy, precision, recall, Macro F1, or production latency claims exist.
- **Datasets:** **`0 B`** downloaded. `PlantVillage` and `PlantDoc` remain `PENDING_LICENSE_VERIFICATION_AND_APPROVAL`.
- **Not Verified Locally:**
  - Live Docker Compose `--profile ml` container build/runtime, PostgreSQL/PostGIS, Redis, and MinIO execution remain pending Docker/CI (`.github/workflows/ci.yml`).
  - PyTorch/ONNX Runtime real training & GPU export are intentionally deferred until licensed datasets and approved compute are provisioned.
  - Pre-existing warnings unchanged: Starlette `httpx2` testclient deprecation, Alembic `path_separator`, Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 5 verification: **`3.247 GB` free**
- After final `pytest` suite: **`3.222 GB` free** (no multi-GB ML wheels or datasets installed)
