# Phase 23.1 — Approved Strategy Baseline (Planning Only)

**Project:** GEOBAL INTELLIGENCE
**Date:** `2026-12-25`
**Scope:** Consolidated cross-domain summary of the **8 conditionally approved planning strategies**. Every strategy remains strictly **subject to implementation and operational authorization gates** (`$0 — no spend authorized`).

---

## 1. Legal & Privacy (`LEG-001` = Option B)
- Qualified Nigerian legal & privacy review **planning** (NDPA 2023, NDPC, DPIA preparation, consent & lawful basis, data residency & cross-border transfers, dataset licensing & AI-training rights, Open-Meteo/Copernicus commercial terms, retention/erasure, agricultural advisory liability).
- **Non-claim:** Zero legal conclusions issued; zero counsel engaged; zero compliance claimed.

## 2. Object Storage (`INF-001` = Option A)
- **Cloudflare R2-first hybrid architecture** candidate (provider-independent SigV4 adapter preserved; local filesystem dev/CI; RustFS remains future evaluation candidate; future portability & off-host backup integrity).
- **Non-claim:** Pricing, DPA/residency terms, live S3 compatibility, and live off-host backup/restore remain **`NOT_VERIFIED`**. Zero accounts/buckets/Compose edits authorized.

## 3. Security (`SEC-001` = Option A)
- **Security-first operational hold:** preserve all compensating controls (`JPEG`/`PNG`/`WEBP` allowlist, TIFF blocked pre-Pillow, `25 MP` & `10 MiB` caps, zero `PIL.ImageMath`, `DecompressionBombWarning`-as-error) and **unwaived advisory visibility** (`pip-audit`/Trivy untouched).
- **Non-claim:** `SECURITY_OPERATIONAL_HOLD = ACTIVE`; **`VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`**; vulnerability is **NOT** remediated.

## 4. Disaster Recovery (`DR-001` = Option B, `DR-004` = Option F, `DR-005` = Option A)
- **Pilot design targets:** `PILOT_RPO_HOURS = 24`, `PILOT_RTO_HOURS = 4` (design targets ONLY — NOT achieved performance).
- **Redis hybrid durability (Option F):** ephemeral Redis for disposable dev/CI; AOF or verified managed persistence planned for pilot with PostgreSQL-backed reconciliation of critical jobs.
- **Dual-person recovery governance (Option A):** separate recovery execution & independent verification responsibilities, RACI templates, escalation procedures, privacy erasure reconciliation (`ADR-002` design).
- **Non-claim:** Zero confirmed personnel, zero 24/7 coverage, zero live off-host/AOF/end-to-end recovery proof.

## 5. Agricultural AI (`AI-001` = Option C, `AI-004` = Option C)
- `RESEARCH_PORTFOLIO = maize, rice, sorghum` | `INITIAL_AI_RESEARCH_CROP = maize` | `INITIAL_OPERATIONAL_STRATEGY = human-in-the-loop-first` | `PRODUCTION_DIAGNOSTIC_CLASSES = 0`.
- Rice and sorghum AI expansion remains strictly evidence-dependent.
- Phased academic & independent expert validation **planning** (qualifications, COI, scientific evaluation, uncertainty/abstention, agricultural safety).
- **Non-claim:** Zero datasets acquired, zero models trained, zero experts/institutions engaged, zero accuracy established, zero human-in-the-loop live operations authorized.
