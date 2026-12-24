# PHASE 22 TRACK B3 — EXPOSURE & MITIGATION ASSESSMENT

**Project:** GEOBAL INTELLIGENCE
**Date:** 2026-12-24
**Advisory:** `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`)

---

## 1. Control Effectiveness Matrix

| Control | Implementation Location | Test Evidence | Effectiveness | Gap |
| --- | --- | --- | --- | --- |
| **No `PIL.ImageMath` usage** | Zero imports/calls in `services/`, `ml/`; rule `PY_PIL_IMAGEMATH` in [security_audit.py](../../scripts/security_audit.py) | `test_no_pil_imagemath_usage_in_repository`, `test_security_audit_detects_prohibited_imagemath_pattern` | **Prevents known exploit path** (`DIV_I`/`MOD_I` never reachable) | Does not protect against hypothetical non-`ImageMath` decoder bugs |
| **Magic-byte allowlist (JPEG/PNG/WebP only)** | [media.py](../../services/api/app/services/media.py) (`detect_image_magic_mime`), [quality.py](../../ml/inference/quality.py) (`_is_allowed_magic_bytes`) | `test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision`, `test_reject_unsupported_formats_and_malformed_payloads` | **Prevents known TIFF exploit path** before Pillow executes | Does not inspect arbitrary internal codec anomalies inside JPEG/PNG/WebP |
| **Decoded format matches header** | [media.py](../../services/api/app/services/media.py) (`img_format in _ALLOWED_SIGNATURES`, `mime_type != detected_mime`) | `test_reject_decompression_bomb_warning_and_error_and_format_mismatch` | **Prevents format-confusion/polyglot bypass** | None for API path; `quality.py` checks `img.format in _ALLOWED_FORMATS` only |
| **Upload size limit (`<= max_upload_bytes`, `413`)** | [crop_health.py](../../services/api/app/api/crop_health.py) (`file.read(max_bytes + 1)`), [cropvision/main.py](../../services/cropvision/app/main.py) (fixed in B3 to raise `413` instead of truncating) | `test_observations_idempotency_secure_upload_exif_strip_and_not_trained`, `test_cropvision_rejects_oversized_upload_with_413` | **Reduces exposure** (prevents unbounded memory reads) | Does not mitigate `GHSA-rr9w-vmjp-9cg9` itself |
| **Dimension & pixel cap (`32..8192`, `<= 25M px`)** | [media.py](../../services/api/app/services/media.py), [quality.py](../../ml/inference/quality.py) | `test_reject_dimension_and_pixel_limit_violations` | **Reduces exposure** (limits decoded bitmap RAM/CPU) | Does not mitigate `GHSA-rr9w-vmjp-9cg9` itself |
| **Decompression-bomb warning/error rejection** | [media.py](../../services/api/app/services/media.py), [quality.py](../../ml/inference/quality.py) (`warnings.simplefilter("error", Image.DecompressionBombWarning)` added in B3) | `test_reject_decompression_bomb_warning_and_error_and_format_mismatch` | **Reduces exposure** (deterministic rejection of bombs) | Does not mitigate `GHSA-rr9w-vmjp-9cg9` itself |
| **Pixel-only re-encoding (`Image.frombytes`)** | [media.py](../../services/api/app/services/media.py) | `test_observations_idempotency_secure_upload_exif_strip_and_not_trained` (EXIF count `0`) | **Reduces exposure** (strips EXIF/GPS/XMP/polyglots; re-sanitizes stored objects) | Runs Pillow decode on untrusted JPEG/PNG/WebP bytes |
| **Validation before storage write** | [crop_health.py](../../services/api/app/api/crop_health.py) | `test_validation_rejects_before_storage_write_and_error_hides_secrets` (`put_bytes` not called) | **Reduces exposure** (no poisoned blobs persisted) | None identified |
| **Auth, RBAC, rate limit (`30 / 300s`)** | [crop_health.py](../../services/api/app/api/crop_health.py) (`require_farm_access`, `enforce_rate_limit`) | `test_observations_and_uploads.py`, `test_rbac_and_idor.py` | **Reduces exposure** (blocks anonymous upload traffic on public API) | CropVision `/v1/infer` relies on internal-network isolation (no API auth) — **unverified in live prod** |
| **Container hardening (non-root `10001`, RO FS, `cap_drop: ALL`)** | `api.Dockerfile`, `worker.Dockerfile`, `cropvision.Dockerfile`, `docker-compose.yml` | Hadolint + Trivy CI Run `#34` | **Reduces blast radius** | Does not prevent `SIGFPE` process crash if vulnerable path were reached |
| **Unwaived `pip-audit` visibility** | [ci.yml](../../.github/workflows/ci.yml) (`advisory` step + single-ID gate) | CI Run `#34` (`Found 1 known vulnerability in 1 package`) | **Detection control only** (does not block exploit) | Local `.venv` lacks `pip-audit` |

## 2. Summary Classification

- **Prevents known `GHSA-rr9w-vmjp-9cg9` exploit path:** Zero `PIL.ImageMath` usage + magic-byte TIFF block before Pillow.
- **Reduces overall image-ingestion exposure:** Format mismatch checks, `413` caps, pixel/dimension caps, `DecompressionBombWarning`-as-error, `Image.frombytes` EXIF stripping, pre-storage validation, auth/rate limiting, and container hardening.
- **Does NOT fix the advisory:** All runtime controls above leave `pillow==13.0.0` installed until an upstream patched release ships.
- **Unverified:** Live production network isolation of `geobal-cropvision` `/v1/infer` (internal service boundary) and live reverse-proxy `client_max_body_size` enforcement.
