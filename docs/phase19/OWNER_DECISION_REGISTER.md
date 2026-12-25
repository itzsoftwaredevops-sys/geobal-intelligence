# GEOBAL INTELLIGENCE — Owner Decision Register (Phase 19)

**Document Status:** Active Decision Gate
**Project Baseline Commit:** `aa2f0b34bcd7e32084a934961abbfea62c35f322` (`main`, synced with `origin/main`)
**Latest Verified CI Run:** [51302817337](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51302817337) (`SUCCESS` — 3/3 jobs)
**Register Date:** 2026-12-23
**Decisions Recorded:** 16
**Decisions Approved (Conditional Planning Only):** 8 (`LEG-001`, `INF-001`, `SEC-001`, `AI-004`, `DR-001`, `DR-004`, `DR-005`, `AI-001`)
**Decisions Approved (Unconditional):** 0
**Decisions Pending Owner Decision:** 8 (`DR-003`, `LEG-002`, `DR-002`, `PILOT-001`, `AI-002`, `AI-003`, `PILOT-002`, `PILOT-003`)
**Operational Blockers Open:** 16 / 16 (`0` removed by Phase 23 / 23.1)

> **Governance Rule:** No decision in this register may be marked `APPROVED` based on an engineering recommendation, prior discussion, or assumption. Every approval requires an explicit written directive from the project owner.
>
> **Phase 22 Track B9 Navigation (`2026-12-25`):** See the reconciled [Executive Owner Decision Dashboard](../phase22/PHASE_22_B9_OWNER_DECISION_DASHBOARD.md) (`8` `READY_FOR_OWNER_REVIEW`, `2` `BLOCKED_BY_EXTERNAL_REVIEW`, `2` `BLOCKED_BY_EVIDENCE`, `4` `BLOCKED_BY_DEPENDENCY` — **NOT approvals**), [Decision Dependency Graph](../phase22/PHASE_22_B9_DECISION_DEPENDENCY_GRAPH.md), and [Phase 22 Track B9 Closure Report](../phase22/PHASE_22_B9_CLOSURE_REPORT.md).
>
> **Phase 23.1 Closure Navigation (`2026-12-25`):** All 8 review-ready owner decisions were recorded as **`APPROVE_WITH_CONDITIONS` (planning only, `USD 0.00`, `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED`, `OPERATIONAL_BLOCKER: OPEN`)**. See [Owner Decision Session Record](../phase23/PHASE_23_OWNER_DECISION_SESSION_RECORD.md), [Readiness Reassessment](../phase23/PHASE_23_READINESS_REASSESSMENT.md), [Phase 24 Authorization Request](../phase23/PHASE_23_1_PHASE_24_AUTHORIZATION_REQUEST.md), and [Phase 23 Closure Report](../phase23/PHASE_23_CLOSURE_REPORT.md). Remaining **8** decisions stay **`PENDING_OWNER_DECISION`**.

---

## Allowed Status Vocabulary

| Status | Meaning |
| --- | --- |
| `PENDING_OWNER_DECISION` | Evidence and recommendation prepared; awaiting explicit owner decision. |
| `APPROVED` | Explicitly approved in writing by the project owner. |
| `REJECTED` | Explicitly rejected by the project owner. |
| `DEFERRED` | Explicitly postponed by the project owner to a future phase. |
| `BLOCKED` | Cannot advance until a prerequisite decision, dependency, or external input resolves. |
| `IMPLEMENTATION_PENDING` | Approved, but technical/operational implementation has not yet started or completed. |
| `IMPLEMENTED` | Implementation completed in repository/infrastructure; awaiting independent verification. |
| `VERIFIED` | Implemented and independently verified with reproducible evidence. |

---

## Decision Summary Index

| ID | Category | Decision Title | Approval Status | Blocks Pilot? | Blocks v1.0.0 GA? |
| --- | --- | --- | --- | --- | --- |
| `SEC-001` | Security | Pillow operational hold (`GHSA-rr9w-vmjp-9cg9`) | `APPROVE_WITH_CONDITIONS` *(Option A planning only — blocker OPEN)* | Yes | Yes |
| `INF-001` | Infrastructure | Production & pilot object storage provider | `APPROVE_WITH_CONDITIONS` *(Option A planning only — blocker OPEN)* | Yes | Yes |
| `DR-001` | Disaster Recovery | Controlled pilot RPO/RTO targets (`<=24h` / `<=4h` design) | `APPROVE_WITH_CONDITIONS` *(Option B planning only — blocker OPEN)* | Yes | Yes |
| `DR-002` | Disaster Recovery | Production RPO/RTO targets | `PENDING_OWNER_DECISION` | No (GA only) | Yes |
| `DR-003` | Disaster Recovery | Backup retention policy | `PENDING_OWNER_DECISION` | Yes | Yes |
| `DR-004` | Disaster Recovery | Redis durability & job reconciliation strategy | `APPROVE_WITH_CONDITIONS` *(Option F planning only — blocker OPEN)* | Yes | Yes |
| `DR-005` | Disaster Recovery | Dual-person recovery ownership & accountability | `APPROVE_WITH_CONDITIONS` *(Option A planning only — blocker OPEN)* | Yes | Yes |
| `AI-001` | AI & Agronomy | Initial crop & disease class scope | `APPROVE_WITH_CONDITIONS` *(Option C planning only — blocker OPEN)* | Yes | Yes |
| `AI-002` | AI & Agronomy | Dataset licensing & acquisition budget | `PENDING_OWNER_DECISION` | AI track only | Yes |
| `AI-003` | AI & Agronomy | GPU training & experiment budget | `PENDING_OWNER_DECISION` | AI track only | Yes |
| `AI-004` | AI & Agronomy | Agronomic validation / NARS engagement | `APPROVE_WITH_CONDITIONS` *(Option C planning only — blocker OPEN)* | Yes | Yes |
| `LEG-001` | Legal & Privacy | NDPA 2023 & GDPR legal/privacy review | `APPROVE_WITH_CONDITIONS` *(Option B planning only — blocker OPEN)* | Yes | Yes |
| `LEG-002` | Legal & Privacy | Consent forms & data-processing agreements (DPAs) | `PENDING_OWNER_DECISION` | Yes | Yes |
| `PILOT-001` | Pilot Operations | Pilot geography & partner cooperative selection | `PENDING_OWNER_DECISION` | Yes | Yes |
| `PILOT-002` | Pilot Operations | Pilot participant limits & rollback triggers | `PENDING_OWNER_DECISION` | Yes | Yes |
| `PILOT-003` | Pilot Operations | Explicit controlled pilot deployment authorization | `PENDING_OWNER_DECISION` | Yes | Yes |

