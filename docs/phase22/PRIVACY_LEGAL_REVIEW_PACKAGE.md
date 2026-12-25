# Phase 22 Track B7 — Privacy & Legal Review Package (For Qualified Counsel)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stage 8 & Section 12
**Date:** `2026-12-25`
**Disclaimer:** **THIS IS A TECHNICAL READINESS ASSESSMENT — NOT LEGAL ADVICE.** GEOBAL makes **zero** claims of compliance or non-compliance. All statutory interpretations, lawful bases, retention periods, DPA clauses, and cross-border transfer approvals require **qualified legal counsel** (`LEG-001`, `LEG-002`).

> Relevant frameworks flagged for independent counsel verification (confirm current in-force texts & amendments): **Nigeria Data Protection Act 2023 (NDPA 2023)**, **NDPC regulations/guidance**, contractual DPAs, and laws of any additional deployment jurisdictions.

---

## 20-Topic Legal Review Matrix

| # | Topic | Engineering Evidence | Question for Counsel | Owner Decision | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Data controller & processor roles | Multi-tenant orgs (`organizations`, `memberships`) + platform ops | For cooperative vs direct farmer accounts, who is controller vs processor? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 2 | Processing purposes | Crop monitoring, disease assessment, weather/satellite, advisory, reporting | Are all evidenced purposes accurately specified and compatible? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 3 | Lawful basis | No lawful-basis column or consent table exists in DB | Which lawful basis applies to each processing activity (consent vs contract vs legitimate interest vs public interest)? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 4 | Consent requirements | Only `users.preferred_language` and org `data_access_grants` exist | Where is explicit, freely given, withdrawable consent legally required? | `LEG-002` | `OWNER DECISION REQUIRED` |
| 5 | Privacy notice | Draft requirements in `docs/security/PRIVACY_POLICY_REQUIREMENTS.md` | Approve final multilingual notice disclosures & backup-retention language | `LEG-001`, `LEG-002` | `COUNSEL REVIEW REQUIRED` |
| 6 | Data subject rights | `GET /me`, `PATCH /me`, `GET /me/export`, `DELETE /me` | Are additional rights (restriction, objection, automated-decision info) required before pilot? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 7 | Export & access requests | `/me/export` v2.0 (8 categories, paginated JSON, `Cache-Control: no-store`) | Are excluded categories (`farm_memberships`, `notifications`, agronomic tables, binary photos) required for portability/access? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 8 | Erasure requests | `DELETE /me` scrubs PII + deletes S3 media (`PARTIAL_FAILURE` honest retry) | Are shared-farm retention, anonymized `audit_logs`, and no post-revocation status endpoint acceptable? | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 9 | Retention & deletion exceptions | `backup.sh` keeps historical encrypted snapshots; `DR-003` pending | Confirm statutory/contractual retention periods & erasure exceptions | `DR-003`, `LEG-001` | `OWNER DECISION REQUIRED` |
| 10 | Data processing agreements | No executed DPAs in repo | Draft/execute cooperative, hosting, storage, and vendor DPAs | `LEG-002` | `OWNER DECISION REQUIRED` |
| 11 | Processor / subprocessor inventory | Potential: R2/S3/B2 (`INF-001`), Open-Meteo, Copernicus, optional LLM | Confirm complete subprocessor register & notice obligations | `INF-001`, `LEG-002` | `COUNSEL REVIEW REQUIRED` |
| 12 | Cross-border transfers | None of R2, S3 (`af-south-1`), or B2 operate a Nigerian datacenter | Which transfer mechanism (adequacy, SCCs, consent, authorization) is required under NDPA 2023? | `INF-001`, `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 13 | Hosting & residency | `S3_REGION` configurable; no prod host selected | Are there sectoral/local-residency mandates for government/NARS data? | `INF-001`, `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 14 | Security controls | JWT/MFA/RBAC, TLS enforcement, SigV4, redaction, `AES-256-CBC` (AEAD proposed) | Are technical measures proportionate to risk pending `SEC-001` & `DR-005`? | `SEC-001`, `DR-005` | `COUNSEL REVIEW REQUIRED` |
| 15 | Breach response | `RECOVERY_RUNBOOKS.md` + `audit_logs` | Confirm statutory notification triggers, recipients, and timelines | `DR-005`, `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 16 | DPIA requirements | Precise GPS polygons + farmer photos + regional intelligence | Determine mandatory DPIA scope and approve assessment before pilot | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 17 | Children's data | No age-gate implemented in registration | Confirm whether intended users are strictly adults / whether age-gating is required | `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 18 | Research data & secondary use | `GEOBAL RESEARCH`, `data_access_grants` (`AGGREGATED_ONLY` / `DEIDENTIFIED_OBS` / `FULL_CONSENTED`) | Confirm de-identification thresholds & research ethics/IRB requirements | `AI-002`, `LEG-001` | `COUNSEL REVIEW REQUIRED` |
| 19 | AI/ML training & derived data | `CropVision` is `NOT_TRAINED`; zero prod datasets acquired | Confirm separate opt-in/license basis before training on farmer photos | `AI-001`, `AI-002`, `LEG-002` | `COUNSEL REVIEW REQUIRED` |
| 20 | Institutional / gov sharing | `k`-anonymity threshold (`FOODSECURITY_K_ANONYMITY_MIN_FARMS`, default `10`, range `5..1000`) | Confirm aggregation threshold prevents re-identification in sparse regions | `LEG-001`, `PILOT-001` | `COUNSEL REVIEW REQUIRED` |
