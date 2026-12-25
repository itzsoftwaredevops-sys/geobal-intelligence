# Phase 23.1 — Proposed Phase 24 Authorization Request

**Proposed Phase 24 Title:** *Authorized Prerequisite Remediation & Controlled Implementation Planning*
**Package Status:** **`PROPOSED_NOT_AUTHORIZED`** *(Phase 24 has NOT started; zero spend / zero execution authorized.)*
**Date:** `2026-12-25`

> **Hard Gate:** Every track below requires a **separate, explicit Project Owner authorization** before work begins. No vendor price is invented (`COST_NOT_VERIFIED`).

---

## Track A — Security Advisory Reassessment & Verified Remediation Planning (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Monitor `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` for a verified released Pillow patch and prepare reviewed upgrade plan.
- **Existing approved planning scope:** `SEC-001` Option A (security-first operational hold, `\$0`).
- **Additional authorization required:** Dependency lockfile upgrade authorization + remote CI run (only once patched release ships).
- **Proposed files/components:** `services/api/requirements.lock`, `services/cropvision/requirements.lock`, `ml/requirements-train.lock`, SBOMs.
- **Technical / Legal dependencies:** Official PyPI release `>13.0.0` / `LEG-001` awareness.
- **Security implications:** Preserves unwaived audit visibility; eliminates known CVE only after verified upgrade.
- **Resource requirements:** Engineering + CI runner time | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** `pip-audit`, Trivy, `test_pillow_security_controls.py`, full CI | **Rollback:** Revert lockfile PR.
- **Git commit strategy:** Dedicated `security(pillow): ...` commit | **Stop conditions:** Any regression, unverified fork, or missing patch hash.

## Track B — Storage Provider Verification Preparation (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Verify Cloudflare R2 pricing, contractual DPA, S3 compatibility checklist, and local Compose MinIO replacement options.
- **Existing approved planning scope:** `INF-001` Option A (R2-first hybrid planning, `\$0`).
- **Additional authorization required:** Account creation, spend cap, bucket creation, `docker-compose.yml` edit, live smoke test.
- **Proposed files/components:** `docker-compose.yml`, `.env.example`, live smoke script (post-auth only).
- **Technical / Legal dependencies:** `LEG-001` cross-border residency review + `DR-003` retention.
- **Security implications:** Scoped media vs backup tokens, private buckets, TLS, B4.1 redaction.
- **Resource requirements:** Test bucket + ops time | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** 24-item live S3 test + `HeadBucket` + 403 negative test | **Rollback:** Disable bucket creds; retain `local` dev.
- **Git commit strategy:** Dedicated `feat(storage): ...` commit | **Stop conditions:** Residency blocker, unexpected pricing, failed SHA-256 check.

## Track C — Disaster Recovery Architecture Implementation Proposal (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Design/propose `ADR-001` AEAD v2 backup format, off-host upload wiring, `ADR-002` erasure replay CLI, and live PG 16 restore drill matching `DR-001` (`24h`/`4h`).
- **Existing approved planning scope:** `DR-001` Option B + `DR-005` Option A planning (`\$0`).
- **Additional authorization required:** Code edits, backup bucket access, live non-prod restore drill, named `DR-005` personnel roster.
- **Proposed files/components:** `infrastructure/database/backup.sh`, `restore.sh`, `offhost_backup.py`, `least_privilege_roles.sql`.
- **Technical / Legal dependencies:** `INF-001`, `DR-003`, `DR-005`, `LEG-001`.
- **Security implications:** Authenticated encryption, key custody separation, tamper refusal.
- **Resource requirements:** Disposable PG 16 + bucket + 2 operators | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** Timed isolated off-host restore + `least_privilege_roles.sql` + `ADR-002` replay test | **Rollback:** Keep prior `AES-256-CBC` scripts intact until v2 passes.
- **Git commit strategy:** Separate commits per script/ADR | **Stop conditions:** Unverified key recovery or RTO > 4h.

## Track D — Redis Durability & Critical Job Reconciliation Proposal (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Propose pilot Redis AOF/managed persistence config + scheduled PG sweep for stranded `PARTIAL_FAILURE` deletions.
- **Existing approved planning scope:** `DR-004` Option F phased hybrid planning (`\$0`).
- **Additional authorization required:** Config/code changes, `docker-compose.yml` edits, live Redis 7 persistence restart drill.
- **Proposed files/components:** `services/api/app/worker.py`, `privacy.py`, staging Redis manifest.
- **Technical / Legal dependencies:** `DR-001`, `DR-005`.
- **Security implications:** TLS (`rediss://`), auth, `noeviction`, redacted error logs.
- **Resource requirements:** Staging Redis 7 + disk/managed tier | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** `INFO persistence` + restart + mid-job kill + PG sweep test | **Rollback:** Drain/re-enqueue from authoritative PG.
- **Git commit strategy:** Dedicated `feat(redis): ...` commit | **Stop conditions:** Data loss on restart or silent eviction.