---

## Detailed Decision Records

### `SEC-001` — Pillow Temporary Risk Acceptance

- **Unique decision ID:** `SEC-001`
- **Decision category:** Security
- **Decision title:** Temporary risk acceptance for unfixed upstream Pillow advisory `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`
- **Why it matters:** `pillow==13.0.0` is pinned in the Python lockfiles and remains the latest PyPI release as of 2026-12-23. Deploying with an unfixed upstream advisory requires formal, time-bounded owner risk acceptance — never silent suppression.
- **Available options:**
  1. Approve time-bounded temporary risk acceptance backed by existing server-side controls (30-day reassessment / 90-day expiration).
  2. Hold all staging/pilot deployments until upstream Pillow publishes a patched release.
  3. Replace Pillow entirely in image quality validation (significant refactor with new dependency risk).
- **Recommended option:** Option 1 (time-bounded risk acceptance for controlled pilot only, conditional on existing mitigations remaining enforced and re-verified on every CI run).
- **Technical evidence:**
  - Live authoritative recheck (**`2026-12-24T14:09:00Z`**): `pillow==13.0.0` remains latest on PyPI and GitHub Releases (`2026-10-16`); `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` remains unfixed upstream (`<= 13.0.0`, `first_patched_version: null`, CVSS 4.0 `MEDIUM`, OSV modified `2026-12-22T00:45:13.627279936Z`). Upstream PR `#10641` (`f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`) merged `2026-11-27T02:23:52Z` to `main` but has **not** shipped in any released version.
  - Phase 22 Track B3 disposition pack: [PHASE_22_B3_ADVISORY_REASSESSMENT.md](../phase22/PHASE_22_B3_ADVISORY_REASSESSMENT.md), [PHASE_22_B3_PILLOW_USAGE_AND_DEPENDENCY_INVENTORY.md](../phase22/PHASE_22_B3_PILLOW_USAGE_AND_DEPENDENCY_INVENTORY.md), [PHASE_22_B3_EXPOSURE_AND_MITIGATION_ASSESSMENT.md](../phase22/PHASE_22_B3_EXPOSURE_AND_MITIGATION_ASSESSMENT.md), [PHASE_22_B3_REMEDIATION_OPTIONS.md](../phase22/PHASE_22_B3_REMEDIATION_OPTIONS.md), [PILLOW_ADVISORY_MONITORING_RUNBOOK.md](../phase22/PILLOW_ADVISORY_MONITORING_RUNBOOK.md), and [PHASE_22_B3_CLOSURE_REPORT.md](../phase22/PHASE_22_B3_CLOSURE_REPORT.md).
  - Phase 17.2 assessment: [PILLOW_RISK_ACCEPTANCE.md](../phase17_2/PILLOW_RISK_ACCEPTANCE.md).
  - Phase 18 closure assessment: [PILLOW_SECURITY_CLOSURE_ASSESSMENT.md](../phase18/PILLOW_SECURITY_CLOSURE_ASSESSMENT.md).
  - Mitigations enforced in [media.py](../../services/api/app/services/media.py), [quality.py](../../ml/inference/quality.py) (incl. `DecompressionBombWarning`-as-error in B3), [cropvision/main.py](../../services/cropvision/app/main.py) (HTTP `413` cap in B3), [security_audit.py](../../scripts/security_audit.py) (`PY_PIL_IMAGEMATH` rule), `test_observations_and_uploads.py`, and `test_pillow_security_controls.py`.
  - CI Run `#34` (`51591942311`) keeps the unwaived advisory visible (`Found 1 known vulnerability in 1 package`) while restricting the `pip-audit` exception strictly to `GHSA-rr9w-vmjp-9cg9`.
- **Financial implications:** \$0 for Option 1; indeterminate engineering cost for Option 3; schedule delay cost for Option 2.
- **Security implications:** Unfixed upstream vulnerability remains present in `pillow==13.0.0`. Mitigations eliminate known `PIL.ImageMath` and TIFF attack paths, and restrict image decoding to JPEG/PNG/WebP under pixel caps, reducing exposure without claiming remediation.
- **Operational implications:** Requires monthly advisory checks and immediate CI action if a patched release ships or a new exploit emerges.
- **Risks of delaying the decision:** Pilot deployment remains hard-blocked (`PILOT_AUTHORIZATION_MATRIX.md` Gate 1).
- **Required owner approval:** Signed written acceptance of the Risk Acceptance Record below (or directive selecting Option 2 or Option 3).
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option A — Security-first operational hold; formal vulnerability risk acceptance NOT_AUTHORIZED)*
- **Selected option / strategy:** `Option A` — Security-first operational hold *(supersedes prior Option B/1 risk-acceptance recommendation)*
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Preserve compensating controls & unwaived `pip-audit`/Trivy visibility; no dependency changes, unverified patches, or external exposure. Reassess upon verified patched release, advisory status change, new exploit evidence, image-processing dependency changes, or before external exposure/pilot.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Monitor PyPI/OSV for Pillow `>13.0.0`; upon patch release, bump lockfiles, remove narrow `pip-audit` exception, regenerate CycloneDX SBOMs, and re-run CI *(requires separate implementation auth)*.

#### Explicit Risk Acceptance Record — `SEC-001` (UNSIGNED — SUPERSEDED BY OPTION A OPERATIONAL HOLD)

