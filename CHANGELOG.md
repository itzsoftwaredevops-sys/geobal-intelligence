# Changelog

All notable changes to GEOBAL INTELLIGENCE are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Phase 23.1 — Owner Decision Consolidation & Final Phase 23 Closure (2026-12-25)

#### Added (Governance Consolidation Only — Zero Code Changes, No Version Bump)
- Recorded 8 explicit conditional planning owner decisions (`2026-12-25`, `Project Owner`, `$0 — no spend authorized`, `APPROVE_WITH_CONDITIONS`): `LEG-001=B`, `INF-001=A`, `SEC-001=A` (operational hold — no risk acceptance), `AI-004=C`, `DR-001=B` (`RPO <= 24h`, `RTO <= 4h` design targets), `DR-004=F` (phased hybrid durability), `DR-005=A` (dual-person governance), `AI-001=C` (human-in-the-loop first → maize-first research).
- Preserved 8 remaining pending decisions (`DR-003`, `LEG-002`, `DR-002`, `PILOT-001`, `AI-002`, `AI-003`, `PILOT-002`, `PILOT-003`) and all `16/16` operational blockers **`OPEN`**.
- Created `PHASE_23_OWNER_DECISION_SESSION_RECORD.md`, `PHASE_23_READINESS_REASSESSMENT.md`, `PHASE_23_CLOSURE_REPORT.md`, `PHASE_23_1_PHASE_24_AUTHORIZATION_REQUEST.md`, and supporting reconciliation reports under `docs/phase23/`; appended traceable addenda to all 8 Phase 23 briefs; updated `OWNER_DECISION_REGISTER.md`, `V1_GO_NO_GO_CHECKLIST.md`, and `PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md`.
- `CONTROLLED_PILOT = BLOCKED`, `CONTROLLED_PILOT_AUTHORIZATION = DENIED`, `V1_0_0_GA = NO_GO`, `PHASE_24_IMPLEMENTATION = NOT_AUTHORIZED`.

### Phase 23 — Owner Decision Session Preparation (2026-12-25)

#### Added (Governance Documentation Only — Zero Code Changes)
- Created 17 Phase 23 preparation deliverables under `docs/phase23/` (`PHASE_23_BASELINE_AUDIT.md`, `PHASE_23_EVIDENCE_RECONCILIATION.md`, `PHASE_23_OWNER_DECISION_SESSION_GUIDE.md`, `PHASE_23_DECISION_DEPENDENCY_MATRIX.md`, `PHASE_23_PILOT_BLOCKER_RECONCILIATION.md`, `PHASE_23_CONTROLLED_AUTHORIZATION_MATRIX.md`, `PHASE_23_OWNER_RESPONSE_TEMPLATE.md`, 8 decision briefs for `LEG-001`, `INF-001`, `SEC-001`, `AI-004`, `DR-001`, `DR-004`, `DR-005`, `AI-001`, `PHASE_23_AUTHORIZATION_ACTION_PLAN.md`, and `PHASE_23_PREPARATION_REPORT.md`).
- Intentionally withheld post-deliberation records (`PHASE_23_OWNER_DECISION_SESSION_RECORD.md`, `PHASE_23_READINESS_REASSESSMENT.md`, `PHASE_23_CLOSURE_REPORT.md`) pending explicit owner responses.
- Reconciled Phase 22 B9 blocker counts (`12 + 1 + 2 + 1 = 16`, zero double counting); updated `OWNER_DECISION_REGISTER.md`, `V1_GO_NO_GO_CHECKLIST.md`, and `PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md` (`16/16` `PENDING_OWNER_DECISION`, `17/17` permissions `NOT_AUTHORIZED`, `PILOT = BLOCKED`, `v1.0.0 GA = NO-GO`). No application version bump.

### Phase 22 Track B9 — Owner Decision Readiness & Prerequisite Evidence Closure (2026-12-25)

#### Added (Documentation & Governance Only)
- Created 10 Phase 22 Track B9 deliverables under `docs/phase22/` reconciling all 16 owner decisions with full 15-field decision packages, proposed `INF-001` weighted comparison model, `DR-001`–`DR-005` / `AI-001`–`AI-004` / `LEG-001`–`LEG-002` / `PILOT-001`–`PILOT-003` specs, non-linear Mermaid dependency graph, and executive readiness dashboard (`PHASE_22_B9_EVIDENCE_RECONCILIATION.md`, `SEC_001_PILLOW_OWNER_DECISION_PACKAGE.md`, `INF_001_STORAGE_PROVIDER_DECISION_PACKAGE.md`, `DR_001_TO_DR_005_OWNER_DECISION_PACKAGES.md`, `AI_001_TO_AI_004_OWNER_DECISION_PACKAGES.md`, `LEG_001_LEG_002_LEGAL_PRIVACY_REVIEW_PACKAGE.md`, `PILOT_001_TO_PILOT_003_AUTHORIZATION_PACKAGES.md`, `PHASE_22_B9_DECISION_DEPENDENCY_GRAPH.md`, `PHASE_22_B9_OWNER_DECISION_DASHBOARD.md`, `PHASE_22_B9_CLOSURE_REPORT.md`).
- Updated `OWNER_DECISION_REGISTER.md`, `V1_GO_NO_GO_CHECKLIST.md`, and `PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md` (zero source/infra/lockfile edits; all 16 owner decisions remain `PENDING_OWNER_DECISION`, `PILOT = BLOCKED`, `CONTROLLED PILOT AUTHORIZATION = DENIED`, `v1.0.0 GA = NO-GO`).

### Phase 22 Track B8 — Agricultural Expert Validation & Controlled Pilot Design (2026-12-25)

#### Added & Hardened
- Added backward-compatible `weighted_f1` and `balanced_accuracy` fields to `EvaluationReport` in `ml/evaluation/metrics.py` (`compute_classification_metrics`).
- Added optional `content_sha256` field to `SampleRecord` and cross-split exact duplicate-hash leakage rejection to `SplitManifest.assert_zero_leakage()` in `ml/datasets/splitting.py`.
- Added 2 synthetic regression tests in `services/api/tests/test_ml_pipeline.py` verifying minority-class imbalance detection and cross-group SHA-256 leakage rejection.
- Created 9 Phase 22 Track B8 deliverables under `docs/phase22/` (`AGRICULTURAL_VALIDATION_FRAMEWORK.md`, `INITIAL_CROP_AND_DISEASE_SCOPE.md`, `DATASET_PROVENANCE_AND_LICENSING_ASSESSMENT.md`, `INDEPENDENT_MODEL_EVALUATION_PROTOCOL.md`, `NIGERIAN_PILOT_GEOGRAPHY_ASSESSMENT.md`, `FARMER_SAFEGUARDS_AND_PILOT_DESIGN.md`, `PILOT_MEASUREMENT_FRAMEWORK.md`, `AI_AND_PILOT_OWNER_DECISION_PACKAGES.md`, `PHASE_22_B8_CLOSURE_REPORT.md`) and updated governance records (keeping all 16 owner decisions `PENDING_OWNER_DECISION`, `PILOT = BLOCKED`, `CONTROLLED PILOT AUTHORIZATION = DENIED`, `v1.0.0 GA = NO-GO`).

### Phase 22 Track B7 — Privacy Deletion, Data Export, Erasure Reconciliation & Legal Validation (2026-12-25)

