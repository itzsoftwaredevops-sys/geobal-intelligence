# PHASE 21.3.1 CLOSURE REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1 — PGDG Non-Interactive Key Import Fix & PostgreSQL 16 Backup/Restore CI Closure
**Date:** 2026-12-24
**Final Verdict:** **`B — CONDITIONALLY VERIFIED`**

1. **Initial baseline SHA:** `7813e3386b51b45fc22fe3971869ea4c12a9d069` (`main == origin/main`).
2. **Final local commit SHA:** Created immediately after this report (local-only, **not pushed**; see `git log -1`).
3. **Branch / working tree:** `main`, clean after local commit.
4. **Disk space:** `1,417,109,504` bytes (`~1.32 GiB`) free on `C:`.
5. **CI Run `51567424989` failure:** `backup-restore-drill` (Job `159377451503`) exited `2` with `gpg: cannot open '/dev/tty': No such device or address` and `curl: (23) Failure writing output to destination, passed 4812 returned 0`. The 5 other jobs passed.
6. **Root cause & fix:** Piping `curl` directly into `gpg --dearmor -o <path>` without `--batch --yes --no-tty` triggered an interactive prompt on a headless runner and sat outside the fallback guard. Extracted [install_pg16_clients.sh](../../infrastructure/database/install_pg16_clients.sh) to download to a `0600` temp file, validate non-empty download, dearmor via `gpg --batch --yes --no-tty --dearmor --output`, atomically install keyring (`0644`), verify `-s`/`-r`, delete temp key files, retain `[signed-by=...]` APT verification, fall back cleanly to verified `postgis/postgis:16-3.4` Docker wrappers if PGDG fails (verifying Docker CLI/daemon and PG 16 versions), and fail explicitly if neither works or only PG 17+ is present.
7. **CI workflow change:** Updated only the `Install and pin PostgreSQL 16 client utilities` step in [ci.yml](../../.github/workflows/ci.yml) to invoke `bash ../../infrastructure/database/install_pg16_clients.sh`. All 6 independent jobs preserved; zero `continue-on-error` masking.
8. **Local quality gates:** Ruff `All checks passed!` (`0`), MyPy `76 source files` (`0`), Security Audit `227 files, 0 findings` (`0`), `bash -n` on all 4 scripts (`0`), `git diff --check` (`0`), full pytest `116 passed, 1 skipped, 1 warning` (`0`).
9. **Live CI status:** All 18 live PostgreSQL 16 backup/restore checks remain **`NOT VERIFIED`** until authorized push to `main`.
10. **Governance:** Pillow `SEC-001`, `INF-001`, `DR-004`, AEAD evaluation, and all 16 Phase 19 owner decisions remain unchanged (`PENDING_OWNER_DECISION`). Controlled Pilot **`BLOCKED`**; `v1.0.0 GA` **`NO-GO`**; unauthorized remote actions **`NONE`**.
11. **Next action awaiting approval:** Approve pushing the local Phase 21.3.1 commit to `main` so all 6 independent CI jobs execute and prove live PostgreSQL 16 encrypted backup and restore end-to-end.

## Phase 21.3.2 Live CI Reconciliation Addendum (2026-12-24)

*(Historical Phase 21.3.1 pre-push record above is preserved unchanged.)*

- **Verified commit SHA on `origin/main`:** `dad3916ccd762dea51bffd603f6ce112cd65c941`
- **GitHub Actions Run:** [`#32` / `51574741109`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51574741109) — **`6/6 PASS`** (`2026-12-24T11:23:51Z` – `2026-12-24T11:27:55Z`, artifact `geobal-supply-chain-sboms`)
- **Backup/Restore Drill (Job `159401830185`, `51s`):** Non-interactive PGDG key import succeeded; native `postgresql-client-16` (`16.16`) installed from `resolute-pgdg` (**no Docker fallback required**); server `16.4 (Debian 16.4-1.pgdg110+2)` (`server_version_num: 160004`); `check_pg_compat.py --expected-major 16` returned `"compatible": true` (with `postgis_full_version: "unavailable"` in admin DB — verified post-restore in target DB); `[drill] PASS: schema_version=20261223_0002 restore_seconds=1 fk_join=1 gist_indexes=8 src_unchanged=true`.
- **Reconciled Phase 21.3.1 Technical Verdict:** **`A — VERIFIED`**
- **Release Governance Verdict (unchanged):** All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`; Controlled Pilot **`BLOCKED`**; `v1.0.0 GA` **`NO-GO`**.
