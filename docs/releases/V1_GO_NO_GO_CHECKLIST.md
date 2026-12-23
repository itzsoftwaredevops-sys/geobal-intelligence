# v1.0.0 Production Go / No-Go Checklist (PRD Section 9 Mapping)

**Product:** GEOBAL INTELLIGENCE
**Evaluated Commit / Baseline:** Phase 15 local baseline (`2026-12-23`)
**Current `v1.0.0 GA` Verdict:** **NO-GO** *(Expected and honest — platform engineering is complete locally, while external CI/staging drills, dependency upgrades, pilot field data, ML training/evaluation, and legal sign-offs remain open.)*

---

| # | PRD v1.0 Acceptance Criterion | Status | Evidence / Remaining Action |
| --- | --- | --- | --- |
| 1 | All released modules function end-to-end across critical user workflows | **VERIFIED_LOCALLY** | All **18/18** API domains & **8/8** engines implemented and tested (`pytest` local + 4 Next.js 15 builds). Live staging E2E pending. |
| 2 | Backend auth, MFA (privileged roles), RBAC, and cross-tenant isolation pass automated tests | **VERIFIED_LOCALLY** | Argon2id, rotating refresh reuse revocation, TOTP MFA, 8 roles, `404` IDOR isolation, atomic rate limiter (`test_auth.py`, `test_rbac_and_idor.py`, `test_production_hardening.py`). Live Redis Lua check pending. |
| 3 | Farmer PII, coordinates, and uploaded photos pass security & privacy verification | **VERIFIED_LOCALLY** | Magic-byte checks, 10 MB / 25 MP caps, `Image.frombytes` EXIF stripping, `k=10` farm suppression, `0.5°` coarse gridding, zero-PII reports, `security_audit.py` `0` hits. **`pnpm` & `postcss` prod advisories remediated (`pnpm audit --prod` = `0`) and all 6 dev-only advisories remediated in Phase 16 (`pnpm audit` = `0`).** |
| 4 | CropVision has documented, leak-free, independent external evaluation evidence | **OPEN_BEFORE_V1_GA** | Evaluation harness & promotion gates built (`ml/`); **`0` datasets downloaded, `0` models trained** (`NOT_TRAINED`). |
| 5 | Low-confidence, unknown-class, and unavailable-model states properly enforced | **VERIFIED_LOCALLY** | `NOT_TRAINED` / `MODEL_UNAVAILABLE` / `UNCERTAIN_HUMAN_REVIEW_REQUIRED` / `PREDICTED` enforced in API, ML engine, and UI (`test_ml_pipeline.py`, `ui.test.tsx`, `offlineUi.test.tsx`). |
| 6 | Weather and satellite provider adapters handle timeouts, fallbacks, and attribution | **VERIFIED_LOCALLY** | Tested with offline `MockTransport` (`test_agro_climate_*.py`, `test_geo_agro_*.py`). Live Open-Meteo smoke test & Copernicus credentials pending. |
| 7 | Geospatial calculations (PostGIS areas, SCL cloud masking, NDVI bounds) verified | **VERIFIED_IN_CI** | Geodesic area, RDP, SCL masking, SQLite/offline DDL pass; **live PostgreSQL 16 + PostGIS 3.4 `alembic upgrade/downgrade/upgrade` PASSED in CI run `51267581843` (`0bd1645`).** Hash-pinned `requirements-geo.lock` added; CI native import smoke check pending push. |
| 8 | Agricultural recommendations and advisory rules carry expert agronomic validation | **OPEN_BEFORE_BETA** | Safety guardrails & red-team tests pass; calendars, height envelopes, pest profiles, and 12-article KB remain **`DRAFT_PENDING_NARS_VALIDATION`**. |
| 9 | Offline capture, queuing, sync, conflict handling & stale warnings verified on mobile | **PARTIAL (OPEN_BEFORE_PILOT)** | Automated unit/UI/build checks pass (`offline.test.ts`, `offlineUi.test.tsx`, `a11yAudit.test.tsx`); **live Chrome & physical Android device QA pending**. |
| 10 | Database backup and recovery tested | **PARTIAL (OPEN_BEFORE_PILOT)** | Automated SQLite 40-table parity & tamper drill passed; **live PostgreSQL 16 + PostGIS 3.4 `backup.sh`/`restore.sh` drill pending**. |
| 11 | Monitoring, alerting, security review, pilot report, docs & rollback complete | **OPEN_BEFORE_V1_GA** | Prometheus `/metrics`, alert rules, runbook, OWASP static scan (`212` files, `0` hits), Phase 17/17.1 4-group hash-pinned Python lockfiles/`pip-audit`/CycloneDX 1.6 SBOMs/TIFF & `ImageMath` guards/Dockerfile hardening/CI `trivy-action@v0.36.0` fix, and draft release notes complete; **CI `supply-chain-security` run (pending push), MinIO S3 replacement decision, staging load test, Sentry/OTel SDKs, pilot report, legal review (NDPA/GDPR/DPAs), and `LICENSE`/`SECURITY.md` confirmations pending**. |
