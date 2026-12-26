# GEOBAL INTELLIGENCE — Phase 25 Engineering Plan

**Phase:** 25 — Infrastructure, Resilience, Operational Engineering, Resource Isolation & Deployment Readiness  
**Protocol:** Accelerated Milestone Execution Protocol (`AMEP`)  
**Budget:** `USD 0.00` (strict zero-spend)  
**Baseline Commit:** `da2ef79cd43d44592a48bd57cb6c66fe6fcaef82` (`main`)

## 1. Workstreams (`25A`–`25J`)

| Workstream | Objective | Primary Artifacts |
| --- | --- | --- |
| `25A` | Configuration contract & secret-safe validation | `services/api/app/core/config.py`, `.env.example` |
| `25B` | Bounded streamed storage retrieval & SHA-256 integrity | `services/api/app/adapters/storage.py`, `services/api/app/api/crop_health.py` |
| `25C` | Backup/restore v2.0 Encrypt-then-MAC HMAC & safety guards | `infrastructure/database/backup.sh`, `restore.sh`, `run_backup_restore_drill.sh` |
| `25D` | Durable job reconciliation (`0003` migration) & Redis AOF verifier | `services/api/app/services/job_reconciliation.py`, `alembic/versions/20261226_0003_add_durable_jobs.py`, `scripts/verify_redis_aof_persistence_ci.py` |
| `25E` | CropVision subprocess isolation & bounded API upload processing | `services/cropvision/app/worker_process.py`, `services/api/app/services/upload_admission.py` |
| `25F` | Container runtime limits, network segmentation & Nginx guardrails | `docker-compose.yml`, `infrastructure/docker/nginx.conf`, `scripts/verify_infra_and_proxy_ci.py` |
| `25G` | CI hardening across all 6 jobs | `.github/workflows/ci.yml` |
| `25H` | Low-cardinality operational observability & synthetic E2E-25 | `services/api/app/core/observability.py`, `tests/test_phase25_observability_and_e2e.py` |
| `25I` | Operational documentation, runbook & risk traceability | `docs/operations/OPERATIONAL_RUNBOOK.md`, `docs/phase25/*.md` |
| `25J` | Controlled fast-forward push & exact-commit 6-job CI verification | GitHub Actions remote verification |

## 2. Explicit Non-Goals & Boundaries

- Zero external spending, cloud provisioning, live storage activation, domain registration, or production deployment.
- Zero changes to dependency manifests/lockfiles (`package.json`, `pnpm-lock.yaml`, `requirements*.lock`).
- Zero edits to historical migrations (`0001`, `0002`), owner decisions, or vulnerability exceptions (`GHSA-rr9w-vmjp-9cg9`).
- Zero Phase 26 AI/ML model training or dataset acquisition (`CROPVISION_MODEL_STATUS = NOT_TRAINED`).
- All `16/16` operational blockers remain `OPEN`; `CONTROLLED_PILOT = BLOCKED`; `PRODUCTION_GA = NO_GO`; `v1_0_0_release_eligible = false`.