| Field | Detail |
| --- | --- |
| Advisory IDs | `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` |
| Affected Package & Version | `pillow==13.0.0` (status: **UNFIXED UPSTREAM** as of `2026-12-24T14:09:00Z`; PR `#10641` merged, unreleased) |
| Attack Prerequisites & Exposure | Requires an authenticated or authorized upload path reaching vulnerable Pillow decoding/expression code (e.g., `PIL.ImageMath` or malicious TIFF inputs). Exposure is constrained by strict server-side validation, though zero-day decoder flaws cannot be ruled out while upstream remains unfixed. |
| Existing Technical Mitigations | JPEG/PNG/WebP magic-byte & format allowlist; TIFF rejected prior to Pillow decode; `Image.MAX_IMAGE_PIXELS = 25_000_000`; zero `PIL.ImageMath` usage across codebase; `PY_PIL_IMAGEMATH` static security rule; 2 automated pytest guards; narrow single-advisory `pip-audit` exception with unwaived report visibility in CI. |
| Residual Risk | **MODERATE / RESIDUAL** — unpatched image library remains in runtime dependency tree (`services/api`, `services/cropvision`, `ml`). |
| Compensating Controls | Strict upload size limit (`max_upload_bytes = 10 MiB`), authenticated endpoints, non-root UID `10001` read-only containers (`cap_drop: [ALL]`, `no-new-privileges`), `imageCompression.ts` client-side re-encoding, and continuous CI unwaived audit reporting. |
| Risk Owner | `PROJECT OWNER — UNSIGNED` |
| Acceptance Date | `PENDING — NOT YET SIGNED` |
| Proposed Reassessment Cadence | Every **30 days** (next due: **`2027-01-23`**; monthly OSV/PyPI check) |
| Proposed Expiration Date | **90 days from owner signature date** (auto-expires if not renewed or patched) |
| Automatic Invalidation Triggers | (1) Patched Pillow release published upstream; (2) Active exploit or public PoC confirmed; (3) Any change to upload validation allowlist/magic-byte logic; (4) Any new Pillow API usage (especially `ImageMath`, TIFF, or untrusted metadata parsers); (5) New security disclosure affecting `pillow==13.0.0`. |

---

### `INF-001` — Object Storage Provider

- **Unique decision ID:** `INF-001`
- **Decision category:** Infrastructure
- **Decision title:** Select production and pilot S3-compatible object storage provider
- **Why it matters:** `docker-compose.yml` still references `minio/minio:latest` and `minio/mc:latest`, which returned Docker Hub `HTTP 404` during Phase 17 supply-chain verification. No production-ready object storage provider has been approved.
- **Available options:**
  1. **Cloudflare R2** (managed S3-compatible, zero egress fees).
  2. **Managed AWS S3** (enterprise standard, strict IAM/KMS/residency options).
  3. **RustFS** (self-hosted Apache-2.0 S3-compatible; higher ops burden).
  4. **MinIO AIStor** (commercial enterprise offering; live quotation required).
  5. **Other reference alternatives:** Google Cloud Storage (S3 XML interop) or Garage (lightweight self-hosted).
- **Recommended option:** Option 1 (**Cloudflare R2**) for controlled pilot (lowest ops burden, zero egress, native compatibility with existing pure-Python SigV4 adapter); Option 2 (**Managed AWS S3 `af-south-1`**) for regulated/WORM/Africa-region production needs; **Backblaze B2** as low-cost WORM backup-vault alternative; **RustFS `1.1.0` (`Apache-2.0`)** as local Compose MinIO replacement. See [INFRASTRUCTURE_DECISION_MATRIX.md](./INFRASTRUCTURE_DECISION_MATRIX.md) and [PHASE_22_B4_INF001_OWNER_DECISION_PACKAGE.md](../phase22/PHASE_22_B4_INF001_OWNER_DECISION_PACKAGE.md).
- **Technical evidence:** [storage.py](../../services/api/app/adapters/storage.py) implements pure-Python AWS SigV4 (`httpx` + `hmac`, no `boto3`) with **both `path` and `virtual` addressing**, `head_object()`, validated `x-amz-meta-*`, `expected_sha256` verification, opt-in retries, multipart upload APIs, `HeadBucket` readiness separation (`endpoint_available` / `bucket_ready` / `reason`), and safe `httpx`/`httpcore` `WARNING` logging with centralized `redact_presigned_urls()` ([logging.py](../../services/api/app/core/logging.py)). [offhost_backup.py](../../services/api/app/services/offhost_backup.py) implements the 7-state off-host backup verification state machine (live uploads pending `INF-001`). Phase 22 B4/B4.1 reports: [PHASE_22_B4_PROVIDER_COMPARISON.md](../phase22/PHASE_22_B4_PROVIDER_COMPARISON.md), [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](../phase22/PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md) (re-verified `minio/minio:latest` & `minio/mc:latest` `HTTP 404` + GitHub repo archived `2026-04-24` on `2026-12-24`), [PHASE_22_B4_STORAGE_COMPATIBILITY_REPORT.md](../phase22/PHASE_22_B4_STORAGE_COMPATIBILITY_REPORT.md), [PHASE_22_B4_OFFHOST_BACKUP_ARCHITECTURE.md](../phase22/PHASE_22_B4_OFFHOST_BACKUP_ARCHITECTURE.md), [PHASE_22_B4_1_CLOSURE_REPORT.md](../phase22/PHASE_22_B4_1_CLOSURE_REPORT.md). Prior packs: [OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md](../phase18/OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md), [OBJECT_STORAGE_EVALUATION.md](../phase17_2/OBJECT_STORAGE_EVALUATION.md).
- **Financial implications:** Pilot-scale managed storage is expected to be low under standard tiers (note Cloudflare R2 scheduled `$0.015 → $0.0185/GB-mo` change in Jan/Mar 2027; free tiers are **not** permanently free); exact production bills across R2/S3/B2/self-hosted are **`COST_NOT_VERIFIED`** pending volume, `DR-003` retention, and live provider quotes. Do not commit funds without approval.
- **Security implications:** Requires TLS in transit, encryption at rest, least-privilege bucket credentials, private-only buckets with short-lived presigned URLs (`1..3600s`), and verified backup/versioning/Object Lock policy.
- **Operational implications:** Replacing Compose MinIO requires removing `HTTP 404` references (`docker-compose.yml` intentionally preserved unchanged pending `INF-001`); live provider smoke tests and live off-host backup restore drill remain required post-approval.
- **Risks of delaying the decision:** Object storage integration tests and pilot deployment remain blocked (Gates 2 & 3).
- **Required owner approval:** Written selection of provider, target region/residency, and permission to provision a pilot bucket.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option A — Cloudflare R2-first hybrid planning only; no activation authorized)*
- **Selected option / strategy:** `Option A` — Cloudflare R2-first hybrid architecture *(local dev/CI allowed; RustFS remains future candidate)*
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend local planning only; no accounts, buckets, credentials, real uploads, paid services, Compose changes, or deployment. Before activation verify pricing, legal/residency, S3 compatibility, security controls, and off-host recovery.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Update `storage.py` (if virtual-hosted-style or multipart needed), replace `minio` in `docker-compose.yml` only after approval, run S3 integration smoke tests (presigned PUT/GET/DELETE, health probe, IAM scoping).

---

### `DR-001` — Controlled Pilot RPO/RTO

