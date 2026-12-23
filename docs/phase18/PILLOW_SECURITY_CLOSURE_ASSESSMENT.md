# Pillow Security Closure Assessment (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`)

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 18 — Workstream A
**Assessed Date:** 2026-12-23
**Baseline Commit:** `abbb40c085b2fdd812a87fdeea2ee3c223bee6a1`
**Vulnerability Status:** **UNFIXED UPSTREAM** *(Do **NOT** claim fixed.)*
**Risk Acceptance Status:** **`OWNER APPROVAL REQUIRED`**
**Cross-Reference:** Builds on `docs/phase17_2/PILLOW_RISK_ACCEPTANCE.md`.

---

## 1. Upstream Advisory Recheck (Live Query, 2026-12-23)

- **PyPI latest release (`pillow`):** `13.0.0` (no `13.0.1` or `13.1.0` published).
- **OSV advisory (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`):** `modified: 2026-12-22T00:45:13.627279936Z`, `ranges: introduced 0 → last_affected 13.0.0`, severity `MODERATE`.
- **Root cause:** `PIL.ImageMath` integer division/modulo (`DIV_I`, `MOD_I`) fails to guard against `INT32_MIN / -1` on crafted mode-`I` TIFFs, causing a hardware divide exception crash.

---

## 2. Installed & Locked Pillow Inventory

| Location | Version | `GHSA-rr9w-vmjp-9cg9` Status | CI Exception |
| --- | --- | --- | --- |
| `services/api/.venv` (local Windows dev) | `13.0.0` | Unfixed upstream | N/A |
| `services/api/requirements.lock` | `13.0.0` | Unfixed upstream | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) |
| `services/cropvision/requirements.lock` | `13.0.0` | Unfixed upstream | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) |
| `ml/requirements-train.lock` | `13.0.0` | Unfixed upstream | `--ignore-vuln GHSA-rr9w-vmjp-9cg9` (gated step only) |
| `infrastructure/docker/requirements-geo.lock` | Not installed | Not affected | **None** (`0` vulns unwaived) |

*(Note: Unwaived `pip-audit` runs on every CI push in `.github/workflows/ci.yml` as an advisory visibility step so the advisory can never be forgotten.)*

---

## 3. Complete Image-Processing Entry-Point Audit

| Entry Point | Format Restriction | TIFF Blocked Before Pillow? | Decompression-Bomb Protection | `ImageMath` Usage |
| --- | --- | --- | --- | --- |
| `services/api/app/services/media.py::sanitize_uploaded_image` | Magic-byte strict allowlist: `JPEG`, `PNG`, `WEBP` + post-decode `img.format` match | **YES** (HTTP `400`) | `Image.MAX_IMAGE_PIXELS = 25_000_000`, dim `32..8192 px`, catches `DecompressionBombError`, strips EXIF/GPS via `Image.frombytes` | **NONE** |
| `ml/inference/quality.py::assess_image_quality` | Magic-byte strict allowlist: `JPEG`, `PNG`, `WEBP` + post-open `img.format` check | **YES** (`UNSUPPORTED_IMAGE_FORMAT`) | `Image.MAX_IMAGE_PIXELS = 25_000_000`, pixel cap `25M`, catches `DecompressionBombError` | **NONE** |
| `services/cropvision/app/main.py::infer` | Reads max `10 MB` → delegates to `assess_image_quality` | **YES** (via `quality.py`) | Inherited from `quality.py` | **NONE** |
| `apps/farmer-web/src/lib/offline/imageCompression.ts` | Client-side MIME allowlist (`image/jpeg`, `image/png`, `image/webp`), max `10 MB` | Client-side only (server re-validates) | Max edge `1280 px` Canvas re-encode stripping EXIF | N/A (browser) |

---

## 4. Regression Tests & Static Guard Review

- `services/api/tests/test_observations_and_uploads.py::test_observations_idempotency_secure_upload_exif_strip_and_not_trained` — verifies EXIF removal, spoofed SVG rejection (`400`), empty rejection (`400`), oversized rejection (`413`), and PNG acceptance.
- `services/api/tests/test_observations_and_uploads.py::test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision` — verifies real mode-`I` `INT32_MIN` TIFF, little-endian `II*\x00`, and big-endian `MM\x00*` TIFFs are blocked before Pillow decoding in both API & CropVision while valid JPEG/PNG/WebP succeed.
- `services/api/tests/test_observations_and_uploads.py::test_no_pil_imagemath_usage_in_repository` — fails pytest if `ImageMath` appears in non-test Python code under `services/` or `ml/`.
- `scripts/security_audit.py` rule `PY_PIL_IMAGEMATH` — blocks `from PIL import ... ImageMath`, `import PIL.ImageMath`, and `ImageMath.<attr>` across `services/`, `ml/`, and `scripts/`.

---

## 5. Potential Future Attack Surfaces Identified

1. **Satellite GeoTIFF ingestion (GeoAgro):** Must remain strictly isolated to `rasterio` / GDAL in the dedicated geospatial container (`infrastructure/docker/requirements-geo.lock`) — **never** routed through Pillow.
2. **Future ML training augmentations (`ml/training/`):** Must validate dataset image formats before opening and never invoke `PIL.ImageMath`.
3. **Direct CropVision HTTP exposure:** `services/cropvision` is intended as an internal service behind the API. Keep port `8001` private in production.

---

## 6. Disposition & Reassessment Schedule

- **Disposition:** Preserve the exact `--ignore-vuln GHSA-rr9w-vmjp-9cg9` exception on the 3 Pillow-bearing lockfiles **only**, keep unwaived advisory output visible in CI, and hold production sign-off pending **`OWNER APPROVAL REQUIRED`**.
- **Reassessment Cadence:** Monthly during pilot/pre-GA **and immediately** upon: (1) new Pillow release `>13.0.0`, (2) exploit/PoC disclosure, (3) change to `media.py`/`quality.py`, (4) new Pillow API usage, or (5) new Pillow advisory.
