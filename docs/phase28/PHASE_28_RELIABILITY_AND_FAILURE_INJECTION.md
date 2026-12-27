# GEOBAL INTELLIGENCE — Reliability & Controlled Failure Injection (`28F`)

## Permitted Targets Only

All Phase 28 fault injections run strictly against dedicated synthetic test resources (`tmp_path`, in-memory queues/caches, disposable CI services). Existing local PostgreSQL 19, shared Redis, external providers, and host resources are never modified.

## Verified Controlled Scenarios

| Scenario | Mechanism | Verified Behavior |
| --- | --- | --- |
| Storage tamper (`P28-REL-01`) | Overwrite local synthetic object bytes | `503 STORAGE_INTEGRITY_ERROR`; CropVision backend NOT called (`calls` unchanged) |
| Redis admission outage (`P28-REL-02`) | Unreachable loopback `127.0.0.1:1` with `inference_admission_backend="redis"` | Fails closed (`503`); zero memory fallback; CropVision NOT called (`calls == 0`) |
| Quota exhaustion (`P28-E2E-03`) | Synthetic `user_max=2` limit | Call 1 `200`, Call 2 fails storage integrity, Call 3 `429` with `Retry-After` header |
| Worker crash & lease takeover (`P28-REL-04`/`05`) | Expired 5s lease on synthetic `DurableJob` | Active lease blocks Worker 2 (`LEASE_ACTIVE`); after expiry `reconcile_durable_jobs` recovers (`recovered_stale=1`) and Worker 2 claims |
| Stale fence & duplicate completion (`P28-REL-06`) | Worker 1 submits `expected_version=claim_1.version`; Worker 2 double-completes | Both return `False`; status remains `SUCCEEDED` |
| Backup tamper (`P28-REL-07`) | Append bytes to disposable SQLite backup | `verify_backup_checksum()` returns `False` |
| Offline/auth expiry (`P28-SEC-05`) | `401` / Account B switch | Sync halts on `401`/`403`; Account A drafts skipped untouched (`skippedForeignAccount=1`) |

## Honest Limitation

Controlled graceful Redis AOF restart and synthetic lease-expiry tests do **not** prove production RPO, RTO, multi-zone HA, or abrupt power-loss durability.
