# Phase 29 — Documentation and Licensing Review

**Repository License:** `Apache-2.0` ([LICENSE](../../LICENSE); matches root `package.json` `"license": "Apache-2.0"`)  
**Current Package Version:** `0.1.0-alpha.1` (no version bump performed in Phase 29)

---

## 1. Documentation Reconciliation Summary

| Document | Action in Phase 29 | Verified Alignment |
| --- | --- | --- |
| `README.md` | **Updated** | Replaced stale Phase 0–15 table, `"Only Phase 0..."` wording, and `"40 tables"` reference with Phase 0–29 summary, `43` app tables, `8` GiST indexes, Alembic `20261226_0003`, `pnpm@12.30.1`, updated test commands, and explicit `v1.0.0 GA = NO-GO` / `16/16 OPEN` / `SEC-001 ACTIVE` / `NOT_TRAINED` notices. |
| `SECURITY.md` | **Updated** | Replaced stale `"Phase 0 (main pre-release)"` supported-versions row with `0.1.0-alpha.1` Phase 29 pre-release status, `SEC-001` active hold, `16/16` open blockers, and no production deployment. |
| `docs/phase29/*.md` (`16` files) | **Created** | Consolidated final architecture, historical evidence, product acceptance, security, supply-chain, operational config, reliability, scientific governance, licensing, traceability, residual risks, 16-blocker matrix, RC readiness, draft release notes, and Phase 30 decision package. |
| `LICENSE` | **Inspected (unchanged)** | Apache License 2.0 text intact; owner confirmation prior to any public release remains noted. |
| `package.json` | **Inspected (unchanged)** | `"version": "0.1.0-alpha.1"`, `"license": "Apache-2.0"`, `"packageManager": "pnpm@12.30.1"`. |

## 2. Licensing & Third-Party Obligations (Pending Legal Review)

- **Codebase License Confirmation:** Confirm trademark/licensing posture and contributor CLA/DCO terms before any public release (`LEG-001`).
- **External Data / API Terms:** Open-Meteo (CC BY 4.0 attribution noted in adapter), Copernicus Sentinel-2, and FAO WaPOR commercial/operational redistribution terms require legal sign-off (`LEG-001`).
- **Future ML Datasets & Pretrained Weights:** Any external crop-disease dataset or pretrained checkpoint requires explicit license audit before ingestion (`AI-002`, `LEG-001`).
- **Open-Source Dependency Licenses:** `4` Python CycloneDX SBOMs exist under `docs/security/sbom/`, but formal legal counsel review of transitive dependency licenses across Python and JS ecosystems has **not** been completed (`LEG-001`).
- **Privacy & Regulatory Compliance:** Formal NDPA / GDPR / data-residency legal opinion has **not** been obtained (`LEG-002`).