- **Unique decision ID:** `DR-001`
- **Decision category:** Disaster Recovery
- **Decision title:** Approve Recovery Point Objective (RPO) and Recovery Time Objective (RTO) for Controlled Pilot
- **Why it matters:** Engineering cannot size backup automation or validate pass/fail restore drills without explicit owner-accepted loss and downtime tolerances.
- **Available options:**
  1. Proposed Controlled Pilot profile: **RPO ≤ 24 hours**, **RTO ≤ 4 hours** (daily `pg_dump`, SHA-256 checksum, encrypted off-host copy).
  2. Tighter pilot profile: **RPO ≤ 1 hour**, **RTO ≤ 1 hour** (managed PG + WAL/PITR; higher cost).
  3. Best-effort manual snapshots (not recommended; unverified recovery risk).
- **Recommended option:** Option 1 (**RPO ≤ 24 h / RTO ≤ 4 h**) for a human-in-the-loop controlled pilot.
- **Technical evidence:** [DISASTER_RECOVERY_DECISION_PACKAGE.md](../phase18/DISASTER_RECOVERY_DECISION_PACKAGE.md), [backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh), [DISASTER_RECOVERY_AUTHORIZATION.md](./DISASTER_RECOVERY_AUTHORIZATION.md), [DR_RPO_RTO_OWNER_DECISIONS.md](../phase22/DR_RPO_RTO_OWNER_DECISIONS.md), [PHASE_22_B6_CLOSURE_REPORT.md](../phase22/PHASE_22_B6_CLOSURE_REPORT.md).
- **Financial implications:** Low incremental storage cost under Option 1; higher managed database tier required for Option 2 (*live provider quotation required*).
- **Security implications:** Backups must be encrypted at rest and access-restricted to authorized recovery operators.
- **Operational implications:** Sets the exact pass/fail timing threshold for the mandatory staging PostgreSQL/PostGIS restore drill (Gate 5).
- **Risks of delaying the decision:** Gate 4 (`BLOCKED`) and Gate 5 (`NOT VERIFIED`) cannot close.
- **Required owner approval:** Written approval of numeric pilot RPO and RTO targets.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option B — pilot design targets `RPO <= 24h`, `RTO <= 4h` only; NOT achieved performance)*
- **Selected option / strategy:** `Option B` — Balanced controlled-pilot recovery objectives (`RPO <= 24 hours`, `RTO <= 4 hours` design targets)
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Design targets only; no provisioning, DB/Redis edits, external uploads, destructive drills, or Windows PG 19 changes. Before pilot verify off-host restore, integrity, Redis durability, retention, ownership, erasure replay, and end-to-end recovery performance.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Add backup encryption + off-host upload wrapper, execute timed live PostgreSQL/PostGIS restore drill against a disposable database, record measured RTO.

---

### `DR-002` — Production RPO/RTO

- **Unique decision ID:** `DR-002`
- **Decision category:** Disaster Recovery
- **Decision title:** Approve Recovery Point Objective (RPO) and Recovery Time Objective (RTO) for Production (`v1.0.0 GA`)
- **Why it matters:** Production food-security and cooperative operations require stronger recovery guarantees than a bounded pilot.
- **Available options:**
  1. Proposed Production profile: **RPO ≤ 15 minutes**, **RTO ≤ 1 hour** (managed PostgreSQL/PostGIS with continuous WAL archiving / PITR + multi-AZ failover).
  2. Strict enterprise profile: **RPO ≤ 5 minutes**, **RTO ≤ 30 minutes** (active-passive cross-region replica; significantly higher cost).
  3. Pilot-equivalent profile (**RPO ≤ 24 h / RTO ≤ 4 h** — not recommended for GA).
- **Recommended option:** Option 1 (**RPO ≤ 15 min / RTO ≤ 1 h**).
- **Technical evidence:** [DISASTER_RECOVERY_DECISION_PACKAGE.md](../phase18/DISASTER_RECOVERY_DECISION_PACKAGE.md), [DISASTER_RECOVERY_PLAN.md](../phase17_2/DISASTER_RECOVERY_PLAN.md), and [DR_RPO_RTO_OWNER_DECISIONS.md](../phase22/DR_RPO_RTO_OWNER_DECISIONS.md).
- **Financial implications:** Requires managed database tier with automated PITR and multi-AZ option (*live provider quotation required*).
- **Security implications:** Cross-account/immutable backup vault recommended to mitigate ransomware or accidental deletion.
- **Operational implications:** Dictates production database selection and quarterly failover drill cadence.
- **Risks of delaying the decision:** Delays `v1.0.0 GA` architecture sizing (does not block initial controlled pilot if `DR-001` is approved).
- **Required owner approval:** Written approval of production RPO/RTO targets.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Provision managed PG with WAL/PITR after budget approval; execute scheduled PITR restore drill.

---

### `DR-003` — Backup Retention Policy

- **Unique decision ID:** `DR-003`
- **Decision category:** Disaster Recovery
- **Decision title:** Approve database and object-storage backup retention periods
- **Why it matters:** Retention governs both disaster-recovery lookback depth and statutory erasure compliance under NDPA 2023 and GDPR (backups must purge erased personal data on a documented schedule).
- **Available options:**
  1. **Pilot:** 30 days daily; **Production:** 90 days daily + 12 months monthly snapshots.
  2. Short retention: 14 days daily (pilot) / 30 days daily (production).
  3. Extended regulatory retention (e.g., 3–7 years anonymized aggregates — requires legal review).
- **Recommended option:** Option 1 (**30 d pilot; 90 d daily + 12 m monthly production**), harmonized with legal review (`LEG-001`).
- **Technical evidence:** [DISASTER_RECOVERY_DECISION_PACKAGE.md](../phase18/DISASTER_RECOVERY_DECISION_PACKAGE.md); [users.py](../../services/api/app/api/users.py) `DELETE /me` anonymization semantics; [BACKUP_RETENTION_ASSESSMENT.md](../phase22/BACKUP_RETENTION_ASSESSMENT.md).
- **Financial implications:** Longer retention increases cold/archive storage fees linearly with database and photo volume (*estimate pending `INF-001` live quote*).
- **Security implications:** Old backups hold historical PII until expiration; must be encrypted and disclosed in privacy notices (`LEG-002`).
- **Operational implications:** Lifecycle expiration rules must be configured in object storage and DB backup tooling.
- **Risks of delaying the decision:** Cannot finalize lifecycle policies or privacy retention disclosures.
- **Required owner approval:** Written approval of pilot and production backup retention windows.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Configure automated backup lifecycle expiration rules; confirm alignment with NDPA 2023 / GDPR counsel (`LEG-001`).

---

