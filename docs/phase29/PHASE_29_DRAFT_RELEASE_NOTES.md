# DRAFT — Unpublished Release Notes (`0.1.0-alpha.1` Pre-Release Engineering Snapshot)

> **UNPUBLISHED DRAFT — DO NOT TAG, PUBLISH, OR DEPLOY.**  
> **Production GA Status:** `NO-GO` | **Controlled Pilot:** `BLOCKED (DENIED)` | **Security Hold:** `SEC-001 ACTIVE` | **ML Status:** `NOT_TRAINED` | **Open Blockers:** `16/16 OPEN`

---

## Highlights (Engineering Baseline Through Phase 29)

- **Four Connected Web Applications:** GEOBAL FARMER (`farmer-web`), GEOBAL OPERATIONS (`operations-dashboard`), GEOBAL COMMAND (`institutional-console`), and GEOBAL RESEARCH (`research-workspace`) built on Next.js 15, React, strict TypeScript, and shared accessible UI/localization packages (`en`, `ha`, `yo`, `ig`, `fr`).
- **Modular FastAPI Backend & 8 Intelligence Engines:** `18` API domains backed by PostgreSQL 16 + PostGIS 3.4 (`43` application tables, `8` GiST indexes, Alembic head `20261226_0003`), Redis 7 Lua rate limiting, S3-compatible storage adapter, and standalone authenticated CropVision service boundary (`ISO-28`).
- **Security & Privacy Engineering:** Argon2id auth, rotating refresh tokens, TOTP MFA, 8-role RBAC, memory-only frontend sessions, owner-bound offline queue isolation, EXIF stripping/magic-byte upload pipeline, pesticide/POP safety guardrails, `k=10` farm anonymity exports, and complete unwaived 4-lockfile supply-chain audit orchestration (`SC-01`).
- **Reliability & Acceptance Harnesses:** Automated historical migration lifecycle (`0001 -> 0002 -> 0003`), encrypted HMAC backup/restore & tamper drills, live Redis 7 reliability suite, synthetic benchmark (`420/420`), PostGIS query-plan checks, and `15` headless Chrome CDP browser scenarios (`BROWSER-01`–`15`).

## Known Limitations & Release Blocks (Mandatory Disclosures)

1. **No Trained ML Models (`NOT_TRAINED`):** CropVision defaults honestly to `NOT_TRAINED` / `MODEL_UNAVAILABLE`. No real-world accuracy claims exist.
2. **Active Security Hold (`SEC-001`):** Upstream-unfixed Python dependency advisories remain reported in unwaived lockfile audits (`3/4` non-zero audit exits).
3. **Browser Upload Scope:** `BROWSER-13` tests client-side MIME validation, Canvas compression, and offline queue persistence only; live multipart API upload is verified separately in backend `pytest`.
4. **No Production Infrastructure or Legal Sign-Off:** Live cloud hosting, managed off-host DR, NDPA/GDPR opinion, third-party API commercial terms, native linguistic review, manual WCAG testing, and physical mobile field trials remain **`16/16 OPEN`**.
