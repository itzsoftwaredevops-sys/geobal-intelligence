# GEOBAL INTELLIGENCE — Phase 20.1 Test & Verification Evidence

**Date:** 2026-12-23
**Baseline Commit:** `06d2184e384e3e1a988c10f12434d9d95a244136`
**Environment:** Windows 11, Python `3.14.5` (`services/api/.venv`), `pytest 9.2.0`, `ruff 0.17.6`, `mypy 2.5.0`, Git Bash, `~1.26 GiB` free disk on `C:\`.

## 1. Executed Checks & Results
| Check | Command | Result | Exit Code | Status |
| --- | --- | --- | --- | --- |
| **Alembic heads** | `alembic heads` | `20261223_0002 (head)` (linear, 0 branches) | `0` | **Verified** |
| **Alembic history** | `alembic history --verbose` | `base -> 20261222_0001 -> 20261223_0002` | `0` | **Verified** |
| **Ruff** | `python -m ruff check services/api` | `All checks passed!` (after replacing 3 f-string test counts with `sa.select(...).select_from(sa.table(...))`) | `0` | **Verified** |
| **MyPy** | `python -m mypy services/api/app` | `Success: no issues found in 76 source files` | `0` | **Verified** |
| **Full backend Pytest** | `python -m pytest services/api/tests -q` | `97 passed, 1 warning in 97.81s` (+2 new migration tests vs Phase 20 `95`) | `0` | **Verified** |
| **Static security audit** | `python scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=220 FINDINGS=0` | `0` | **Verified** |
| **Bash syntax check** | `bash -n infrastructure/database/backup.sh infrastructure/database/restore.sh` | Valid syntax | `0` | **Verified** |
| **GitHub Actions CI (prior push)** | Run [51378718030](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51378718030) on `06d2184` | `3/3` jobs `SUCCESS` (`Backend` `1m24s`, `Supply-Chain Security` `2m38s`, `Frontend` `1m28s`) | `0` | **Verified** *(for `06d2184`)* |

## 2. Checks NOT Verified Locally (Exact Reasons)
- **Live PostgreSQL 16 + PostGIS 3.4 populated `0001 -> 0002 -> 0001 -> 0002`:** **Not verified** (no local PostgreSQL/Docker runtime; `~1.26 GiB` free disk).
- **Live PostgreSQL 16 + PostGIS 3.4 fresh install of Phase 20.1 corrective commit (`_INITIAL_40_TABLES`):** **Not verified** (awaits next authorized push to GitHub Actions).
- **Live Redis `BLMOVE` / restart / persistence test:** **Not verified** (no local Redis daemon; persistence remains off per `DR-004`).
- **Live object-storage provider integration tests:** **Not verified** (pending `INF-001`).
- **Live `backup.sh`/`restore.sh` drill:** **Not verified** (requires disposable PG 16/PostGIS 3.4).
