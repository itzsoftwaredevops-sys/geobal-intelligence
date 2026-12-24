# CI Node 24 Modernization Report (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-B`
**Date:** 2026-12-24
**Workflow Audited:** [.github/workflows/ci.yml](../../.github/workflows/ci.yml)

---

## 1. Upstream Node 24 Action Verification

Every upgraded action tag was verified directly via the GitHub Releases API and each action's upstream `action.yml` (`runs.using`):

| Action | Previous Pin | New Pin | Latest Upstream Tag (Published) | `runs.using` | Input Compatibility |
| --- | --- | --- | --- | --- | --- |
| `actions/checkout` | `@v4` | **`@v7`** | `v7.0.1` (`2026-07-20`) | `node24` | Compatible (`fetch-depth` default unchanged; fork-PR hardening defaults) |
| `actions/setup-python` | `@v5` | **`@v7`** | `v7.1.0` (`2026-10-22`) | `'node24'` | Compatible (`python-version: "3.12"`) |
| `actions/setup-node` | `@v4` | **`@v7`** | `v7.2.0` (`2026-12-02`) | `node24` | Compatible (`node-version: "22"`, `cache: "pnpm"`) |
| `pnpm/action-setup` | `@v4` | **`@v6`** | `v6.1.1` (`2026-11-03`) | `node24` | Compatible (`version: 12.30.1`; `pnpm v12` uses native package executable) |
| `actions/upload-artifact` | `@v4` | **`@v7`** | `v7.0.2` (`2026-10-07`) | `'node24'` | Compatible (`name`, `path`, `if-no-files-found`, `retention-days`) |

Runner compatibility: GitHub Actions Run `#32` (`51574741109`) executed on runner version `2.338.2` (`>= v2.327.1` minimum required for Node 24).

Unchanged pinned non-JS/Docker actions:
- `hadolint/hadolint-action@v3.5.0` (container/binary action)
- `aquasecurity/trivy-action@v0.36.0` (aligned with `trivy v0.77.0`)

## 2. Preserved CI Guarantees

- All **6 independent required jobs** preserved (`frontend`, `backend-static-and-unit`, `postgres-migrations`, `backup-restore-drill`, `redis-worker-reliability`, `supply-chain-security`).
- Zero `continue-on-error` masking added to any required job.
- `permissions: contents: read` least-privilege scope preserved.
- Zero test coverage removed; zero security gates weakened.

## 3. Live Verification Status (Reconciled in Phase 22.1)

- Local structural regression tests: **`PASS`** (`test_worker_observability_and_ci.py`).
- Live GitHub Actions execution (Run [`#34` / `51591942311`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51591942311), commit `3e008c63d9b87b146cb19433eb7a68843d48a708`): **`PASS` (`6/6` jobs, `0` Node.js 20 deprecation warnings)**.
- Verified resolved action SHAs: `checkout@v7` (`3d3c42e5`), `setup-python@v7` (`6d4fd22b`), `pnpm/action-setup@v6` (`73e46992`), `setup-node@v7` (`8fccf151`), `upload-artifact@v7` (`cf430e03`).
