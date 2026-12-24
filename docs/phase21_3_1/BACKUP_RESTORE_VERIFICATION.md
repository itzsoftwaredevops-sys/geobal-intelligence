# BACKUP & RESTORE VERIFICATION MATRIX

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1
**Date:** 2026-12-24

All 18 live CI acceptance items remain **`NOT VERIFIED`** until the Phase 21.3.1 commit is approved for push and CI completes:

| # | Required Live CI Check | Current Status |
| --- | --- | --- |
| 1 | PG 16 client versions printed (`pg_dump`, `pg_restore`, `psql`) | `NOT VERIFIED` (pending push) |
| 2 | PostgreSQL 16 server version printed | `NOT VERIFIED` (pending push) |
| 3 | `check_pg_compat.py --expected-major 16` passes | `NOT VERIFIED` (pending push) |
| 4 | Mandatory encryption negative test exits `2` | `PASS` locally (Git Bash); live CI `NOT VERIFIED` |
| 5 | Encrypted backup generated | `NOT VERIFIED` (pending push) |
| 6 | Metadata contains `pg_dump_version` & `server_version` (`16.x`) | `NOT VERIFIED` (pending push) |
| 7 | Missing `--confirm-restore` rejected (exit `2`) | `NOT VERIFIED` (pending push) |
| 8 | Tampered checksum rejected | `NOT VERIFIED` (pending push) |
| 9 | Destination remains empty after rejection | `NOT VERIFIED` (pending push) |
| 10 | Valid encrypted restore succeeds | `NOT VERIFIED` (pending push) |
| 11 | Six-table FK integrity check (`DST_FK_JOIN == 1`) | `NOT VERIFIED` (pending push) |
| 12 | Source DB unchanged (`SRC_BEFORE == SRC_AFTER`) | `NOT VERIFIED` (pending push) |
| 13 | PostGIS extension & spatial integrity | `NOT VERIFIED` (pending push) |
| 14 | SRID `4326` & geometry WKT parity | `NOT VERIFIED` (pending push) |
| 15 | All 8 GiST indexes verified | `NOT VERIFIED` (pending push) |
| 16 | Zero plaintext dump or encryption key leaks | `NOT VERIFIED` (pending push) |
| 17 | Temporary artifacts cleaned up | `NOT VERIFIED` (pending push) |
| 18 | Actual restore duration (`RESTORE_SECONDS`) recorded | `NOT VERIFIED` (pending push) |

Prior Phase 21.3 Run `51567424989` aborted during PGDG key import before reaching items 1–18. No live restore success is claimed.
