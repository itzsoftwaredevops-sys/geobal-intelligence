# PHASE 22 TRACK B3 — PILLOW USAGE & DEPENDENCY INVENTORY

**Project:** GEOBAL INTELLIGENCE
**Date:** 2026-12-24

---

## 1. Complete Environment & Lockfile Inventory

| Environment | Lockfile / Manifest | Resolved Pillow | Dependency Path | Audit Result |
| --- | --- | --- | --- | --- |
| **API & Worker** (`api.Dockerfile`, `worker.Dockerfile`) | `services/api/requirements.lock` (from `services/api/pyproject.toml` & `requirements.txt`: `pillow>=13.0.0,<14.0.0`) | **`13.0.0`** (SHA-256 hash-pinned) | **Direct** | Unwaived advisory: **`GHSA-rr9w-vmjp-9cg9`** (`1` unfixed); gated CI Run `#34` passes with single-ID exception |
| **CropVision Service** (`cropvision.Dockerfile`) | `services/cropvision/requirements.lock` (from `services/cropvision/requirements.txt`: `pillow>=13.0.0,<14.0.0`) | **`13.0.0`** (SHA-256 hash-pinned) | **Direct** | Unwaived advisory: **`GHSA-rr9w-vmjp-9cg9`** (`1` unfixed); gated CI Run `#34` passes with single-ID exception |
| **Geospatial** | `infrastructure/docker/requirements-geo.lock` | **None** | Not installed | `0` Pillow findings (zero ignores in CI) |
| **ML Training (CPU)** | `ml/requirements-train.lock` (from `ml/requirements-train.txt`: `pillow>=13.0.0,<14.0.0`) | **`13.0.0`** (SHA-256 hash-pinned) | **Direct + Transitive** (via `torchvision==0.29.2+cpu`) | Unwaived advisory: **`GHSA-rr9w-vmjp-9cg9`** (`1` unfixed); gated CI Run `#34` passes with single-ID exception |
| **Local dev `.venv`** | `services/api/.venv` (Python `3.14.5`, pip `26.3.1`) | **`13.0.0`** | Installed from API lock | `pip-audit` not installed locally (`NOT VERIFIED` locally; covered by CI Run `#34`) |

- **Multiple versions resolved?** **No** — all Python environments pinning Pillow resolve identically to `13.0.0`.
- **Hash pinning:** **Yes** — all 4 lockfiles are SHA-256 hash-pinned and installed with `--require-hashes --no-deps`.
- **Container parity:** `api.Dockerfile` & `worker.Dockerfile` install `services/api/requirements.lock`; `cropvision.Dockerfile` installs `services/cropvision/requirements.lock`.
- **Local vs CI delta:** Local `.venv` runs Windows Python `3.14.5`; CI runs Linux Python `3.12`. Both resolve Pillow `13.0.0`.

## 2. Complete Runtime Pillow API Inventory

Only **two** runtime source files in the entire repository import `PIL`:

1. **[services/api/app/services/media.py](../../services/api/app/services/media.py)** (`sanitize_uploaded_image`):
   - Imports: `from PIL import Image, UnidentifiedImageError`
   - Calls: `Image.MAX_IMAGE_PIXELS = 25_000_000`, `Image.open(io.BytesIO(raw))`, `img.format`, `img.size`, `img.load()`, `img.mode`, `img.convert(...)`, `Image.frombytes(...)`, `clean.save(...)` (JPEG/PNG/WEBP only).
   - Exceptions/Warnings caught: `UnidentifiedImageError`, `OSError`, `Image.DecompressionBombError`, `Image.DecompressionBombWarning` (promoted to error in Phase 22 B3).
2. **[ml/inference/quality.py](../../ml/inference/quality.py)** (`assess_image_quality`):
   - Imports: `from PIL import Image, UnidentifiedImageError`
   - Calls: `Image.MAX_IMAGE_PIXELS = 25_000_000`, `Image.open(io.BytesIO(image_bytes))`, `img.format`, `img.size`, `img.convert("L")`, `gray.histogram()`, `gray_img.resize((128, 128), Image.Resampling.BILINEAR)`, `sample.load()`.
   - Exceptions/Warnings caught: `UnidentifiedImageError`, `OSError`, `Image.DecompressionBombError`, `Image.DecompressionBombWarning` (promoted to error in Phase 22 B3).

### Explicitly Absent APIs (Verified by Code Search)
- `PIL.ImageMath`: **0 runtime usages** (blocked by `scripts/security_audit.py` `PY_PIL_IMAGEMATH` + pytest).
- `PIL.ImageOps`: **0 runtime usages**.
- `PIL.ImageFilter`: **0 runtime usages**.
- Untrusted EXIF parsing (`getexif` / `_getexif`): **0 runtime usages** (EXIF/XMP/GPS is stripped by rebuilding pixels via `Image.frombytes`).
- Test-only Pillow imports exist in `test_ml_pipeline.py`, `test_observations_and_uploads.py`, `test_privacy_export_and_deletion.py`, and new `test_pillow_security_controls.py` (synthetic fixture generation/assertions only).
