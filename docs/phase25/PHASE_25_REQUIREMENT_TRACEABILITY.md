# GEOBAL INTELLIGENCE — Phase 25 Requirement Traceability

## 1. Workstream-to-Evidence Mapping

| Workstream | Commit Scope | Automated Verification |
| --- | --- | --- |
| `25A` Config contracts | `d15b437` (`config.py`, `.env.example`) | `test_phase25_infra_and_storage.py`, standalone import check |
| `25B` Bounded storage & integrity | `311912a` (`storage.py`, `observability.py`, `main.py`, `crop_health.py`) | `test_phase25_infra_and_storage.py` |
| `25C` Backup/restore v2.0 HMAC | `70908ba` (`backup.sh`, `restore.sh`, `run_backup_restore_drill.sh`) | `bash -n`, PG 16 CI drill (`DR_HMAC_VERIFIED=true`) |
| `25D` Durable jobs & Redis AOF | `73cfacd` (`operations.py`, `0003` migration, `job_reconciliation.py`, `worker.py`, `verify_redis_aof_persistence_ci.py`) | `test_durable_job_reconciliation.py`, PG migration CI, live Redis 7 CI (`DRJ-01`–`DRJ-10`, AOF) |
| `25E` Process & upload isolation | `c9f471d`, `335d1eb` (`worker_process.py`, `cropvision/app/main.py`, `upload_admission.py`, `api/app/main.py`, `crop_health.py`) | `test_phase25_process_isolation.py`, `test_phase25_upload_isolation.py`, Linux `ISO-28` CI |
| `25F` Container & proxy guardrails | `17a2718` (`docker-compose.yml`, `nginx.conf`, `verify_infra_and_proxy_ci.py`) | CI `INFRA_PROXY_CI_VERIFIED=true` |
| `25G` CI hardening | `044c41b` (`.github/workflows/ci.yml`, `test_worker_observability_and_ci.py`) | Exact-HEAD 6-job GitHub Actions CI run |
| `25H` Observability & E2E-25 | `8777b1a` (`test_phase25_observability_and_e2e.py`) | Low-cardinality/canary checks + synthetic E2E-25 |
| `25I` Docs & runbook | Docs commit (`OPERATIONAL_RUNBOOK.md`, `docs/phase25/*.md`) | Diff review & link accuracy |
| `25J` Publication & remote CI | Fast-forward push to `origin/main` | `gh run watch` 6/6 jobs green |

## 2. Operational Readiness Tabletop Scenarios (`OPS-01`–`OPS-14`)

> All scenarios below are **tabletop walkthroughs** (NOT live production incident simulations).

| ID | Scenario | Expected Safeguard / Runbook Action | Verification Basis |
| --- | --- | --- | --- |
| `OPS-01` | Placeholder creds in `production` | Startup fails fast with `ValueError`; secrets redacted in `repr` | Unit (`25A`) |
| `OPS-02` | S3 returns HTTP 302 redirect | `httpx.Client(follow_redirects=False)` refuses redirect; fails closed | Unit (`25B`) |
| `OPS-03` | Stored image byte tampered in bucket | Incremental SHA-256 mismatch raises `503 STORAGE_INTEGRITY_ERROR`; inference not called | Unit (`25B`) |
| `OPS-04` | Backup ciphertext or `.meta.json` tampered | `restore.sh` rejects HMAC mismatch before invoking decryption | CI drill (`25C`) |
| `OPS-05` | Restore run against wrong decryption key | Rejected before database mutation | CI drill (`25C`) |
| `OPS-06` | Restore accidentally targets non-local DB | Blocked unless `ALLOW_NONLOCAL_RESTORE=1` explicitly supplied | CI drill (`25C`) |
| `OPS-07` | Worker crashes mid-job leaving stale lease | `reconcile_durable_jobs` reclaims expired lease via optimistic `version` fencing | Unit + live Redis CI (`25D`) |
| `OPS-08` | Redis restarts with AOF enabled | Committed keys survive controlled container restart; DB remains source of truth | Container CI (`25D`) |
| `OPS-09` | Redis loses volatile queue completely | `reconcile_durable_jobs(..., requeue_queued=True)` rebuilds queue from `durable_jobs` | Unit + live Redis CI (`25D`) |
| `OPS-10` | Inference child hangs indefinitely | Supervisor executes `terminate -> wait -> kill -> reap`; returns `WORKER_EXECUTION_TIMEOUT` | Unit + Linux CI (`25E`) |
| `OPS-11` | Inference child crash-loops repeatedly | Circuit breaker halts spawning with `WORKER_RESTART_LIMIT_REACHED` | Unit (`25E`) |
| `OPS-12` | Upload burst saturates API concurrency | Auth checked before slot; excess returns immediate `503 UPLOAD_OVERLOADED`; `/health/live` stays `200` | Unit (`25E`) |
| `OPS-13` | External caller probes `/metrics` via Nginx | Edge proxy returns `403` | CI `nginx -t` + contract (`25F`) |
| `OPS-14` | Secret/UUID injected into metric label | Bounded allowlist collapses unknown labels to `"other"`; zero PII emitted | Unit + E2E-25 (`25H`) |
