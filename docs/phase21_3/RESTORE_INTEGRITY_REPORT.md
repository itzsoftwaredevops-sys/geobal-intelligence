# RESTORE INTEGRITY REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24

## 1. Status Overview

| Drill Requirement | Implementation in [run_backup_restore_drill.sh](../../infrastructure/database/run_backup_restore_drill.sh) | Local Status | Live CI PG 16 Status |
| --- | --- | --- | --- |
| D1–D4: Client/server PG 16 compatibility & PostGIS version print | `pg_dump`/`pg_restore`/`psql --version`, `version()`, `server_version`, `server_version_num`, `PostGIS_Full_Version()`, `check_pg_compat.py --expected-major 16` | `PASS` (unit/mock) | `NOT VERIFIED` (pending push) |
| D5: Disposable host & DB identifier guard | Localhost regex + `^[a-z0-9_]+$` DB name check | `PASS` (static) | `NOT VERIFIED` |
| D6–D7: Schema migration & synthetic 6-table seed | `alembic upgrade head` (`postgresql+psycopg://`) + SRID 4326 Point/Polygon inserts | `PASS` (static; passed in Run `51562208726`) | `PASS` (prior Run `51562208726`) |
| D8–D13: Mandatory encryption & `.meta.json` assertions | Negative Test 0 (`NO_KEY_EXIT == 2`) + `.enc`, `.sha256`, `.meta.json` checks | `PASS` (`NO_KEY_EXIT` live `bash` test) | `NOT VERIFIED` |
| D15: Missing `--confirm-restore` refusal | Negative Test 1 (`NO_CONFIRM_EXIT == 2`) | `PASS` (prior Run `51562208726`) | `PASS` (prior Run `51562208726`) |
| D16–D17: Tampered archive rejection & empty destination | Negative Test 2 (rewritten `.sha256` + `TAMPER_EXIT != 0` + `DST_EMPTY_CNT == 0`) | `PASS` (prior Run `51562208726`) | `PASS` (prior Run `51562208726`) |
| D18: Full encrypted `pg_restore` into isolated DB | `bash "${RESTORE_SCRIPT}" "${ENC_FILE}" --confirm-restore` (`--exit-on-error`) | `NOT APPLICABLE` (no local PG) | `FAIL` in Run `51562208726` -> fix pending push |
| D19–D21: Row count + sorted PK set parity (6 tables) | `users`, `organizations`, `farms`, `fields`, `observations`, `crop_images` | `PASS` (static) | `NOT VERIFIED` |
| D22: Foreign-key relational join across 6 tables | `DST_FK_JOIN == 1` | `PASS` (static) | `NOT VERIFIED` |
| D23–D25: Spatial SRID `4326` + WKT parity | `farms.centroid` + `fields.boundary` | `PASS` (static) | `NOT VERIFIED` |
| D26–D28: `alembic_version`, `PostGIS_Full_Version()`, `DST_GIST == 8` | Explicit assertions | `PASS` (static) | `NOT VERIFIED` |
| D29: Wall-clock restore duration | `RESTORE_SECONDS` printed | `PASS` (static) | `NOT VERIFIED` |
| D30: Zero stray plaintext `.dump` files | `find "${BACKUP_DIR}" -maxdepth 1 -name '*.dump'` empty | `PASS` (static) | `NOT VERIFIED` |
| D31: Zero key material leakage | `grep -qF "${KEY_MATERIAL}" "${ENC_FILE}.meta.json"` fails if found | `PASS` (static) | `NOT VERIFIED` |
| D32: Cleanup of disposable DBs and `TMP_DIR` | `trap cleanup EXIT` (`DROP DATABASE ... WITH (FORCE)`, `rm -rf "${TMP_DIR}"`) | `PASS` (static) | `NOT VERIFIED` |
| D33: Source DB unchanged after drill | `SRC_BEFORE == SRC_AFTER` (row counts + PK sets across all 6 tables) | `PASS` (static) | `NOT VERIFIED` |

## 2. Explicit Verdict Note

Because this Windows workstation has no local PostgreSQL 16/PostGIS daemon or Docker Engine, live execution of the fixed encrypted PostgreSQL 16 restore **cannot** be claimed complete until the user authorizes pushing Phase 21.3 to GitHub so CI executes `backup-restore-drill` end-to-end.
