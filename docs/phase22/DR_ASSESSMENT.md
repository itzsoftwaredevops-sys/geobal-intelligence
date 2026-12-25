# Phase 22 Track B6 — Disaster Recovery Assessment & Evidence Matrix

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B6 — Disaster Recovery, Backup/Restore Assurance & Operational Recovery Readiness
**Date:** `2026-12-25`
**Starting Baseline:** `b69d74a42d2ea0a02ab786039db290cf23223871` (`main == origin/main`)
**Overall B6 Verdict:** **`B — CONDITIONALLY VERIFIED`**

---

## 1. Cross-Phase Evidence Reconciliation Matrix (Phases 20 → 22 B5)

Allowed statuses: `VERIFIED`, `CONDITIONALLY VERIFIED`, `NOT VERIFIED`, `NOT IMPLEMENTED`, `BLOCKED`, `OWNER DECISION REQUIRED`.

| Capability | Existing Implementation | Previous Evidence | Current Verification | Status |
| --- | --- | --- | --- | --- |
| PG 16 logical backup & restore scripts | [backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh), [install_pg16_clients.sh](../../infrastructure/database/install_pg16_clients.sh) | CI Run `#32` (`51574741109`) & `#34` (`51591942311`): PG `16.16`/`16.4`, `restore_seconds=1`, `fk_join=1`, `gist_indexes=8`, `src_unchanged=true` | B6 added `"encryption_algorithm"` to `.meta.json`; Git Bash `-n` + unit/parity tests pass; **no local PG 16 binary** (host has unrelated `postgresql-x64-19`) | `CONDITIONALLY VERIFIED` |
| Backup encryption (current cipher) | `openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt` | Mandatory encryption, missing-key exit `2`, tamper rejection verified in CI `#32`/`#34` | Unchanged; AEAD v2 ADR exists (`ADR_001`), implementation awaiting `DR-005` | `CONDITIONALLY VERIFIED` |
| Backup manifest & `OffHostBackupCoordinator` parity | `backup.sh` `.meta.json` ↔ [offhost_backup.py](../../services/api/app/services/offhost_backup.py) | Gap discovered in B6: `backup.sh` omitted `"encryption_algorithm"` | Fixed in `backup.sh` (`"aes-256-cbc-pbkdf2-sha256"`); verified via `test_dr_readiness_and_tabletop.py` | `VERIFIED` |
| Continuous WAL archiving / PITR | None configured | Documented gap in Phase 17.2/18/22 | None added (requires `DR-001`/`DR-002` + managed PG) | `NOT IMPLEMENTED` |
| Historical migration `0001` → `0002` populated lifecycle | [verify_pg_migration_lifecycle.py](../../services/api/scripts/verify_pg_migration_lifecycle.py) | Verified in CI `#32`/`#34` against verbatim `06d2184` migration `0001` | Preserved untouched; no local PG 16 re-run | `CONDITIONALLY VERIFIED` |
| Off-host backup state machine (7 states) | [offhost_backup.py](../../services/api/app/services/offhost_backup.py) | B4 loopback mock tests (16 scenarios) | Re-verified in B6 (`DR-EX-02`–`DR-EX-05`); **no live upload** | `CONDITIONALLY VERIFIED` |
| Real cloud S3 storage & off-host durability | [storage.py](../../services/api/app/adapters/storage.py) (SigV4, `HeadBucket`, multipart, redaction) | B4/B4.1 loopback mock only; `docker-compose.yml` `minio/*` returns `HTTP 404` | No cloud account / provider approved (`INF-001`) | `BLOCKED` |
| Presigned URL & credential redaction | [logging.py](../../services/api/app/core/logging.py) (`redact_presigned_urls`, `httpx`/`httpcore` `WARNING`) | B4.1 `43/43` targeted + `157 passed` | Re-verified in B5 (`redis://`/`rediss://`/`postgresql*://` added) | `VERIFIED` |
| S3 `HeadBucket` health-check semantics | `S3ObjectStorageAdapter.health_check()` + `ComponentHealth` fields | B4.1 loopback tests (`200`, `404`, `401`, `403`, `5xx`, timeouts) | Live provider `HeadBucket` IAM behavior not tested | `CONDITIONALLY VERIFIED` |
| Backup retention & lifecycle enforcement | `select_expired_backups()` / `prune_expired_backups()` (pure Python) | Unit-tested boundary logic in B4 | No approved policy, no automated schedule, no object lock (`DR-003`) | `OWNER DECISION REQUIRED` |
| Least-privilege PG recovery roles | [least_privilege_roles.sql](../../infrastructure/database/templates/least_privilege_roles.sql) | Static security test (`test_pg_role_template_security.py`) | B6 recovery-invariant checks pass; **live PG 16 execution not run** | `NOT VERIFIED` |
| Redis durability (RDB / AOF) | `docker-compose.yml`: `--save "" --appendonly no` | Inspected in B5; ephemeral in Compose & CI | No local Redis 7 binary/container; `DR-004` pending | `OWNER DECISION REQUIRED` |
| Redis queue observability & worker recovery | [queue.py](../../services/api/app/adapters/queue.py), [worker.py](../../services/api/app/worker.py), [observability.py](../../services/api/app/core/observability.py) | B5 `160 passed, 1 skipped` (fake Redis command tests) | Re-verified in B6 (`DR-EX-06`–`DR-EX-08`); **live Redis 7 queue-age not run locally** | `CONDITIONALLY VERIFIED` |
| Privacy deletion durability (`AccountDeletionRequest`) | [privacy.py](../../services/api/app/services/privacy.py) (DB-backed pending state) | Verified in Phase 20–21 CI & B6 `DR-EX-11` | Live S3 blob deletion & historical backup expiry pending `INF-001`/`DR-003` | `CONDITIONALLY VERIFIED` |
| RPO / RTO targets & recovery ownership | [DR_RPO_RTO_OWNER_DECISIONS.md](./DR_RPO_RTO_OWNER_DECISIONS.md) | `DR-001`–`DR-005` drafted in Phase 18/19 | All 5 remain `PENDING_OWNER_DECISION` | `OWNER DECISION REQUIRED` |