### `DR-004` — Redis Durability

- **Unique decision ID:** `DR-004`
- **Decision category:** Disaster Recovery
- **Decision title:** Approve Redis persistence strategy and background-job durability architecture
- **Why it matters:** `docker-compose.yml` still launches Redis with `--save "" --appendonly no`. While the queue implementation now uses atomic `BLMOVE` + processing list + visibility-timeout recovery + `DLQ` + `SIGTERM` graceful shutdown (Phase 20–22 B5), a Redis restart or crash without AOF/RDB persistence permanently drops in-RAM queued jobs (`geobal:jobs`) and dead-letter entries (`geobal:dlq`) unless backed by PostgreSQL state.
- **Available options:**
  1. **Hybrid (recommended):** Enable Redis AOF (`appendonly yes`, `appendfsync everysec`) **plus** keep/extend PostgreSQL-backed job outbox / reconciliation for critical workflows (already present for `account_deletion_requests`).
  2. **Redis AOF only:** Enable `appendonly yes` + `appendfsync everysec` with persistent encrypted volume and `maxmemory-policy noeviction` (acceptable pilot minimum).
  3. **Ephemeral Redis:** Treat Redis strictly as cache/rate-limiter; move all durable jobs to PostgreSQL.
- **Recommended option:** Option 1 for production (Option 2 acceptable as minimum pilot baseline after live Redis 7 AOF restart verification).
- **Technical evidence:** [queue.py](../../services/api/app/adapters/queue.py), [worker.py](../../services/api/app/worker.py), [cache.py](../../services/api/app/adapters/cache.py), [docker-compose.yml](../../docker-compose.yml), [DISASTER_RECOVERY_AUTHORIZATION.md](./DISASTER_RECOVERY_AUTHORIZATION.md), [PHASE_22_B5_CLOSURE_REPORT.md](../phase22/PHASE_22_B5_CLOSURE_REPORT.md), [PHASE_22_B5_REDIS_DURABILITY_ASSESSMENT.md](../phase22/PHASE_22_B5_REDIS_DURABILITY_ASSESSMENT.md).
- **Financial implications:** Minimal extra cost (persistent disk/managed Redis tier); engineering time required if extending DB outbox.
- **Security implications:** Persistent AOF files must reside on encrypted volumes because queued payloads could carry resource IDs/metadata. Dedicated queue instances should enforce `noeviction` and TLS (`rediss://`) in staging/production.
- **Operational implications:** Enables repeatable crash-recovery testing (Gates 6 & 7).
- **Risks of delaying the decision:** Gates 6 (`BLOCKED`) and 7 (`NOT VERIFIED`) remain open.
- **Required owner approval:** Written selection of Option 1, Option 2, or Option 3.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option F — phased hybrid durability planning only)*
- **Selected option / strategy:** `Option F` *(owner-added alternative)* — Phased hybrid durability strategy (ephemeral dev/CI; AOF or managed persistence + PG critical-job reconciliation planned for pilot)
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend local planning; no Redis/Compose/app/DB schema edits, provisioning, paid services, or live restart drills. Before pilot verify persistence, storage, auth, TLS, eviction, restart recovery, queue integrity, idempotency, reconciliation, and `DR-001` alignment.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Update staging/prod Redis persistence & `noeviction` config after approval; run live Redis 7 CI verification including newly added B5 queue-age checks; execute live AOF restart persistence drill.

---

### `DR-005` — Recovery Ownership

- **Unique decision ID:** `DR-005`
- **Decision category:** Disaster Recovery
- **Decision title:** Designate named Primary SRE/DBRE, Secondary On-Call, and Incident Commander roles
- **Why it matters:** Automated runbooks cannot execute incident triage, backup authorization, or stakeholder communications without accountable human owners.
- **Available options:**
  1. Name internal Primary, Secondary, and Incident Commander with explicit contact escalation matrix.
  2. Contract external managed DevOps/SRE support for pilot operations.
  3. Single named owner (acceptable only for small internal dry-runs; single-point-of-failure risk for external farmer pilot).
- **Recommended option:** Option 1 (at least two named individuals covering Primary/Secondary + Incident Commander authority before external farmer onboarding).
- **Technical evidence:** [BACKUP_RESTORE_RUNBOOK.md](../phase17_2/BACKUP_RESTORE_RUNBOOK.md), [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md) Gate 16, [RECOVERY_RUNBOOKS.md](../phase22/RECOVERY_RUNBOOKS.md), [DR_RPO_RTO_OWNER_DECISIONS.md](../phase22/DR_RPO_RTO_OWNER_DECISIONS.md).
- **Financial implications:** \$0 for internal assignments; contractor fee if Option 2 (*requires live quotation*).
- **Security implications:** Recovery owners require scoped break-glass access to encrypted backups and audit logs; offboarding procedures must revoke access immediately.
- **Operational implications:** Required before Gate 16 can move off `BLOCKED`.
- **Risks of delaying the decision:** Unassigned incidents risk exceeding RTO and leaking sensitive recovery credentials informally.
- **Required owner approval:** Written designation of named individuals, roles, escalation SLAs, and backup-access boundaries.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option A — dual-person governance planning only; zero confirmed personnel)*
- **Selected option / strategy:** `Option A` — Dual-person recovery governance (separate execution & independent verification)
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend planning; no unconfirmed personnel assignments, hiring, outreach, live recovery, prod access, or credential edits. Before pilot verify named qualified personnel, SoD, availability, contacts, escalation, access controls, auth procedures, privacy/security roles, and exercises.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Record approved escalation contacts in private operational vault (never in Git); execute tabletop recovery walkthrough.

---

### `AI-001` — Initial Crop and Disease Class Scope

- **Unique decision ID:** `AI-001`
- **Decision category:** AI & Agronomy
- **Decision title:** Approve initial crop and disease class scope (Maize, Rice, Sorghum proposals)
- **Why it matters:** Narrowing scope prevents sprawling unvalidated claims and focuses dataset curation and expert review. Currently `CropVision` is `NOT_TRAINED`.
- **Available options:**
  1. **Human-in-the-loop operational pilot first** (no automated farmer-facing AI diagnosis; `CropVision` remains `NOT_TRAINED` while collecting consented expert-labeled field images across Maize, Rice, Sorghum).
  2. Single-crop narrow AI track first (e.g., Maize only, proposed classes pending NARS confirmation).
  3. Three-crop track (Maize, Rice, Sorghum proposed classes simultaneously — higher labeling/training cost).
