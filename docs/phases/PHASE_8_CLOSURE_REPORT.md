# Phase 8 Closure Report — GeoAgro Satellite Adapters, SCL Cloud Masking, Spectral Indices & MapLibre Layer

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 8 — GeoAgro (`v0.6.0-beta.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across 56 source files, **57/57 `pytest`** using offline `httpx.MockTransport` and fake providers, static security scan across 90 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; zero schema migrations and zero new local dependencies; Copernicus/WaPOR credentials are unconfigured locally and live STAC/WaPOR/GDAL/Rasterio/PostGIS/Docker execution remain pending credentials & Python 3.12 container host)*

---

## 1. Phase 8 Deliverables

Implemented **Engine 04 — GeoAgro** strictly inside the modular monolith (`services/api/`), reusing existing Alembic migration `20261222_0001` tables (`satellite_observations`, `vegetation_indices`, `fields`, `farms`, `audit_logs`) with **zero schema migrations**, **zero new local packages**, and **zero premature microservices**.

- **Configuration, Enums & Decoupled Raster Deps (`app/core/config.py`, `schemas.py`, `.env.example`, `infrastructure/docker/requirements-geo.txt`):**
  - Added typed GeoAgro settings (`sentinel_stac_url`, `sentinel_client_id`, `sentinel_client_secret`, `wapor_api_url`, `geo_timeout_seconds`, `geo_max_retries`, `geo_retry_backoff_seconds`, `geo_max_cloud_cover_pct`, `geo_min_valid_pixel_pct`) with range validators.
  - Added `VegetationIndexType` (`NDVI`, `EVI`, `NDWI`) and updated `ApiMetaResponse.phase` to `"Phase 8 — GeoAgro"`.
  - Documented Python 3.12 container geospatial raster dependencies (`rasterio`, `shapely`, `geopandas`, `pyproj`, `numpy`) in `infrastructure/docker/requirements-geo.txt` (**NOT installed locally** on Windows Python 3.14).
- **Pure-Python Geometry Helpers (`services/api/app/services/geospatial.py`):**
  - `extract_geometry_bbox()`, `bbox_to_polygon_ewkt()`, `bboxes_intersect()`, and zoom-dependent Ramer-Douglas-Peucker `simplify_geojson_for_zoom()` (preserving closed rings with `>= 4` vertices at low zoom).
- **Replaceable Satellite Provider Adapters (`services/api/app/adapters/satellite.py`):**
  - `SatelliteProvider` protocol, `SpectralBandSamples`, `SatelliteScenePayload`, `SatelliteProviderError`, and `SatelliteProviderUnconfiguredError`.
  - `CopernicusSentinel2Adapter` — STAC `/search` POST adapter with bounded retries on timeout/network/`429`/`5xx`, Copernicus year-stamped attribution (`Contains modified Copernicus Sentinel data [year]`), and honest `PROVIDER_UNAVAILABLE` error when credentials are unset.
  - `FaoWaporAdapter` — optional complementary adapter with `FAO WaPOR (CC BY-NC-SA 3.0 IGO)` attribution and honest unconfigured error.
- **Spectral Processing, SCL Cloud Masking & Anomaly Engine (`services/api/app/services/geo_agro.py`):**
  - `SCL_VALID_CLASSES = {4, 5}` (Vegetation, Bare Soil/Not Vegetated); masks out clouds, cirrus, shadows, water, snow, saturated, and no-data classes.
  - Normalizes Sentinel-2 L2A reflectance DN (`> 1.5` → `/ 10000.0`, clamped `[0, 1]`).
  - Quality gate enforces `cloud_cover_pct < 40.0` AND `valid_pixel_pct >= 70.0`; failing scenes store metadata ONLY (`scl_quality_passed = False`, zero rows in `vegetation_indices`).
  - Computes zonal `mean`, `median`, `min`, `max` for `NDVI` `(B08-B04)/(B08+B04)`, `EVI` `2.5*(B08-B04)/(B08+6*B04-7.5*B02+1)`, and `NDWI` `(B08-B11)/(B08+B11) [NDMI canopy water-content variant]`.
  - `evaluate_vegetation_anomaly()` requires `>= 2` prior valid observations (`INSUFFICIENT_HISTORY` otherwise) and flags drops with `delta <= -0.15` or `z_score <= -2.0`. Every output attaches `disclaimer_code = "ANOMALY_NOT_DISEASE_CONFIRMATION"` and non-diagnostic text.
  - Idempotent `ingest_satellite_scene()` deduplicating by `(field_id, provider_name, scene_id)`.
- **GeoAgro API Router & Schemas (`services/api/app/api/schemas_geo.py`, `geo.py`, `main.py`):**
  - `GET /api/v1/geo/fields/compare` (declared before `/{field_id}`; validates farm read access on every field → `404` on cross-tenant mix).
  - `GET /api/v1/geo/fields/{field_id}/satellite-observations` (`passed_only`, paginated).
  - `GET /api/v1/geo/fields/{field_id}/vegetation-indices` (joins `scl_quality_passed = True` only, trend summary, exact formula, mandatory disclaimer).
  - `POST /api/v1/geo/fields/{field_id}/sync` (rate-limited, write RBAC `403` `VIEWER`, `<= 180`-day window, honest `503 PROVIDER_UNAVAILABLE` when unconfigured, `audit_logs`).
  - `POST /api/v1/geo/fields/{field_id}/ingest-scene` (band length check, SCL/index/anomaly pipeline, `audit_logs`).
  - `GET /api/v1/geo/layers/ndvi` (strict `bbox` validation, MapLibre GeoJSON `FeatureCollection` scoped strictly to authorized fields, RDP simplification at `zoom < 13`, excludes cloud-masked scenes, Copernicus attribution & disclaimer).
  - Injectable `satellite_providers` parameter on `create_app(...)`.
- **Offline Test Suites:**
  - `services/api/tests/test_geo_agro_service.py` — 5 tests (NDVI/EVI/NDWI math + DN scaling + SCL masking, cloudy/low-valid-pixel rejection, anomaly baseline logic, unconfigured & `MockTransport` Copernicus/WaPOR adapters, bbox & RDP simplification).
  - `services/api/tests/test_geo_agro_api.py` — 2 tests (unconfigured `503 PROVIDER_UNAVAILABLE`, full sync/SCL/anomaly/compare/MapLibre layer/RBAC/IDOR/`audit_logs` suite).

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check --config services/api/pyproject.toml services/api/app services/api/tests services/api/alembic services/cropvision/app ml` | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 56 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **57 passed, 36 warnings in 37.96s** |
| Static security & scope scan (`services/`, `ml/`, 90 `.py` files) | `0` | `SECURITY_HITS=0`; `services/` contains only `api` and `cropvision` |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. Fixed 6 `ruff` items (`E501` line lengths and `I001` import wrap in `satellite.py`, `geo.py`, `test_geo_agro_api.py`). `mypy` and all **57/57 `pytest`** tests passed on the first run.

---

## 3. Scientific Honesty, Privacy & Environment Disclosures

- **Non-Diagnostic Vegetation Rule:** Every vegetation index, trend summary, field comparison, and MapLibre GeoJSON feature carries `disclaimer_code = "ANOMALY_NOT_DISEASE_CONFIRMATION"` and states anomalies never independently confirm crop disease.
- **No Fabricated Imagery:** Default unconfigured `CopernicusSentinel2Adapter` returns honest HTTP `503 PROVIDER_UNAVAILABLE` on `/sync`.
- **Cloud-Corrupted Data Exclusion:** Scenes with `cloud_cover_pct >= 40.0` or `valid_pixel_pct < 70.0` are excluded from `vegetation_indices`, `/fields/compare`, and `/layers/ndvi`.
- **Not Verified Locally:**
  - Live Copernicus Data Space STAC API, FAO WaPOR API, and COG raster windowing (`rasterio`/`GDAL`) remain pending credentials and Python 3.12 container host.
  - Live PostgreSQL/PostGIS, Redis, MinIO, and Docker Compose runtime remain pending Docker/CI (`.github/workflows/ci.yml`).
  - Pre-existing warnings unchanged (36): Starlette `httpx2` testclient deprecation, Alembic `path_separator`, Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), live Open-Meteo smoke check, Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), NARS validation of draft crop calendars/IPM content, draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 8: **`3.233 GB` free**
- After verification suite: **`3.233 GB` free** (zero new packages installed)
