# PHASE 21.3 CLOSURE REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3 — PostgreSQL 16 Client/Server Compatibility, Encrypted Restore Verification & Backup Reliability Closure
**Date:** 2026-12-24
**Final Phase Verdict:** **`B — CONDITIONALLY VERIFIED`**

1. **Initial baseline SHA:** `591dae3483cc933a2b2d3960221d3141c7026281` (synced with `origin/main`).
2. **Final local commit SHA:** Created immediately after this report (local-only, **not pushed**; see `git log -1`).
3. **Branch and working-tree state:** `main`, clean after local commit.
4. **CI Run `51562208726` evidence:** 5/6 jobs `PASS` (`frontend`, `supply-chain-security`, `backend-static-and-unit`, `postgres-migrations`, `redis-worker-reliability`); `backup-restore-drill` (Job `159359951151`) `FAIL` with `ERROR: unrecognized configuration parameter "transaction_timeout"` on `SET transaction_timeout = 0;`.
5. **Root cause:** `ubuntu-26.04` runner preinstalled a PostgreSQL >= 17 client; the unpinned `if ! command -v pg_dump` check skipped installing PostgreSQL 16 client utilities, producing a dump incompatible with `postgis/postgis:16-3.4` (`PostgreSQL 16.4`). Exact preinstalled client minor version was not printed in Run `51562208726` (`NOT VERIFIED` until next CI run).
6. **Client/server compatibility fix:** Added [check_pg_compat.py](../../services/api/scripts/check_pg_compat.py) (pure stdlib, credential-redacting) and pinned PostgreSQL 16 clients in [.github/workflows/ci.yml](../../.github/workflows/ci.yml) (`postgresql-client-16` via official PGDG repo with `/usr/lib/postgresql/16/bin` in `GITHUB_PATH`, plus deterministic `postgis/postgis:16-3.4` container-wrapper fallback if unavailable for the runner OS codename).
7. **Script hardening:** [backup.sh](../../infrastructure/database/backup.sh) now enforces mandatory encryption (exit `2`, plaintext fallback removed), checks `pg_dump`/`pg_restore`/`psql`/`openssl` presence, enforces client/server major-version equality, documents `--no-owner --no-acl` policy, and records `pg_dump_version`/`server_version` in `.meta.json`. [restore.sh](../../infrastructure/database/restore.sh) verifies `pg_restore` major version matches target server and preserves strict checksum-before-decrypt ordering and `--exit-on-error` with zero error suppression.
8. **Expanded drill coverage:** [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh) adds PG 16 pre-flight version diagnostics + `check_pg_compat.py --expected-major 16`, DB identifier validation, Negative Test 0 (`NO_KEY_EXIT == 2`), `.meta.json` version checks, 6-table FK join (`DST_FK_JOIN == 1`), `SRC_BEFORE == SRC_AFTER` immutability, zero stray `.dump` check, and key-non-leakage check.
9. **Local verification:** Ruff `All checks passed!` (`0`), MyPy `76 source files` (`0`), Security Audit `227 files, 0 findings` (`0`), `bash -n` (`0`), `git diff --check` (`0`), full pytest `112 passed, 1 skipped, 1 failed` (test regex typo), fixed `test_pg_backup_compatibility.py` `7 passed` (`0`). Live PG 16 restore remains `NOT VERIFIED` locally pending next authorized push.
10. **Live Redis 7 status:** `PASS` in CI Run `51562208726` (Job `159359951165`); job left untouched.
11. **Outstanding risks:** Pillow `GHSA-rr9w-vmjp-9cg9` unfixed upstream (`SEC-001` unsigned); MinIO `HTTP 404` (`INF-001`); volatile Redis (`DR-004`); no off-host backup/PITR/AEAD; live Phase 21.3 PG 16 backup/restore CI run pending push approval.
12. **Governance:** All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`; Controlled Pilot **`BLOCKED`**; `v1.0.0 GA` **`NO-GO`**; unauthorized remote actions **`NONE`**.
13. **Recommended next action:** Approve pushing the Phase 21.3 commit to `main` so all 6 independent CI jobs execute and confirm live PostgreSQL 16 encrypted restore end-to-end.