- **Recommended option:** Option 1 for the initial controlled pilot, paired with scoped Option 2/3 proposal approval for dataset acquisition (`AI-002`). All disease classes remain **proposals pending NARS/agronomist confirmation**.
- **Technical evidence:** [AI_PILOT_READINESS_PLAN.md](../phase18/AI_PILOT_READINESS_PLAN.md), [AI_DATASET_AND_VALIDATION_AUTHORIZATION.md](./AI_DATASET_AND_VALIDATION_AUTHORIZATION.md), [INITIAL_CROP_AND_DISEASE_SCOPE.md](../phase22/INITIAL_CROP_AND_DISEASE_SCOPE.md), [AI_AND_PILOT_OWNER_DECISION_PACKAGES.md](../phase22/AI_AND_PILOT_OWNER_DECISION_PACKAGES.md).
- **Financial implications:** Option 1 avoids premature GPU/labeling spend until real field image quality is measured.
- **Security implications:** Prevents misrepresenting unvalidated ML output as agricultural advice, avoiding crop-loss liability and trust harm.
- **Operational implications:** Keeps UI disclaimers explicit (`NOT_TRAINED` / human agronomist review required).
- **Risks of delaying the decision:** Blocks dataset curation charter (`AI-002`) and NARS review scope (`AI-004`).
- **Required owner approval:** Written approval of initial pilot mode (human-in-the-loop) and proposed crop/class shortlist for expert confirmation.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option C — human-in-the-loop first, maize-first AI research planning only)*
- **Selected option / strategy:** `Option C` — Human-in-the-loop first, followed by maize-first AI research and evidence-driven crop expansion (`maize, rice, sorghum` research portfolio; `0` prod diagnostic classes)
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend planning; no dataset downloads, annotation, training, GPU provisioning, code edits, expert outreach, real farmer data, prod diagnosis, or accuracy claims. Before acquisition/training/pilot verify taxonomy, provenance, licensing, experts, budgets, legal/privacy, evaluation, abstention, safety, and field generalization.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Submit approved candidate class list to engaged agronomists (`AI-004`) before collecting or licensing training data.

---

### `AI-002` — Dataset Licensing and Acquisition Budget

- **Unique decision ID:** `AI-002`
- **Decision category:** AI & Agronomy
- **Decision title:** Approve commercial-use dataset licensing rules, field collection budget, and storage budget
- **Why it matters:** Academic-only or non-commercial datasets cannot be used legally to train a commercial/global platform. No dataset has been downloaded or cleared yet.
- **Available options:**
  1. Approve budget for **commercial-license audit + consented Nigeria field collection** (preferred long-term provenance).
  2. Use only verified permissive/commercial-compatible public datasets (e.g., explicit CC-BY-4.0 / CC0 verification required per dataset; poor Nigeria field-domain match risk).
  3. Defer dataset acquisition until after human-in-the-loop operational pilot concludes.
- **Recommended option:** Option 3 for immediate pilot launch preparation, transitioning to Option 1 after `LEG-001`, `LEG-002`, and `AI-004` are finalized.
- **Technical evidence:** [DATASET_GOVERNANCE_POLICY.md](../phase17_2/DATASET_GOVERNANCE_POLICY.md), [AI_DATASET_AND_VALIDATION_AUTHORIZATION.md](./AI_DATASET_AND_VALIDATION_AUTHORIZATION.md), [DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md](../phase22/DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md), [AI_AND_PILOT_OWNER_DECISION_PACKAGES.md](../phase22/AI_AND_PILOT_OWNER_DECISION_PACKAGES.md).
- **Financial implications:** Dependent on sample count, field logistics, and annotation stipends (*no quotation available; requires owner budget cap*).
- **Security implications:** Datasets containing GPS/farmer imagery must inherit NDPA 2023 / GDPR access and anonymization controls.
- **Operational implications:** Enforces zero unverified downloads (no PlantVillage/third-party scraping without written license clearance).
- **Risks of delaying the decision:** Delays `CropVision` training and `v1.0.0 GA` AI readiness (does not block human-in-the-loop pilot).
- **Required owner approval:** Written budget ceiling, approved dataset storage location, and legal-clearance rule for commercial use.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Conduct license-by-license provenance audit before ingesting any image into training storage.

---

### `AI-003` — GPU Training Budget

- **Unique decision ID:** `AI-003`
- **Decision category:** AI & Agronomy
- **Decision title:** Approve remote cloud GPU training, experiment tracking, and evaluation budget
- **Why it matters:** Local developer hardware (`4 GB RAM`, `~1.25 GB` free disk, no CUDA) cannot train vision models. Remote GPU spend requires explicit owner authorization.
- **Available options:**
  1. Set a capped pilot-training cloud GPU budget (triggered only *after* `AI-002` cleared dataset exists).
  2. Defer GPU training spend completely until operational pilot confirms field-image distribution.
  3. Seek research/institutional compute partnership via NARS/university collaborator.
- **Recommended option:** Option 2 now, transitioning to Option 1 (with hard billing alerts) or Option 3 once an approved, leak-free dataset exists.
- **Technical evidence:** `ml/requirements-train.lock` (CPU-only verified in CI Run `51302817337`: `ML_CPU_SMOKE_OK`); no GPU run executed.
- **Financial implications:** Cloud GPU hourly costs vary widely by provider/region/instance (*requires live provider quotation before approval*).
- **Security implications:** Cloud training buckets and experiment trackers must enforce private access, IAM scoping, and dataset-version provenance.
- **Operational implications:** Protects against premature/unreproducible compute spend.
- **Risks of delaying the decision:** Delays trained `CropVision` model delivery (does not block human-in-the-loop operational pilot).
- **Required owner approval:** Written spend ceiling, cloud provider approval, and hard stop-loss billing limit.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Author reproducible GPU training CI/job manifest only after `AI-002` and `AI-003` are approved.

---

### `AI-004` — Agronomic Validation Engagement

- **Unique decision ID:** `AI-004`
- **Decision category:** AI & Agronomy
- **Decision title:** Authorize formal engagement of certified agronomists / NARS validation partners
- **Why it matters:** Agronomic rules (`PlantHealth`, `PestRisk`, `CropGrowth`, `AgroAdvisor`) and proposed disease classes require domain expert verification before farmer-facing deployment.
- **Available options:**
  1. Engage independent certified Nigerian agronomist(s) for controlled-pilot rule and advisory review.
  2. Pursue formal institutional review partnership with relevant NARS (e.g., IITA, NCRI, IAR, NAERLS — no outreach yet).
  3. Combined phased approach: independent agronomist for pilot + formal NARS partnership for GA/model validation.
