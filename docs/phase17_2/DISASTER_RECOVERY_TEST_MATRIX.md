# GEOBAL INTELLIGENCE — Disaster Recovery Test Matrix

**Phase:** Phase 17.2 — Workstream D
**Date:** 2026-12-23
**Honesty Rule:** Only scenarios executed with captured output are marked `TESTED`. All live/staging infrastructure drills remain `UNTESTED` until executed on isolated target infrastructure.

---

| # | Recovery Scenario | Target Environment | Status | Evidence / Exact Gap |
| --- | --- | --- | --- | --- |
| 1 | Online consistent snapshot + SHA-256 manifest + restore + 40-table row parity | Disposable local SQLite DB | **TESTED (PASS)** | `services/api/tests/test_production_hardening.py::test_backup_and_restore_drill_and_tamper_rejection` (passes inside `82 passed` pytest suite) |
| 2 | Tampered backup rejection via SHA-256 mismatch | Disposable local SQLite DB | **TESTED (PASS)** | Verified inside `test_production_hardening.py` |
| 3 | PostGIS 3.4 schema `upgrade head → downgrade base → upgrade head` | GitHub Actions Ubuntu + `postgis/postgis:16-3.4` | **TESTED (PASS in CI)** | CI Run `51293605650` (`7db8237`, Backend job `158450756069`) |
| 4 | `backup.sh` (`pg_dump --format=custom`) + `restore.sh --confirm-restore` + `PostGIS_Version()` + row parity | Isolated PostgreSQL 16 + PostGIS 3.4 | **UNTESTED** | Requires staging/CI disposable Postgres container drill (no local Postgres daemon) |
| 5 | `restore.sh` refusal without `--confirm-restore` & missing `.sha256` rejection | Isolated bash/Postgres environment | **UNTESTED** | Logic inspected in `infrastructure/database/restore.sh`; live shell execution pending |
| 6 | Continuous WAL archiving / Point-in-Time Recovery (PITR) | Staging PostgreSQL 16 | **UNTESTED** | Not yet configured (depends on approved RPO) |
| 7 | Redis crash recovery & `geobal:jobs` / `geobal:dlq` durability | Staging Redis 7 | **UNTESTED** | Compose disables persistence (`--save "" --appendonly no`); AOF or DB reconciliation decision pending |
| 8 | Object storage accidental deletion recovery & `sha256_hash` reconciliation | Approved S3 provider staging bucket | **UNTESTED / BLOCKED** | Blocked on Workstream B owner provider approval |
| 9 | Timed end-to-end RTO/RPO measurement under realistic dataset size | Dedicated staging environment | **UNTESTED / BLOCKED** | Requires owner-approved RPO/RTO targets and staging infrastructure |
| 10 | Encrypted off-site backup key rotation & cold-start decrypt restore | Dedicated staging environment | **UNTESTED** | Pending cloud/KMS architecture approval |
