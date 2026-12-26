# Phase 24 — Security Verification Matrix

## 1. Regression Suites Executed (`VERIFIED_SYNTHETIC` / `VERIFIED_LOCAL`)

| Suite | Coverage | Result |
|---|---|---|
| `services/api/tests/test_inference_rate_limiting.py` | `A01`–`A15`, `B01`–`B10`, `RP-G01`–`RP-G10`, Lua contract, no-retry config, strict parser, memory parity, static sole-caller check | `7/7 passed` |
| `services/api/tests/test_config_security.py` | `G01`–`G12`, URL/token parity, standalone import, `sys.meta_path` ML guard, Alembic `ScriptDirectory` | Passed inside full suite |
| `services/api/tests/test_cropvision_admission.py` | `CVP-01`–`CVP-30`: auth-before-admission, shared rotation pool, concurrency saturation `503`, offloaded worker thread, timeout/cancel permit retention, no double release, shutdown drain, `Content-Length` & streaming `413` | `5/5 passed` |
| `services/api/tests/test_inference_resource_integration.py` | End-to-end API ↔ CropVision ASGI happy path (`NOT_TRAINED`), `401`/`404`/`429`/`503` zero-downstream-call proof, `INFERENCE_OVERLOADED`, `IMAGE_VALIDATION_REJECTED`, secret redaction, low-cardinality `/metrics` | `2/2 passed` |
| `services/api/tests/test_ml_pipeline.py` + `test_pillow_security_controls.py` | Existing auth, rotation, pre-body boundary, image validation, decompression bomb, `ImageMath` guard | `25/25 passed` |
| Full Backend Suite (`pytest -q tests`) | All API/security/worker/storage/privacy/migration/admission suites | **`307 passed, 1 skipped, 1 warning`** |

## 2. Static, Typing & Standalone Checks (`VERIFIED_LOCAL`)

| Gate | Command | Result |
|---|---|---|
| Ruff API | `python -m ruff check app tests scripts` (`services/api`) | `All checks passed!` |
| Ruff ML | `python -m ruff check --config services/api/pyproject.toml ml` | `All checks passed!` |
| Ruff CropVision | `python -m ruff check --config services/api/pyproject.toml services/cropvision/app` | `All checks passed!` |
| MyPy `M1` | `python -m mypy app` (`services/api`) | `0 issues in 77 source files` |
| MyPy `M2` | `python -m mypy --config-file services/api/pyproject.toml services/api/app` | `0 issues in 77 source files` |
| MyPy `M3` | `python -m mypy --config-file services/api/pyproject.toml services/api/app ml` | `0 issues in 87 source files` |
| MyPy `M4` | `python -m mypy --config-file services/api/pyproject.toml --no-incremental services/api/app ml` | `0 issues in 87 source files` |
| MyPy CropVision | `python -m mypy --config-file services/api/pyproject.toml services/cropvision/app` | `0 issues in 2 source files` |
| Static Security Audit | `python ../../scripts/security_audit.py` | `240 files scanned, 0 findings` |
| Standalone API/ML/Alembic | Clean subprocess `cwd=services/api`, ML import blocker | `heads=['20261223_0002'] bases=['20261222_0001'] tables=42 ml_attempts=0` |

## 3. Isolated CropVision Runtime Matrix (`CV-R01`–`CV-R10`)

| ID | Description | Status | Evidence Basis |
|---|---|---|---|
| `CV-R01` | Isolated container build (`geobal-cropvision:ci`) | `HISTORICALLY_VERIFIED` | CI Run `#51` (`51989907795`) — predates Phase 24 changes |
| `CV-R02` | Isolated pinned dependency imports (`services/cropvision/requirements.lock`) | `HISTORICALLY_VERIFIED` | CI Run `#51` (`CROPVISION_IMPORTS_OK`) |
| `CV-R03`–`CV-R10` | Shared `ml.inference.engine` import, `app.main` import, startup, `/health/live`, unconfigured `/health/ready`, auth rejection, authenticated `/v1/infer`, rotation & redaction **in isolated CropVision runtime** | `PREPARED_ONLY` | Verified synthetically inside API venv only; isolated venv/container execution not authorized locally |

## 4. Explicitly Unverified Items

- Live Redis 7 Lua execution, concurrency, TTL precision, and Cluster slot behavior (`NOT_VERIFIED`).
- Exact-commit GitHub Actions CI run for Phase 24 commits (`NOT_EXECUTED`).
- Live PostgreSQL migration/backup drill on Phase 24 commits (`NOT_EXECUTED`; `alembic` metadata-only checked).
- Production workload capacity & latency (`NOT_VERIFIED`).
