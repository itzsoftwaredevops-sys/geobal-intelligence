# Changelog

All notable changes to GEOBAL INTELLIGENCE are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Phase 0 — Product Foundation & Architecture Specification (2026-12-22)

#### Added
- Repository foundation and governance files: `.gitignore`, `.editorconfig`, `.gitattributes`, `LICENSE` (draft Apache-2.0 pending owner confirmation), `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, and `.github/PULL_REQUEST_TEMPLATE.md`.
- Product & UX specifications:
  - `docs/product/PRD.md` — Ecosystem vision, 8 RBAC personas, 4 applications, 8 intelligence engines, localization, offline-first, and demo/production data governance.
  - `docs/product/SRS.md` — Traceable functional and non-functional requirements.
  - `docs/product/UX_SPECIFICATION.md` — Brand palette, light/dark semantic tokens, typography, mobile-first Farmer PWA, institutional console UX, and mandatory UI states.
  - `docs/product/ROADMAP.md` — 16-phase execution plan (Phases 0–15) with quality gates, release tags, and Mermaid dependency graph.
- Architecture specifications:
  - `docs/architecture/SYSTEM_ARCHITECTURE.md` — Modular monolith architecture, AI/worker boundaries, Mermaid architecture and sequence diagrams, target monorepo layout, and tech stack strategy.
  - `docs/architecture/DATABASE_ARCHITECTURE.md` — Normalized PostgreSQL + PostGIS schema covering all 39 entities across 8 domains with Mermaid ERD, indexing, tenant isolation, and retention strategy.
  - `docs/architecture/API_ARCHITECTURE.md` — `/api/v1` specification across all 18 required API domains, error envelopes, idempotency, CropVision status contracts, and RBAC matrix.
  - `docs/architecture/GEOSPATIAL_ARCHITECTURE.md` — PostGIS validation, Sentinel-2/WaPOR adapter design, SCL cloud masking, NDVI/EVI/NDWI pipeline, scientific anomaly guardrails, and spatial privacy.
  - `docs/architecture/INFRASTRUCTURE_SPECIFICATION.md` — Docker Compose dev/staging stack, CI/CD pipelines, observability, backup/DR strategy, and honest local host constraints assessment.
- AI/ML research & scientific governance:
  - `docs/research/ML_STRATEGY.md` — 11-stage ML lifecycle, anti-leakage splitting, CropVision `NOT_TRAINED` contract, and AgroAdvisor hybrid safety architecture.
  - `docs/research/DATASET_DOCUMENTATION.md` — Candidate dataset registry with pending license verification status and storage boundaries.
  - `docs/research/MODEL_EVALUATION.md` — Evaluation protocol, calibration, promotion gates, and honest `NONE / NOT_TRAINED` model baseline.
- Security, privacy, risk & release governance:
  - `docs/security/SECURITY_ARCHITECTURE.md` — OWASP-aligned threat model, Auth/MFA, RBAC/tenant isolation, upload pipeline, HTTP hardening, and audit logging.
  - `docs/security/PRIVACY_POLICY_REQUIREMENTS.md` — Data classification, farmer consent, k-anonymity aggregation, retention/erasure, and jurisdiction review checklist.
  - `docs/security/RISK_REGISTER.md` — Technical, scientific, operational, privacy, and local-environment risk register (`RISK-001` through `RISK-015`).
  - `docs/releases/RELEASE_POLICY.md` — Conventional commits, SemVer progression, approval boundaries, and rollback policy.
- Phase report:
  - `docs/phases/PHASE_0_CLOSURE_REPORT.md` — Verified environment inspection, deliverable matrix, quality gates, and Phase 1–2 prerequisites.

#### Notes
- No application source code, database migrations, trained models, or downloaded datasets are included in Phase 0.
- Local repository initialized on branch `main`; no remote configured and no push performed.
