# POSTGRESQL CLIENT/SERVER COMPATIBILITY

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24
**Status:** `PASS` (static guard & unit tests); `NOT VERIFIED` (live CI PG 16 restore pending push)

## 1. Compatibility Finding from CI Run `51562208726`

| Component | Observed Value in CI Run `51562208726` | Source |
| --- | --- | --- |
| GitHub runner OS | `Ubuntu 26.04.1 LTS` (`ubuntu-26.04`, image `20261214.36.1`) | Job `159359951151` log |
| PostgreSQL service image | `postgis/postgis:16-3.4` | [ci.yml](../../.github/workflows/ci.yml) |
| Server banner | `PostgreSQL 16.4 (Debian 16.4-1.pgdg110+2) on x86_64-pc-linux-gnu` | Job `159359951151` log |
| `apt-get install postgresql-client` | **Skipped** (`if ! command -v pg_dump` evaluated false; preinstalled client found) | Job `159359951151` log (`10:08:06.43Z`) |
| Failing restore statement | `SET transaction_timeout = 0;` | Job `159359951151` log (`10:08:08.706Z`) |
| Exact PostgreSQL error | `ERROR:  unrecognized configuration parameter "transaction_timeout"` | Job `159359951151` log (`10:08:08.705Z`) |

`transaction_timeout` was introduced in PostgreSQL 17.0. PostgreSQL 16.4 does not recognize this GUC parameter.

> **Important honesty note:** Job `159359951151` did **not** print `pg_dump --version` or `pg_restore --version` before executing `backup.sh`. Therefore, while `SET transaction_timeout = 0;` proves the dump was emitted by a PostgreSQL >= 17 `pg_dump`, exact minor version of the preinstalled runner client is `NOT VERIFIED` until the new pre-flight version print executes in the next authorized CI run.

## 2. Implemented Pinning Strategy

In [.github/workflows/ci.yml](../../.github/workflows/ci.yml) (`backup-restore-drill` job):

1. Checks for `/usr/lib/postgresql/16/bin/pg_dump`.
2. If absent, configures the official PostgreSQL Global Development Group (PGDG) apt repository (`ACCC4CF8.asc`, `https://apt.postgresql.org/pub/repos/apt ${CODENAME}-pgdg main`) and installs `postgresql-client-16`, appending `/usr/lib/postgresql/16/bin` to `GITHUB_PATH` so it precedes `/usr/bin/pg_wrapper`.
3. Deterministic fallback if PGDG lacks `postgresql-client-16` for the runner OS codename (`ubuntu-26.04`): creates `/tmp/pg16-bin/{pg_dump,pg_restore,psql}` wrappers executing `docker run --rm --network host -i --user "$(id -u):$(id -g)" -e PGPASSWORD -e PGAPPNAME -v /tmp:/tmp postgis/postgis:16-3.4 <tool> "$@"` and appends `/tmp/pg16-bin` to `GITHUB_PATH`.
4. Executes `python scripts/check_pg_compat.py --expected-major 16 --pg-admin-url "${PG_ADMIN_URL}"` **before** running `run_backup_restore_drill.sh`.

## 3. Automated Compatibility Verification Gate

[check_pg_compat.py](../../services/api/scripts/check_pg_compat.py) verifies:

- `pg_dump`, `pg_restore`, and `psql` are all present in `PATH`.
- `SELECT version();`, `SHOW server_version;`, `SHOW server_version_num;`, and `SELECT PostGIS_Full_Version();` are queried via sanitized URI (`PGPASSWORD` env only).
- `pg_dump_major == pg_restore_major == psql_major == server_major == 16` (when `--expected-major 16` is specified).
- Fails immediately (exit `1`) on any missing binary or major-version mismatch.

Both [backup.sh](../../infrastructure/database/backup.sh) and [restore.sh](../../infrastructure/database/restore.sh) independently enforce client/server major-version equality before dumping or restoring.
