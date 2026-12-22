# Phase 10 Closure Report — CropGrowth Phenology Timelines, Harvest Records & Anomaly Detection

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 10 — CropGrowth (`v0.7.0-beta.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across 63 source files, **64/64 `pytest`**, static security scan across 101 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; zero schema migrations and zero new dependencies; draft height/calendar envelopes remain pending NARS calibration and live PostgreSQL/PostGIS/Redis/MinIO containers remain pending)*

---

## 1. Phase 10 Deliverables

Implemented **Engine 06 — CropGrowth** strictly inside the modular monolith (`services/api/`), reusing existing Alembic migration `20261222_0001` tables (`growth_records`, `crop_cycles`, `crop_calendars`, `field_activities`, `satellite_observations`, `vegetation_indices`, `audit_logs`) with **zero schema migrations**, **zero new packages**, and **zero premature microservices**.

- **Shared Enum & Meta (`services/api/app/core/schemas.py`):**
  - Added `GrowthObservationSource` (`FARMER`, `EXTENSION_OFFICER`, `AGRONOMIST`, `SATELLITE_PROXY`) and updated `ApiMetaResponse.phase` to `"Phase 10 — CropGrowth"`.
- **CropGrowth Domain & Anomaly Engine (`services/api/app/services/crop_growth.py`):**
  - `PHENOLOGY_DISCLAIMER` separating direct field observations (`OBSERVED`) from calendar estimates and satellite proxies (`MODEL_ESTIMATE`).
  - `DRAFT_HEIGHT_MIN_CM` conservative draft height envelopes for Maize/Rice/Sorghum active stages (clearly labeled draft pending NARS calibration).
  - `compute_yield_t_per_ha()` (with zero/missing area guards).
  - `evaluate_stage_alignment()` comparing ordinal observed stage against expected calendar stage (`ALIGNED`, `DELAYED`, `AHEAD`, `NO_FIELD_STAGE_RECORDED`, `NO_CALENDAR_MATCH`).
  - `detect_growth_anomalies()` evaluating `STAGE_DELAY` (`FIELD_OBSERVED`/`OBSERVED`), `HEIGHT_BELOW_EXPECTED_RANGE` (`FIELD_OBSERVED`/`OBSERVED`), `VEGETATION_DROP_PROXY` / `SATELLITE_VIGOR_LOW` (`SATELLITE_PROXY`/`MODEL_ESTIMATE` with `ANOMALY_NOT_DISEASE_CONFIRMATION`), and `HARVEST_OVERDUE` (`CALENDAR_REFERENCE`).
- **CropGrowth API Router (`services/api/app/api/schemas_crop_growth.py`, `crop_growth.py`, `main.py`):**
  - `POST /api/v1/crop-growth/growth-records` (`Idempotency-Key` replay returning `200`, blocks dates `> 14` days pre-planting `400`, `VIEWER` blocked `403`, agronomist & farmer allowed, `audit_logs`).
  - `GET /api/v1/crop-growth/growth-records` (paginated, tenant/farm scoped, filterable by `crop_cycle_id`/`field_id`/`source`/`stage_code`).
  - `POST /api/v1/crop-growth/cycles/{cycle_id}/harvest` (rejects `actual_harvest_date < planting_date` `400`, sets `status="HARVESTED"`, computes `yield_t_per_ha`, logs `FieldActivity(HARVEST)` when notes provided, `audit_logs`).
  - `GET /api/v1/crop-growth/cycles/{cycle_id}/timeline` (unified chronological `PLANTING`, `GROWTH_OBSERVATION`, `FIELD_ACTIVITY`, `VEGETATION_PROXY` from `scl_quality_passed=True` scenes only, and `HARVEST` events with strict provenance labels, calendar milestones, stage alignment, and disclaimers).
  - `GET /api/v1/crop-growth/cycles/{cycle_id}/anomalies` (combines field observations and `scl_quality_passed=True` in-cycle NDVI rows via `detect_growth_anomalies()`).
- **Test Suites:**
  - `services/api/tests/test_crop_growth_service.py` — 2 unit tests (stage alignment & yield helper; normal vs multi-source anomaly detection & provenance).
  - `services/api/tests/test_crop_growth_api.py` — end-to-end API test covering RBAC, pre-planting rejection, `Idempotency-Key` replay, cloudy scene exclusion, timeline provenance separation, anomaly detection, harvest logging with `yield_t_per_ha`, cross-tenant IDOR `404`, and `audit_logs`.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check --config services/api/pyproject.toml services/api/app services/api/tests services/api/alembic services/cropvision/app ml` | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 63 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **64 passed, 38 warnings in 48.50s** |
| Static security & scope scan (`services/`, `ml/`, 101 `.py` files) | `0` | `SECURITY_HITS=0`; `services/` contains only `api` and `cropvision` |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. Wrapped 2 `E501` lines (`101` and `106` chars) in `crop_growth.py` (router & service). `mypy` and all **64/64 `pytest`** tests passed on the first run.

---

## 3. Scientific Honesty & Environment Disclosures

- **Provenance Separation:** Every field growth observation carries `source_kind="FIELD_OBSERVED"` / `provenance_class="OBSERVED"`, while every satellite NDVI proxy carries `source_kind="SATELLITE_PROXY"` / `provenance_class="MODEL_ESTIMATE"` and `ANOMALY_NOT_DISEASE_CONFIRMATION`.
- **Cloud-Masked Exclusion:** Cloudy/failed satellite scenes (`scl_quality_passed=False`) are excluded from timelines and anomaly checks.
- **Draft Baselines:** Height minimum envelopes and calendar day ranges are conservative drafts pending country NARS variety calibration.
- **Not Verified Locally:**
  - Live PostgreSQL/PostGIS, Redis, MinIO, and Docker Compose runtime remain pending Docker/CI (`.github/workflows/ci.yml`).
  - Pre-existing warnings unchanged (38): Starlette `httpx2` testclient deprecation, Alembic `path_separator`, Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), live Open-Meteo smoke check, Copernicus/WaPOR credentials & Python 3.12 GDAL/Rasterio container runtime, Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 10: **`3.205 GB` free**
- After verification suite: **`3.192 GB` free** (zero new packages installed)
