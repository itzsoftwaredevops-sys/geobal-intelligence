# Privacy Policy Requirements & Data Governance

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Status:** Technical Requirements — Legal Counsel Review Required Before Production Launch
**Last Updated:** 2026-12-22

---

## 1. Data Classification Tiers

| Tier | Description | Examples | Access & Storage Rule |
| --- | --- | --- | --- |
| **Tier 1 — Public / Aggregated** | Non-identifying macro intelligence meeting k-anonymity rules. | Regional crop calendar templates, country-level risk bands, published docs. | Public or authenticated read; provenance tag required. |
| **Tier 2 — Internal Operational** | Organization-scoped metadata without personal identity. | De-identified crop counts, anonymized weather cache, ML experiment configs. | Scoped to organization or approved `RESEARCHER` role. |
| **Tier 3 — Sensitive Farmer Data** | Personal identifiers and exact farm/field locations. | Farmer name, phone, email, exact `fields.boundary` polygon, `farms.centroid`, raw field photos. | Encrypted at rest/in transit; strict owner/org RBAC; never exposed on Command Console without consent & grant. |
| **Tier 4 — Security Credentials** | Secrets enabling authentication or service access. | Password hashes, TOTP secrets, refresh tokens, S3/API keys. | Never logged, never exported, strict isolation & rotation. |

---

## 2. Core Privacy Principles

1. **Lawful Purpose & Explicit Consent:** Collect plain-language, localized consent (`en`, `ha`, `yo`, `ig`, `fr`) covering (a) core farm advisory processing, (b) optional sharing with cooperative/extension teams, and (c) separate opt-in for anonymized research/ML dataset inclusion.
2. **Data Minimization:** Collect only attributes required for agricultural intelligence. Strip camera EXIF metadata from uploaded photos after extracting user-approved coordinates.
3. **Institutional Aggregation & k-Anonymity:** GEOBAL COMMAND and external institutional exports must **never** expose single-farm pins or small clusters. Default baseline: suppress or coarsen cells containing fewer than **k = 10 distinct farms** (tunable stricter per country policy) and snap displayed coordinates to administrative boundaries or coarse spatial grids (e.g., H3 resolution adjusted for rural density).
4. **Farmer Data Rights:**
   - **Access & Portability:** `GET /api/v1/users/me/export` returns machine-readable user and farm records.
   - **Correction:** Farmers may update inaccurate profile, farm, and field entries.
   - **Erasure:** `DELETE /api/v1/users/me` initiates PII anonymization, session revocation, and private S3 image deletion while preserving legally required anonymized audit events.
   - **Consent Withdrawal:** Users may revoke cooperative or research-sharing opt-ins at any time without losing baseline platform rights where applicable.

---

## 3. Retention Schedule (Baseline Defaults)

| Data Category | Default Active Retention | Post-Retention Action |
| --- | --- | --- |
| Expired/revoked `sessions` | 30 days | Hard delete |
| Raw `crop_images` | 36 months (or per org agreement) | Delete from S3 unless explicitly consented for anonymized archive |
| Unverified password-reset tokens | 24 hours | Hard delete |
| `audit_logs` | Minimum 24 months (configurable per jurisdiction) | Cold archive / purge per policy |
| `weather_observations` (hourly cache) | 90 days | Roll up to daily aggregates |
| Erasure-requested `users` PII | Immediate workflow trigger (target ≤ 30 days completion) | Anonymize + revoke sessions + delete media |

---

## 4. Jurisdiction-Specific Legal Review Checklist (Before Production)

Because GEOBAL targets global deployment starting with West African multilingual support (`en`, `ha`, `yo`, `ig`, `fr`), formal legal review is **mandatory** before pilot/production launch covering:

- **Nigeria Data Protection Act (NDPA)** — data controller registration, DPO designation, cross-border transfer safeguards, breach notification timelines (72 hours).
- **EU General Data Protection Regulation (GDPR)** — if serving EU users or processing EU resident data (lawful basis, DPAs, SCCs, DPIA).
- **Applicable ECOWAS / AU Malabo Convention** regional data-governance frameworks and national agricultural data sovereignty rules.
- **Data Processing Agreements (DPAs)** with cloud hosting, weather, messaging, and optional LLM/AI API providers (ensuring zero unauthorized model training on farmer data).
