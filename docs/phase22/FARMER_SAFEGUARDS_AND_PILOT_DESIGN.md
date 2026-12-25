# Phase 22 Track B8 — Farmer Safeguards and Controlled Pilot Design

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.6
**Date:** `2026-12-25`
**Evidence Status:** `PROPOSED` / `BLOCKED_BY_OWNER_DECISION` (`PILOT-002`, `PILOT-003`, `LEG-001`, `LEG-002` = **`PENDING_OWNER_DECISION`**).

> **Strict Non-Launch Declaration:** This document is a **design specification only**. Zero farmers have been recruited, zero cooperatives contacted, zero invitations issued, and zero regulatory/legal compliance approvals are claimed.

---

## 1. Mandatory 4-Tier Maturity Differentiation

These four activities carry fundamentally different risk, governance, and evidence standards and must **never** be conflated:

| Attribute | **1. Research Demonstration** | **2. Supervised Field Evaluation** | **3. Controlled Pilot** | **4. Production Agricultural Service** |
| --- | --- | --- | --- | --- |
| **Primary purpose** | Demonstrate UX/offline/workflow mechanics on synthetic fixtures | Evaluate usability, image quality, or shadow-mode model behavior under facilitator supervision | Bounded real-world operational use (`human-in-the-loop`) with real farmers | Open-access reliable service at regional/national scale |
| **Data used** | Synthetic (`is_simulated=True`) only | Consented controlled subset (small supervised cohort) | Consented bounded cohort (`PILOT-002` cap) | Live production farmer data |
| **AI mode (`CropVision`)** | `NOT_TRAINED` | `NOT_TRAINED` or silent `STAGING` shadow mode | `NOT_TRAINED` (recommended launch) or promoted narrow model only | Independently validated & monitored `PRODUCTION` model |
| **Human oversight** | Internal team | Direct facilitator + agronomist present | Extension triage + agronomist `ExpertReview` SLA | Scaled support, continuous drift & incident monitoring |
| **Required gates** | CI + synthetic tests | `LEG-001`/`LEG-002` + ethics check + `AI-004` + owner approval | All 17 hard gates in `PILOT_AUTHORIZATION_MATRIX.md` + `PILOT-003` | Full DR/PITR, multi-zone validation, legal/regulatory clearance, `v1.0.0 GA` |
| **Current GEOBAL status** | `VERIFIED` (local/CI) | **`BLOCKED`** | **`BLOCKED` / `DENIED`** | **`NO-GO`** |

---

## 2. Eighteen-Dimension Farmer Safeguard Specification

