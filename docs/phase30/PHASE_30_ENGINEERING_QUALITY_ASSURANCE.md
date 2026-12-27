# Phase 30 — Engineering Quality Assurance

## 1. Track 30B — Offline Queue Regression Investigation (`RR-29-11`)

- **Affected File:** `apps/farmer-web/src/lib/offline/__tests__/offline.test.ts` (test `"halts mutation replay without auth session or on HTTP 401 expiry (NET-07/NET-08)"`).
- **Proven Root Cause:**
  - Both `InMemoryOfflineStore.listMutations()` and `IndexedDbOfflineStore.listMutations()` sort descending (`b.createdAt.localeCompare(a.createdAt)`).
  - `syncPendingMutations()` iterates `store.listMutations()` directly and `break`s on HTTP `401` / `403`.
  - The test enqueued `m1` and `m2` back-to-back on the real wall clock without fake timers: when both shared the same millisecond, JavaScript's stable sort preserved `[m1, m2]` (passing); when the wall clock ticked `1ms` between awaits, `listMutations()` returned `[m2, m1]`, causing `m2` to trigger `401`, halt immediately, and leave `m1.lastError === null`.
- **Production Impact Assessment:** `OfflineProvider.tsx` currently queues independent mutation kinds (`FIELD_DRAFT_CREATE`, `OBSERVATION_CREATE`, `ADVISOR_MESSAGE`) with no local foreign-key ordering dependency; therefore **zero production source change** is required to fix this test defect. Newest-first ordering is recorded honestly as `RR-30-05` for future FIFO evaluation if dependent writes are introduced.
- **Minimal Authorized Test Fix:**
  1. Wrapped `NET-07/NET-08` in `vi.useFakeTimers()` / `try ... finally { vi.useRealTimers(); }` at a fixed timestamp and asserted exact `attemptedIds === [m1.id]`, `m1.lastError` containing `"SESSION_EXPIRED"`, and `m2.attempts === 0` / `m2.lastError === null`.
  2. Added `P30-OFF-01` proving distinct timestamps (`T0` vs `T0 + 10ms`) sort `[newer, older]`, halt `401` before `older` (`PENDING`, `0` attempts, `null` error), preserve `id` and `idempotencyKey` across retriable `503` → `201` replay, and suppress duplicate attempts after `SYNCED`.

## 2. Track 30B — MyPy Mandatory Gate Reconciliation (`RR-29-12`)

**Evidence Source:** `.github/workflows/ci.yml` (`mypy app`) and `docs/phase25/PHASE_25_RESIDUAL_RISKS.md:15` (`RR-25-09`).  
**Tooling:** `mypy 2.5.0`, config `services/api/pyproject.toml` (`python_version = "3.12"`, `disallow_untyped_defs = true`, `warn_return_any = true`, `ignore_missing_imports = true`), interpreter `services/api/.venv/Scripts/python.exe`.

| Context | Classification | Command / Scope | Files | Errors | Exit |
| --- | --- | --- | --- | --- | --- |
| CI-equivalent | **Mandatory** | `services/api`: `mypy --python-executable .venv/Scripts/python.exe app` | `79` | **`0`** | **`0`** |
| Explicit config | **Mandatory** | `services/api`: `mypy --config-file pyproject.toml --python-executable .venv/Scripts/python.exe app` | `79` | **`0`** | **`0`** |
| Non-incremental | **Mandatory** | `services/api`: `mypy --no-incremental --config-file pyproject.toml --python-executable .venv/Scripts/python.exe app` | `79` | **`0`** | **`0`** |
| ML & CropVision | **Mandatory** | repo root: `mypy --config-file services/api/pyproject.toml --python-executable services/api/.venv/Scripts/python.exe ml services/cropvision` | `18` | **`0`** | **`0`** |
| Standalone scripts | **Mandatory** | repo root: `mypy --config-file services/api/pyproject.toml --python-executable services/api/.venv/Scripts/python.exe scripts` | `9` | **`0`** | **`0`** |
| Expanded `M2` | **Supplemental** | `services/api`: `mypy --config-file pyproject.toml --python-executable .venv/Scripts/python.exe --explicit-package-bases app tests scripts` | `145` | **`37`** | **`1`** |

- **Honest Residual Breakdown of Supplemental `M2` (`37` pre-existing errors in `18` untouched files; `0` in `app/`):**
  - `17` test files (`36` errors): `test_inference_rate_limiting.py` (`5`), `test_ml_pipeline.py` (`5`), `test_agro_advisor_api.py` (`3`), `test_inference_resource_integration.py` (`3`), `test_dr_readiness_and_tabletop.py` (`2`), `test_storage_compatibility_and_offhost_backup.py` (`2`), `test_worker_observability_and_ci.py` (`2`), `test_storage_logging_and_health_remediation.py` (`2`), `test_privacy_security_and_erasure.py` (`2`), `test_privacy_export_and_deletion.py` (`2`), `test_durable_job_reconciliation.py` (`2`), `test_users_privacy.py` (`1`), `test_food_security_api.py` (`1`), `test_phase25_upload_isolation.py` (`1`), `test_phase25_infra_and_storage.py` (`1`), `test_cropvision_admission.py` (`1`), `test_live_redis_durability.py` (`1`).
  - `1` script (`1` error): `scripts/verify_pg_migration_lifecycle.py` (`pk_rows`, previously documented as `RR-25-09`).
- No strictness weakened, no `# type: ignore` added, no files excluded, no production code touched.

## 3. Resource-Aware Sequential Execution Notes

Local host had ~`318 MiB` free RAM and ~`2.79 GiB` free disk at Phase 30 start. Local verification runs strictly sequentially. Local `pnpm build` is skipped to avoid host instability and verified via Linux CI (`4/4` builds). Exact final local + CI outputs are recorded in the Phase 30 IDE Closure Report.
