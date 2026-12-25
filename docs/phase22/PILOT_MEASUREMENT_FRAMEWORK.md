# Phase 22 Track B8 — Pilot Measurement Framework

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B8 — Workstream B8.7
**Date:** `2026-12-25`
**Evidence Status:** `PROPOSED` — Measurement specification only. **Zero pilot participants enrolled; zero measured pilot results exist.**

> **Target Governance Rule:** Every target/threshold below is explicitly **`PROPOSED — NOT APPROVED`** until formally accepted by the project owner (and qualified agronomist for agricultural metrics). Synthetic test outputs must **never** be entered into pilot measurement reports.

---

## 1. Model Quality Metrics *(Applicable Only Once a Shadow/Candidate Model Exists — Currently `NOT_TRAINED`)*

| Metric Name | Purpose | Formula | Data Source | Frequency | Owner | Target / Threshold Status | Known Limitations | Requires Real Participants? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Per-class Precision / Recall / F1** | Track accuracy & false-negative risk per disease | `TP/(TP+FP)`, `TP/(TP+FN)`, `2PR/(P+R)` | Sealed `EXTERNAL_OOD` + `ExpertReview` | Per evaluation run & monthly in pilot | Independent Evaluator | **`PROPOSED — NOT APPROVED`** *(high-impact FN focus)* | Unstable when class support is very small | **Yes** |
| **False Negative Rate (High-Impact Classes)** | Quantify missed severe diseases (e.g., FAW, Blast) | `FN / (TP + FN)` | Adjudicated ground truth vs predictions | Per evaluation run & bi-weekly | Agronomist + Evaluator | **`PROPOSED — NOT APPROVED`** | Depends on consistent severity/class labels | **Yes** |
| **False Positive Rate (Alarm Fatigue)** | Quantify erroneous disease flags on healthy crops | `FP / (FP + TN)` | Adjudicated ground truth vs predictions | Per evaluation run | Evaluator | **`PROPOSED — NOT APPROVED`** | Nutrient/senescence lookalikes inflate FP | **Yes** |
| **Unknown / OOD Rejection Rate** | Verify abstention on non-crop/unseen inputs | `Abstained_OOD / Total_OOD` | OOD suite + flagged real uploads | Per evaluation run | Evaluator | **`PROPOSED — NOT APPROVED`** *(e.g., `>= 90%` discussion anchor)* | OOD suite composition shapes score | **Yes** (real edge cases) |
| **Expert Disagreement Rate** | Measure label ambiguity / inter-rater reliability | `Disagreed_pairs / Total_dual_reviewed` (+ Cohen's kappa) | Blinded dual `ExpertReview` logs | Weekly during labeling | Lead Agronomist | **`PROPOSED — NOT APPROVED`** | High disagreement may reflect poor photo quality vs true ambiguity | **Yes** |
| **Calibration Error (ECE & Brier)** | Confirm confidence reflects real probability | Weighted bin `|acc-conf|`; mean squared prob error | `evaluation_runs` | Per evaluation run | Evaluator | **`PROPOSED — NOT APPROVED`** *(e.g., `<= 0.08` anchor)* | Sensitive to binning & small sample counts | **Yes** |
| **Abstention Rate** | Track share routed to `UNCERTAIN_HUMAN_REVIEW_REQUIRED` | `Abstained_inputs / Total_valid_crop_inputs` | `inference_records` | Weekly | ML Ops / Evaluator | **`PROPOSED — NOT APPROVED`** | Too high burdens experts; too low risks false confidence | **Yes** |

## 2. Agricultural Usefulness Metrics

| Metric Name | Purpose | Formula | Data Source | Frequency | Owner | Target / Threshold Status | Known Limitations | Requires Real Participants? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Expert-Confirmed Usefulness** | Assess whether surfaced context helped field decisions | `Count(rated useful by reviewer) / Total_reviewed` | Structured `ExpertReview` feedback | Bi-weekly | Lead Agronomist | **`PROPOSED — NOT APPROVED`** | Subjective unless rubric anchored | **Yes** |
| **Time to Useful Guidance** | Measure end-to-end farmer wait for reviewed guidance | `median & p95 (reviewed_at - submitted_at)` | `observations` + `expert_reviews` | Weekly | Extension Lead | **`PROPOSED — NOT APPROVED`** | Reflects staffing hours & connectivity lag | **Yes** |
| **Recommendation Relevance Score** | Confirm cultural/IPM steps fit local zone & stage | Mean `1–5` rubric score from agronomists | Sampled `recommendations` audit | Monthly | Lead Agronomist | **`PROPOSED — NOT APPROVED`** | Small pilot sample limits subgroup slicing | **Yes** |
| **Unsafe / Misleading Advice Incidents** | Zero-tolerance safety tracking (dosages, banned POPs) | Count of confirmed unsafe/unverified outputs | Escalations, red-team logs, complaint log | Continuous (immediate alert) | Security + Agronomist | **`PROPOSED — NOT APPROVED`** *(zero-tolerance anchor: `0`)* | Under-reporting possible without easy complaint channel | **Yes** |
| **Escalation Completion Rate** | Confirm severe/uncertain cases reach a human | `Closed_escalations_within_SLA / Total_escalations` | `alerts` + `expert_reviews` | Weekly | Extension Lead | **`PROPOSED — NOT APPROVED`** | Requires named shift coverage (`DR-005`) | **Yes** |

## 3. Product Usability Metrics

| Metric Name | Purpose | Formula | Data Source | Frequency | Owner | Target / Threshold Status | Known Limitations | Requires Real Participants? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Core Task Completion Rate** | Verify farm/field/observation registration without facilitator | `Completed_unassisted / Total_attempts` | Facilitated usability log | Onboarding & mid-pilot | Product / UX Lead | **`PROPOSED — NOT APPROVED`** *(prior doc anchor: `>= 85%`)* | Observer effect during supervised sessions | **Yes** |
| **Image Upload Failure Rate** | Track failed uploads (network, timeout, format, `413`) | `Failed_uploads / Total_upload_attempts` | Client telemetry + API logs | Daily | Platform Ops | **`PROPOSED — NOT APPROVED`** | Offline devices defer reporting until online | **Yes** |
| **Offline Submission Success Rate** | Confirm IndexedDB capture survives reload/airplane mode | `Captured_offline_persisted / Attempted_offline` | Device QA + sync audit | Per test / weekly | QA / Frontend Lead | **`PROPOSED — NOT APPROVED`** *(prior doc anchor: `>= 98%`)* | Hard to measure aborted un-synced sessions | **Yes** (real phones) |
| **Sync Reliability & Duplicate Rate** | Verify `Idempotency-Key` prevents duplicate observations | `Synced_once_no_dup / Total_queued_offline` | `idempotency_records` + `observations` | Daily | Backend Lead | **`PROPOSED — NOT APPROVED`** | Clock skew affects timeout diagnostics | **Partially** (staging + field) |
| **Accessibility / Comprehension Rate** | Confirm icons, stale-weather banner & warnings understood | `% passing 5-question comprehension check` | Facilitator survey (`en`/`ha`/`yo`/`ig`/`fr`) | Mid-pilot & exit | Product / UX Lead | **`PROPOSED — NOT APPROVED`** *(prior doc anchor: `>= 90%`)* | Literacy/translation nuance affects scoring | **Yes** |

## 4. Reliability and Operations Metrics

| Metric Name | Purpose | Formula | Data Source | Frequency | Owner | Target / Threshold Status | Known Limitations | Requires Real Participants? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Service Availability** | Track uptime of API & auth during pilot windows | `Healthy_probe_minutes / Total_minutes` | `/health/live`, `/health/ready` | Continuous | SRE / Ops (`DR-005`) | **`PROPOSED — NOT APPROVED`** | Synthetic probe misses rural ISP routing failures | **No** (staging) / **Yes** (pilot) |
| **API Latency (p50 / p95 / p99)** | Measure backend responsiveness under load | Request duration percentiles | Prometheus / structured logs | Continuous | Backend Lead | **`PROPOSED — NOT APPROVED`** | Local SQLite numbers invalid for PG 16 | **No** (staging load test) |
| **CropVision Inference Latency** | Ensure inference meets timeout/SLA budget | `p50 / p95 / p99 ms` per call | `inference_records.latency_ms` | Continuous | ML Ops | **`PROPOSED — NOT APPROVED`** | `NOT_TRAINED` latency (`~ms`) invalid for real ONNX | **No** (benchmark once trained) |
| **Queue / DLQ Failure Count** | Track background retry exhaustion & `ACK_FAILED` | Count entering `geobal:dlq` + `ack_failed` | Worker Prometheus metrics (B5) | Continuous | Platform Ops | **`PROPOSED — NOT APPROVED`** | Redis `--save ""` loses counters on restart (`DR-004`) | **No** (CI/staging) |
| **Data Sync Error / `409` Rate** | Monitor conflict frequency on offline edits | `HTTP_409_count / Total_sync_POST_PUT` | API access logs | Daily | Backend Lead | **`PROPOSED — NOT APPROVED`** | Legitimate double-edits vs bugs need triage | **Yes** |
| **Recovery Time (Actual DR Drill)** | Measure isolated restore duration vs target | `t_verified_healthy - t_restore_start` | DR drill evidence report | Quarterly / pre-pilot | DB Recovery Op (`DR-005`) | **`PROPOSED — NOT APPROVED`** (`DR-001`) | Synthetic `1s` CI drill cannot predict prod RTO | **No** (staging drill) |

## 5. Privacy and Safety Metrics

| Metric Name | Purpose | Formula | Data Source | Frequency | Owner | Target / Threshold Status | Known Limitations | Requires Real Participants? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Consent Completion Rate** | Confirm 100% of enrolled farmers hold valid consent | `Enrolled_with_valid_consent / Total_enrolled` | Future `consent_records` + paper audit | Pre-onboarding & weekly | Privacy Reviewer (`LEG-002`) | **`PROPOSED — NOT APPROVED`** *(zero-gap anchor: `100%`)* | **No consent table exists yet in code** | **Yes** |
| **Unauthorized Access Incidents** | Detect cross-org IDOR, privilege escalation, auth bypass | Count of confirmed unauthorized reads/writes | `audit_logs` + security alerts | Continuous | Security Lead | **`PROPOSED — NOT APPROVED`** *(zero-tolerance: `0`)* | Relies on alert tuning & log completeness | **No** (pen-test) / **Yes** (pilot) |
| **Deletion Completion Rate & SLA** | Track `DELETE /me` finishing DB + S3 cleanup | `COMPLETED_within_SLA / Total_requests` | `account_deletion_requests` | Weekly | Privacy / Ops | **`PROPOSED — NOT APPROVED`** | Historical encrypted backups await `DR-003`/`ADR-002` | **No** (synthetic) / **Yes** (pilot) |
| **Sensitive-Location Exposure Incidents** | Detect unredacted GPS/EXIF in exports, logs, or reports | Count of leaked raw coordinates/EXIF | Audit scan + `k`-anonymity tests + log scrubber | Continuous | Security Lead | **`PROPOSED — NOT APPROVED`** *(zero-tolerance: `0`)* | External CDN/proxy logs must be audited too | **No** (audit) / **Yes** (pilot) |
| **Security Incidents (Severity 1–3)** | Track breaches, leaks, malware uploads, secret exposure | Count by severity + MTTR | Incident register | Continuous | Incident Commander (`DR-005`) | **`PROPOSED — NOT APPROVED`** | Zero-incident window requires active monitoring | **No** / **Yes** |
| **Unresolved Participant Complaints** | Ensure farmer grievances are closed transparently | Count open past SLA | Future complaint log | Weekly | Pilot Facilitator | **`PROPOSED — NOT APPROVED`** *(anchor: `0` past SLA)* | No complaint tracking schema built yet | **Yes** |
