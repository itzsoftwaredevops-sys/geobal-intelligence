# Phase 4 Closure Report — Farm, Field, Crop Management & Secure Observation Uploads

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 4 — Farm and Crop Management (`v0.3.0-alpha.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy`, 33/33 `pytest` tests including geodesic area, self-intersection, DoS vertex limits, EXIF/GPS stripping, spoofed SVG/oversized upload attacks, `Idempotency-Key` offline replay, farm-level RBAC, cross-tenant IDOR `404`, and honest `NOT_TRAINED` analysis, static security scan, and Phase 1 regression passed; live PostgreSQL/PostGIS/MinIO containers remain pending Docker/CI)*

---

## 1. Phase 4 Deliverables

- **Geospatial Service (`app/services/geospatial.py`):** EPSG:4326 Point/Polygon validator, ring-closure and duplicate-vertex checks, self-intersection rejection, `2000`-vertex DoS cap, WGS-84 authalic geodesic area calculation (`> 5000 ha` review flag), and EWKT ↔ GeoJSON conversion helpers.
- **Media Upload Sanitizer (`app/services/media.py`):** Enforces size bounds (`400` empty, `413` oversized), magic-byte MIME allowlist (JPEG/PNG/WebP only), `25 MP` decompression-bomb cap, dimension bounds (`32..8192 px`), and fresh pixel-buffer re-encoding stripping all EXIF/GPS/XMP/polyglot payloads.
- **Farm-Level RBAC (`app/core/rbac.py`):** `require_farm_access()` enforces tenant membership (`404` cross-tenant), permission codes (`403`), and `OWNER`/`MANAGER`/`VIEWER` farm access (`403` when `VIEWER` attempts writes).
- **Seed Calendars (`app/db/seed.py`):** 12 draft `NG` crop calendar stages (Maize, Rice, Sorghum) clearly tagged pending NARS/FAO country validation; added `observations:write` to `ORGANIZATION_ADMIN`.
- **API Routers (`app/api/schemas_agriculture.py`, `farms.py`, `fields.py`, `crops.py`, `crop_health.py`):**
  - `/api/v1/farms`: `POST /`, `GET /`, `GET /{farm_id}`, `PATCH /{farm_id}`, `DELETE /{farm_id}` (soft-archive), `POST /{farm_id}/members`.
  - `/api/v1/fields`: `POST /validate-geometry`, `POST /`, `GET /`, `GET /{field_id}`, `PATCH /{field_id}`.
  - `/api/v1/crops`: `GET /catalog`, `GET /calendars`, `POST /cycles`, `GET /cycles`, `PATCH /cycles/{cycle_id}`, `POST /activities`, `GET /activities`.
  - `/api/v1/crop-health`: `POST /observations` (`Idempotency-Key` deduplication), `GET /observations`, `GET /observations/{obs_id}`, `POST /observations/{obs_id}/images` (rate-limited sanitized upload with random UUID object key), `GET /observations/{obs_id}/images/{image_id}/url` (presigned `<= 900s`), `POST /observations/{obs_id}/analyze` (honest `NOT_TRAINED` + `inference_records` persistence).
- **Tests:** `test_geospatial.py`, `test_farms_fields_crops.py`, `test_observations_and_uploads.py` (33 total backend tests).

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check app tests alembic` | `0` | `All checks passed!` |
| `mypy app` | `0` | `Success: no issues found in 42 source files` |
| `pytest -q tests` | `0` | **33 passed, 27 warnings in 26.12s** |
| Static security & scope scan (56 `.py` files) | `0` | `PREMATURE_DIRS: 0`, `eval(: 0`, `exec(: 0`, `shell=True: 0`, `pickle.load: 0`, `raw_fstring_sql: 0`, `md5_or_sha1: 0` |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Key Security & Integrity Checks Verified
- Input JPEG containing EXIF `Make`/`Model` verified to have **`0` EXIF entries** and no device string bytes after upload sanitization; random UUID `object_key` avoids trusting client filenames.
- Spoofed SVG disguised as `image/jpeg` rejected (`400`); empty rejected (`400`); oversized rejected (`413`).
- `Idempotency-Key` replay returns `200` with the original observation UUID (no duplicate row).
- Cross-tenant Org B admin receives **`404`** across farms, fields, crop cycles, activities, observations, and presigned image URLs; farm `VIEWER` receives **`403`** on writes.
- `/observations/{id}/analyze` returns `status="NOT_TRAINED"`, `predicted_label=None`, `confidence=None`, and logs an `InferenceRecord`.

### Not Verified Locally / Notes
- Live PostgreSQL/PostGIS (`ST_IsValid`, `ST_Area(geography)`) and MinIO container execution remain pending Docker/CI (`.github/workflows/ci.yml`).
- Pillow 12 emits a deprecation warning on `Image.getdata()` (scheduled for removal in Pillow 14, Oct 2027); replace with `get_flattened_data()` during routine cleanup.
- Carried-forward open items: Phase 1 manual browser check (`360×740`, `1280×720`) and `SEC-P1-01` (`next>postcss >= 8.5.23` override).

---

## 3. Disk Space Telemetry (`C:\`)

- Start of Phase 4: **`3.256 GB` free**
- After `python-multipart` install: **`3.247 GB` free**
- After verification suite: **`3.236 GB` free**
