# Phase 6 Closure Report — PlantHealth Diagnostics, Expert Review Queue & Safety-Gated Guidance

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 6 — PlantHealth (`v0.4.0-alpha.2` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all local `ruff`, `mypy` across 48 source files, **45/45 `pytest`**, static security scan across 78 Python files, and Phase 1 regression **10/10 `pnpm test`** passed; zero schema migrations required; draft IPM/calendar references remain pending NARS country validation and live PostgreSQL/PostGIS/Redis/MinIO containers remain pending Docker/CI)*

---

## 1. Phase 6 Deliverables

Implemented **Engine 02 — PlantHealth** strictly inside the modular monolith (`services/api/`), reusing existing Alembic migration `20261222_0001` tables (`diagnoses`, `expert_reviews`, `field_reports`, `recommendations`, `observations`, `crop_images`, `crop_cycles`, `crop_calendars`, `crops`, `predictions`, `inference_records`, `audit_logs`) with **zero new dependencies** and **zero premature microservices**.

- **Shared Enums & Meta (`services/api/app/core/schemas.py`):**
  - `DiagnosisStatus` (`POSSIBLE_SYMPTOM`, `AI_SCREENING`, `UNCERTAIN`, `EXPERT_CONFIRMED`, `REJECTED`)
  - `SeverityLevel` (`UNKNOWN`, `LOW`, `MODERATE`, `HIGH`, `CRITICAL`)
  - `ExpertReviewDecision` (`CONFIRM`, `RECLASSIFY`, `REJECT`, `NEEDS_MORE_DATA`)
  - `RecommendationSourceType` (`RULE_ENGINE`, `KNOWLEDGE_BASE`, `EXPERT_AUTHORED`)
  - Updated `ApiMetaResponse.phase` to `"Phase 6 — PlantHealth"`.
- **PlantHealth Domain & Safety Rule Engine (`services/api/app/services/plant_health.py`):**
  - Severity triage ordering (`CRITICAL` → `HIGH` → `MODERATE` → `LOW` → `UNKNOWN`), unconfirmed status constants, and explicit clinical disclaimers distinguishing preliminary assessments from `EXPERT_CONFIRMED` and `REJECTED`.
  - `resolve_growth_stage_context()` — computes days after planting against `crop_calendars` for `(crop_id, country_code)` without fabricating stages when cycles are missing, pre-planting, or out of range.
  - `NUTRIENT_INDICATORS` & `list_nutrient_indicators()` — curated non-diagnostic indicators (`NITROGEN`, `PHOSPHORUS`, `POTASSIUM`, `ZINC/IRON`, `MAGNESIUM`) for Maize, Rice, and Sorghum with visual cues, differentiation notes, soil/tissue test verification advice, and mandatory disclaimer.
  - `validate_recommendation_safety()` — blocks banned WHO Class Ia/Ib hazardous substances (`paraquat`, `carbofuran`, `monocrotophos`, `endosulfan`, `methamidophos`, `aldicarb`, `phorate`, `methyl parathion`, `dichlorvos`) **always** regardless of author role, and blocks numeric chemical dosage instructions on non-`EXPERT_AUTHORED` sources.
  - `generate_guidance_draft()` (`planthealth-ipm-v1.0`) — non-chemical scouting/IPM/sanitation draft guidance with localized headers & urgent escalation text (`en`, `ha`, `yo`, `ig`, `fr`), English draft body fallback notice for non-English locales pending NARS review, and `requires_expert_review = (status != "EXPERT_CONFIRMED")`.
- **Diagnoses & Expert Review API (`services/api/app/api/diagnoses.py`):**
  - `POST /api/v1/diagnoses/` — creates unconfirmed screening assessment (`400` if caller tries to set `EXPERT_CONFIRMED` or `REJECTED` directly), resolves crop from `crop_code` or linked `crop_cycle`, optionally attaches a safety-checked draft IPM recommendation, logs `diagnoses.create`.
  - `GET /api/v1/diagnoses/` — paginated, filtered by org/farm/field/status/severity/nutrient flag, tenant & farm scoped with `contains_simulated` derived from parent `Observation.is_simulated`.
  - `GET /api/v1/diagnoses/review-queue` — declared before `/{diagnosis_id}`; restricted to `AGRONOMIST`, `EXTENSION_OFFICER`, `ORGANIZATION_ADMIN`, `GLOBAL_ADMIN`; prioritizes unconfirmed assessments by severity then oldest `created_at` with image count, best quality score, latest CropVision status, and growth-stage context.
  - `GET /api/v1/diagnoses/{diagnosis_id}` — detailed view with reviews, recommendations, growth stage, and CropVision stats.
  - `PATCH /api/v1/diagnoses/{diagnosis_id}` — blocks direct `EXPERT_CONFIRMED`/`REJECTED` transitions and blocks direct edits to already-confirmed diagnoses (`400`).
  - `POST /api/v1/diagnoses/{diagnosis_id}/expert-reviews` & `GET /{diagnosis_id}/expert-reviews` — immutable audit-logged expert review workflow gated strictly to `expert_reviews:write` (`AGRONOMIST` / `GLOBAL_ADMIN`); `CONFIRM`/`RECLASSIFY` optionally generate an approved recommendation (`approved_by=reviewer_id`, `requires_expert_review=False`).
