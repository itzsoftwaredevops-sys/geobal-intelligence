# GEOBAL INTELLIGENCE — Phase 25 Resilience & Recovery

**Scope:** Local/ephemeral CI recovery safeguards only.  
**External Off-Host Backup:** `NOT VERIFIED` (`external_off_host_backup_verified = false`).  
**Production RPO/RTO:** `NOT VERIFIED` (requires live cloud DR drills & owner-approved targets).

## 1. Backup & Restore Safeguards (`infrastructure/database/`)

- `backup.sh` preserves `AES-256-CBC` with `PBKDF2` (`600000` iterations) and adds **v2.0 Encrypt-then-MAC (`HMAC-SHA256`)** manifest integrity:
  - `manifest_version: "2.0"`
  - `backup_id`
  - `encryption_authenticated: false` (honestly distinguishes CBC+HMAC from native AEAD)
  - `ciphertext_hmac_sha256` and `manifest_hmac_sha256`
  - Atomic temp-file write + rename (`mv`) with partial artifact cleanup on `EXIT`.
- `restore.sh` verifies v2.0 HMACs **before** invoking decryption, logs a compatibility notice for v1 manifests, and refuses non-local database targets unless `ALLOW_NONLOCAL_RESTORE=1` is explicitly supplied.
- `run_backup_restore_drill.sh` validates schema revision `20261226_0003` and runs negative tests for wrong decryption key, tampered `.meta.json` manifest, and unsafe non-local target rejection.

## 2. Durable Job Reconciliation (`20261226_0003_add_durable_jobs.py`)

- Additive, reversible Alembic migration adding `durable_jobs` (`43` application tables total). Historical revisions `0001` and `0002` are untouched.
- `services/api/app/services/job_reconciliation.py` provides:
  - `create_durable_job`, `dispatch_durable_job`, `claim_durable_job` (optimistic `version` fencing), `complete_durable_job`, `fail_durable_job` (secret-safe error codes), and `reconcile_durable_jobs` (stale lease recovery, pending dispatch, due retry scheduling, optional `requeue_queued=True` queue reconstruction).
- Verified against live Redis 7 in CI (`test_live_redis_durability.py`, `DRJ-01`–`DRJ-10`).

## 3. Isolated Redis 7 AOF Persistence Check (`scripts/verify_redis_aof_persistence_ci.py`)

- Runs an isolated disposable `redis:7-alpine` container configured with AOF persistence in CI, writes sentinel records, performs a controlled restart, and verifies persistence of committed keys.
- **Honest Caveat:** Validates container-level AOF restart semantics only — does NOT verify managed HA Redis failover, multi-AZ replication, or production durability SLAs.

## 4. Historical Migration Preservation

- `services/api/scripts/verify_pg_migration_lifecycle.py` uses `historical_metadata_scope()` to temporarily mask `durable_jobs` while executing the SHA-pinned `06d2184` historical fixture, proving `0001 -> 0002 -> 0003 -> 0002 -> 0003` upgrade/downgrade/re-upgrade fidelity without mutating historical fixtures.
