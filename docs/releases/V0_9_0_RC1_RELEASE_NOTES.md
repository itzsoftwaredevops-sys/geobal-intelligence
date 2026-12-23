# GEOBAL INTELLIGENCE — `v0.9.0-rc.1` Draft Release Notes

> **Status: DRAFT — NOT TAGGED, NOT PUSHED, NOT PUBLISHED.**
> Do not tag `v0.9.0-rc.1` until (1) live PostGIS CI passes green after the `services/api/app/db/base.py` fix, (2) upstream `pnpm < 12.10.0` & `postcss <= 8.5.22` advisories are remediated with owner approval, and (3) explicit owner approval is granted to create and push the tag.

---

## Summary

`v0.9.0-rc.1` represents the complete engineering baseline across **Phases 0–15**:
- **4 Next.js 15 Applications:** GEOBAL FARMER (offline-first PWA), GEOBAL OPERATIONS, GEOBAL COMMAND, and GEOBAL RESEARCH.
- **18/18 API Domains (`/api/v1/*`) & 8/8 Intelligence Engines:** CropVision, PlantHealth, AgroClimate, GeoAgro, PestRisk, CropGrowth, AgroAdvisor, and FoodSecurity inside one clean modular monolith (`services/api/`), plus standalone `services/cropvision`.
- **5-Locale Support:** `en`, `ha`, `yo`, `ig`, `fr` localization scaffolding and bundled offline advisory pack.
- **Production Hardening:** Atomic Redis Lua `INCR`+`EXPIRE` rate limiter, Prometheus `/metrics` (`X-Metrics-Token`), CSP/HSTS/`no-store` headers, hardened Nginx, alert rules, `backup.sh`/`restore.sh`, automated OWASP static scanner (`0` findings), and WCAG 2.1 AA tests.

## Critical Fix Included Since `6add541`
- Fixed live PostgreSQL/PostGIS `alembic upgrade head` crash (`AttributeError: 'NoneType' object has no attribute 'name'` in `services/api/app/db/base.py` triggered by GeoAlchemy2 `check_management` calling `load_dialect_impl(None)`).

## Known Limitations & Honest Disclosures
- **No trained ML models:** CropVision and PestRisk ML remain honestly **`NOT_TRAINED`** (`0` datasets downloaded). PestRisk and FoodSecurity composite indices use transparent heuristic estimates (`is_ml_model=False`).
- **Draft agronomic baselines:** Crop calendars, height envelopes, pest profiles, and multilingual KB articles are pending NARS expert validation.
- **Open upstream advisories (must resolve before GA):** `pnpm` (`12.8.1` → `>=12.10.0`, critical) and `postcss` (`<=8.5.22` → `>=8.5.23`, high/moderate via `next>postcss`).
- **Pending external/infrastructure drills:** Live staging PostgreSQL/PostGIS backup/restore drill, live Redis 7 Lua verification, multi-node load test, physical Android/Chrome PWA QA, Open-Meteo/Copernicus credentials, Sentry/OTel SDKs, and NDPA/GDPR/DPA legal sign-off.