- **Recommended option:** Option 3 (fast, accountable review for pilot advisory safety; institutional rigor for GA model promotion).
- **Technical evidence:** [AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md](../phase17_2/AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md), [AI_DATASET_AND_VALIDATION_AUTHORIZATION.md](./AI_DATASET_AND_VALIDATION_AUTHORIZATION.md), [AGRICULTURAL_VALIDATION_FRAMEWORK.md](../phase22/AGRICULTURAL_VALIDATION_FRAMEWORK.md), [INDEPENDENT_MODEL_EVALUATION_PROTOCOL.md](../phase22/INDEPENDENT_MODEL_EVALUATION_PROTOCOL.md), [AI_AND_PILOT_OWNER_DECISION_PACKAGES.md](../phase22/AI_AND_PILOT_OWNER_DECISION_PACKAGES.md).
- **Financial implications:** Consulting honoraria or institutional collaboration costs (*requires live proposals/quotations — no outreach performed*).
- **Security implications:** Mitigates incorrect treatment recommendations, chemical misuse, and agronomic harm.
- **Operational implications:** Required before Gate 12 can move off `BLOCKED`.
- **Risks of delaying the decision:** All agronomic rule sets and advisory outputs remain unvalidated (`BLOCKED`).
- **Required owner approval:** Written authorization to initiate expert/NARS outreach and approve engagement budget.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option C — phased academic & independent expert planning only)*
- **Selected option / strategy:** `Option C` — Phased academic and independent expert validation planning
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend internal planning; no outreach, commitments, appointments, fees, dataset acquisition, training, farmer recruitment, field validation, or endorsement claims. Verify qualifications, independence, scope, legal terms, and budget before engagement.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Prepare NDA/review packet and class validation sheets after approval.

---

### `LEG-001` — Legal / Privacy Review

- **Unique decision ID:** `LEG-001`
- **Decision category:** Legal & Privacy
- **Decision title:** Authorize NDPA 2023 and GDPR legal review, DPIA, and cross-border transfer assessment
- **Why it matters:** Processing farmer names, phone numbers, precise GPS field polygons, and crop photos triggers statutory privacy obligations under Nigeria's NDPA 2023 (and GDPR where EU infrastructure/users apply).
- **Available options:**
  1. Retain qualified external privacy counsel familiar with NDPA 2023 & GDPR to complete DPIA and review `PRIVACY_POLICY_REQUIREMENTS.md`.
  2. Defer external counsel (blocks any real farmer data collection — internal synthetic testing only).
- **Recommended option:** Option 1 prior to any non-synthetic farmer onboarding.
- **Technical evidence:** [PRIVACY_POLICY_REQUIREMENTS.md](../security/PRIVACY_POLICY_REQUIREMENTS.md); Phase 20–22 B7 export v2.0 (`Cache-Control: no-store`), durable `AccountDeletionRequest` + S3 blob cleanup + Redis-outage-safe `PARTIAL_FAILURE` handling, and remaining gaps (no post-revocation status endpoint, no external post-restore erasure replay ledger, unexported secondary tables) documented in [PHASE_22_B7_CLOSURE_REPORT.md](../phase22/PHASE_22_B7_CLOSURE_REPORT.md), [PRIVACY_LEGAL_REVIEW_PACKAGE.md](../phase22/PRIVACY_LEGAL_REVIEW_PACKAGE.md), and [ADR_002_POST_RESTORE_ERASURE_REPLAY.md](../phase22/ADR_002_POST_RESTORE_ERASURE_REPLAY.md).
- **Financial implications:** Legal review fee (*requires live law-firm quotation*).
- **Security implications:** Identifies lawful basis, data minimization, cross-border hosting restrictions (`INF-001` alignment), and DPO registration requirements.
- **Operational implications:** Blocks Gate 13 and real farmer PII processing.
- **Risks of delaying the decision:** Regulatory exposure, fines, and inability to launch pilot legally.
- **Required owner approval:** Written authorization and budget to engage privacy counsel.
- **Approval status:** `APPROVE_WITH_CONDITIONS` *(Phase 23.1 Option B — qualified legal review planning only; zero engagement authorized)*
- **Selected option / strategy:** `Option B` — Qualified legal review planning
- **OWNER_DECISION_OUTCOME:** `APPROVE_WITH_CONDITIONS` | **PLANNING_AUTHORIZATION:** `AUTHORIZED_WITH_CONDITIONS` | **IMPLEMENTATION_AUTHORIZATION:** `NOT_AUTHORIZED` | **OPERATIONAL_VERIFICATION:** `NOT_VERIFIED` | **OPERATIONAL_BLOCKER:** `OPEN` | **DECISION_RECORD_STATUS:** `RECORDED`
- **Budget ceiling:** `$0 — no spend authorized` | **Source provenance:** Explicit owner deliberation response (`2026-12-25`, Project Owner)
- **Conditions & review requirement:** Zero-spend local planning; no external engagement, legal fees, real participant data, deployment, or legal compliance claims. Required before any external legal engagement or controlled pilot authorization.
- **Decision date:** `2026-12-25`
- **Decision owner:** `Project Owner`
- **Follow-up implementation tasks:** Remediate `DELETE /me` media/export gaps; incorporate counsel findings into system retention and residency config.

---

### `LEG-002` — Consent and DPA Approval

- **Unique decision ID:** `LEG-002`
- **Decision category:** Legal & Privacy
- **Decision title:** Approve multilingual farmer consent forms and processor/cooperative DPAs
- **Why it matters:** Informed consent (oral/digital/paper fallback) and Data Processing Agreements (DPAs) are legally required before collecting farmer images, GPS coordinates, or farm observations.
- **Available options:**
  1. Counsel-drafted multilingual consent forms (English + Hausa/Yoruba/Igbo/Pidgin matching pilot geography) and signed cooperative/cloud-vendor DPAs.
  2. English-only consent (not recommended for smallholder accessibility/informed consent compliance).