#### Fixed & Added
- Guarded `queue.enqueue()` in `services/api/app/services/privacy.py` (`process_account_deletion`) so a Redis outage during `PARTIAL_FAILURE` retry scheduling logs `privacy_deletion_enqueue_failed` instead of turning HTTP `202` into HTTP `500` over committed PostgreSQL deletion state.
- Added `Cache-Control: no-store` header on `GET /api/v1/users/me/export` in `services/api/app/api/users.py` to prevent browser/proxy caching of personal data exports.
- Added `services/api/tests/test_privacy_security_and_erasure.py` covering security scenarios `A`–`O` with synthetic accounts/organizations.
- Created 9 Phase 22 Track B7 deliverables under `docs/phase22/` (`PRIVACY_DATA_INVENTORY.md`, `PRIVACY_EXPORT_ASSESSMENT.md`, `PRIVACY_DELETION_ASSESSMENT.md`, `ERASURE_RECONCILIATION_ASSESSMENT.md`, `ADR_002_POST_RESTORE_ERASURE_REPLAY.md`, `PRIVACY_LEGAL_REVIEW_PACKAGE.md`, `CONSENT_AND_DPA_ASSESSMENT.md`, `PRIVACY_THREAT_MODEL.md`, `PHASE_22_B7_CLOSURE_REPORT.md`) and updated governance records (keeping all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22 Track B6 — Disaster Recovery, Backup/Restore Assurance & Operational Readiness (2026-12-25)

#### Fixed & Added
- Fixed `infrastructure/database/backup.sh` `.meta.json` manifest contract mismatch with `OffHostBackupCoordinator` by adding `"encryption_algorithm": "aes-256-cbc-pbkdf2-sha256"` (preserving existing cipher, key handling, `"off_host_uploaded": false`, and `"restore_verified": false`).
- Added deterministic DR readiness & tabletop test suite `services/api/tests/test_dr_readiness_and_tabletop.py` covering manifest parity, `DR-EX-02`–`DR-EX-08` & `DR-EX-11`, synthetic SQLite parity drill, and `least_privilege_roles.sql` PostGIS exclusion invariants.
- Created 8 Phase 22 Track B6 deliverables under `docs/phase22/` (`DR_ASSESSMENT.md`, `RECOVERY_DEPENDENCY_GRAPH.md`, `RECOVERY_RUNBOOKS.md`, `DR_TABLETOP_SCENARIOS.md`, `DR_RPO_RTO_OWNER_DECISIONS.md`, `BACKUP_RETENTION_ASSESSMENT.md`, `DATABASE_RECOVERY_ROLE_ASSESSMENT.md`, `PHASE_22_B6_CLOSURE_REPORT.md`) and updated governance records (keeping all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22 Track B5 — Redis Durability, Queue Observability & Worker Reliability (2026-12-25)

#### Added & Hardened
- Added `QueueAgeInspection`, `MAX_JOB_PAYLOAD_BYTES` (`256 KiB`), and O(1) non-destructive `inspect_oldest_queued_age()` in `services/api/app/adapters/queue.py`, distinguishing `empty`, `ok`, `future_clamped`, `malformed`, `missing_timestamp`, `invalid_timestamp`, and `unavailable` without fabricating current timestamps or zeros.
- Updated `MetricsRegistry` (`services/api/app/core/observability.py`) to accept `float | None` for `geobal_worker_oldest_queued_job_age_seconds` and render Prometheus `NaN` when unknown/unavailable.
- Separated handler execution from `ACK` execution in `WorkerRunner.process_one()` (`services/api/app/worker.py`) so Redis `ACK` failures record `ack_failed` / `ACK_FAILED` and leave succeeded work in `processing` for recovery rather than falsely retrying/DLQ-ing or reporting `"completed"`; guarded `refresh_observability()` against transient `RedisError`/`OSError`/`TimeoutError`; redacted stored worker errors via `redact_presigned_urls()`.
- Extended `redact_presigned_urls()` (`services/api/app/core/logging.py`) to scrub `redis://`, `rediss://`, and `postgresql*://` URI credentials; changed `RedisCacheAdapter.health_check()` (`services/api/app/adapters/cache.py`) to emit `type(exc).__name__` instead of raw `str(exc)`.
- Added deterministic command-faithful fake-Redis contract suite (`services/api/tests/test_redis_durability_and_observability.py`), enhanced CI live Redis 7 test (`services/api/tests/test_redis_worker_reliability.py`), created 5 reports under `docs/phase22/PHASE_22_B5_*.md`, and reconciled governance records (keeping `DR-004` and all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22 Track B4.1 — Storage Presigned URL Redaction & Health-Check Semantics (2026-12-24)

#### Security & Fixed
- Added centralized case-insensitive `redact_presigned_urls()` and `ensure_safe_http_client_logging()` in `services/api/app/core/logging.py`, raising `httpx`/`httpcore` loggers to `WARNING`, scrubbing query parameters (raw and `%3D`/`%26` encoded), `Authorization` headers, and `AKIA`/`ASIA` key IDs in structured JSON messages/fields/tracebacks, and reusing it from `services/api/app/services/offhost_backup.py`.
- Replaced `S3ObjectStorageAdapter.health_check()`'s `HEAD /{bucket}/healthprobe` `404`-as-`HEALTHY` behavior with standard S3 `HeadBucket` (`HEAD /{bucket}` / virtual `HEAD /`), extending `ComponentHealth` with backward-compatible optional `endpoint_available`, `bucket_ready`, and `reason` fields so missing buckets return `UNAVAILABLE` (`endpoint_available=True, bucket_ready=False, reason="bucket_not_found"`) while missing objects do not mark valid buckets unhealthy.
- Updated loopback S3 mock handlers for `HeadBucket` and added `services/api/tests/test_storage_logging_and_health_remediation.py` plus 4 reports under `docs/phase22/PHASE_22_B4_1_*.md` and dated addenda across governance docs (keeping all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22 Track B4 — Storage Provider & Off-Host Backup Architecture (2026-12-24)

#### Added
- Pure-Python 7-state off-host backup verification state machine (`services/api/app/services/offhost_backup.py`) with `BackupLifecycleState`, `OffHostBackupCoordinator`, `redact_storage_secrets()`, single/multipart upload with automatic abort cleanup, remote metadata/manifest/SHA-256 verification, isolated restore-verifier callback gating, and retention boundary pruning.
- Loopback SigV4 S3 compatibility contract suite (24 items) and off-host backup integrity/recovery suite (16 scenarios) in `services/api/tests/test_storage_compatibility_and_offhost_backup.py` (in-process mock only; real cloud providers remain `NOT VERIFIED`).
- 7 Phase 22 Track B4 reports and `INF-001` owner decision package under `docs/phase22/` (`PHASE_22_B4_*`).

#### Changed
- Safely extended `services/api/app/adapters/storage.py` (zero new dependencies, 100% backward-compatible): enforced `validate_bucket_name()` for both `path` and `virtual` styles, added `head_object()`, validated optional `x-amz-meta-*` headers, optional `expected_sha256` download digest verification, opt-in `max_retries` transient backoff, and pure-Python SigV4 multipart upload methods (`create_multipart_upload`, `upload_part`, `complete_multipart_upload`, `abort_multipart_upload`).
- Updated `INF-001` evidence in `docs/phase19/OWNER_DECISION_REGISTER.md`, `docs/phase22/PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md`, and `docs/releases/V1_GO_NO_GO_CHECKLIST.md` (preserving `docker-compose.yml` untouched, all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22 Track B3 — Pillow Security Advisory Disposition & SEC-001 Preparation (2026-12-24)

#### Security & Hardening
- Promoted `Image.DecompressionBombWarning` to error inside `services/api/app/services/media.py` and `ml/inference/quality.py` so decompression-bomb warnings are deterministically rejected.
- Updated `services/cropvision/app/main.py` `/v1/infer` to read `10 MiB + 1` bytes and return HTTP `413` instead of silently truncating oversized uploads.
- Added targeted security regression suite `services/api/tests/test_pillow_security_controls.py` (6 tests covering unsupported/malformed formats, dimension/pixel limits, bomb warning/error, format mismatch, CropVision `413`, pre-storage rejection, error redaction, and `PY_PIL_IMAGEMATH` audit detection).

#### Documentation & Governance
- Re-verified `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` live (`2026-12-24T14:09:00Z`): still unfixed upstream in `pillow==13.0.0` (PR `#10641` merged `2026-11-27`, unreleased). Created 6 reports under `docs/phase22/` (`PHASE_22_B3_*`, `PILLOW_ADVISORY_MONITORING_RUNBOOK.md`) and updated `SEC-001` technical evidence in `docs/phase19/OWNER_DECISION_REGISTER.md` (keeping `SEC-001` and all 16 owner decisions `PENDING_OWNER_DECISION`, Pilot `BLOCKED`, `v1.0.0 GA` `NO-GO`).

### Phase 22.1 — CI Evidence Reconciliation & Track B Planning (2026-12-24)

#### Documentation
- Reconciled GitHub Actions Run `#34` (`51591942311`) on verified commit `3e008c63d9b87b146cb19433eb7a68843d48a708` (`6/6 PASS`: Backend `159459203257`, Frontend `159459203667`, Backup/Restore `159459203741`, Live Redis 7 `159459203752`, Migration Lifecycle `159459203800`, Supply-Chain `159459203909`), recording exact Node 24 action SHAs and confirming `0` Node.js 20 deprecation warnings.
- Added `docs/phase22/PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md` documenting honest live Redis `lindex` peek & supply-chain advisory limitations alongside a read-only Phase 22 Track B engineering assessment (`B1`–`B8`). All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`; Controlled Pilot remains `BLOCKED`; `v1.0.0 GA` remains `NO-GO`.

### Phase 22 Track A — Zero-Spend Production Readiness Engineering (2026-12-24)

#### Added
- **P22-A (Cryptography ADR — Docs Only):** `docs/phase22/ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md`, `KEY_MANAGEMENT_DECISION_MATRIX.md`, and `CRYPTOGRAPHY_THREAT_MODEL.md` evaluating AES-256-GCM, ChaCha20-Poly1305/`age`, legacy AES-256-CBC, Encrypt-then-MAC, envelope DEK/KEK encryption, and optional cloud KMS without altering current backup cipher implementation.
- **P22-B (Worker Observability):** Low-cardinality Prometheus metrics (`geobal_worker_heartbeat_timestamp_seconds`, `geobal_worker_queue_depth`, `geobal_worker_oldest_queued_job_age_seconds`, `geobal_worker_active_processing`, `geobal_worker_dlq_depth`, `geobal_worker_recoveries_total`, `geobal_worker_job_failures_total`, `geobal_worker_job_duration_seconds`) across `queue.py`, `observability.py`, `worker.py`, and `/metrics` refresh in `main.py`, plus `test_worker_observability_and_ci.py` and 3 docs.
- **P22-C (PostgreSQL Least-Privilege Roles):** Parameterized, credential-free template `infrastructure/database/templates/least_privilege_roles.sql` (6-role separation, PostGIS `spatial_ref_sys`, post-`--no-owner --no-acl` reassign snippet, validation queries), `test_pg_role_template_security.py`, and 2 docs.
- **P22-D (Mock-Safe Provider Contracts):** 7 deterministic JSON fixtures under `tests/fixtures/providers/`, network-isolated contract test suite `test_provider_contracts_mock_safe.py` (15/15 scenarios), and 2 docs (`125 passed, 1 skipped` total backend suite).

#### Changed
- **P22-B (CI Node 24 Modernization):** Upgraded verified Node 24 GitHub Actions in `.github/workflows/ci.yml` (`actions/checkout@v7`, `actions/setup-python@v7`, `actions/setup-node@v7`, `pnpm/action-setup@v6`, `actions/upload-artifact@v7`) while preserving all 6 independent required jobs and zero `continue-on-error` masking.
- **P22-D (Input Validation):** Added pre-flight finite WGS84 coordinate, bbox, `forecast_days`, `end_date >= start_date`, and `max_cloud_cover_pct` validation inside `OpenMeteoWeatherAdapter`, `SecondaryHttpWeatherAdapter`, `CopernicusSentinel2Adapter`, and `FaoWaporAdapter` before any outbound request.

### Phase 21.3.2 — CI Evidence Reconciliation & Release Governance Record (2026-12-24)

#### Documentation
- Reconciled GitHub Actions Run `#32` (`51574741109`) on verified commit `dad3916ccd762dea51bffd603f6ce112cd65c941` (`6/6 PASS`: Migration Lifecycle `159401829572`, Backend `159401830058`, Supply-Chain `159401830137`, Live Redis 7 `159401830153`, Encrypted Backup/Restore Drill `159401830185`, Frontend `159401830230`) across Phase 21.3/21.3.1 reports, `docs/releases/V1_GO_NO_GO_CHECKLIST.md`, and new `docs/phase21_3_2/PHASE_21_3_2_CLOSURE_AND_PHASE_22_ASSESSMENT.md`.
- Recorded exact PostgreSQL 16 versions (`pg_dump`/`pg_restore`/`psql` `16.16`, server `16.4`, `server_version_num: 160004`, native PGDG install, no Docker fallback required), encrypted artifact manifest (`127536` bytes, `off_host_uploaded: false`, `restore_seconds=1`, `fk_join=1`, `gist_indexes=8`, `src_unchanged=true`), and explicit diagnostic qualification that PostGIS was `unavailable` in the administrative `postgres` database and verified post-restore in the target database.
- Added 10-finding read-only Phase 22 reliability/governance assessment (`P22-01`–`P22-10`) and proposed Track A / Track B roadmap. All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`; Controlled Pilot remains `BLOCKED`; `v1.0.0 GA` remains `NO-GO`.

### Phase 21.3.1 — PGDG Non-Interactive Key Import Fix & PG 16 Fallback Hardening (2026-12-24)

#### Fixed
- Resolved CI Run `51567424989` `backup-restore-drill` failure (`gpg: cannot open '/dev/tty'`, `curl: (23)`, exit `2`) by replacing the interactive `curl | sudo gpg --dearmor -o` pipeline with dedicated non-interactive installer `infrastructure/database/install_pg16_clients.sh` (temp `0600` key download, non-empty check, `gpg --batch --yes --no-tty --dearmor --output`, atomic `0644` keyring install + `-s`/`-r` checks, immediate temp key deletion, intact `[signed-by=...]` APT verification, verified `postgis/postgis:16-3.4` Docker wrapper fallback, and explicit refusal of PG 17+ clients or missing Docker).

#### Added
- 3 regression tests in `services/api/tests/test_pg_backup_compatibility.py` covering non-interactive GPG/APT security invariants, live mocked PGDG-failure-to-Docker-fallback with `PGPASSWORD` env forwarding & non-leakage, and PG 17 rejection / missing-Docker explicit failure (`116 passed, 1 skipped` full backend suite).
- 8 Phase 21.3.1 reports under `docs/phase21_3_1/` (verdict `B — CONDITIONALLY VERIFIED`).

### Phase 21.3 — PostgreSQL 16 Client/Server Compatibility & Backup Hardening (2026-12-24)

#### Fixed
- Diagnosed CI Run `51562208726` `backup-restore-drill` failure (`ERROR: unrecognized configuration parameter "transaction_timeout"`): `ubuntu-26.04` runner preinstalled a newer PostgreSQL client (`>= 17`), causing the unpinned `if ! command -v pg_dump` check to skip installing PostgreSQL 16 clients against `postgis/postgis:16-3.4` (`PostgreSQL 16.4`).
- Pinned PostgreSQL 16 client utilities in `.github/workflows/ci.yml` (`backup-restore-drill` job) via official PGDG `postgresql-client-16` (`/usr/lib/postgresql/16/bin` prepended to `GITHUB_PATH`) with a deterministic `postgis/postgis:16-3.4` container-wrapper fallback, plus explicit `check_pg_compat.py --expected-major 16` pre-flight verification.

#### Added
- Pure-stdlib PostgreSQL client/server major-version compatibility verifier (`services/api/scripts/check_pg_compat.py`) with URI credential redaction and missing-binary/mismatch refusal.
- Workstream G regression test suite (`services/api/tests/test_pg_backup_compatibility.py`, 7 tests covering version mismatch, missing tools, secret redaction, mandatory encryption live `bash` check, non-suppression, and 6-job CI invariants).
- 9 Phase 21.3 reports under `docs/phase21_3/` (verdict `B — CONDITIONALLY VERIFIED`).

#### Changed
- `infrastructure/database/backup.sh`: enforced mandatory encryption (exit `2`, plaintext fallback removed), pre-dump client/server major-version check, `--no-owner --no-acl` policy documentation, and `pg_dump_version`/`server_version` metadata fields.
- `infrastructure/database/restore.sh`: added pre-restore `pg_restore` major-version check against target server and `PG_BIN_DIR` support while preserving strict checksum-before-decrypt ordering and `--exit-on-error` with zero error suppression.
- `infrastructure/database/run_backup_restore_drill.sh`: expanded to cover D1–D34 assertions (version prints, `NO_KEY_EXIT == 2`, `.meta.json` PG 16 fields, 6-table FK join, source-DB immutability, plaintext cleanup, key non-leakage).

### Phase 21.2 — Backup Drill Execution Fix, Live Redis Isolation & CI Closure (2026-12-23)

#### Fixed
- Resolved CI Run `51393951591` exit `126` (`Permission denied`) by invoking `bash "${BACKUP_SCRIPT}"` and `bash "${RESTORE_SCRIPT}"` explicitly inside `infrastructure/database/run_backup_restore_drill.sh` (scripts tracked as `100644`), and strengthened parity checks (`.meta.json` assertions, PK-set parity on all 6 seeded tables, `fields.boundary` SRID/WKT check).
- Split monolithic `backend` CI job into 4 independent required jobs in `.github/workflows/ci.yml` (`backend-static-and-unit`, `postgres-migrations`, `backup-restore-drill`, `redis-worker-reliability` — 6 total independent jobs with `timeout-minutes` and zero `continue-on-error` masking) so live Redis tests run independently of backup drill outcomes.
- Expanded `test_redis_worker_reliability.py` to cover C1–C18 (including C17 Redis connection failure without credential leakage) and added CI structural & `bash`-invocation regression tests in `test_observability_and_drill_harness.py` (`106 passed, 1 skipped`).
- Preserved live `PASS` migration evidence from CI Run `51393951591` inside `docs/phase21/POSTGRESQL_MIGRATION_COMPATIBILITY_REPORT.md` and added 7 reports under `docs/phase21_2/`.

### Phase 21.1 — CI Failure Correction & Historical PG Migration Verification (2026-12-23)

#### Fixed
- Diagnosed CI Run `51390378121` failure (`verify_pg_migration_lifecycle.py:267`): PostGIS-owned `spatial_ref_sys` caused raw table count `41 != 40`. Partitioned application tables from extension-owned relations (`POSTGIS_EXTENSION_TABLES` + dynamic `pg_depend` `deptype='e'`) and replaced integer-count checks with exact expected application table-set assertions (`EXPECTED_0001_APP_TABLES` / `EXPECTED_0002_APP_TABLES`).
- Preserved verbatim historical `0001` migration from commit `06d2184` (`services/api/tests/fixtures/historical_0001_06d2184.py`, SHA-256 verified) and executed it inside an isolated temp Alembic directory for true `0001 -> 0002 -> 0001 -> 0002` verification plus 8-entity FK join integrity check.
- Fixed two lurking bugs in `infrastructure/database/run_backup_restore_drill.sh` (using `postgresql+psycopg://` for Alembic and rewriting `${TAMPERED}.sha256` to reference `${TAMPERED}`), adding empty-DB and `DST_GIST == 8` checks.
- Added 3 regression tests in `test_observability_and_drill_harness.py` (`105 passed, 1 skipped` total) and `docs/phase21/PHASE_21_1_CLOSURE_REPORT.md`.

### Phase 21 — Live DB Compatibility, DR Drill & Reliability Verification (2026-12-23)

#### Added
- Live disposable PostgreSQL/PostGIS migration lifecycle verifier (`services/api/scripts/verify_pg_migration_lifecycle.py`: separate historical populated `0001 -> 0002 -> 0001 -> 0002` + fresh install) and encrypted backup/restore drill script (`infrastructure/database/run_backup_restore_drill.sh`), both wired into `.github/workflows/ci.yml` `backend` job alongside `GEOBAL_LIVE_REDIS_URL`.
- 3 new reliability test suites (`102 passed, 1 skipped` total): `test_object_storage_verification.py` (loopback SigV4 S3 server covering D1–D18), `test_redis_worker_reliability.py` (C1–C15 + live Redis CI test), and `test_observability_and_drill_harness.py`.
- Prometheus counters `geobal_storage_errors_total` and `geobal_dependency_health_failures_total` plus structured redacted failure logs in `health.py` and `storage.py`.
- 9 Phase 21 reports under `docs/phase21/` (verdict `B — CONDITIONALLY VERIFIED`).

#### Changed
- `infrastructure/database/backup.sh` now records `schema_version` (`alembic_version`) in `<artifact>.meta.json`.
- `S3ObjectStorageAdapter` (`put_bytes`, `get_bytes`, `delete`) now logs redacted error types and raises sanitized `OSError` messages without presigned URLs or credentials.

### Phase 20.1 — Migration Compatibility & Pre-CI Audit (2026-12-23)

#### Fixed
- Replaced `_PHASE20_TABLES` denylist in `services/api/alembic/versions/20261222_0001_initial_geobal_schema.py` with frozen `_INITIAL_40_TABLES` allowlist so future migrations (`0003+`) never require modifying `0001`.
- Purged user-owned `idempotency_records` rows during `DELETE /api/v1/users/me` (`services/api/app/services/privacy.py`) to eliminate up to 24h cached JSON PII/GPS retention, reporting `idempotency_records_deleted` in `retention_summary`.

#### Added
- Populated `0001 -> 0002 -> 0001 -> 0002` migration compatibility test and incremental PostgreSQL offline DDL test (`services/api/tests/test_migrations.py`, `97 passed` total), plus `IdempotencyRecord` erasure assertion in `test_privacy_export_and_deletion.py`.
- 9 audit documents under `docs/phase20_1/` (verdict `B — CONDITIONALLY VERIFIED`).

### Phase 20 — Critical Engineering Remediation & Reliability Hardening (2026-12-23)

#### Added
- Alembic migration `20261223_0002_phase20_privacy_and_idempotency.py` adding `account_deletion_requests` and `idempotency_records` (preserving `20261222_0001` as the original 40 tables).
- Privacy service (`services/api/app/services/privacy.py`): bounded paginated `GET /api/v1/users/me/export` (`export_schema_version = "2.0"`) including farms, fields, observations, crop image metadata (no `object_key`/URLs), advisory sessions, and audits; durable `DELETE /api/v1/users/me` workflow with immediate session revocation, `PENDING_DELETION` lockout, DB PII scrubbing, shared-farm retention policy, object-storage cleanup with retry, and honest `PARTIAL_FAILURE` (`202`) reporting.
- Authoritative DB-backed server-side idempotency (`services/api/app/services/idempotency.py`) wired onto `POST /api/v1/farms/`, `POST /api/v1/fields/`, `POST /api/v1/crop-health/observations`, `POST /api/v1/crop-health/observations/{obs_id}/images`, and `POST /api/v1/advisor/sessions`.
- Reliable worker processing (`services/api/app/adapters/queue.py`, `services/api/app/worker.py`) with atomic Redis `BLMOVE` processing list, explicit `ACK`/`NACK`/release, abandoned-job recovery, malformed payload quarantine, bounded exponential backoff, `SIGTERM` graceful shutdown, and bounded DLQ operations CLI (`services/api/app/cli_dlq.py`, `1..100`).
- Recursive sensitive-field log redaction (`sanitize_log_fields`) and 5 new Prometheus metric families in `MetricsRegistry`.
- 4 new regression test suites (`95 passed` total, Ruff `0`, MyPy `0`, static security audit `220 files, 0 findings`, `bash -n` `0`) and 10 governance/technical docs under `docs/phase20/`.

#### Fixed
- `S3ObjectStorageAdapter.health_check()` now uses safe probe key `"healthprobe"` (fixing leading-dot rejection bug) and redacts `httpx.HTTPError` messages so presigned URLs/signatures never leak into `/health/ready`.
- Added `S3_ADDRESSING_STYLE=path|virtual` and `S3_VERIFY_TLS` enforcement (rejecting `http://` and disabled TLS in staging/production).
- Hardened `infrastructure/database/backup.sh` and `restore.sh` (`umask 077`, `mktemp -d` + `trap`, password stripped from CLI argv via `PGPASSWORD`, `pg_restore --list`, optional external OpenSSL AES-256-CBC encryption, `.meta.json` manifest).

### Phase 19 — Owner Decisions & Pilot Authorization Gate (2026-12-23)

#### Added
- Owner decision register, authorization matrices, and engineering preparedness audit under `docs/phase19/`:
  - `OWNER_DECISION_REGISTER.md` (`16` unique Decision IDs: `SEC-001`, `INF-001`, `DR-001`..`DR-005`, `AI-001`..`AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`..`PILOT-003` — `0` approved, `16` `PENDING_OWNER_DECISION`; includes unsigned `SEC-001` Pillow risk acceptance record)
  - `OWNER_DECISION_SUMMARY.md` (concise executive summary of verified baseline, pending decisions, recommendations, cost assumptions, and blockers)
  - `INFRASTRUCTURE_DECISION_MATRIX.md` (16-criterion storage comparison across Cloudflare R2, Managed AWS S3, RustFS, and MinIO AIStor; verified adapter facts vs live-quotation cost notes)
  - `DISASTER_RECOVERY_AUTHORIZATION.md` (12-item DR verification matrix separating passed vs documented vs staging-required vs owner-approved; never conflates SQLite drill with PostgreSQL readiness)
  - `AI_DATASET_AND_VALIDATION_AUTHORIZATION.md` (8-engine status table, Maize/Rice/Sorghum proposed classes, licensing/provenance/consent/SOP/anti-leakage/shadow/rollback checklists)
  - `NIGERIA_PILOT_AUTHORIZATION_CHECKLIST.md` (13 role/operational gates, 10 physical Android Chrome `360×740` checks, 9 field validation metrics; strictly human-in-the-loop)
  - `PILOT_AUTHORIZATION_MATRIX.md` (17 mandatory hard gates: `0 PASS`, `0 CONDITIONAL`, `11 BLOCKED`, `6 NOT VERIFIED`, `0 NOT APPLICABLE` — Controlled Pilot `BLOCKED`, `v1.0.0 GA` = `NO-GO`)
  - `PHASE_19_ENGINEERING_AUDIT.md` (15-area read-only codebase preparedness audit identifying concrete gaps including `DELETE /me` media cleanup, server-side `Idempotency-Key` dedup, worker `SIGTERM`/DLQ replay, and `S3_ADDRESSING_STYLE` toggle)
  - `PHASE_19_CLOSURE_REPORT.md` (formal 19-section closure report, verdict `B — CONDITIONALLY VERIFIED`)

### Phase 18 — Production Blocker Resolution & Pilot Readiness (2026-12-23)

#### Added
- Decision, readiness, and pilot-governance packages under `docs/phase18/`:
  - `PILLOW_SECURITY_CLOSURE_ASSESSMENT.md` (live recheck: `GHSA-rr9w-vmjp-9cg9` unfixed in `pillow==13.0.0`; full entry-point audit)
  - `OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md` (recommended R2 / AWS S3 vs RustFS; no unapproved adoption)
  - `DISASTER_RECOVERY_DECISION_PACKAGE.md` (3 proposed profiles: Development, Controlled Pilot, Production — `OWNER APPROVAL REQUIRED`)
  - `AI_PILOT_READINESS_PLAN.md` (8-engine re-audit + Maize/Rice/Sorghum narrow pilot strategy; distinguishes CI `ML_CPU_SMOKE_OK` from trained models)
  - `NIGERIA_CONTROLLED_PILOT_PLAN.md` (plan-only, 12-pillar operational evaluation, human-in-the-loop launch gates)
  - `PHASE_18_PRODUCTION_READINESS_MATRIX.md` (16 domains: `4 PASS`, `4 CONDITIONAL`, `2 BLOCKED`, `6 NOT VERIFIED`)
  - `PHASE_18_CLOSURE_REPORT.md`

#### Changed
- Updated `docs/releases/V1_GO_NO_GO_CHECKLIST.md` referencing CI Run `51298881353` (`abbb40c`), promoting **ML environment** to `VERIFIED` (`ML_CPU_SMOKE_OK`) while keeping **AI governance** `NOT VERIFIED` and **`v1.0.0 GA` = `NO-GO`**.

### Phase 17.2 — Production Readiness, Residual Risk Elimination & Release Governance (2026-12-23)

#### Added
- Full Phase 17.2 governance, risk-acceptance, DR, storage, and AI-readiness documentation under `docs/phase17_2/`:
  - `PILLOW_RISK_ACCEPTANCE.md` (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` formal unfixed risk record, mitigations, reassessment triggers)
  - `OBJECT_STORAGE_EVALUATION.md` (16-criterion matrix across Cloudflare R2, AWS S3, RustFS, Garage, MinIO AIStor; no unapproved provider adoption)
  - `DISASTER_RECOVERY_PLAN.md`, `BACKUP_RESTORE_RUNBOOK.md`, `DISASTER_RECOVERY_TEST_MATRIX.md` (flags Redis persistence disabled & RPO/RTO as `OWNER DECISION REQUIRED`)
  - `AI_MODEL_READINESS_MATRIX.md`, `DATASET_GOVERNANCE_POLICY.md`, `AGRONOMIC_EXPERT_VALIDATION_PROTOCOL.md` (all 8 engines honestly classified `NOT TRAINED` / `NOT VALIDATED` / `NOT PRODUCTION READY`)
  - `PHASE_17_2_CLOSURE_REPORT.md`
- Added Python 3.12 Linux ML CPU lock installation, import, zero-CUDA, matmul, ONNX Runtime, and scikit-learn smoke-test step to `.github/workflows/ci.yml` (`supply-chain-security` job).

#### Changed
- Aligned Trivy scanning binary version (`version: v0.77.0`) across all three `aquasecurity/trivy-action@v0.36.0` steps in `.github/workflows/ci.yml` to match `aquasec/trivy:0.77.0` container SBOM generation, and removed redundant `--no-deps` flag from `pip-audit --require-hashes` commands.
- Updated `docs/releases/V1_GO_NO_GO_CHECKLIST.md` with the 16-domain Final Evidence Matrix referencing CI Run `51293605650` (`7db8237`); `v1.0.0 GA` remains **`NO-GO`**.

### Phase 17.1 — Supply-Chain Verification & Security Closure (2026-12-23)

#### Security
- Compiled SHA-256 hash-pinned Python 3.12 Linux (`x86_64-unknown-linux-gnu`) lockfiles using `uv 0.14.0` for all four Python environments: `services/api/requirements.lock` (`39`), `services/cropvision/requirements.lock` (`19`), `infrastructure/docker/requirements-geo.lock` (`15`, new), and `ml/requirements-train.lock` (`98`, new, CPU-only `torch==2.16.0+cpu` / `torchvision==0.29.2+cpu`, zero CUDA packages).
- Generated CycloneDX 1.6 JSON SBOMs with hashes for all four environments (`docs/security/sbom/{api,cropvision,geo,ml-train}-python-sbom.cdx.json`) and audited all `171` normalized entries via `pip-audit` and OSV (`0` fixable vulnerabilities; `requirements-geo.lock` clean with zero ignores).
- Hardened `ml/inference/quality.py` (`Image.MAX_IMAGE_PIXELS = 25_000_000` and strict JPEG/PNG/WebP magic-byte filtering before `Image.open()`), added `PY_PIL_IMAGEMATH` check to `scripts/security_audit.py`, and added TIFF/`ImageMath` regression tests in `services/api/tests/test_observations_and_uploads.py` (`82` pytest passed).
- Enforced `--require-hashes` in all three Dockerfiles and CI backend install; fixed invalid `aquasecurity/trivy-action@0.30.0` (from CI run `51267581843`) to `v0.36.0`, updated Hadolint to `v3.5.0`, pinned `aquasec/trivy:0.77.0` digest, and added 4-lockfile audit/SBOM, `docker compose config -q`, and Linux native import checks.
- Added `docs/security/PHASE_17_1_VERIFICATION_CLOSURE.md` including the MinIO vs RustFS/Garage/Managed S3 decision matrix; updated `DEPENDENCY_SECURITY_REMEDIATION_REPORT.md`, `PHASE_17_PYTHON_CONTAINER_SUPPLY_CHAIN.md`, and `V1_GO_NO_GO_CHECKLIST.md`.

### Phase 17 — Python & Container Supply-Chain Security Hardening (2026-12-23)

#### Security
- Remediated Python vulnerabilities across `services/api/requirements.txt`, `services/api/pyproject.toml`, `services/cropvision/requirements.txt` *(new)*, `infrastructure/docker/requirements-geo.txt`, and `ml/requirements-train.txt` (`cryptography>=51.0.1`, `pillow>=13.0.0`, `PyJWT>=2.15.1`, `python-multipart>=0.0.37`, `redis>=5.3.1`, `geopandas>=1.2.1`, `torch>=2.16.0`, `torchvision>=0.29.2`, `onnx>=1.24.0`, `onnxruntime>=1.32.0`, `mlflow>=3.19.0`; upgraded `pip==26.3.1`, `cryptography==51.0.1`, `pillow==13.0.0` in `services/api/.venv`).
- Generated native `pip 26.3.1` Python 3.12 Linux Bookworm lockfiles (`services/api/requirements.lock`, `services/cropvision/requirements.lock`) and reproducible CycloneDX 1.6 JSON SBOMs (`docs/security/sbom/api-python-sbom.cdx.json`, `docs/security/sbom/cropvision-python-sbom.cdx.json`).
- Added root `.dockerignore`, converted `cropvision.Dockerfile` to multi-stage, pinned all 3 Dockerfiles and `docker-compose.yml` (`postgres`, `redis`, `nginx`) by multi-arch digest, enforced UID/GID `10001:10001`, added `HEALTHCHECK` to `worker.Dockerfile`, added `no-new-privileges`, `cap_drop: [ALL]`, `read_only` + `tmpfs`, and bound dev ports to `127.0.0.1:`. Documented MinIO Docker Hub `404` removal risk without substituting an unapproved fork.
- Extended `scripts/security_audit.py` with Dockerfile/`.dockerignore` checks (`212` files scanned, `0` findings) and added the `supply-chain-security` job (`pip-audit`, Hadolint, Docker build, Trivy `CRITICAL,HIGH`, SBOM artifacts) in `.github/workflows/ci.yml`.
- Added `docs/security/PHASE_17_PYTHON_CONTAINER_SUPPLY_CHAIN.md` and updated `docs/security/PHASE_14_SECURITY_AUDIT.md`, `docs/security/DEPENDENCY_SECURITY_REMEDIATION_REPORT.md`, and `docs/releases/V1_GO_NO_GO_CHECKLIST.md`.

### Phase 16 — Development Dependency Security Remediation (2026-12-23)

#### Security
- Upgraded `vitest` (`^3.2.7` → `^4.1.12`) and `jsdom` (`^26.1.0` → `^29.1.1`) in `package.json` and regenerated `pnpm-lock.yaml` with `pnpm@12.30.1`.
- Eliminated `tinypool` (`GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`, critical), upgraded `@vitest/mocker` to `4.1.12` and `vitest` to `4.1.12` (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`, moderate), and resolved `parse5@8.1.1` natively via `jsdom@29.1.1` (`GHSA-wp8c-jm64-5g84`, high) while preserving Node 20/22/24 compatibility, `vite@7.3.8`, `pnpm@12.30.1`, and `postcss@8.5.35`.
- Both `pnpm audit --prod` and full `pnpm audit` now report `0` known vulnerabilities (exit `0`); deprecated transitive `whatwg-encoding@3.1.1` was also removed.
- Added `docs/security/PHASE_16_DEV_DEPENDENCY_REMEDIATION.md` and updated `docs/security/PHASE_14_SECURITY_AUDIT.md`, `docs/security/DEPENDENCY_SECURITY_REMEDIATION_REPORT.md`, and `docs/releases/V1_GO_NO_GO_CHECKLIST.md`.

### Dependency Security Remediation — pnpm & PostCSS (2026-12-23)

#### Security
- Upgraded pinned package manager from `pnpm@12.8.1` to exact `pnpm@12.30.1` across `package.json`, `pnpm-lock.yaml` (regenerated via pnpm), and `.github/workflows/ci.yml`, remediating `GHSA-jg5c-8mvg-5wph` (critical, `SEC-P14-01`).
- Added `overrides: { postcss: "^8.5.23" }` in `pnpm-workspace.yaml` (pnpm v12 configuration home; pnpm v12 ignores `"pnpm.overrides"` in `package.json`) and regenerated `pnpm-lock.yaml`, unifying all workspace resolutions including `next@15.5.31 > postcss` onto `postcss@8.5.35` and remediating `GHSA-6g55-p6wh-862q` (high), `GHSA-r28c-9q8g-f849` (high), `GHSA-qx2v-qp2m-jg93` (moderate), and `GHSA-fxqj-rqcc-2cmp` (moderate) (`SEC-P1-01`).
- `pnpm audit --prod` now reports `0` known vulnerabilities (down from 5); 6 pre-existing dev-only advisories (`tinypool`, `parse5`, `vitest`/`@vitest/mocker`) are documented as out of scope.
- Added `docs/security/DEPENDENCY_SECURITY_REMEDIATION_REPORT.md` and updated `docs/security/PHASE_14_SECURITY_AUDIT.md` and `docs/releases/V1_GO_NO_GO_CHECKLIST.md`.

### Phase 15 — Pilot & Production Release Readiness + Live PostGIS Fix (2026-12-23)

#### Fixed
- `services/api/app/db/base.py`: guarded `dialect is None` in `GUID`, `JSONType`, and `GeoGeometry` `load_dialect_impl` to resolve the live PostgreSQL/PostGIS CI `alembic upgrade head` crash (`AttributeError: 'NoneType' object has no attribute 'name'` from GeoAlchemy2 `check_management`, CI run `51201653655`).

#### Added
- Regression test `test_geoalchemy2_postgresql_check_management_handles_none_dialect` (`services/api/tests/test_migrations.py`) and `services/api/tests/test_release_readiness.py` verifying all 18/18 `/api/v1/*` OpenAPI domains & honest `NOT_TRAINED` defaults.
- Verification & audit scripts: `scripts/verify_demo_seed.py` (enforces `is_simulated=true` demo isolation & production seed block) and `scripts/release_readiness_check.py`.
- Phase 15 release, validation, and demo pack:
  - `docs/releases/PILOT_DEPLOYMENT_PLAN.md` (3-tier Controlled Pilot / Public Beta / Production GA progression)
  - `docs/research/FARMER_FIELD_VALIDATION_PROTOCOL.md`
  - `docs/research/EXPERT_VALIDATION_CHECKLIST.md`
  - `docs/releases/INSTITUTIONAL_DEMO_GUIDE.md`
  - `docs/releases/V1_GO_NO_GO_CHECKLIST.md` (explicit honest **`v1.0.0 GA = NO-GO`** status pending external gates)
  - `docs/releases/V0_9_0_RC1_RELEASE_NOTES.md` (draft — not tagged or published)
  - `docs/phases/PHASE_15_CLOSURE_REPORT.md`

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 15 — Pilot & Release Readiness"`, `docs/research/MODEL_EVALUATION.md` (Section 5 pilot shadow-evaluation protocol), `README.md`, and `docs/product/ROADMAP.md`.

### Phase 14 — Production Hardening, Observability, Backup Drills & Security Audit (2026-12-23)

#### Added
- `services/api/app/core/observability.py`: thread-safe Prometheus `MetricsRegistry` (`GET /metrics` with constant-time `X-Metrics-Token` auth & UUID cardinality collapsing) and honest `get_telemetry_status()` for Sentry/OpenTelemetry.
- `infrastructure/monitoring/prometheus.yml` and `infrastructure/monitoring/alert_rules.yml` (`High5xxErrorRate`, `HighApiP95Latency`, `ReadinessCheckFailed`, `AuthRateLimitSpike`).
- `infrastructure/database/backup.sh` and `restore.sh` (compressed `pg_dump`, SHA-256 verification, mandatory `--confirm-restore` safety gate).
- `services/api/app/services/backup_drill.py` (online SQLite snapshot, SHA-256 manifest, 40-table parity verification, tampered-backup rejection).
- `scripts/security_audit.py` (automated OWASP static scanner wired into `.github/workflows/ci.yml`) and `scripts/load_test.py` (reproducible `--in-process` / `--base-url` benchmark harness).
- Phase 14 tests (`services/api/tests/test_production_hardening.py` and `packages/ui/src/__tests__/a11yAudit.test.tsx`).
- `docs/operations/OPERATIONAL_RUNBOOK.md`, `docs/security/PHASE_14_SECURITY_AUDIT.md`, and `docs/phases/PHASE_14_CLOSURE_REPORT.md`.

#### Changed
- Atomic Lua `INCR`+`EXPIRE` rate limiting in `RedisCacheAdapter.incr_with_ttl` and thread-safe TTL locking in `InMemoryCacheAdapter.incr_with_ttl` (`services/api/app/adapters/cache.py`, `core/security.py`).
- Added CSP (`default-src 'none'; frame-ancestors 'none'`), `Cache-Control: no-store` on `/api/v1/auth/`, and `Strict-Transport-Security` (staging/production) in `services/api/app/main.py`; hardened `infrastructure/docker/nginx.conf` with `limit_req_zone` and external `/metrics` `403` block.
- Eliminated 39 of 40 pytest warnings (`alembic.ini` `path_separator = os`, `media.py` `Image.frombytes`, `main.py` `HTTP_422_UNPROCESSABLE_CONTENT`).
- Updated `ApiMetaResponse.phase` to `"Phase 14 — Production Hardening"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 13 — Offline & Mobile Farmer PWA (2026-12-22)

#### Added
- Shared strict TypeScript offline contracts in `packages/shared-types/src/index.ts` (`OfflineMutationKind`, `OfflineMutationState`, `ConflictResolutionStrategy`, `QueuedMutationRecord`, `LocalImageDraftRecord`, `OfflineKnowledgeArticle`, `OfflineKnowledgePackCache`, `CachedWeatherSnapshot`, `OnDeviceOnnxGateStatus`).
- PWA brand icon (`apps/farmer-web/public/icons/geobal-icon.svg`), expanded `apps/farmer-web/public/manifest.json` (shortcuts for `/scan`, `/advisor`, `/more`), and Service Worker (`apps/farmer-web/public/sw.js`) precaching the app shell, never caching `/api/v1/auth/`, returning honest `503 OFFLINE_LIVE_DATA_UNAVAILABLE` for offline `/api/v1/climate/` and `/api/v1/geo/` requests, and supporting Background Sync (`geobal-offline-sync`).
- Offline-first storage & sync library under `apps/farmer-web/src/lib/offline/`:
  - `indexedDbStore.ts`: native IndexedDB (`geobal-farmer-offline`, 5 object stores) with SSR/test `InMemoryOfflineStore` fallback.
  - `imageCompression.ts`: MIME/size validation (`jpeg`/`png`/`webp`, 10 MB max), aspect-ratio dimension constraining (`maxEdgePx=1280`), and Canvas JPEG re-encoding stripping camera EXIF client-side for low-bandwidth devices.
  - `syncEngine.ts`: `Idempotency-Key` queueing, offline skip, `200`/`201` sync, `409` conflict capture + manual resolution (`KEEP_SERVER`, `KEEP_CLIENT_RETRY`, `DISCARD_LOCAL`), bounded retry backoff, non-retryable `4xx` handling, `deriveOverallSyncStatus()`, and graceful SW/Background Sync registration.
  - `onnxDeviceGate.ts`: honest on-device ONNX gate (`15 MB` budget, WebAssembly & SHA-256/eval validation; strictly defaults to `NOT_TRAINED`).
  - `defaultOfflinePack.ts`: bundled 5-locale (`en`/`ha`/`yo`/`ig`/`fr`) draft offline knowledge pack.
- `apps/farmer-web/src/components/OfflineProvider.tsx` integrated across `layout.tsx`, `FarmerShell.tsx`, and all 5 Farmer PWA routes (`/`, `/farms`, `/scan`, `/advisor`, `/more`).
- Phase 13 unit & UI tests (`apps/farmer-web/src/lib/offline/__tests__/offline.test.ts`, `apps/farmer-web/src/components/__tests__/offlineUi.test.tsx`).
- `docs/phases/PHASE_13_CLOSURE_REPORT.md`.

#### Changed
- Updated `eslint.config.mjs` (serviceworker globals for `apps/**/public/sw.js`), `vitest.config.ts` (`@` alias and `apps/farmer-web` test include), `README.md`, and `docs/product/ROADMAP.md`.

### Phase 12 — FoodSecurity Regional Intelligence, k-Anonymity, Cross-Org Grants & Audited Exports (2026-12-22)

#### Added
- FoodSecurity governance settings in `services/api/app/core/config.py` (`FOODSECURITY_K_ANONYMITY_MIN_FARMS=10`, `REPORT_PRESIGN_TTL_SECONDS=300`) and `.env.example`.
- `VulnerabilityLevel`, `ReportFormat`, and `ReportType` enums in `services/api/app/core/schemas.py`.
- `services/api/app/services/food_security.py`:
  - `snap_to_coarse_grid()` (0.5° / ~55 km coarse cell snapping), `compute_regional_vulnerability()` (`foodsecurity-composite-v1.0`, `is_ml_model=False`, strict `distinct_farms_count < k` suppression zeroing counts and coordinates, explicit `OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED` provenance breakdown, `ANOMALY_NOT_DISEASE_CONFIRMATION`).
  - `sanitize_csv_cell()` formula-injection neutralization and `render_report_bytes()` for zero-PII `CSV`, `JSON`, and `GEOJSON` exports with mandatory `SIMULATED_DATA_BANNER`.
- `services/api/app/api/schemas_food_security.py`, `services/api/app/api/institutions.py` (`/api/v1/institutions`: `/overview`, `/regional-indicators`, `/vulnerability-map`, `/data-access-grants`), and `services/api/app/api/reports.py` (`/api/v1/reports`: `POST /generate`, `GET /`, `GET /{id}/status`, `GET /{id}/download` with short-lived presigned URL & `?inline=true` attachment) registered in `services/api/app/main.py` — completing all **18/18** API domains and **8/8** intelligence engines.
- Registered `"reports.post_export_audit"` worker task in `services/api/app/worker.py`.
- Phase 12 test suites (`services/api/tests/test_food_security_service.py`, `services/api/tests/test_food_security_api.py`) bringing total backend tests to 74.
- `docs/phases/PHASE_12_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 12 — FoodSecurity"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 11 — AgroAdvisor Hybrid Advisory, Offline Knowledge Base, Safety Guardrails & Expert Escalation (2026-12-22)

#### Added
- Optional AgroAdvisor LLM explanation provider settings in `services/api/app/core/config.py` (`ADVISOR_LLM_API_URL`, `ADVISOR_LLM_API_KEY`, `ADVISOR_LLM_MODEL`, `ADVISOR_LLM_TIMEOUT_SECONDS`, `ADVISOR_MAX_MESSAGES_PER_SESSION`) and documented empty defaults in `.env.example`.
- `AdvisorInputMode` and `AdvisorLlmStatus` enums in `services/api/app/core/schemas.py`.
- `services/api/app/adapters/advisor_llm.py`:
  - `AdvisorExplanationAdapter` protocol, honest default `RuleGroundedOnlyAdapter` (`NOT_CONFIGURED`), and pluggable `OpenAICompatibleExplanationAdapter` transmitting de-identified facts only with graceful `FALLBACK_UNAVAILABLE` handling.
- `services/api/app/services/agro_advisor.py`:
  - Curated 12-article multilingual offline knowledge base (`KNOWLEDGE_ARTICLES`, `geobal-kb-2026.12-draft`) across Maize, Rice, Sorghum, and cross-crop topics with complete `en`, `ha`, `yo`, `ig`, and `fr` titles, summaries, and voice scripts (zero chemical dosages, zero banned substances, `DRAFT_PENDING_NARS_VALIDATION`).
  - Deterministic `normalize_advisor_locale()`, `search_knowledge_base()`, and `build_offline_knowledge_pack()` with canonical JSON `content_sha256`.
  - Two-stage safety guardrails (`inspect_user_prompt_safety()`, `validate_advisory_output_safety()`) extending Phase 6 PlantHealth banned-chemical checks with Rotterdam/Stockholm POPs, unsafe mixing/PPE/container reuse detection, chemical dosage refusal, and unconfirmed diagnosis blocking.
  - 5-layer hybrid pipeline (`generate_advisory_turn()`, `generate_contextual_recommendations()`) integrating persisted multi-engine context (excluding cloud-masked satellite scenes) and strictly post-filtering optional LLM output (`FALLBACK_SAFETY_BLOCKED` on violation).
- `services/api/app/api/schemas_advisor.py` and `services/api/app/api/advisor.py` (`/api/v1/advisor`: `GET /knowledge-base`, `GET /knowledge-base/offline-pack` with `ETag`, `POST`/`GET /sessions`, `GET /sessions/{id}`, `POST /sessions/{id}/messages` with `VOICE_TRANSCRIPT` & `Idempotency-Key` replay, `POST /sessions/{id}/escalate` creating `ADVISORY_ESCALATION` alerts & expert notifications, `POST /recommendations/contextual`) registered in `services/api/app/main.py` with injectable `advisor_explanation_adapter`.
- Phase 11 unit, red-team, and API test suites (`services/api/tests/test_agro_advisor_service.py`, `services/api/tests/test_agro_advisor_api.py`) bringing total backend tests to 71.
- `docs/phases/PHASE_11_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 11 — AgroAdvisor"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 10 — CropGrowth Phenology Timelines, Harvest Records & Anomaly Detection (2026-12-22)

#### Added
- `GrowthObservationSource` enum (`FARMER`, `EXTENSION_OFFICER`, `AGRONOMIST`, `SATELLITE_PROXY`) in `services/api/app/core/schemas.py`.
- `services/api/app/services/crop_growth.py`:
  - `compute_yield_t_per_ha()`, `evaluate_stage_alignment()`, and `detect_growth_anomalies()` covering `STAGE_DELAY` (`FIELD_OBSERVED`/`OBSERVED`), `HEIGHT_BELOW_EXPECTED_RANGE` (draft conservative height envelopes pending NARS calibration), `VEGETATION_DROP_PROXY` / `SATELLITE_VIGOR_LOW` (`SATELLITE_PROXY`/`MODEL_ESTIMATE` with `ANOMALY_NOT_DISEASE_CONFIRMATION`), and `HARVEST_OVERDUE` (`CALENDAR_REFERENCE`).
  - Explicit `PHENOLOGY_DISCLAIMER` separating direct field observations from calendar estimates and satellite proxies.
- `services/api/app/api/schemas_crop_growth.py` and `services/api/app/api/crop_growth.py` (`/api/v1/crop-growth`: `POST`/`GET /growth-records` with `Idempotency-Key` replay, `POST /cycles/{cycle_id}/harvest`, `GET /cycles/{cycle_id}/timeline`, `GET /cycles/{cycle_id}/anomalies`) registered in `services/api/app/main.py` (strictly excluding cloud-masked satellite scenes).
- Phase 10 test suites (`services/api/tests/test_crop_growth_service.py`, `services/api/tests/test_crop_growth_api.py`) bringing total backend tests to 64.
- `docs/phases/PHASE_10_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 10 — CropGrowth"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 9 — PestRisk Heuristic Scoring, Regional Overview & Outbreak Alerting (2026-12-22)

#### Added
- `PestIncidenceLevel` enum in `services/api/app/core/schemas.py`.
- `services/api/app/services/pest_risk.py`:
  - Curated 6-pest catalog across Maize, Rice, and Sorghum (`FALL_ARMYWORM`, `MAIZE_STEM_BORER`, `RICE_GALL_MIDGE`, `RICE_STEM_BORER`, `SORGHUM_MIDGE`, `SORGHUM_SHOOT_FLY`) with draft scouting/IPM guidance validated through Phase 6 `validate_recommendation_safety`.
  - Transparent additive heuristic scorer `score_pest_risk()` (`pestrisk-heuristic-v1.0`, `provenance_class="MODEL_ESTIMATE"`, `is_ml_model=False`, confidence capped `0.75`, explicit `NOT_TRAINED` ML limitations).
  - Pure backtest evaluation harness `evaluate_pest_risk_backtest()` (Brier score, high-risk precision/recall/F1 with fixture-only disclaimer).
- `services/api/app/api/schemas_pest_risk.py`, `services/api/app/api/pest_risk.py` (`/api/v1/pest-risk`: `/catalog`, `/reports` with `Idempotency-Key` replay, agronomist-only `/reports/{id}/verify`, `/assess` triggering `HIGH`/`CRITICAL` outbreak alerts & in-app `notifications`, `/risk-assessments`, `/regional-risk`), and `services/api/app/api/alerts.py` (`/api/v1/alerts`: `GET /`, `PATCH /{id}/acknowledge`), registered in `services/api/app/main.py`.
- Phase 9 test suites (`services/api/tests/test_pest_risk_service.py`, `services/api/tests/test_pest_risk_api.py`) bringing total backend tests to 61.
- `docs/phases/PHASE_9_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 9 — PestRisk"`, `README.md`, `docs/product/ROADMAP.md`, and `docs/research/MODEL_EVALUATION.md`.

### Phase 8 — GeoAgro Satellite Adapters, SCL Cloud Masking, Spectral Indices & MapLibre Layer (2026-12-22)

#### Added
- Typed GeoAgro configuration settings & validators in `services/api/app/core/config.py`, `VegetationIndexType` enum in `services/api/app/core/schemas.py`, documented non-secret defaults in `.env.example`, and decoupled Python 3.12 raster dependency manifest (`infrastructure/docker/requirements-geo.txt` — not installed locally on Windows Python 3.14).
- Pure-Python geometry helpers in `services/api/app/services/geospatial.py`: `extract_geometry_bbox()`, `bbox_to_polygon_ewkt()`, `bboxes_intersect()`, and zoom-dependent Ramer-Douglas-Peucker `simplify_geojson_for_zoom()`.
- `services/api/app/adapters/satellite.py`:
  - `SatelliteProvider` protocol, `SpectralBandSamples`, `SatelliteScenePayload`, `SatelliteProviderError`, and `SatelliteProviderUnconfiguredError`.
  - `CopernicusSentinel2Adapter` (STAC search with bounded retries, Copernicus attribution formatting, honest `PROVIDER_UNAVAILABLE` when credentials are unset) and optional `FaoWaporAdapter` (CC BY-NC-SA 3.0 IGO attribution).
- `services/api/app/services/geo_agro.py`:
  - Sentinel-2 L2A SCL cloud/shadow/water masking (`SCL ∈ {4, 5}`), L2A DN (`*10000`) reflectance normalization, quality gating (`cloud_cover_pct < 40%` and `valid_pixel_pct >= 70%`), and pixel-wise `NDVI`, `EVI`, and `NDWI` (NDMI canopy water-content variant) zonal stats with exact formulas documented.
  - Temporal anomaly detection (`evaluate_vegetation_anomaly`) requiring ≥ 2 prior valid observations (`INSUFFICIENT_HISTORY` otherwise) and mandatory `disclaimer_code = "ANOMALY_NOT_DISEASE_CONFIRMATION"`.
  - Idempotent `ingest_satellite_scene()` storing metadata only on failed quality gates (never persisting cloud-corrupted index values).
- `services/api/app/api/schemas_geo.py` and `services/api/app/api/geo.py` (`/api/v1/geo`: `/fields/compare`, `/fields/{field_id}/satellite-observations`, `/fields/{field_id}/vegetation-indices`, `/fields/{field_id}/sync`, `/fields/{field_id}/ingest-scene`, `/layers/ndvi`) registered in `services/api/app/main.py` with injectable `satellite_providers`.
- Offline Phase 8 test suites (`services/api/tests/test_geo_agro_service.py`, `services/api/tests/test_geo_agro_api.py`) bringing total backend tests to 57.
- `docs/phases/PHASE_8_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 8 — GeoAgro"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 7 — AgroClimate Weather Provider Abstraction, Fallback Caching & Risk Indicators (2026-12-22)

#### Added
- Typed AgroClimate configuration settings & validators in `services/api/app/core/config.py` and documented defaults in `.env.example`.
- `ClimateRiskLevel` enum in `services/api/app/core/schemas.py`.
- `services/api/app/adapters/weather.py`:
  - `WeatherProvider` protocol, `DailyWeatherPoint`, `WeatherSeriesResult`, `WeatherProviderError`, and physical-bounds sanitizer (`temp_c`, `humidity_pct`, `rainfall_mm`, `wind_speed_ms`, `soil_moisture`).
  - `OpenMeteoWeatherAdapter` rounding outbound coordinates to 2 decimal places for plot privacy, bounded retries on timeout/network/`429`/`5xx`, CC BY 4.0 attribution & license note, and strict JSON validation.
  - `SecondaryHttpWeatherAdapter` optional normalized fallback provider with Bearer API key support (never logged).
- `services/api/app/services/agro_climate.py`:
  - Privacy-preserving `compute_location_hash()` (~1.1 km grid cell) and `extract_field_coordinates()` (field point → polygon centroid → farm centroid).
  - `fetch_weather_with_fallback()` orchestrating fresh cache → live provider chain → stale cache → persisted `weather_observations` DB fallback → honest `ClimateUnavailableError` (`503`).
  - `compute_climate_indicators()` (crop-specific heat thresholds: Maize/Rice `35°C`, Sorghum `38°C`; dry-spell/drought indicators; heavy-rain days; non-diagnostic high-humidity advisory; soil-moisture availability) and `generate_weather_recommendations()` validated through Phase 6 `validate_recommendation_safety`.
- `services/api/app/api/schemas_climate.py` and `services/api/app/api/climate.py` (`/api/v1/climate`: `/forecast`, `/history`, `/indicators`, `/fields/{field_id}/summary`, `/observations/ingest`) registered in `services/api/app/main.py` with injectable `weather_providers`.
- Offline Phase 7 test suites (`services/api/tests/test_agro_climate_service.py`, `services/api/tests/test_agro_climate_api.py`) bringing total backend tests to 50.
- `docs/phases/PHASE_7_CLOSURE_REPORT.md`.

#### Fixed
- Anchored cache `expires_at` / `stale_until` to the injected `current_time` parameter inside `_serialize_series()` so freshness/staleness evaluation is deterministic (caught by `test_provider_failover_stale_cache_db_fallback_and_honest_outage`).

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 7 — AgroClimate"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 6 — PlantHealth Diagnostics, Expert Review Queue & Safety-Gated Guidance (2026-12-22)

#### Added
- Shared PlantHealth enums in `services/api/app/core/schemas.py`: `DiagnosisStatus`, `SeverityLevel`, `ExpertReviewDecision`, and `RecommendationSourceType`.
- `services/api/app/services/plant_health.py` domain engine:
  - Growth-stage context resolution against `crop_calendars` without inventing missing/out-of-range stages.
  - Curated non-diagnostic nutrient-deficiency indicator catalog (N, P, K, Zn/Fe, Mg) for Maize, Rice, and Sorghum with differentiation notes and verification disclaimers.
  - Deterministic recommendation safety guardrail (`validate_recommendation_safety`) blocking banned WHO Class Ia/Ib hazardous substances for all roles and blocking unverified numeric chemical dosage rates for non-expert-authored sources.
  - Non-chemical IPM draft guidance generator (`planthealth-ipm-v1.0`) with localized title/escalation headers (`en`, `ha`, `yo`, `ig`, `fr`), draft FAO/IITA/AfricaRice/ICRISAT references, and mandatory confirmation gating.
- `services/api/app/api/schemas_plant_health.py`, `services/api/app/api/diagnoses.py` (`/api/v1/diagnoses`), and `services/api/app/api/plant_health.py` (`/api/v1/plant-health`):
  - Diagnoses CRUD (`POST /`, `GET /`, `GET /{diagnosis_id}`, `PATCH /{diagnosis_id}`) strictly blocking direct `EXPERT_CONFIRMED` / `REJECTED` transitions and direct edits to confirmed diagnoses.
  - Severity-prioritized `GET /api/v1/diagnoses/review-queue` (declared ahead of `/{diagnosis_id}`) and immutable `POST`/`GET /api/v1/diagnoses/{diagnosis_id}/expert-reviews` gated strictly to `expert_reviews:write` (`AGRONOMIST` / `GLOBAL_ADMIN`).
  - Field summaries (`GET /fields/{field_id}/summary`), chronological diagnosis + field-report history (`GET /fields/{field_id}/history`), nutrient screening (`GET /nutrient-indicators`), `field-reports` CRUD, and safety-checked `recommendations` with explicit agronomist approval (`POST /recommendations/{id}/approve`).
- Registered both routers in `services/api/app/main.py` (no Alembic migration needed — all tables already existed in `20261222_0001`).
- Phase 6 test suites (`services/api/tests/test_plant_health_service.py`, `services/api/tests/test_plant_health_api.py`) bringing total backend tests to 45.
- `docs/phases/PHASE_6_CLOSURE_REPORT.md`.

#### Changed
- Updated `ApiMetaResponse.phase` to `"Phase 6 — PlantHealth"`, `README.md`, and `docs/product/ROADMAP.md`.

### Phase 5 — CropVision AI Infrastructure, Governance & Inference Contract (2026-12-22)

#### Added
- `ml/` scientific ML package (decoupled from heavy GPU wheels; `ml/requirements-train.txt` targets approved Python 3.12 training environments and is NOT installed locally):
  - `ml/datasets/splitting.py`: anti-leakage grouped splitting (`FARM_GROUPED`, `GEO_GROUPED`, `SESSION_GROUPED`, `PLANT_GROUPED`), blocking `RANDOM` and `is_simulated=True` rows, emitting deterministic SHA-256 `SplitManifest` with `assert_zero_leakage()`.
  - `ml/evaluation/metrics.py`: classification metrics (accuracy, per-class precision/recall/F1, macro F1, confusion matrix), ECE/Brier calibration, entropy-aware confidence/OOD rejection policy (`apply_confidence_policy`), and lifecycle promotion gate (`validate_promotion_gate`).
  - `ml/inference/quality.py`: deterministic Pillow image quality assessment (resolution, brightness, discrete Laplacian blur variance → `PASSED` / `POOR_QUALITY_RECAPTURE`).
  - `ml/inference/engine.py`: replaceable `InferenceBackend` protocol with `NotTrainedInferenceBackend` (honest default), `OnnxRuntimeInferenceBackend` (mandatory SHA-256 verification), and `HttpInferenceClient` (`MODEL_UNAVAILABLE` on unreachable/HTTP errors).
  - `ml/training/train_cropvision.py`: MobileNetV3-small / EfficientNet-B0 training & ONNX export blueprint enforcing license-verification and zero-leakage pre-flight gates.
- Standalone `services/cropvision/` microservice (`GET /health/live`, `GET /health/ready`, `POST /v1/infer`), `infrastructure/docker/cropvision.Dockerfile`, and `docker-compose.yml` `ml` profile service.
- `/api/v1/ml` governance router & schemas (`services/api/app/api/ml.py`, `schemas_ml.py`): `/status`, `/datasets`, `/datasets/{id}/verify-license`, `/datasets/{id}/versions`, `/experiments`, `/models`, `/models/{id}/evaluations`, `/models/{id}/promote`, and `/inference/{record_id}` with RBAC, MFA gates for `GLOBAL_ADMIN` license/promotion actions, audit logging, and strict `404` / tenant checks.
- Phase 5 test suites (`services/api/tests/test_ml_pipeline.py`, `services/api/tests/test_ml_api.py`) bringing total backend tests to 40.
- `docs/phases/PHASE_5_CLOSURE_REPORT.md`.

#### Changed
- `services/api/app/api/crop_health.py` computes and persists real image quality metrics on upload and delegates `/analyze` to injectable `app.state.inference_backend`, persisting both `InferenceRecord` and `Prediction`.
- `services/api/app/api/meta.py` removed duplicate `/ml/status` route (consolidated under `/api/v1/ml/status`).
- `infrastructure/docker/api.Dockerfile` copies `ml/` into the API image; `services/api/pyproject.toml` configures `mypy_path` and `pythonpath` for `ml/`.
- Updated `README.md`, `docs/product/ROADMAP.md`, `docs/research/MODEL_EVALUATION.md`, and `/api/v1/meta` phase label.

#### Fixed
- Isolated `services/cropvision/app/main.py` import via `importlib.util.spec_from_file_location` in `test_ml_pipeline.py` to avoid `sys.modules["app"]` collision with `services/api/app`.
- Replaced FastAPI default calls with `Annotated` parameters in `services/cropvision/app/main.py` and resolved `ruff` lint/import-order rules across `ml/`, `services/api/`, and `services/cropvision/`.

### Phase 4 — Farm, Field, Crop Management & Secure Observation Uploads (2026-12-22)

#### Added
- `python-multipart` and `pillow` dependency declarations in `services/api/pyproject.toml` and `requirements.txt`.
- `services/api/app/services/geospatial.py`: pure-Python EPSG:4326 GeoJSON Point/Polygon validator, self-intersection & vertex-cap (`2000`) guards, spherical-excess geodesic area calculator (`> 5000 ha` review flag), and EWKT conversion helpers.
- `services/api/app/services/media.py`: secure image upload sanitizer (empty/`413` size caps, magic-byte JPEG/PNG/WebP allowlist, `MAX_IMAGE_PIXELS` bomb cap, pixel-buffer re-encode stripping EXIF/GPS/polyglots).
- `require_farm_access()` in `services/api/app/core/rbac.py` enforcing org isolation (`404`), permission checks (`403`), and farm-level `OWNER`/`MANAGER`/`VIEWER` access.
- Idempotent draft `NG` crop calendar seeding (12 stage entries across Maize, Rice, Sorghum) in `app/db/seed.py`.
- FastAPI routers & Pydantic schemas:
  - `/api/v1/farms` (CRUD, soft-archive, `/{farm_id}/members`).
  - `/api/v1/fields` (`validate-geometry`, CRUD with geodesic area computation).
  - `/api/v1/crops` (`catalog`, `calendars`, `cycles`, `activities`).
  - `/api/v1/crop-health` (`observations` with `Idempotency-Key` deduplication, multipart `images` upload, presigned read URLs, honest `NOT_TRAINED` `/analyze` persisting `inference_records`).
- Phase 4 test suites (`test_geospatial.py`, `test_farms_fields_crops.py`, `test_observations_and_uploads.py`) bringing total backend tests to 33.
- `docs/phases/PHASE_4_CLOSURE_REPORT.md`.

#### Fixed
- Granted `observations:write` permission to `ORGANIZATION_ADMIN` in `app/db/seed.py` (caught by `test_observations_and_uploads.py`).

#### Changed
- Updated `README.md`, `docs/product/ROADMAP.md`, and `/api/v1/meta` phase label.

### Phase 3 — Identity, Authentication, RBAC, MFA & Organizations (2026-12-22)

#### Added
- Phase 3 auth dependencies in `services/api`: `argon2-cffi`, `PyJWT`, `pyotp`, `cryptography`, `email-validator`.
- `services/api/app/core/security.py`: Argon2id hashing + timing-parity dummy verification, password policy, JWT access tokens, opaque rotating refresh/reset tokens, HMAC IP hashing, Fernet-encrypted TOTP MFA secrets, and cache-backed rate limiter (`429 Retry-After`).
- `services/api/app/services/audit.py`: append-only `audit_logs` helper with defensive sensitive-field redaction.
- `services/api/app/core/rbac.py`: backend RBAC, privileged-role MFA gating (`ORGANIZATION_ADMIN`, `COUNTRY_ADMIN`, `GLOBAL_ADMIN`), privilege-escalation prevention, and strict `404` cross-tenant IDOR protection.
- Expanded `seed_reference_data()` in `app/db/seed.py` to idempotently seed 17 canonical permissions and `role_permissions` mappings for all 8 RBAC roles.
- FastAPI routers & Pydantic schemas:
  - `/api/v1/auth` (`register`, `login`, `refresh` with reuse-attack revocation, `logout`, non-enumerating `password-reset` + `confirm`, `mfa/setup`, `mfa/verify`).
  - `/api/v1/users` (`me` GET/PATCH, `me/export`, `me` DELETE PII erasure, org-scoped `/{user_id}`).
  - `/api/v1/organizations` (create, list, get/update, memberships list/invite/update, `audit-logs`, `data-access-grants` create/list/revoke).
- Phase 3 test suites (`test_auth.py`, `test_users_privacy.py`, `test_rbac_and_idor.py`) bringing total backend suite to 26 tests.
- `docs/phases/PHASE_3_CLOSURE_REPORT.md`.

#### Fixed
- Preserved `HTTPException.headers` (e.g., `Retry-After` on `429`) inside `_build_error_response()` in `services/api/app/main.py` — caught by `test_login_rate_limiting_returns_429`.

#### Changed
- Updated `README.md`, `docs/product/ROADMAP.md`, and `/api/v1/meta` phase label.

### Phase 2 — Backend Core & Infrastructure (2026-12-22)

#### Added
- `.env.example`, `docker-compose.yml` (`core` and `edge` profiles), `infrastructure/docker/` (`api.Dockerfile`, `worker.Dockerfile`, `nginx.conf`), `infrastructure/database/init/01_extensions.sql`, and `.github/workflows/ci.yml` (frontend + backend with PostGIS & Redis service containers).
- `services/api/` FastAPI modular monolith (`pyproject.toml`, `requirements.txt`, `requirements-docker.txt`):
  - Core config with staging/production secret and CORS allowlist enforcement (`app/core/config.py`), structured JSON logger with sensitive-field redaction (`app/core/logging.py`), and shared Pydantic v2 envelopes (`app/core/schemas.py`).
  - Replaceable adapters: Redis/in-memory cache (`app/adapters/cache.py`), pure-Python S3 SigV4 presigning + safe local storage with traversal validation (`app/adapters/storage.py`), and Redis list queue + DLQ (`app/adapters/queue.py`).
  - SQLAlchemy 2.0 ORM models covering all 39 domain entities across 8 domains + `role_permissions` join table (40 tables total) with PostGIS `EPSG:4326` geometry types (`POINT`, `POLYGON`, `MULTIPOLYGON`), `UUID` PKs, UTC timestamps, `is_simulated` governance flag, tenant indexes, and observation idempotency constraint (`app/db/models/*`).
  - Alembic initial migration `20261222_0001` supporting live SQLite execution and offline PostgreSQL/PostGIS `--sql` DDL emission with `CREATE EXTENSION IF NOT EXISTS postgis` and 8 named GiST spatial indexes.
  - Idempotent reference seeding (`8` roles + `3` crops with 5-language names) and production-guarded demo seeding (`is_simulated=True`) in `app/db/seed.py`.
  - Health probes (`GET /health/live`, `GET /health/ready` returning `503` on unhealthy deps), `GET /api/v1/meta`, honest `NOT_TRAINED` `GET /api/v1/ml/status`, security headers, `X-Request-ID`, and consistent JSON error envelopes (`app/main.py`).
  - Background worker runtime (`app/worker.py`) with retries and dead-letter queue isolation.
  - 18 pytest unit/integration/migration/security tests in `services/api/tests/`.
- `docs/phases/PHASE_2_CLOSURE_REPORT.md`.

#### Changed
- Updated `README.md` and `docs/product/ROADMAP.md` to reflect Phase 2 status, tree, and commands.

### Phase 1 — Design System, Localization & Application UX Shells (2026-12-22)

#### Added
- Monorepo frontend workspace (`pnpm-workspace.yaml`, `package.json`, `tsconfig.base.json`, `eslint.config.mjs`, `vitest.config.ts`, `vitest.setup.ts`, `pnpm-lock.yaml`).
- `packages/shared-types` (`@geobal/shared-types`): strict domain types for roles, locales, crops (`maize`, `rice`, `sorghum`), `CropVisionStatus`, `DiagnosisStatus`, `ProvenanceClass`, `SyncStatus`, and UI preview contracts.
- `packages/design-system` (`@geobal/design-system`): brand palette, light/dark semantic CSS/TS tokens adjusted for WCAG 2.1 AA (≥ 4.5:1), Tailwind preset, exact contrast ratio utility, and automated AA contrast test suite.
- `packages/localization` (`@geobal/localization`): complete keyed dictionaries for English (`en`), Hausa (`ha`), Yorùbá (`yo`), Igbo (`ig`), and French (`fr`), React `LocaleProvider` with `localStorage` persistence, template interpolation, and automated key-parity tests.
- `packages/ui` (`@geobal/ui`): accessible component library (`GeobalLogo`, `ThemeProvider`, `ThemeToggle`, `LanguageSwitcher`, `Button`, `Card`, `Badge`, `Input`, `Select`, `Tabs`, `Modal`, `Table`, `MetricCard`, `LoadingSkeleton`, `EmptyState`, `ErrorState`, `OfflineStaleBanner`, `AiStatusBanner`, `SimulatedDataBanner`, `NdviDisclaimer`, `AppShell`, `MobileTabShell`, `NdviTrendChart`, `SeverityBarChart`, `ConfusionMatrixView`) and Vitest + Testing Library unit tests.
- Four Next.js 15 / React 19 application shells (no premature backend/ML directories created):
  - `apps/farmer-web` (port 3001): mobile-first PWA shell (`/`, `/farms`, `/scan`, `/advisor`, `/more`, `manifest.json`).
  - `apps/operations-dashboard` (port 3002): cooperative & agronomist workspace (`/`, `/surveillance` split-pane Expert Verification Workbench, `/farms`, `/monitoring`, `/reports`).
  - `apps/institutional-console` (port 3003): GEOBAL COMMAND executive console shell with k ≥ 10 farm aggregation indicator, provenance filter, and interactive regional SVG grid shell.
  - `apps/research-workspace` (port 3004): ML workspace (`/`, `/datasets`, `/evaluation`) displaying honest `NOT_TRAINED` model baseline, `0 B` downloaded datasets, and empty confusion matrix state.
- `docs/phases/PHASE_1_CLOSURE_REPORT.md`.

#### Changed
- Updated `docs/product/UX_SPECIFICATION.md` with WCAG 2.1 AA-verified semantic token adjustments.
- Updated `docs/product/ROADMAP.md` and `README.md` to reflect Phase 1 status, structure, and commands.

#### Security / Follow-up
- Static scan across 77 source files found 0 `dangerouslySetInnerHTML`, 0 `eval(`, 0 explicit `any`, and 0 hardcoded secrets.
- `pnpm audit --prod` flagged 4 transitive advisories in `next > postcss` (2 high, 2 moderate; patched in `postcss >= 8.5.23`); tracked as `SEC-P1-01` for override pinning.

### Phase 0 — Product Foundation & Architecture Specification (2026-12-22)

#### Added
- Repository foundation and governance files: `.gitignore`, `.editorconfig`, `.gitattributes`, `LICENSE` (draft Apache-2.0 pending owner confirmation), `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, and `.github/PULL_REQUEST_TEMPLATE.md`.
- Product & UX specifications:
  - `docs/product/PRD.md` — Ecosystem vision, 8 RBAC personas, 4 applications, 8 intelligence engines, localization, offline-first, and demo/production data governance.
  - `docs/product/SRS.md` — Traceable functional and non-functional requirements.
  - `docs/product/UX_SPECIFICATION.md` — Brand palette, light/dark semantic tokens, typography, mobile-first Farmer PWA, institutional console UX, and mandatory UI states.
  - `docs/product/ROADMAP.md` — 16-phase execution plan (Phases 0–15) with quality gates, release tags, and Mermaid dependency graph.
- Architecture specifications:
  - `docs/architecture/SYSTEM_ARCHITECTURE.md` — Modular monolith architecture, AI/worker boundaries, Mermaid architecture and sequence diagrams, target monorepo layout, and tech stack strategy.
  - `docs/architecture/DATABASE_ARCHITECTURE.md` — Normalized PostgreSQL + PostGIS schema covering all 39 entities across 8 domains with Mermaid ERD, indexing, tenant isolation, and retention strategy.
  - `docs/architecture/API_ARCHITECTURE.md` — `/api/v1` specification across all 18 required API domains, error envelopes, idempotency, CropVision status contracts, and RBAC matrix.
  - `docs/architecture/GEOSPATIAL_ARCHITECTURE.md` — PostGIS validation, Sentinel-2/WaPOR adapter design, SCL cloud masking, NDVI/EVI/NDWI pipeline, scientific anomaly guardrails, and spatial privacy.
  - `docs/architecture/INFRASTRUCTURE_SPECIFICATION.md` — Docker Compose dev/staging stack, CI/CD pipelines, observability, backup/DR strategy, and honest local host constraints assessment.
- AI/ML research & scientific governance:
  - `docs/research/ML_STRATEGY.md` — 11-stage ML lifecycle, anti-leakage splitting, CropVision `NOT_TRAINED` contract, and AgroAdvisor hybrid safety architecture.
  - `docs/research/DATASET_DOCUMENTATION.md` — Candidate dataset registry with pending license verification status and storage boundaries.
  - `docs/research/MODEL_EVALUATION.md` — Evaluation protocol, calibration, promotion gates, and honest `NONE / NOT_TRAINED` model baseline.
- Security, privacy, risk & release governance:
  - `docs/security/SECURITY_ARCHITECTURE.md` — OWASP-aligned threat model, Auth/MFA, RBAC/tenant isolation, upload pipeline, HTTP hardening, and audit logging.
  - `docs/security/PRIVACY_POLICY_REQUIREMENTS.md` — Data classification, farmer consent, k-anonymity aggregation, retention/erasure, and jurisdiction review checklist.
  - `docs/security/RISK_REGISTER.md` — Technical, scientific, operational, privacy, and local-environment risk register (`RISK-001` through `RISK-015`).
  - `docs/releases/RELEASE_POLICY.md` — Conventional commits, SemVer progression, approval boundaries, and rollback policy.
- Phase report:
  - `docs/phases/PHASE_0_CLOSURE_REPORT.md` — Verified environment inspection, deliverable matrix, quality gates, and Phase 1–2 prerequisites.

#### Notes
- No application source code, database migrations, trained models, or downloaded datasets are included in Phase 0.
- Local repository initialized on branch `main`; no remote configured and no push performed.