| # | Safeguard Dimension | Design Requirement for Any Future Pilot | Current Repo Support / Gap |
| --- | --- | --- | --- |
| 1 | **Participant eligibility** | Adult (`18+`) active grower cultivating approved Wave 1 crop within selected LGA/cooperative (`PILOT-001`). | **Gap:** No age-gate implemented in `/auth/register` (`LEG-001`). |
| 2 | **Recruitment safeguards** | Strictly voluntary opt-in; zero pressure from cooperative leaders or credit/input tie-ins; right to decline without penalty. | Process SOP only (no recruitment executed). |
| 3 | **Informed consent** | Plain-language, culturally appropriate oral/digital/paper consent separating: (a) core app use, (b) cooperative review, (c) optional research/ML training opt-in. | **Gap:** No individual `consent_records` table exists yet (`LEG-002`, B7). |
| 4 | **Data minimization** | Collect only fields strictly needed for agronomic context; avoid national IDs, banking details, or irrelevant demographic fields. | `VERIFIED` in schema (no NIN/BVN/bank fields). |
| 5 | **Image ownership & usage rights** | Explicitly document farmer/cooperative rights vs platform license (no implicit commercial resale or cross-border dataset sharing). | **Blocked:** Requires counsel-drafted terms (`LEG-001`/`LEG-002`). |
| 6 | **Farm-location privacy** | Keep exact GPS polygons org-scoped; enforce `k`-anonymity (`default 10`) & `0.5°` coarse grid on regional reports; strip EXIF/GPS from uploaded photos (`media.py`). | `VERIFIED` in code/tests; staging proxy privacy check pending. |
| 7 | **Withdrawal procedures** | Simple in-app **and** assisted extension/paper withdrawal without retaliation; triggers `DELETE /api/v1/users/me` + consent revocation. | `DELETE /me` exists (B7); **gap:** offline/assisted withdrawal SOP & post-revocation status link pending. |
| 8 | **Complaint handling** | Accessible non-digital & digital grievance channel (extension contact + logged ticket ID) with defined response SLA and zero retaliation. | **Gap:** No dedicated complaint-tracking workflow yet. |
| 9 | **Human review** | All `NOT_TRAINED`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, high-severity, or lookalike cases route to qualified human `AGRONOMIST`/`EXTENSION_OFFICER`. | `VERIFIED` workflow in `diagnoses.py` (`ExpertReview`). |
| 10 | **Escalation pathways** | Clear tiered escalation: Farmer → Extension Officer → Qualified Agronomist → Plant Pathologist / Lab → Incident Commander (for unsafe advice/outbreak). | Conceptual; contact roster empty pending `AI-004`/`DR-005`. |
| 11 | **Offline operation** | Service Worker shell, 5-store IndexedDB queue, `Idempotency-Key` replay, `409` conflict UI, `OfflineStaleBanner` for cached weather. | Implemented & unit-tested; **physical Android field QA pending**. |
| 12 | **Language accessibility** | Full validated translations + voice/icon aids for low-literacy users (`en`/`ha`/`yo`/`ig`/`fr`; add Pidgin if required by `PILOT-001`). | **Gap:** Draft framing only; native-speaker + NARS validation pending. |
| 13 | **Low-end devices** | Support budget Android Chrome (`360×740`), Canvas JPEG compression, modest RAM/storage footprint, no forced on-device heavy ML. | Implemented; **physical budget-device testing `NOT_VERIFIED`**. |
| 14 | **Connectivity limitations** | Graceful 2G/3G retries, resume/backoff, clear upload progress, capped image bytes, zero blocking spinner traps. | Simulated only; live rural 2G/3G soak test pending. |
| 15 | **Participant support** | Dedicated named field facilitator + local phone/SMS helpdesk hours during pilot windows. | Empty pending `PILOT-001`/`PILOT-002` budget. |
| 16 | **Incident management** | Immediate pause/rollback triggers for unsafe guidance, privacy breach, data loss, or >threshold errors (aligned with `RECOVERY_RUNBOOKS.md`). | Runbooks written (B6); named Incident Commander pending (`DR-005`). |
| 17 | **Data retention & deletion** | Align live DB, S3 media/versions, Redis, and encrypted backups (`ADR-002` tombstone ledger); disclose backup expiry honestly in consent notice. | `BLOCKED` pending `DR-003`, `LEG-001`, `INF-001`. |
| 18 | **Research ethics review** | Determine with Nigerian counsel/institutional partners whether formal **ethics / IRB review** is required before collecting farmer observations as a research dataset. | **`OWNER DECISION REQUIRED`** (`LEG-001`, `AI-002`). |

---

## 3. Phased Controlled Pilot Stages (Entry, Exit & Pause/Rollback Criteria)

| Stage | Scope | Mandatory Entry Criteria | Exit Criteria | Automatic Pause / Rollback Trigger |
| --- | --- | --- | --- | --- |
| **Stage 0 — Pre-Pilot Gate** | Zero external users; engineering & governance closure | Current state (`B8`) | All 16 owner decisions cleared as applicable; Gates 1–16 `PASS`; `PILOT-003` signed | Any unresolved `CRITICAL`/`HIGH` blocker holds Stage 0 |
| **Stage 1 — Internal Dry-Run** | Internal team + synthetic plots only | Staging deployed (`INF-001`, live PG 16/Redis 7, load test, backup/restore drill passed) | Zero severity-1/2 bugs; offline sync, RBAC, deletion & rollback drill verified | Any auth/RBAC leak, backup failure, or `5xx` spike |
| **Stage 2 — Supervised Extension Shadowing** | Extension officers + agronomists only (tiny facilitator-led cohort) | Stage 1 exit + `AI-004` onboarding + `LEG-001`/`LEG-002` approval | Image quality SOP calibrated; review SLA met; zero unsafe advice incidents | Any unsafe chemical recommendation, PII leak, or unresolvable offline loss |
| **Stage 3 — Bounded Controlled Pilot** | Capped farmer cohort (`PILOT-002`: recommended `<= 50` farmers, `<= 100` fields) | Stage 2 exit + signed MoU + translated consents + `PILOT-003` Go | Target duration completed; `PILOT_MEASUREMENT_FRAMEWORK.md` report audited | Breach of consent/privacy, >threshold sync failures, agronomist queue collapse, or security alert |
| **Stage 4 — Post-Pilot Audit & Decision** | Read-only retrospective (no auto-expansion) | Stage 3 completion or early pause | Independent safety, privacy, usability & agronomic audit reviewed by owner | Owner decides: Stop / Remediate / Expand / Authorize ML Wave 2 |

> **Hard Rollback Rule:** At any stage, reverting `CropVision` to `MODEL_UNAVAILABLE` + human review queue (or pausing new onboarding via invite gate) must succeed immediately without deleting already-submitted farmer records.
