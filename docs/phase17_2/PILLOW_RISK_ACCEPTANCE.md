# Pillow Advisory Formal Risk Acceptance (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`)

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 17.2 — Workstream A
**Assessed Date:** 2026-12-23
**Baseline Commit:** `7db8237678da209b8cdc6d31f1a91a634ed2baef`
**Advisory Status:** **UNFIXED UPSTREAM** (DO **NOT** report as fixed)
**Risk Owner:** **`OWNER APPROVAL REQUIRED`**

---

## 1. Authoritative Vulnerability Record

| Field | Value |
| --- | --- |
| **Advisory IDs** | `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` |
| **Affected Package** | `pillow==13.0.0` (latest published release on PyPI as of 2026-12-23) |
| **Severity** | `MODERATE` |
| **Affected Range** | `>=0, <=13.0.0` (`last_affected: 13.0.0`; OSV modified `2026-12-22T00:45:13Z`) |
| **Patched Version** | **None published upstream** |
| **Root Cause** | `PIL.ImageMath` integer division and modulo (`DIV_I`, `MOD_I`) guard against divisor `0` but not `INT32_MIN / -1`, allowing a crafted mode-`I` TIFF to trigger a hardware divide exception crash when processed through `ImageMath`. |

---

## 2. Affected Repository Lockfiles & Scope of Exception

| Lockfile | Contains `pillow==13.0.0` | CI Exception Applied | Notes |
| --- | --- | --- | --- |
| `services/api/requirements.lock` | Yes | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) | Unwaived audit always runs and prints advisory |
| `services/cropvision/requirements.lock` | Yes | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) | Unwaived audit always runs and prints advisory |
| `ml/requirements-train.lock` | Yes | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) | Unwaived audit always runs and prints advisory |
| `infrastructure/docker/requirements-geo.lock` | No | **None** | `0` vulnerabilities unwaived |

No other Pillow advisory is suppressed. Any new Pillow or transitive advisory fails the required CI security gate immediately.

---

## 3. Verified Technical Mitigations

1. **Zero `PIL.ImageMath` usage:** Repository-wide static inspection (`scripts/security_audit.py` rule `PY_PIL_IMAGEMATH`) and unit test (`test_no_pil_imagemath_usage_in_repository`) enforce zero imports or attribute calls to `PIL.ImageMath`.
2. **Strict server-side upload format gating (`services/api/app/services/media.py`):**
   - Magic-byte inspection strictly allows JPEG (`\xff\xd8\xff`), PNG (`\x89PNG\r\n\x1a\n`), and WebP (`RIFF....WEBP`) **before** calling `Image.open()`.
   - TIFF headers (`II*\x00`, `MM\x00*`) and all other formats are rejected with HTTP `400`.
   - Post-decode `img.format` must match magic-byte MIME type; pixel dimensions bounded (`32..8192 px`, max `25,000,000` pixels); `Image.MAX_IMAGE_PIXELS = 25_000_000`; `Image.DecompressionBombError` caught cleanly.
   - Pure pixel re-encoding via `Image.frombytes()` strips EXIF, GPS, XMP, and trailing polyglot payloads.
3. **CropVision defense-in-depth (`ml/inference/quality.py`):**
   - `assess_image_quality()` enforces the identical JPEG/PNG/WebP magic-byte gate and `Image.MAX_IMAGE_PIXELS = 25_000_000` **before** calling `Image.open()`, plus post-open format verification and `DecompressionBombError` handling.
4. **Regression tests (`services/api/tests/test_observations_and_uploads.py`):**
   - `test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision` tests a real mode-`I` `INT32_MIN` TIFF plus little-endian/big-endian TIFF headers against both API sanitizer and CropVision quality assessor while confirming JPEG/PNG/WebP pass.
   - `test_no_pil_imagemath_usage_in_repository` blocks regression to `ImageMath`.

---

## 4. Residual Risk, Ownership & Reassessment

- **Residual Risk:** **LOW** (vulnerable `PIL.ImageMath` code path is unreachable and TIFF inputs are rejected before Pillow decoding). Risk would escalate only if future code introduces `ImageMath` or relaxes image format filtering.
- **Accountable Risk Owner:** **`OWNER APPROVAL REQUIRED`** (formal acceptance pending project owner sign-off).
- **Reassessment Cadence:** Monthly during pilot/pre-GA **and immediately** upon any trigger below.
- **Mandatory Reassessment Triggers:**
  1. New patched Pillow release published on PyPI (`>13.0.0`).
  2. New exploit proof-of-concept or active exploitation evidence.
  3. Any change to image upload validation (`media.py` or `quality.py`).
  4. Any new Pillow API usage across `services/` or `ml/`.
  5. Any new vulnerability disclosure affecting Pillow or its image decoders.
- **Exit Condition:** Upgrade `pillow` across all manifests & hash-pinned lockfiles, regenerate CycloneDX 1.6 SBOMs, remove `--ignore-vuln GHSA-rr9w-vmjp-9cg9` from `.github/workflows/ci.yml`, and verify `pip-audit` passes unwaived.
