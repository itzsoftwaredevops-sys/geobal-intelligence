# Phase 22 Track B7 — Consent & Data Processing Agreement (DPA) Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stage 8 & Section 13
**Date:** `2026-12-25`
**Decision Status:** `LEG-002` = **`PENDING_OWNER_DECISION`** *(No consent copy approved, no legal basis inferred, no DPA signed.)*

---

## 1. Current Implementation Reality

Direct codebase inspection (`services/api/app/db/models/*.py`, `services/api/app/api/auth.py`, `users.py`, `organizations.py`) confirms:
- **No individual user consent table exists** (no versioned notice acceptance, consent purpose, capture timestamp, withdrawal record, or oral/paper consent reference field).
- `users.preferred_language` stores UI language preference only.
- `data_access_grants` (`services/api/app/db/models/operations.py`) models **organization-to-organization** data sharing (`AGGREGATED_ONLY`, `DEIDENTIFIED_OBS`, `FULL_CONSENTED`) approved by an MFA-verified org admin — **NOT** individual farmer informed consent.
- **No legal basis is inferred** from account registration or any checkbox.

## 2. Consent & Purpose Separation Matrix

| Processing / Interaction Type | Currently Modeled? | Required Before Real Farmer Data? | Owner / Counsel Action |
| --- | --- | --- | --- |
| Account registration acceptance (Terms) | No | Yes | `LEG-001` / `LEG-002` |
| Privacy notice acknowledgement (versioned) | No | Yes (multilingual) | `LEG-002` |
| Specific optional consent (e.g., voice/SMS, optional sharing) | No | Confirm w/ counsel | `LEG-001` / `LEG-002` |
| Marketing / outreach preferences | No | Yes (if used) | `LEG-002` |
| Research participation (consented datasets) | Org-level grant only | Yes (separate opt-in) | `AI-002` / `LEG-002` |
| AI/ML model training on farmer photos | **Not implemented** (`NOT_TRAINED`) | **Yes — separate explicit opt-in** | `AI-002` / `LEG-002` |
| Organization-level Data Processing Terms (DPA) | No signed DPAs | Yes (cooperative + cloud vendors) | `LEG-002` / `INF-001` |
| Offline / paper / oral consent capture fallback | No | Recommended for smallholder pilot | `LEG-002` / `PILOT-001` |
| Consent withdrawal & audit proof | No (only full `DELETE /me`) | Yes | `LEG-001` / `LEG-002` |

## 3. Recommended Technical Prerequisites (Pending `LEG-001` & `LEG-002` Approval)

Do **not** implement schema changes before counsel defines required purposes, wording, and lawful bases. Once approved:
1. Add an append-only `consent_records` table (`user_id`, `purpose`, `notice_version`, `channel`, `granted_at`, `withdrawn_at`, `captured_by`).
2. Keep AI/ML training opt-in strictly separate from core app terms and default to `false`.
3. Provide multilingual consent templates matching pilot geography (e.g., English, Hausa, Yoruba, Igbo, French / Pidgin).
4. Execute DPAs with every selected processor/subprocessor (`INF-001`, weather/LLM vendors if enabled).
