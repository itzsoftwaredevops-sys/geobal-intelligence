# Phase 29 — Reliability and Recovery Assurance

**Database Engine:** PostgreSQL 16 + PostGIS 3.4 (Alembic head `20261226_0003`)  
**Queue / Rate-Limit Engine:** Redis 7 (`7.4.12` in historical Run `#66`)  
**Off-Host Recovery Status:** **NOT VERIFIED** (`DR-001`–`DR-005` remain `OPEN`)

---

## 1. Verified Ephemeral CI Controls (Historical Run `#66`, Re-Verify on Phase 29 Commit)

| Capability | Verification Harness | Historical Run `#66` Evidence |
| --- | --- | --- |
| **Migration Lifecycle** | `services/api/scripts/verify_pg_migration_lifecycle.py` | Historical `0001 -> 0002 -> 0003 -> 0002 -> 0003` (`40 -> 42 -> 43 -> 40 -> 43` app tables, `8` GiST indexes). |
| **Query Plan Sanity** | `services/api/scripts/verify_phase28_pg_query_plans.py` | `PHASE28_PG_QUERY_ASSESSMENT_VERIFIED=true`: `tenant_farms_paginated` `0.021ms`, `tenant_observations_joined` `0.039ms`, `postgis_farms_bbox` `Index Scan 0.047ms`, `review_queue_diagnoses` `0.027ms`. |
| **Encrypted Backup & Restore Drill** | `infrastructure/database/run_backup_restore_drill.sh` | `schema_version=20261226_0003`, `restore_seconds=1`, `DR_MANIFEST_VERSION=2.0`, HMAC verification, wrong-key rejection, tamper rejection, and unsafe-target rejection all `true`. |
| **Live Redis 7 Reliability** | Live Redis CI job | `LIVE_INFERENCE_REDIS_VERSION=7.4.12`, `32/32` checks, Lua atomicity, reconciliation, and AOF graceful restart all `true`. |
| **Synthetic API Benchmark** | Phase 28 benchmark harness | `PHASE28_BENCHMARK_VERIFIED=true` (`420/420` synthetic requests). |

## 2. Explicit Reliability Limitations (Why `DR-001`–`DR-005` Stay `OPEN`)

- Ephemeral single-node CI drills (`restore_seconds=1` on tiny synthetic DB) do **NOT** prove production RPO/RTO under multi-GB/TB scale, network partitions, or region loss (`DR-001`, `DR-002`).
- Off-host encrypted backup upload to independent object storage and automated retention/purge scheduling are **not yet provisioned** (`INF-001`, `DR-001`, `DR-005`).
- On-call ownership, formal incident response tabletop exercises, and stakeholder notification drills have not been executed (`DR-003`, `DR-004`).
- In-process/synthetic benchmarks (`420/420`) do **NOT** establish production concurrent-user capacity, tail latency under load, or mobile network resilience.
