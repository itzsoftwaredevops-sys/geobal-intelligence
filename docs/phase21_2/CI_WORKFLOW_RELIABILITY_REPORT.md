# GEOBAL INTELLIGENCE — CI Workflow Reliability Report (Phase 21.2, Workstream D)

**Workflow File:** [.github/workflows/ci.yml](../../.github/workflows/ci.yml)
**Status:** **PASS** *(structurally verified locally; live execution awaits push approval)*

## 1. Six Independent Required Jobs (Zero `continue-on-error` Masking)
| # | Job ID | Service Container | Timeout | Purpose |
| --- | --- | --- | --- | --- |
| 1 | `frontend` | None | `15m` | Frozen install, typecheck, lint, Vitest, 4 Next.js builds. |
| 2 | `backend-static-and-unit` | None | `15m` | Ruff (`app tests scripts`), MyPy, `security_audit.py`, `pytest -v tests`. |
| 3 | `postgres-migrations` | `postgis/postgis:16-3.4` | `10m` | `alembic` round-trip + verbatim `06d2184` historical populated `0001 -> 0002 -> 0001 -> 0002` + fresh install. |
| 4 | `backup-restore-drill` | `postgis/postgis:16-3.4` | `10m` | Encrypted backup, tamper/confirm refusal, isolated restore, PK/SRID/GiST parity. |
| 5 | `redis-worker-reliability` | `redis:7-alpine` | `10m` | Live Redis `test_redis_worker_reliability.py` (`GEOBAL_LIVE_REDIS_URL`). |
| 6 | `supply-chain-security` | None | `20m` | 4 Python locks, ML CPU smoke, `pip-audit`, Hadolint, Docker builds, Trivy `v0.77.0`, SBOMs. |

## 2. Why Failure Isolation Matters
Previously, a single `backend` job coupled migrations, backup drill, and live Redis sequentially — so exit `126` in `backup.sh` skipped live Redis entirely. Splitting into 6 independent jobs ensures:
- Live Redis tests **always** execute even if backup drill fails.
- Every failure stays independently visible and fails the workflow.
- Existing `push` and `pull_request` triggers on `main` are preserved intact.
- Health checks and explicit `timeout-minutes` guard every job.