## 2. Assurance Level Separation (Off-Host Storage)

| Assurance Level | Status | Basis |
| --- | --- | --- |
| 1. Storage contract verification (unit + loopback SigV4 mock) | `VERIFIED` (local) | B4/B4.1 24-item matrix + B6 manifest parity |
| 2. Real provider integration (R2 / S3 / B2 / RustFS / Garage) | `NOT VERIFIED` | Blocked on `INF-001` owner approval |
| 3. Actual off-host durability (cross-host / versioning / WORM) | `NOT VERIFIED` | `backup.sh` still writes `"off_host_uploaded": false` |
| 4. Remote encrypted download & isolated PG 16 restore | `NOT VERIFIED` | No live remote backup exists |

## 3. Redis Failure Modes (`A`–`P`) & State Classification

- **Authoritative business state (PostgreSQL):** Users, orgs, farms/fields/PostGIS polygons, observations, image metadata + `sha256_hash`, diagnoses, alerts, audit logs, `account_deletion_requests`, `idempotency_records`. Survives total Redis loss.
- **Ephemeral/non-authoritative Redis state:** Rate-limit counters, API caches, `geobal:jobs`, `geobal:processing`, `geobal:processing:meta`, `geobal:dlq`. **100% lost on restart/crash under current `--save "" --appendonly no`.**

| ID | Failure Mode | Impact Under Current Config | Reconstructible from PG? |
| --- | --- | --- | --- |
| A | Redis process restart | All queues, processing, meta, DLQ, cache, rate limits lost | Only DB-backed workflows (`account_deletion_requests`) |
| B | Redis host restart | Same as A | Same as A |
| C | Abrupt power loss | Same as A | Same as A |
| D | Redis data dir loss | Same as A (plus lost AOF if later enabled without replication/backup) | Same as A |
| E | Queue loss (`geobal:jobs`) | Pending transient jobs dropped | Only if DB table tracks pending work |
| F | Processing-list loss | In-flight jobs unrecoverable via `requeue_abandoned()` | Only DB-backed workflows |
| G | Metadata loss (`processing:meta`) | Next `requeue_abandoned()` treats entries without timestamp as expired & recovers them | N/A (safe conservative recovery) |
| H | DLQ loss (`geobal:dlq`) | Operator forensic/replay entries permanently lost | Partial via structured logs / `audit_logs` |
| I | Cache loss | Cold cache miss storm; safe functionally | Yes |
| J | Rate-limit counter loss | Brief rate-limit window reset | No (ephemeral security trade-off) |
| K | Redis down during enqueue | Enqueue raises; DB write may commit if not reconciled | Requires reconciliation sweep / retry |
| L | Redis down during `ACK` | Fixed in B5: `ack_failed`, job stays in `processing` for recovery | Re-runs under idempotency |
| M | Redis down during recovery | `requeue_abandoned()` fails cleanly; retries next interval | Safe |
| N | Redis restored with stale state | Duplicate/obsolete jobs may run | Handlers must verify authoritative PG state |
| O | Redis down, PG healthy | `/health/ready` returns `503`; cache/queue/rate-limit degraded | PG remains intact |
| P | PG down, Redis healthy | `/health/ready` returns `503`; DB-dependent workers fail & retry/DLQ | Redis cannot serve authoritative reads |

## 4. Security & Privacy Summary

- Backup artifacts & manifests created with `umask 077` (`0600`), directory `0700`, plaintext temp dump cleaned via `trap cleanup EXIT`, `PGPASSWORD` unset immediately after use.
- **Residual gap:** Current cipher (`AES-256-CBC` PBKDF2-SHA256) is **unauthenticated** (integrity checked via separate `.sha256` manifest, not AEAD tag). Migration to AEAD (`AES-256-GCM` / `age`) remains proposed in [ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md](./ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md) pending `DR-005`.
- No secrets, encryption keys, presigned URLs, or farmer PII exist in any B6 documentation or test fixture.
