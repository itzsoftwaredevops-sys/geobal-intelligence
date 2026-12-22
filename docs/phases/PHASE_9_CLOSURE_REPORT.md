# Phase 9 Closure Report — PestRisk Heuristic Scoring, Regional Overview & Outbreak Alerting

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 9 — PestRisk (`v0.6.0-beta.2` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across 60 source files, **61/61 `pytest`**, static security scan across 96 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; zero schema migrations and zero new dependencies; PestRisk uses an explicit deterministic heuristic engine `pestrisk-heuristic-v1.0` while ML baseline remains honestly `NOT_TRAINED`; NARS validation and live PostgreSQL/PostGIS/Redis/MinIO containers remain pending)*

---

## 1. Phase 9 Deliverables

Implemented **Engine 05 — PestRisk** and foundational **Alert Routing** inside the modular monolith (`services/api/`), reusing existing Alembic migration `20261222_0001` tables (`pest_reports`, `risk_assessments`, `alerts`, `notifications`, `weather_observations`, `crop_cycles`, `crop_calendars`, `audit_logs`) with **zero schema migrations**, **zero new packages**, and **zero premature microservices**.

- **Shared Enum & Meta (`services/api/app/core/schemas.py`):**
  - Added `PestIncidenceLevel` (`LOW`, `MODERATE`, `HIGH`, `CRITICAL`) and updated `ApiMetaResponse.phase` to `"Phase 9 — PestRisk"`.
- **PestRisk Heuristic Domain Engine (`services/api/app/services/pest_risk.py`):**
  - Curated 6-pest catalog across Maize, Rice, and Sorghum (`FALL_ARMYWORM`, `MAIZE_STEM_BORER`, `RICE_GALL_MIDGE`, `RICE_STEM_BORER`, `SORGHUM_MIDGE`, `SORGHUM_SHOOT_FLY`) with draft non-chemical scouting/IPM guidance validated through Phase 6 `validate_recommendation_safety(..., source_type="RULE_ENGINE")`.
  - `score_pest_risk()` — transparent additive heuristic scorer (`0.0..1.0`: stage susceptibility `0.25`, environmental suitability `0.30`, occurrence & regional cluster `0.45`), emitting `engine_version="pestrisk-heuristic-v1.0"`, `provenance_class="MODEL_ESTIMATE"`, `is_ml_model=False`, confidence capped at `0.75`, and explicit `NOT_TRAINED` ML limitations.
  - `evaluate_pest_risk_backtest()` — fixture/backtest harness computing Brier score and high-risk precision/recall/F1 with an explicit non-production disclaimer.
- **PestRisk API Router (`services/api/app/api/schemas_pest_risk.py`, `pest_risk.py`):**
  - `GET /api/v1/pest-risk/catalog` (authenticated, optional `crop_code` filter).
  - `POST /api/v1/pest-risk/reports` (`Idempotency-Key` replay returning `200`, GeoJSON `Point` validation `400`, `VIEWER` blocked `403`, `audit_logs`).
  - `GET /api/v1/pest-risk/reports` (paginated, tenant/farm scoped, filterable by `field_id`/`pest_code`/`incidence_level`/`verified_only`).
  - `POST /api/v1/pest-risk/reports/{report_id}/verify` (strictly gated to `expert_reviews:write` → `AGRONOMIST`/`GLOBAL_ADMIN`; `403` otherwise; `404` cross-tenant).
  - `POST /api/v1/pest-risk/assess` (integrates active crop-cycle growth stage, 14-day `WeatherObservation` averages when present, 30-day field & regional cluster `PestReport` signals; persists `RiskAssessment`; triggers `Alert` + IN_APP `Notification` rows for `HIGH`/`CRITICAL` risk; logs `alerts.create` & `pest_risk.assess`).
  - `GET /api/v1/pest-risk/risk-assessments` (paginated, tenant/farm scoped).
  - `GET /api/v1/pest-risk/regional-risk` (typed `_RegionBucket` aggregation of 30-day reports, verified counts, distinct affected fields, highest risk level, latest score, and active alerts per `region_code`).
- **Alerts Router (`services/api/app/api/alerts.py`):**
  - `GET /api/v1/alerts/` (scoped to caller's active organizations + global `organization_id IS NULL` alerts; joins `Notification` acknowledgement state; filters expired alerts when `active_only=True`).
  - `PATCH /api/v1/alerts/{alert_id}/acknowledge` (strict `404` cross-tenant IDOR protection; marks `Notification` as `READ` with `read_at`; logs `alerts.acknowledge`).
- **Router Registration:** Wired `pest_risk_router` and `alerts_router` in `services/api/app/main.py`.
- **Test Suites:**
  - `services/api/tests/test_pest_risk_service.py` — 3 unit tests (catalog safety, low vs critical scoring & capped confidence, backtest evaluation harness).
  - `services/api/tests/test_pest_risk_api.py` — end-to-end API test covering catalog, `Idempotency-Key` replay, invalid Point/RBAC, agronomist verification, `CRITICAL` assessment & alert creation, alert listing/acknowledgement, regional overview, cross-tenant IDOR `404`, and `audit_logs`.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check --config services/api/pyproject.toml services/api/app services/api/tests services/api/alembic services/cropvision/app ml` | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 60 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **61 passed, 37 warnings in 46.75s** |
| `pytest -q tests/test_pest_risk_api.py` (post-`_RegionBucket` refactor) | `0` | **1 passed, 2 warnings in 3.01s** |
| Static security & scope scan (`services/`, `ml/`, 96 `.py` files) | `0` | `SECURITY_HITS=0`; `services/` contains only `api` and `cropvision` |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. Wrapped 1 `E501` line (`101` chars) in `pest_risk.py`.
2. Replaced untyped `dict[str, object]` bucket in `get_regional_pest_risk()` with a strictly typed `@dataclass class _RegionBucket`, clearing all 6 `mypy` errors and removing every `# type: ignore` comment in that function.

---

## 3. Scientific Honesty & Environment Disclosures

- **Heuristic Only (No Trained ML Model):** PestRisk runs `pestrisk-heuristic-v1.0` (`is_ml_model=False`, `provenance_class="MODEL_ESTIMATE"`, confidence capped at `0.75`). Every assessment and regional view discloses the `NOT_TRAINED` ML status and data limitations.
- **Draft Pest Catalog:** Environmental suitability ranges and scouting references (FAO, IITA, AfricaRice, ICRISAT) are drafts pending country NARS/agronomist validation.
- **Not Verified Locally:**
  - Live PostgreSQL/PostGIS, Redis, MinIO, and Docker Compose runtime remain pending Docker/CI (`.github/workflows/ci.yml`).
  - Pre-existing warnings unchanged (37): Starlette `httpx2` testclient deprecation, Alembic `path_separator`, Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), live Open-Meteo smoke check, Copernicus/WaPOR credentials & Python 3.12 GDAL/Rasterio container runtime, Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 9: **`3.221 GB` free**
- After verification suite: **`3.191 GB` free** (zero new packages installed)
