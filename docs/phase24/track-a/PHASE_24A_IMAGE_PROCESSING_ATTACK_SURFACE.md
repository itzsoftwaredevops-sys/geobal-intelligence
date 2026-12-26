# Phase 24A — Image-Processing Attack Surface Assessment

**Governance Reference:** `SEC-001` | **Review Type:** Defensive read-only static source review
**Review Date (UTC):** `2026-12-26` | **Baseline Commit:** `6bea09b1b12227093e5bf92f08b85fdbdd4b105e`

---

## 1. Complete Production PIL Import Inventory

Across `services/`, `ml/`, and `scripts/` (excluding `.venv`, `__pycache__`, and `tests/`), **only two production modules** import `PIL`:

1. `services/api/app/services/media.py` (lines 11, 13, 36–141): `Image`, `UnidentifiedImageError`, `Image.MAX_IMAGE_PIXELS = 25_000_000`
2. `ml/inference/quality.py` (lines 9, 11, 21–143): `Image`, `UnidentifiedImageError`, `Image.MAX_IMAGE_PIXELS = 25_000_000`

### Checked Pillow APIs Not Observed in Production Code

- `PIL.ImageMath`: **`NOT_OBSERVED_IN_REVIEWED_PATH`** (0 production occurrences; blocked by `scripts/security_audit.py:21-24` `PY_PIL_IMAGEMATH` and `test_no_pil_imagemath_usage_in_repository`).
- `PIL.ImageOps`, `PIL.ImageFilter`, `Image.verify`: **`NOT_OBSERVED_IN_REVIEWED_PATH`**.
- `img.save(..., exif=...)` / EXIF reading in production: **`NOT_OBSERVED_IN_REVIEWED_PATH`** (EXIF is stripped by copying pure pixel bytes into a fresh `Image.frombytes` instance in `media.py:109`).

---

## 2. Entry-Point Trace & Advisory Classification

| Path / Component | Entry Point | Input Origin & Auth Boundary | Validation & Processing Sequence | Allowed Formats / Limits | Advisory Relevance (`CVE-2026-137940`) | Classification |
| --- | --- | --- | --- | --- | --- | --- |
| **API Image Upload** (`crop_health.py:266-366` → `media.py:47-141`) | `POST /api/v1/crop-health/observations/{obs_id}/images` | Authenticated user (`get_auth_context`, `require_farm_access(..., "observations:write")`, rate limit `30 / 300s`, idempotency key) | 1. Bounded read `max_upload_bytes + 1` → `413`<br>2. `detect_image_magic_mime` (strict `JPEG`/`PNG`/`WEBP`)<br>3. `DecompressionBombWarning` as error<br>4. `Image.open` → `img.format` allowlist → `32..8192 px` → `w*h <= 25M`<br>5. `img.load()` → MIME equality check<br>6. Convert to `RGB`/`RGBA` → `Image.frombytes` strip EXIF/GPS/XMP/polyglots → re-encode<br>7. Store sanitized bytes → `assess_image_quality(sanitized.content)` | `JPEG`, `PNG`, `WEBP`; `32–8192 px`; `<= 25 MP`; `max_upload_bytes` | TIFF (`II*`/`MM*`) & mode-`I` blocked pre-Pillow; zero `ImageMath`; output re-encoded strictly as `RGB`/`RGBA` | **`RESTRICTED_BY_EXISTING_CONTROLS`** |
| **API Analyze Observation** (`crop_health.py:409-495` → `engine.py`) | `POST /api/v1/crop-health/observations/{obs_id}/analyze` | Authenticated user (`observations:write`) | Reads already-sanitized bytes from object storage → passes to `inference_backend.predict` → `assess_image_quality` | Inherits sanitized storage object | Stored objects were previously sanitized & re-encoded | **`RESTRICTED_BY_EXISTING_CONTROLS`** |
| **CropVision Direct Inference** (`services/cropvision/app/main.py:55-80` → `engine.py` → `quality.py:64-143`) | `POST /v1/infer` | **No route-level auth or rate limiting** (architecturally intended for internal network only) | 1. Bounded read `10 MiB + 1` → `413`<br>2. `_is_allowed_magic_bytes` (`JPEG`/`PNG`/`WEBP`)<br>3. `DecompressionBombWarning` as error<br>4. `Image.open` → `img.format in _ALLOWED_FORMATS` → `w*h <= 25M`<br>5. `img.convert("L")` → histogram → bilinear `128x128` resize → Laplacian variance | `JPEG`, `PNG`, `WEBP`; `<= 10 MiB`; `<= 25 MP` | Zero `ImageMath`; TIFF blocked pre-Pillow. **Gap:** lacks explicit `MAX_DIM_PX` (`8192`) and decoded-format-vs-magic-byte equality check before `convert("L")`, and relies on unverified deployment network isolation | **`RESTRICTED_BY_EXISTING_CONTROLS`** *(with noted defense-in-depth gaps)* |
| **Quality Assessor (Direct Call)** (`ml/inference/quality.py:64-143`) | Called by `crop_health.py:323` and `engine.py:42,84,132` | Pre-sanitized (API) or bounded raw upload (CropVision) | Same as CropVision sequence above | `JPEG`, `PNG`, `WEBP`; `<= 25 MP` | Zero `ImageMath`; TIFF rejected before `Image.open` | **`RESTRICTED_BY_EXISTING_CONTROLS`** *(missing `MAX_DIM_PX` & MIME-match cross-check)* |
| **Background Worker** (`services/api/app/worker.py`) | Redis queue worker | Internal Redis queue | Zero image-processing imports or calls | N/A | None in reviewed source | **`NOT_OBSERVED_IN_REVIEWED_PATH`** |
| **ML Training Blueprint** (`ml/training/train_cropvision.py`) | Library function `train_and_export_onnx` | Governance-gated (`license_verified=True` + zero-leakage manifest); `torch`/`torchvision` not installed locally; raises `NotImplementedError` | Preflight checks only; no active image decoding | N/A | No active runtime exposure | **`NOT_OBSERVED_IN_REVIEWED_PATH`** |
| **Geo-processing** (`infrastructure/docker/requirements-geo.*`) | Decoupled container lock | N/A | Pillow absent from manifests & locks | N/A | None | **`NOT_APPLICABLE_WITH_EVIDENCE`** |

---

## 3. Honest Limitations & Defense-in-Depth Observations

1. **No Blanket Safety Claim:** Blocking `PIL.ImageMath` and TIFF prevents the *specific* `CVE-2026-137940` vector in reviewed paths, but **does not** eliminate unknown/undiscovered C-extension decoder flaws in `pillow==13.0.0` (JPEG, PNG, or WebP decoders).
2. **`services/cropvision` Network Isolation Dependency:** `POST /v1/infer` relies on external/deployment network isolation (e.g., private Docker network / reverse proxy) because it has no built-in bearer auth or rate limiting. Live deployment isolation is **not verified**.
3. **`ml/inference/quality.py` Minor Parity Gap:** Unlike `media.py`, `quality.py` does not explicitly check `MAX_DIM_PX = 8192` or verify that `img.format` matches the initially detected magic-byte MIME type (though it still checks both allowlists independently).
4. **No Exploit Testing:** No malformed CVE-triggering files or DoS payloads were created or executed.