## Track E — Legal & Privacy Review Preparation (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Finalize counsel RFP/briefing packet (NDPA 2023, DPIA, Open-Meteo/Copernicus API terms, `LEG-002` consent schema spec).
- **Existing approved planning scope:** `LEG-001` Option B planning (`\$0`).
- **Additional authorization required:** External law-firm outreach, engagement contract, fee cap, DB migration auth (`LEG-002`).
- **Proposed files/components:** Future `consent_records`, `complaints`, age-gate, post-revocation status endpoint (post-counsel only).
- **Technical / Legal dependencies:** `INF-001` target region + `PILOT-001` language set.
- **Security implications:** Minimization, auditability, GDPR/NDPA erasure alignment.
- **Resource requirements:** External privacy counsel + translator | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** Signed counsel memo, DPIA, approved DPAs/notices | **Rollback:** Hold all real farmer onboarding.
- **Git commit strategy:** Separate docs vs future migration commits | **Stop conditions:** Unresolved legal/residency prohibition.

## Track F — Agricultural Expert Engagement Preparation (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Finalize reviewer qualification rubrics, COI/NDA templates, and draft validation worksheets for `AI-004`.
- **Existing approved planning scope:** `AI-004` Option C planning (`\$0`).
- **Additional authorization required:** Expert/academic outreach, contracts, honoraria budget.
- **Proposed files/components:** Validation sheets under `docs/research/` (post-auth).
- **Technical / Legal dependencies:** `AI-001` scope, `LEG-001` NDA/IP terms.
- **Security implications:** Scoped `AGRONOMIST` RBAC + COI independence.
- **Resource requirements:** Certified agronomists / pathologist | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** Verified CVs, COI, signed checklists, kappa score | **Rollback:** Keep `DRAFT_PENDING_NARS_VALIDATION`.
- **Git commit strategy:** Docs-only commit | **Stop conditions:** Missing credential verification or COI conflict.

## Track G — Maize-First Research Taxonomy & Dataset Eligibility Planning (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Refine maize candidate taxonomy, 12-item dataset eligibility checklist, pHash near-dup & CI metric designs (zero downloads/training).
- **Existing approved planning scope:** `AI-001` Option C planning (`\$0`).
- **Additional authorization required:** Dataset downloads (`AI-002`), GPU spend (`AI-003`), code changes for pHash/CIs.
- **Proposed files/components:** `ml/datasets/splitting.py`, `ml/evaluation/metrics.py` (post-auth only).
- **Technical / Legal dependencies:** `AI-004`, `AI-002`, `LEG-001`, `LEG-002`, `INF-001`.
- **Security implications:** Zero `is_simulated=True`, zero unverified mirrors, EXIF/GPS strip.
- **Resource requirements:** Engineering + future compute/storage | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** License audit, zero-leakage manifest, dual-agronomist labels | **Rollback:** Keep `CropVision = NOT_TRAINED`.
- **Git commit strategy:** Dedicated `feat(ml): ...` PRs | **Stop conditions:** Copyright ambiguity or domain-shift failure.

## Track H — Governance & Verification Integration (`PROPOSED_NOT_AUTHORIZED`)
- **Objective:** Reconcile Phase 24 approvals, CI evidence on exact commit SHAs, and update `OWNER_DECISION_REGISTER.md` / `V1_GO_NO_GO_CHECKLIST.md`.
- **Existing approved planning scope:** Local governance consolidation (`\$0`).
- **Additional authorization required:** GitHub push authorization for live remote CI verification.
- **Proposed files/components:** Governance docs only (`docs/`).
- **Technical / Legal dependencies:** Tracks A–G outputs.
- **Security implications:** Preserve unwaived security findings & authorization matrix.
- **Resource requirements:** Engineering + CI runner | **Estimated cost:** `COST_NOT_VERIFIED` | **Budget status:** `NOT_AUTHORIZED`.
- **Verification gates:** Link check, Ruff, MyPy, pytest, `security_audit.py` | **Rollback:** Revert docs commit.
- **Git commit strategy:** Focused `docs(governance): ...` commits | **Stop conditions:** Any approval mismatch or unverified claim.