- **Recommended option:** Option 1, finalized with counsel (`LEG-001`) and matched to selected pilot geography (`PILOT-001`).
- **Technical evidence:** [NIGERIA_PILOT_AUTHORIZATION_CHECKLIST.md](./NIGERIA_PILOT_AUTHORIZATION_CHECKLIST.md) (Privacy & Consent gate) and [CONSENT_AND_DPA_ASSESSMENT.md](../phase22/CONSENT_AND_DPA_ASSESSMENT.md) (confirms no individual farmer consent table/capture/withdrawal mechanism exists in code yet; `data_access_grants` covers org-to-org sharing only).
- **Financial implications:** Translation + counsel drafting cost (*bundled or quoted under `LEG-001`*).
- **Security implications:** Documents explicit consent for image storage, human review, future optional model training (separate opt-in), and withdrawal/erasure rights.
- **Operational implications:** Blocks Gate 14 and all farmer onboarding.
- **Risks of delaying the decision:** Pilot cannot legally enroll participants.
- **Required owner approval:** Written sign-off on final consent text, translation accuracy, and DPA templates.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Wire approved consent-version tracking into onboarding UI and backend audit log.

---

### `PILOT-001` — Pilot Geography and Partner Selection

- **Unique decision ID:** `PILOT-001`
- **Decision category:** Pilot Operations
- **Decision title:** Select target Nigerian state/LGA and partner agricultural cooperative (MoU)
- **Why it matters:** Determines agro-ecological crop fit, connectivity profile, local languages, extension officer staffing, and legal MoU requirements. No external partner has been contacted.
- **Available options:**
  1. Single-state, single-cooperative controlled pilot (lowest operational risk; focused logistics).
  2. Multi-state pilot across 2–3 agro-ecological zones (broader validation; higher coordination cost).
- **Recommended option:** Option 1 (one accessible state/LGA aligned with one chosen anchor crop ecosystem and one vetted cooperative partner under signed MoU).
- **Technical evidence:** [NIGERIA_CONTROLLED_PILOT_PLAN.md](../phase18/NIGERIA_CONTROLLED_PILOT_PLAN.md), [NIGERIA_PILOT_AUTHORIZATION_CHECKLIST.md](./NIGERIA_PILOT_AUTHORIZATION_CHECKLIST.md), [NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md](../phase22/NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md), [AI_AND_PILOT_OWNER_DECISION_PACKAGES.md](../phase22/AI_AND_PILOT_OWNER_DECISION_PACKAGES.md).
- **Financial implications:** Field logistics, training stipends, and connectivity support (*requires scoping after state selection*).
- **Security implications:** Partner cooperative admins receive strictly org-scoped RBAC roles (verified org isolation).
- **Operational implications:** Blocks Gate 15 (Cooperative MoU) and drives `LEG-002` language selection.
- **Risks of delaying the decision:** No venue or partner to execute physical-device and field-validation tests.
- **Required owner approval:** Written selection of target geography and authorization to negotiate a cooperative MoU.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Draft non-binding MoU template for legal review; perform connectivity/GPS baseline survey *after* approval.

---

### `PILOT-002` — Pilot Participant Limits

- **Unique decision ID:** `PILOT-002`
- **Decision category:** Pilot Operations
- **Decision title:** Approve hard caps on pilot participants, fields, upload volume, and automatic rollback triggers
- **Why it matters:** Bounding scale caps infrastructure cost, human agronomist review backlog, and potential operational exposure.
- **Available options:**
  1. **Tight controlled cohort:** e.g., ≤ 50 farmers, ≤ 5 extension officers, ≤ 2 agronomists, ≤ 100 fields, capped daily uploads/storage, human-in-the-loop SLA.
  2. Medium cohort: 100–250 farmers (higher review queue and storage cost).
- **Recommended option:** Option 1 (expand only after post-pilot review gates pass).
- **Technical evidence:** [NIGERIA_CONTROLLED_PILOT_PLAN.md](../phase18/NIGERIA_CONTROLLED_PILOT_PLAN.md), [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md), [FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md](../phase22/FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md), [PILOT_MEASUREMENT_FRAMEWORK.md](../phase22/PILOT_MEASUREMENT_FRAMEWORK.md), [PHASE_22_B8_CLOSURE_REPORT.md](../phase22/PHASE_22_B8_CLOSURE_REPORT.md).
- **Financial implications:** Directly bounds pilot cloud storage, weather API calls, and agronomist review hours.
- **Security implications:** Limits blast radius; supports mandatory rollback/pause if error rates, queue lag, or security alerts breach thresholds.
- **Operational implications:** Configures rate-limit quotas, org caps, and staging load-test target sizing (Gate 8).
- **Risks of delaying the decision:** Cannot finalize staging load-test targets or SLA commitments with partner cooperative.
- **Required owner approval:** Written numeric caps (farmers, staff, fields, max upload MB/day, pause/rollback thresholds).
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** Mirror approved limits into staging load test profile and operational dashboard alerts.

---

### `PILOT-003` — Pilot Deployment Authorization

- **Unique decision ID:** `PILOT-003`
- **Decision category:** Pilot Operations
- **Decision title:** Explicit final owner Go/No-Go authorization for controlled pilot deployment
- **Why it matters:** Green CI or finished documentation never authorizes a real-world launch. Pilot launch requires an explicit final owner gate once all 17 hard gates in [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md) are closed.
- **Available options:**
  1. **NO-GO / HOLD** (current mandatory state while gates remain `BLOCKED` or `NOT VERIFIED`).
  2. **GO — AUTHORIZE CONTROLLED PILOT** (eligible *only* when all 17 mandatory hard gates pass).
- **Recommended option:** Option 1 (**HOLD**) until all preceding decisions (`SEC-001`, `INF-001`, `DR-001`, `DR-003`..`DR-005`, `AI-001`, `AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`, `PILOT-002`) and all staging/physical-device/live-provider verifications (`Gates 3, 5, 7, 8, 9, 10`) are `PASS`.
- **Technical evidence:** [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md) (`0 PASS`, `0 CONDITIONAL`, `11 BLOCKED`, `6 NOT VERIFIED`, `0 NOT APPLICABLE`).
- **Financial implications:** Activates live pilot hosting, monitoring, backup, and field-support spend once authorized.
- **Security implications:** Enforces final confirmation that secrets, TLS, non-root containers, backups, and incident contacts are active before exposing real user data.
- **Operational implications:** Triggers deployment runbook, monitoring alerts, and human-in-the-loop onboarding.
- **Risks of delaying the decision:** Delays pilot start — **preferable** to launching with unclosed legal, security, or DR blockers.
- **Required owner approval:** Explicit signed Go/No-Go authorization referencing completed evidence for Gates 1–16.
- **Approval status:** `PENDING_OWNER_DECISION`
- **Decision date:** `PENDING — NOT YET DECIDED`
- **Decision owner:** `PROJECT OWNER (APPROVAL REQUIRED)`
- **Follow-up implementation tasks:** None until Gates 1–16 reach `PASS`.
