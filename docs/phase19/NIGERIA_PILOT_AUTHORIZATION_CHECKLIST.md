# GEOBAL INTELLIGENCE — Nigeria Controlled Pilot Authorization Checklist (Phase 19)

**Source Plan:** [NIGERIA_CONTROLLED_PILOT_PLAN.md](../phase18/NIGERIA_CONTROLLED_PILOT_PLAN.md)
**Governing Decision IDs:** `PILOT-001`, `PILOT-002`, `PILOT-003`, `LEG-001`, `LEG-002`, `AI-001`, `AI-004` (all `PENDING_OWNER_DECISION`)
**External Outreach Status:** **NONE PERFORMED — STRICTLY PROHIBITED UNTIL OWNER APPROVAL**

> **Safety Mandate:** The initial controlled pilot is **strictly human-in-the-loop**. No farmer-facing AI diagnosis may be presented as validated while `CropVision` remains `NOT_TRAINED` and agronomic rule sets remain unreviewed by certified experts.

---

## 1. Role & Operational Readiness Gates (13 Mandatory Items)

| # | Gate Area | Verification Requirement | Current Status | Prerequisite Decision / Blocker |
| --- | --- | --- | --- | --- |
| 1 | **Farmer onboarding** | Plain-language local-language walkthrough, phone/low-literacy workflow check, written/oral consent captured before account creation. | `BLOCKED` | `LEG-002`, `PILOT-001`, `PILOT-002` |
| 2 | **Extension officer onboarding** | Training completed on field registration, photo capture quality, offline sync, and privacy boundaries; org-scoped RBAC assigned. | `BLOCKED` | `PILOT-001`, `PILOT-002` |
| 3 | **Agronomist review** | Certified reviewer assigned with human-in-the-loop SLA queue, escalation guide, and clear disclaimer that `CropVision = NOT_TRAINED`. | `BLOCKED` | `AI-004`, `PILOT-002` |
| 4 | **Cooperative administration** | MoU signed; named cooperative admin provisioned strictly with `org`-scoped permissions (zero cross-org access verified). | `BLOCKED` | `PILOT-001`, `LEG-002` |
| 5 | **Institutional observer access** | Read-only aggregated dashboards verified (`is_simulated` separation preserved); MFA enforced for privileged global roles. | `BLOCKED` | `PILOT-001`, `LEG-001` |
| 6 | **Farm and field registration** | GPS polygon capture, area sanity checks, and PostGIS boundary storage verified on staging + target devices. | `NOT VERIFIED` | Staging deploy + Gate 9 |
| 7 | **Crop image submission** | Strict JPEG/PNG/WebP allowlist, TIFF rejection, `10 MiB` cap, client compression, and approved S3-compatible upload verified live. | `NOT VERIFIED` | `INF-001`, `SEC-001`, Gate 3 |
| 8 | **Weather integration** | Live Open-Meteo smoke test verified with Nigerian test coordinates, caching, timeout/retry, and stale-data banner tested. | `NOT VERIFIED` | Gate 10 |
| 9 | **Offline capture** | IndexedDB persistence of farm/field/observation drafts across page reload and airplane mode verified on physical Android Chrome. | `NOT VERIFIED` | Gate 9 |
| 10 | **Synchronization** | Reconnect auto-sync, `Idempotency-Key` deduplication (backend gap flagged in [PHASE_19_ENGINEERING_AUDIT.md](./PHASE_19_ENGINEERING_AUDIT.md)), and `409` conflict UX verified. | `NOT VERIFIED` | Backend idempotency gap + Gate 9 |
| 11 | **Privacy and consent** | NDPA 2023 / GDPR counsel sign-off, DPIA complete, multilingual consent live, separate ML-training opt-in, `DELETE /me` media cleanup wired. | `BLOCKED` | `LEG-001`, `LEG-002` |
| 12 | **Auditability** | Immutable/traceable audit entries recorded for logins, exports, erasures, consent capture, and agronomist reviews; off-host backup retention set. | `CONDITIONAL` | `DR-003` + off-host export |
| 13 | **Feedback collection** | Non-intrusive farmer/extension feedback form + bug triage owner established (no third-party invasive trackers). | `BLOCKED` | `PILOT-001`, `DR-005` |

---

## 2. Physical-Device Verification Requirements (10 Checks)

Must be executed on **real low/mid-tier Android hardware** representative of pilot users before `PILOT-003`:

- [ ] **Android Chrome:** Exact OS version, RAM, and Chrome version recorded.
- [ ] **`360×740` viewport:** Zero horizontal overflow, readable typography, accessible touch targets across all farmer flows.
- [ ] **Offline reload:** PWA service worker loads app shell cleanly after browser force-close with zero network.
- [ ] **Airplane-mode operation:** Farmer can create drafts, record observations, and attach compressed photos offline without crash/loss.
- [ ] **Image compression:** Verify `imageCompression.ts` output dimensions, JPEG/WebP MIME integrity, and size reduction on real camera photos.
- [ ] **Upload retry:** Kill network mid-upload; verify clean backoff retry and zero corrupted partial objects.
- [ ] **`409` conflict resolution:** Simulate server-side edit divergence; confirm `KEEP_SERVER`, `KEEP_CLIENT_RETRY`, and `DISCARD_LOCAL` work cleanly.
- [ ] **Intermittent 2G/3G connectivity:** Throttle/test in low-signal conditions; confirm timeout messaging and queue resilience.
- [ ] **GPS accuracy:** Verify outdoor fix acquisition time, accuracy indicator, and manual polygon fallback when GPS drifts.
- [ ] **Battery and memory behavior:** Measure memory footprint, thermal/battery impact across consecutive photo captures + sync bursts.

---

## 3. Field Validation Requirements (9 Metrics — *Do Not Fabricate*)

Collected **only after pilot launch authorization** (`PILOT-003`) to decide whether pilot may expand:

- [ ] **Baseline measurements:** Pre-pilot turnaround time, connectivity profile, and existing extension reporting workflow recorded.
- [ ] **Farmer usability feedback:** Structured comprehension & task-completion scores (target cohort under `PILOT-002`).
- [ ] **Extension officer feedback:** Onboarding friction, offline reliability ratings, and feature gaps.
- [ ] **Agronomist review time:** Median & p95 time from observation upload to completed human review.
- [ ] **Image quality distribution:** Share of uploads passing vs rejected by `quality.py` (blur, dark, overexposed, unsupported format).
- [ ] **Offline synchronization success rate:** `%` of queued mutations reaching `SYNCED` without manual intervention or duplicate records.
- [ ] **System availability:** Measured `/health/ready` uptime over pilot window vs target.
- [ ] **Error rates:** API `5xx`, `4xx`, upload failures, and worker DLQ counts.
- [ ] **Data deletion/export verification:** Live test confirming `GET /me/export` completeness and `DELETE /me` full PII + media removal.
