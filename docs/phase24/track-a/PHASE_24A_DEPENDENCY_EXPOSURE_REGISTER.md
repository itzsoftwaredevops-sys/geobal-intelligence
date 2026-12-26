# Phase 24A — Dependency Exposure Register

**Governance Reference:** `SEC-001` | **Advisory:** `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`
**Verification Date (UTC):** `2026-12-26T10:00:44Z` (local) | Historical CI Run `#46` (`51921320553`)

> **Status Key:** `DECLARED` (manifest constraint) · `LOCKED` (SHA-256 hash-pinned lockfile) · `INSTALLED_LOCAL` (inspected via `importlib.metadata` in local venv) · `HISTORICALLY_VERIFIED_CI` (Run `#46` logs, not re-run in Phase 24A) · `LIVE_RUNTIME_NOT_VERIFIED` (not directly probed in running container/deployment)

---

## 1. Eight-Environment Pillow Exposure Matrix

| # | Environment / Component | Declared Version | Locked Version | Installed Status | Dep Type | Runtime / Dev | Import Locations & Entry Points | External Input Exposure | Isolation Boundary | Advisory Applicability | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | **Backend API** (`services/api`) | `pillow>=13.0.0,<14.0.0` (`pyproject.toml:28`, `requirements.txt:17`, `requirements-docker.txt:1` via `-r`) | `pillow==13.0.0` (`services/api/requirements.lock:413`) | `INSTALLED_LOCAL`: `13.0.0` (`Python 3.14.5`); `HISTORICALLY_VERIFIED_CI`: `13.0.0` | Direct | Runtime | `services/api/app/services/media.py` (`sanitize_uploaded_image`); `crop_health.py:323` calls `ml/inference/quality.py` | Authenticated farm image upload (`POST /api/v1/crop-health/observations/{obs_id}/images`) | Auth + MFA + RBAC + rate limit + magic-byte allowlist + `25 MP` + `max_upload_bytes` + EXIF strip | **Present (`<=13.0.0`); `ImageMath`/TIFF path blocked** | No live staging/prod deployment |
| B | **CropVision Service** (`services/cropvision`) | `pillow>=13.0.0,<14.0.0` (`services/cropvision/requirements.txt:4`) | `pillow==13.0.0` (`services/cropvision/requirements.lock:34`) | `HISTORICALLY_VERIFIED_CI`: `13.0.0` (`CROPVISION_IMPORTS_OK`); `LIVE_RUNTIME_NOT_VERIFIED` locally | Direct | Runtime | `services/cropvision/app/main.py:66` -> `ml/inference/engine.py` -> `ml/inference/quality.py` | `POST /v1/infer` (`10 MiB` cap) | Expected internal network isolation (no route-level auth/rate limit); magic-byte allowlist + `25 MP` | **Present (`<=13.0.0`); `ImageMath`/TIFF path blocked** | No separate local CropVision venv; internal-only exposure unverified in live infra |
| C | **Worker Processes** (`services/api/app/worker.py`) | Inherits `services/api/requirements.txt` | `pillow==13.0.0` (`services/api/requirements.lock:413`) | `HISTORICALLY_VERIFIED_CI`: `13.0.0` in `geobal-worker:ci` image | Shared image lockfile | Runtime image (unused) | **0** Pillow/PIL/media/quality/image imports in `worker.py` | None for image decoding | Separate worker process | **Present in image; `NOT_OBSERVED_IN_REVIEWED_PATH`** | Worker Dockerfile shares API lockfile |
| D | **ML Research / Training** (`ml/`) | `pillow>=13.0.0,<14.0.0` (`ml/requirements-train.txt:10`) | `pillow==13.0.0` (`ml/requirements-train.lock:1622`) | `NOT_INSTALLED` locally; `HISTORICALLY_VERIFIED_CI`: `ML_CPU_SMOKE_OK ... pillow=13.0.0` | Direct (+ transitive via `torchvision`) | Training / Eval | `ml/inference/quality.py`; `ml/training/train_cropvision.py` (blocked behind `license_verified` gate) | No live datasets acquired (`DATASETS_ACQUIRED = 0`) | Governance preflight + zero-leakage manifest | **Present in lockfile; no active training** | Full GPU/training env not installed locally (`2.872 GiB` free disk) |
| E | **Geo-processing** (`infrastructure/docker/requirements-geo.*`) | **None** | **None** | `NOT_INSTALLED` locally | N/A | N/A | None | N/A | Decoupled lockfile (`rasterio`, `geopandas`, `shapely`, `pyproj`, `numpy`) | **`NOT_APPLICABLE_WITH_EVIDENCE`** | Verified via Run `#46` unwaived geo audit (`No known vulnerabilities found`) |
| F | **Container Images** (`api`, `worker`, `cropvision`) | Via copied lockfiles (`api.Dockerfile:11-13`, `worker.Dockerfile:11-13`, `cropvision.Dockerfile:11-13`) | `pillow==13.0.0` | `HISTORICALLY_VERIFIED_CI`: `pillow-13.0.0.dist-info/METADATA` visible in Trivy logs; `LIVE_RUNTIME_NOT_VERIFIED` locally | Direct (runtime image) | Runtime | Same as A, B, C above | Same as A, B, C above | Non-root hardened Dockerfiles (Hadolint `3/3` in Run `#46`) | **Present (`<=13.0.0`)** | No local Docker image build performed in Phase 24A |
| G | **Local Development** (`services/api/.venv`) | `pillow>=13.0.0,<14.0.0` | `pillow==13.0.0` | `INSTALLED_LOCAL`: `pillow==13.0.0` (`Python 3.14.5`, Windows) | Direct | Dev / Test | Same as A + synthetic test fixtures | Local test client only (no real farmer images) | Isolated SQLite `tmp_path` test DB | **Present (`<=13.0.0`); test-only locally** | `pip-audit` not installed locally |
| H | **CI Environments** (`.github/workflows/ci.yml`) | Via hash-pinned lockfiles | `pillow==13.0.0` | `HISTORICALLY_VERIFIED_CI`: `pillow==13.0.0` (`Python 3.12.16`, Linux) | Direct | CI | Installs lockfiles with `--require-hashes --no-deps`; runs import & ML smoke tests | Synthetic CI fixtures only | Ephemeral GitHub-hosted `ubuntu-latest` runners | **Present (`<=13.0.0`); visible in unwaived audit** | Historical Run `#46` evidence only (not re-run in Phase 24A) |

---

## 2. Key Inventory Findings

- Exactly **3 of 4** Python lockfiles contain `pillow==13.0.0`: `services/api/requirements.lock`, `services/cropvision/requirements.lock`, and `ml/requirements-train.lock`.
- `infrastructure/docker/requirements-geo.lock` does **not** include Pillow.
- `services/api/app/worker.py` does **not** import Pillow or any image-processing module despite sharing `services/api/requirements.lock` in `worker.Dockerfile`.
- No unauthorized dependency modifications or package installations occurred in Phase 24A.
