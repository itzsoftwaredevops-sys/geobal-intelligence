# BACKUP & RESTORE VERIFICATION MATRIX

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1 (Reconciled in Phase 21.3.2)
**Date:** 2026-12-24
**Verified Commit SHA:** `dad3916ccd762dea51bffd603f6ce112cd65c941`
**CI Evidence:** Run [`#32` / `51574741109`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51574741109), Job `159401830185` (`PostgreSQL/PostGIS Encrypted Backup & Restore Drill`, `51s`, `PASS`)

## 1. Observed PostgreSQL 16 Environment (Job `159401830185`)

| Item | Verbatim Observed Value |
| --- | --- |
| Runner OS | `Ubuntu 26.04.1 LTS` (`ubuntu-26.04`, image `20261214.36.1`) |
| Installation path | Native PGDG `postgresql-client-16` from `resolute-pgdg` (non-interactive GPG batch import; **no Docker fallback required**) |
| Selected bin directory | `/usr/lib/postgresql/16/bin` |
| `pg_dump` | `pg_dump (PostgreSQL) 16.16 (Ubuntu 16.16-1.pgdg26.04+1)` |
| `pg_restore` | `pg_restore (PostgreSQL) 16.16 (Ubuntu 16.16-1.pgdg26.04+1)` |
| `psql` | `psql (PostgreSQL) 16.16 (Ubuntu 16.16-1.pgdg26.04+1)` |
| PostgreSQL server | `16.4 (Debian 16.4-1.pgdg110+2)` (`server_version_num: 160004`) |
| Compatibility verifier | `check_pg_compat.py --expected-major 16` → `"compatible": true` |
| PostGIS in admin DB (`postgres`) | `"postgis_full_version": "unavailable"` (`ERROR: function postgis_full_version() does not exist`) |

> **Diagnostic Qualification:** PostGIS is **not** installed in the administrative `postgres` database. The drill explicitly printed `[drill] PostGIS not loaded in admin DB (verified in target DB after restore)` and verified `PostGIS_Full_Version()`, SRID `4326` WKT parity, and `8` GiST indexes on the restored target database `geobal_p21_drill_dst_20261224112442`.

## 2. Reconciled 18-Check Live CI Verification Matrix

| # | Required Live CI Check | Status | Run `#32` (`159401830185`) Evidence |
| --- | --- | --- | --- |
| 1 | PG 16 client versions printed (`pg_dump`, `pg_restore`, `psql`) | `PASS` | All three printed `16.16 (Ubuntu 16.16-1.pgdg26.04+1)` |
| 2 | PostgreSQL 16 server version printed | `PASS` | `16.4 (Debian 16.4-1.pgdg110+2)`, `server_version_num=160004` |
| 3 | `check_pg_compat.py --expected-major 16` passes | `PASS` | `"compatible": true` (admin DB PostGIS qualified as `unavailable`) |
| 4 | Mandatory encryption negative test exits `2` | `PASS` | Drill Negative test 0 passed (plus local Git Bash test) |
| 5 | Encrypted backup generated | `PASS` | `geobal_20261224T112444Z.dump.enc` (`127536` bytes, `encrypted=true`) |
| 6 | Metadata contains `pg_dump_version` & `server_version` (`16.x`) | `PASS` | `"pg_dump_version": "16.16"`, `"server_version": "16.4 (Debian 16.4-1.pgdg110+2)"` |
| 7 | Missing `--confirm-restore` rejected (exit `2`) | `PASS` | Drill Negative test 1 passed |
| 8 | Tampered checksum rejected | `PASS` | Drill Negative test 2 passed |
| 9 | Destination remains empty after rejection | `PASS` | Verified `DST_EMPTY_CNT == 0` before proceeding to valid restore |
| 10 | Valid encrypted restore succeeds | `PASS` | `[restore] Restore complete.` (`pg_restore_major=16`) |
| 11 | Six-table FK integrity check (`DST_FK_JOIN == 1`) | `PASS` | `fk_join=1` |
| 12 | Source DB unchanged (`SRC_BEFORE == SRC_AFTER`) | `PASS` | `src_unchanged=true` |
| 13 | PostGIS extension & spatial integrity | `PASS` | Verified in restored target DB (not in admin DB; see qualification above) |
| 14 | SRID `4326` & geometry WKT parity | `PASS` | `farms.centroid` and `fields.boundary` parity assertions passed |
| 15 | All 8 GiST indexes verified | `PASS` | `gist_indexes=8` |
| 16 | Zero plaintext dump or encryption key leaks | `PASS` | Stray `.dump` and key-material checks passed |
| 17 | Temporary artifacts cleaned up | `PASS` | `trap cleanup EXIT` executed without error |
| 18 | Actual restore duration (`RESTORE_SECONDS`) recorded | `PASS` | `restore_seconds=1` |

## 3. Verbatim Metadata Manifest Summary (Job `159401830185`)

```json
{
  "backup_type": "logical_pg_dump_custom",
  "schema_version": "20261223_0002",
  "pg_dump_version": "16.16",
  "server_version": "16.4 (Debian 16.4-1.pgdg110+2)",
  "encrypted": true,
  "sha256": "3803c33dcb985996b34ce641bbce2bc1b49ee49b30998624c550036848ac5c07",
  "size_bytes": 127536,
  "off_host_uploaded": false,
  "restore_verified": false
}
```

Final drill line: `[drill] PASS: schema_version=20261223_0002 restore_seconds=1 fk_join=1 gist_indexes=8 src_unchanged=true`.

> **Historical note:** Prior Run `51567424989` aborted during PGDG key import before reaching items 1–18. Note also that `backup.sh` always emits `"restore_verified": false` and `"off_host_uploaded": false` at backup creation time; production off-host upload, PITR, and owner DR sign-offs remain open. Controlled Pilot remains **`BLOCKED`**; `v1.0.0 GA` remains **`NO-GO`**.
