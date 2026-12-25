# Phase 23.1 — Engineering Regression Verification

**Project:** GEOBAL INTELLIGENCE
**Phase:** 23.1 — Track L
**Date:** `2026-12-25`
**Scope:** Documentation-only consolidation; zero application, DB, infra, Compose, CI, or lockfile changes (`PROTECTED_CHANGED=[]`).

---

## 1. Fresh Local Verification Results

| Check / Command | Status | Result | Exit Code | Comparison vs Prior Baseline (`8778726`) |
| --- | --- | --- | --- | --- |
| `services/api/.venv/Scripts/python.exe -m ruff check services/api` | **`PASSED`** | `All checks passed!` | `0` | Matches baseline |
| `services/api/.venv/Scripts/python.exe -m ruff check --config services/api/pyproject.toml ml` | **`PASSED`** | `All checks passed!` | `0` | Matches baseline |
| `services/api/.venv/Scripts/python.exe -m mypy services/api/app ml` | **`PASSED`** | `Success: no issues found in 87 source files` | `0` | Matches baseline |
| `services/api/.venv/Scripts/python.exe scripts/security_audit.py` | **`PASSED`** | `SECURITY_AUDIT_SCANNED_FILES=237 FINDINGS=0` | `0` | Matches baseline *(does NOT clear `pillow==13.0.0` CVE)* |
| `services/api/.venv/Scripts/python.exe -m pytest services/api/tests -q` | **`PASSED`** | **`168 passed, 1 skipped, 1 warning`** in `270.15s` | `0` | Exact count match (`0` regressions) |
| Protected engineering paths check | **`PASSED`** | `PROTECTED_CHANGED=[]` | `0` | Clean |
| `git diff --check` | **`PASSED`** | Clean | `0` | Clean |
| Disk space (`C:`) | **`VERIFIED`** | Start `1,503,383,552` B (`~1.40 GiB`) → End `1,464,565,760` B (`~1.36 GiB`) | — | Safely above `1.0 GiB` |
| Remote GitHub Actions CI (`HEAD`) | **`NOT_RUN_OR_NOT_VERIFIED`** | No push authorized | — | Prior runs (`51574741109`, `51591942311`, `51602955973`) apply strictly to earlier commits |

## 2. Exact Skips & Warnings Disclosed

- **Skipped (`1`):** `services/api/tests/test_redis_worker_reliability.py:177` (`GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI`).
- **Warning (`1`):** `StarletteDeprecationWarning` (`fastapi/testclient.py:1` — using `httpx` with `starlette.testclient` is deprecated).
- **Not executed:** Frontend checks (`apps/`, `packages/` — untouched), local `pip-audit` (not installed), live PostgreSQL 16/Redis 7/cloud storage tests (unauthorized / absent locally).
