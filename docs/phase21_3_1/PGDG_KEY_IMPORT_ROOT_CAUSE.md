# PGDG KEY IMPORT ROOT CAUSE ANALYSIS

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1
**Incident:** CI Run `51567424989`, Job `159377451503` (`Install and pin PostgreSQL 16 client utilities`)

## 1. Exact Error Lines (Job `159377451503`)

```text
2026-12-24T10:39:40.5843851Z gpg: cannot open '/dev/tty': No such device or address
2026-12-24T10:39:41.0725605Z curl: (23) Failure writing output to destination, passed 4812 returned 0
2026-12-24T10:39:41.0758872Z ##[error]Process completed with exit code 2.
```

## 2. Failing Command

```bash
curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | sudo gpg --dearmor -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.gpg
```

## 3. Root Cause

1. In a headless GitHub Actions runner (`ubuntu-26.04` / `resolute`), no controlling terminal (`/dev/tty`) exists.
2. Calling `gpg --dearmor -o <existing_path>` without `--batch --yes --no-tty` triggers an interactive overwrite prompt on `/dev/tty`, which fails immediately with `exit 2`.
3. Because `gpg` exited before reading stdin, `curl` received a broken pipe and reported exit `23` (`passed 4812 returned 0`).
4. Because the key import executed outside any fallback guard, the job aborted before reaching either `postgresql-client-16` installation or the `postgis/postgis:16-3.4` container-wrapper fallback, preventing `check_pg_compat.py` and `run_backup_restore_drill.sh` from running.

## 4. Fix Applied

Extracted client provisioning into [install_pg16_clients.sh](../../infrastructure/database/install_pg16_clients.sh):

- Downloads `ACCC4CF8.asc` to a temporary `0600` file via `curl -fsSL --retry 3 --retry-delay 2 -o "${tmp_asc}" "${PGDG_KEY_URL}"` (no pipe to `gpg`).
- Validates `-s "${tmp_asc}"` (non-empty download).
- Dearmors non-interactively via `gpg --batch --yes --no-tty --dearmor --output "${tmp_gpg}" "${tmp_asc}"`.
- Validates `-s "${tmp_gpg}"`, installs directory (`0755`) and keyring (`0644` readable by `_apt`), verifies `-s` and `-r`, and deletes temporary key files immediately.
- Keeps APT signature verification fully enabled (`deb [signed-by=${PGDG_KEYRING}] ...`); never uses `--allow-unauthenticated` or `[trusted=yes]`.
- Wraps the entire PGDG path inside a fallback guard so any PGDG failure cleanly reaches the verified `postgis/postgis:16-3.4` Docker wrapper path.
