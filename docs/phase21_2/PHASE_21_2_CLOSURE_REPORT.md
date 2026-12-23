# PHASE 21.2 CLOSURE REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.2 — Backup Drill Execution Fix, Live Redis Verification & CI Reliability Closure
**Date:** 2026-12-23
**Final Phase Verdict:** **`B — CONDITIONALLY VERIFIED`**

1. **Initial baseline SHA:** `97f309b1ce3b38d18c7ef39a719ae825e0906d2a` (synced with `origin/main`).
2. **Final local commit SHA:** Pending local commit at file generation (see chat report / `git log -1` — **not pushed**).
3. **Branch and working-tree state:** `main`, clean after local commit.
4. **Root cause of previous failure (CI Run `51393951591`):** `infrastructure/database/{backup,restore,run_backup_restore_drill}.sh` are tracked with Git mode `100644`. `run_backup_restore_drill.sh` invoked `"${BACKUP_SCRIPT}"` and `"${RESTORE_SCRIPT}"` directly, causing exit `126` (`Permission denied`) on Linux and preventing the sequential `backend` job from reaching live Redis tests.
5. **Backup script execution fix:** Replaced all 4 direct calls in [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh) with explicit `bash "${BACKUP_SCRIPT}"` / `bash "${RESTORE_SCRIPT}"`, backed by regression assertions in [test_observability_and_drill_harness.py](../../services/api/tests/test_observability_and_drill_harness.py).
6. **Encryption & tamper verification:** Added explicit `.meta.json` checks (`"encrypted": true`, `"schema_version": "20261223_0002"`, `"off_host_uploaded": false`), missing-confirm refusal (exit `2`), rewritten `${TAMPERED}.sha256` rejection, and empty-destination confirmation. Live execution awaits CI run (`NOT VERIFIED` locally).
7. **Restore integrity results:** Strengthened parity checks to verify row counts **and** sorted PK sets across all 6 seeded tables, `ST_SRID`/`ST_AsText` on both `farms.centroid` and `fields.boundary` (`4326`), `PostGIS_Full_Version()`, `DST_GIST == 8`, and measured `RESTORE_SECONDS`. Live execution awaits CI (`NOT VERIFIED` locally).
8. **Live Redis C1–C18 results:** Local deterministic matrix (incl. C17 connection-failure credential redaction) **PASS**; live `redis:7-alpine` test expanded and isolated in CI job `redis-worker-reliability` (**NOT VERIFIED** locally).
9. **CI workflow changes:** Split monolithic `backend` job in [.github/workflows/ci.yml](../../.github/workflows/ci.yml) into 4 independent jobs (`backend-static-and-unit`, `postgres-migrations`, `backup-restore-drill`, `redis-worker-reliability`) alongside `frontend` and `supply-chain-security` (6 total independent jobs, explicit `timeout-minutes`, zero `continue-on-error` masking).
10–13. **Verification results:** Ruff `All checks passed!` (`0`), MyPy `76 source files` (`0`), Pytest `106 passed, 1 skipped, 1 warning` (`0`), Security Audit `225 files, 0 findings` (`0`), `bash -n` (`0`), `git diff --check` (`0`).
14–15. **Passed / Failed / Skipped:** `0` failed. Skipped locally: live Redis test (`GEOBAL_LIVE_REDIS_URL` unset) and live PG/PostGIS backup drill (no local PG daemon).
16. **Resource usage:** `~1.24 GiB` free on `C:\`; zero packages/Docker/datasets installed.
17. **Outstanding risks:** Pillow `GHSA-rr9w-vmjp-9cg9` unfixed upstream (`SEC-001` unsigned); MinIO `HTTP 404` (`INF-001`); volatile Redis (`DR-004`); no off-host backup/PITR; live backup drill & live Redis pending next CI run.
18–23. **Governance:** All 16 owner decisions remain `PENDING_OWNER_DECISION`; **Pilot `BLOCKED`**; **GA `NO-GO`**; **CI READY** (awaiting push approval); **Recommended next action:** Approve pushing to `main` so all 6 independent CI jobs execute live; **Unauthorized remote actions:** **NONE**.
