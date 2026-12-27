# Phase 30 — Legal, Privacy & Operational Readiness Planning

> **NON-CERTIFICATION NOTICE:** Nothing in this document constitutes legal advice, a compliance opinion, or certification under NDPA 2023, GDPR, or any other statute. Qualified external legal counsel must review every obligation below before processing real participant data.

---

## 1. Consolidated Legal & Privacy Review Scope

| Area | Existing Engineering Support | Qualified External Review Required |
| --- | --- | --- |
| **Software License** | `LICENSE` (Apache-2.0) matches `package.json` & `pyproject.toml` | Owner confirmation, trademark carve-out & contributor CLA/DCO (`LEG-001`) |
| **Third-Party Dependency Licenses** | `4` Python CycloneDX SBOMs (`docs/security/sbom/` + CI artifact) | Formal counsel audit of transitive Python & JS licenses (`LEG-001`) |
| **Weather / Satellite API Terms** | Attribution notes (`CC BY 4.0` Open-Meteo), adapter guards | Commercial/operational redistribution terms for Open-Meteo, Copernicus, WaPOR (`LEG-001`) |
| **ML Dataset Licensing & Provenance** | Datasheets & license gate contracts (`docs/phase26/`) | Written license clearance & AI-training rights per dataset (`AI-002`, `LEG-001`) |
| **NDPA 2023 / International Privacy** | Self-service export, erasure + idempotency purge, `k=10` / `0.5°` anonymity | DPIA, lawful basis, cross-border transfer assessment, NDPC filings (`LEG-001`, `LEG-002`) |
| **Participant Consent & DPAs** | Conceptual design only (no `consent_records` table deployed yet) | Multilingual consent forms, withdrawal flow, vendor DPAs (`LEG-002`) |
| **Retention & Backup Erasure** | `ADR-002` design notes only | Written NDPA retention memo + automated erasure propagation (`DR-003`) |
| **Agricultural Advice Liability** | Non-ML disclosures, WHO Class Ia/Ib & dosage safety guardrails | Disclaimer wording, escalation duty-of-care & institutional MOUs (`LEG-001`, `AI-004`) |
| **Incident Response & Ownership** | Operational runbook & RACI templates | Named personnel, breach notification timelines, 24/7 vs business-hours SLA (`DR-005`) |

## 2. Operational Readiness Boundaries

- Zero legal counsel engaged; zero NDPA/GDPR opinion received; zero participant consent forms approved.
- Zero vendor DPAs executed; zero institutional MOUs signed; zero confirmed on-call personnel assigned.
- `REAL_PARTICIPANT_DATA_PROCESSING = NOT_AUTHORIZED`.
