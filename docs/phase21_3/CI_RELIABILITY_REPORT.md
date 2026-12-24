# CI RELIABILITY REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24

## 1. Workflow Architecture ([ci.yml](../../.github/workflows/ci.yml))

All **6 independent required jobs** are preserved with explicit `timeout-minutes` and zero `continue-on-error` masking on required gates:

| Job | Timeout | Prior Run `51562208726` | Phase 21.3 Change |
| --- | --- | --- | --- |
| `frontend` | `15m` | `PASS` (`1m37s`) | Unchanged |
| `backend-static-and-unit` | `15m` | `PASS` (`1m1s`) | Unchanged (now runs new `test_pg_backup_compatibility.py`) |
| `postgres-migrations` | `10m` | `PASS` (`45s`) | Unchanged |
| `backup-restore-drill` | `10m` | `FAIL` (`42s`) | Pins PG 16 clients (`postgresql-client-16` / `/usr/lib/postgresql/16/bin`, container-wrapper fallback), runs `check_pg_compat.py --expected-major 16`, then executes expanded D1–D34 drill |
| `redis-worker-reliability` | `10m` | `PASS` (`1m2s`) | **Untouched** — live Redis 7 C1–C18 verified `PASS` in Run `51562208726` |
| `supply-chain-security` | `20m` | `PASS` (`2m57s`) | Unchanged |

## 2. Notable CI Observation (Non-Blocking Warning)

GitHub Actions emitted a Node.js 20 deprecation warning forcing `actions/checkout@v4`, `actions/setup-node@v4`, `actions/setup-python@v5`, `pnpm/action-setup@v4`, and `actions/upload-artifact@v4` onto Node.js 24. Tracked as a future maintenance item (outside Phase 21.3 scope to keep diffs minimal).

## 3. Live CI Verification Status

- Live Redis 7 worker reliability (`C1–C18`): **`PASS`** (Run `51562208726`, Job `159359951165`).
- Live PostgreSQL/PostGIS migration lifecycle (`0001 -> 0002 -> 0001 -> 0002`): **`PASS`** (Run `51562208726`, Job `159359950988`).
- Live PostgreSQL 16 encrypted backup & restore drill (Phase 21.3 fix): **`NOT VERIFIED`** (awaiting owner approval to push to `main`).
