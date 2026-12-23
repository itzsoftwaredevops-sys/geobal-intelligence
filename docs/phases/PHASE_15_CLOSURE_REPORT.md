# Phase 15 Closure Report — Pilot & Production Release Readiness

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 15 — Pilot & Production Release (`v0.9.0-rc.1` preparation / `v1.0.0` GA roadmap)
**Date:** 2026-12-23
**Branch:** `main` (local commit only; **NO push, tag, release, or deployment performed**)
**Phase Acceptance Verdict:** **CONDITIONALLY VERIFIED** *(all local engineering deliverables, live PostGIS `dialect is None` fix, demo-seed isolation script, release-readiness audit script, pilot/field-validation/expert-review/demo/release-notes pack, `ruff`, `mypy` across 73 files, **80/80 `pytest`** [1 warning], `pnpm typecheck`, `pnpm lint`, **18/18 `pnpm test`**, and static security scan across 209 files passed; **`v1.0.0 GA` remains honestly `NO-GO`** pending green live PostGIS CI on GitHub Actions, owner-approved `pnpm`/`postcss` advisory upgrades, live staging backup/restore & Redis Lua drills, real Android/Chrome PWA QA, pilot field data, external ML validation, NARS sign-off, and legal review)*

---

## 1. Phase 15 Deliverables

- **Live PostGIS CI Migration Fix (`CI-P14-01`):**
  - Updated `services/api/app/db/base.py` (`GUID`, `JSONType`, `GeoGeometry`) to guard `dialect is None` in `load_dialect_impl`, eliminating the `AttributeError: 'NoneType' object has no attribute 'name'` crash triggered by GeoAlchemy2 `check_management` on live `postgis/postgis:16-3.4` (CI run `51201653655`).
  - Added regression test `test_geoalchemy2_postgresql_check_management_handles_none_dialect()` in `services/api/tests/test_migrations.py`.
- **Release Readiness & Demo Isolation Tooling:**
  - `scripts/verify_demo_seed.py`: verifies reference seeds (`8` roles, `3` crops, `12` draft calendars), blocks `seed_demo_data(env="production")`, and verifies `100%` of synthetic demo entities carry `is_simulated=True`.
  - `scripts/release_readiness_check.py`: programmatically verifies all required docs (`0..15` closure reports, architecture, security, pilot/release pack), all `18/18` `/api/v1/*` OpenAPI domains, honest `NOT_TRAINED` CropVision default, `NOT_CONFIGURED` default LLM adapter, and `0` static security findings.
  - `services/api/tests/test_release_readiness.py`: verifies Phase 15 metadata, `NOT_TRAINED`, and all `18/18` API domain prefixes in `/api/v1/openapi.json`.
- **Pilot, Field Validation, Expert Review, Demo & Release Documentation:**
  - `docs/releases/PILOT_DEPLOYMENT_PLAN.md` (strict 3-tier **Controlled Pilot / Public Beta / Production GA** progression).
  - `docs/research/FARMER_FIELD_VALIDATION_PROTOCOL.md` (localized consent & blank pilot metrics template).
  - `docs/research/EXPERT_VALIDATION_CHECKLIST.md` (NARS/agronomist sign-off matrix for draft calendars, heights, pests, KB, and chemical-safety rules).
  - `docs/research/MODEL_EVALUATION.md` (Section 5 pilot shadow-evaluation protocol; `NOT_TRAINED` preserved).
  - `docs/releases/INSTITUTIONAL_DEMO_GUIDE.md` (strictly `is_simulated=true` demo rehearsal across all 4 apps).
  - `docs/releases/V1_GO_NO_GO_CHECKLIST.md` (maps all 11 PRD Section 9 acceptance criteria; explicit **`v1.0.0 GA = NO-GO`**).
  - `docs/releases/V0_9_0_RC1_RELEASE_NOTES.md` (draft — **not tagged, not pushed, not published**).
- **Updated Governance & Tracking:** `ApiMetaResponse.phase` (`"Phase 15 — Pilot & Release Readiness"`), `CHANGELOG.md`, `README.md`, and `docs/product/ROADMAP.md`.

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `ruff check app tests` (in `services/api`) | `0` | `All checks passed!` |
| `mypy app` (in `services/api`) | `0` | `Success: no issues found in 73 source files` |
| `pytest -q tests` (in `services/api`) | `0` | **80 passed, 1 warning in 78.84s** |
| `scripts/security_audit.py` | `0` | **`SECURITY_AUDIT_SCANNED_FILES=209 FINDINGS=0`** |
| `scripts/verify_demo_seed.py` | `0` | **`DEMO_SEED_VERIFICATION=PASSED`** (`production_seed_blocked: True`, `all_demo_records_simulated: True`) |
| `pnpm typecheck` | `0` | All 8 workspace packages/apps passed |
| `pnpm lint` | `0` | `eslint packages apps` passed cleanly |
| `pnpm test` | `0` | **6/6 test files, 18/18 tests passed** |
| `ruff check ... alembic cropvision/app ml scripts` | `0` | `All checks passed!` |
| `scripts/release_readiness_check.py` | `0` | **`43/43` docs, `18/18` OpenAPI domains, `NOT_TRAINED`, `LLM=False`, `209 files / 0 findings`** |

---

## 3. Explicit Approval Gates Still Open

1. **Push `base.py` fix to `origin/main`** so GitHub Actions re-runs live PostGIS migrations and CI pytest.
2. **Remediate `pnpm audit --prod` advisories** (`pnpm` `12.8.1 → >=12.10.0` critical; `postcss <= 8.5.22 → >=8.5.23` high/moderate).
3. **Create & push annotated tag `v0.9.0-rc.1`** only after Gates 1 & 2 pass green.
4. **Provision staging/pilot infrastructure & external credentials** (PostgreSQL 16 + PostGIS 3.4, Redis 7, S3/MinIO, Copernicus, optional Sentry/OTel, remote GPU if training approved).
5. **Complete pilot/beta/GA non-code gates:** NARS agronomic review, real Android/Chrome PWA QA, pilot field validation, independent external CropVision evaluation, `LICENSE`/`SECURITY.md` owner confirmations, and NDPA/GDPR/DPA legal sign-off.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 15: **`3.165 GB` free**
- After verification suite: **`3.144 GB` free** (zero new packages installed; `pnpm-lock.yaml` unchanged)
