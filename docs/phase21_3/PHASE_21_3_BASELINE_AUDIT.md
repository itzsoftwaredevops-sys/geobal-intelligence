# PHASE 21.3 — BASELINE AUDIT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3 — PostgreSQL 16 Client/Server Compatibility, Encrypted Restore Verification & Backup Reliability Closure
**Date:** 2026-12-24
**Status:** `PASS` (baseline verified cleanly before edits)

## 1. Repository & Git State

| Field | Verified Value |
| --- | --- |
| Repository root | `c:\Users\HP\geobal-intelligence` |
| Remote | `https://github.com/itzsoftwaredevops-sys/geobal-intelligence` |
| Branch | `main` (`## main...origin/main`) |
| Initial `HEAD` SHA | `591dae3483cc933a2b2d3960221d3141c7026281` |
| `origin/main` SHA | `591dae3483cc933a2b2d3960221d3141c7026281` |
| Working tree | Clean prior to Phase 21.3 edits |
| Git file mode (`infrastructure/database/*.sh`) | `100644` (`backup.sh`, `restore.sh`, `run_backup_restore_drill.sh`) |

## 2. Recent Commit History

- `591dae3` — `fix(ci): isolate backup and redis reliability verification`
- `97f309b` — `fix(migrations): exclude PostGIS extension tables and verify verbatim 06d2184 historical 0001`
- `8554d41` — `test(reliability): add phase 21 live pg migration, dr drill, redis worker and storage verification`
- `73c9bec` — `fix(migrations): freeze initial 40-table allowlist and purge idempotency cache on erasure`
- `06d2184` — `fix(reliability): harden privacy, idempotency and worker recovery`

## 3. Baseline CI Run `51562208726` Status

| Job | Job ID | Duration | Result |
| --- | --- | --- | --- |
| Frontend (Typecheck, Lint, Test, Build) | `159359950656` | `1m37s` | `PASS` |
| Supply-Chain Security (pip-audit, Hadolint, Trivy, SBOM) | `159359950838` | `2m57s` | `PASS` |
| Backend Static Checks & Unit Tests | `159359950969` | `1m1s` | `PASS` |
| PostgreSQL/PostGIS Migration Lifecycle | `159359950988` | `45s` | `PASS` |
| PostgreSQL/PostGIS Encrypted Backup & Restore Drill | `159359951151` | `42s` | `FAIL` |
| Live Redis 7 Worker Reliability | `159359951165` | `1m2s` | `PASS` |

Artifacts uploaded by Run `51562208726`: `geobal-supply-chain-sboms`.

## 4. Local Host Resource Constraints

| Resource | Observed Value |
| --- | --- |
| Free disk space on `C:` | `1,403,179,008` bytes (`~1.31 GiB`) |
| Used disk space on `C:` | `253,899,907,072` bytes |
| Local Docker / Podman / PostgreSQL / Redis | Not installed (preserved constraint) |
| Python test environment | `services/api/.venv/Scripts/python.exe` (existing venv reused; zero new packages installed) |
| Shell syntax checker | `C:\Program Files\Git\bin\bash.exe` |

## 5. Authorization Boundaries

- No push, pull request, tag, release, deployment, cloud provisioning, or production database/secret changes executed.
- All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`.
- Controlled Pilot remains **`BLOCKED`**.
- `v1.0.0 GA` remains **`NO-GO`**.