- **PlantHealth API (`services/api/app/api/plant_health.py`):**
  - `GET /api/v1/plant-health/fields/{field_id}/summary` — aggregates diagnosis counts, severity breakdown, nutrient-deficiency flags, active growth stage, recent recommendations, field reports count, and clinical disclaimer.
  - `GET /api/v1/plant-health/fields/{field_id}/history` — reverse-chronological combined timeline of diagnoses and field reports (normalizing naive SQLite datetimes to UTC).
  - `GET /api/v1/plant-health/nutrient-indicators` — authenticated crop/symptom screening endpoint with mandatory non-diagnostic disclaimer.
  - `POST`/`GET /api/v1/plant-health/field-reports` — scouting/follow-up/treatment/soil/harvest reports with farm/org RBAC and audit logging.
  - `POST`/`GET /api/v1/plant-health/recommendations` & `POST /recommendations/{recommendation_id}/approve` — safety-guarded recommendation creation (`400` on banned chemicals or unverified dosages) and agronomist-only approval workflow.
- **Router Registration:** Wired `diagnoses_router` and `plant_health_router` in `services/api/app/main.py`.
- **Schemas:** `services/api/app/api/schemas_plant_health.py`.
- **Test Suites:**
  - `services/api/tests/test_plant_health_service.py` — 4 unit tests (growth stage, nutrient filtering/disclaimers, banned substances/dosages, localized IPM drafts).
  - `services/api/tests/test_plant_health_api.py` — end-to-end API test covering creation gates, severity-ordered review queue, full RBAC matrix, `NEEDS_MORE_DATA` → `RECLASSIFY` lifecycle, immutable review history, recommendation approval & safety blocks, summary/history/nutrient endpoints, cross-tenant IDOR `404` checks, and `audit_logs`.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check --config services/api/pyproject.toml services/api/app services/api/tests services/api/alembic services/cropvision/app ml` | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 48 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **45 passed, 31 warnings in 32.92s** |
| Static security & scope scan (`services/`, `ml/`, 78 `.py` files) | `0` | `SECURITY_HITS=0`; `services/` contains only `api` and `cropvision` |
| Raw SQL check on Phase 6 files | `0` | Zero `text()` / f-string SQL execution calls |
| Phase 1 regression (`pnpm test`) | `0` | **3/3 test files, 10/10 tests passed** |

### Issues Found & Resolved During Verification
1. Fixed 4 `E501` line-length findings (`101–102` chars) and 2 `mypy` list element annotations (`list[sa.ColumnElement[bool]]`) in `diagnoses.py` and `plant_health.py`.
2. Fixed 2 test fixture setup bugs in the new Phase 6 tests (`country_code="NG"` required on `Organization`; `seed_reference_data`, `with_mfa=True`, and `@example.com` email domain required by `email-validator` instead of `.invalid`).

---

## 3. Scientific Honesty & Environment Disclosures

- **Model Baseline:** Maize, Rice, and Sorghum CropVision models remain honestly **`NOT_TRAINED`** (`0` datasets downloaded, `0` models trained).
- **Draft Agronomic Content:** Crop calendar stage ranges and IPM guidance references (FAO, IITA, AfricaRice, ICRISAT) are labeled as drafts pending country NARS/agronomist validation. Non-English locale templates (`ha`, `yo`, `ig`, `fr`) provide localized headers/urgent escalation notices with an explicit English draft body fallback notice.
- **Not Verified Locally:**
  - Live PostgreSQL/PostGIS, Redis, MinIO, and Docker Compose execution remain pending Docker/CI (`.github/workflows/ci.yml`).
  - Pre-existing warnings unchanged: Starlette `httpx2` testclient deprecation, Alembic `path_separator`, Pillow 12 `Image.getdata()` (`media.py:105`), Starlette `HTTP_422_UNPROCESSABLE_ENTITY`.
  - Carried-forward open items: Phase 1 live Chrome viewport check (`360×740`, `1280×720`), `SEC-P1-01` (`next > postcss <= 8.5.22`), Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 6: **`3.245 GB` free**
- After verification suite: **`3.240 GB` free** (zero new packages installed)
