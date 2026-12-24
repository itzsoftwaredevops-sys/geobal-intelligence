# CLIENT INSTALLATION AND FALLBACK

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1
**Implementation:** [install_pg16_clients.sh](../../infrastructure/database/install_pg16_clients.sh)

## 1. Selection Order

1. **Existing native PG 16:** Checks `/usr/lib/postgresql/16/bin/{pg_dump,pg_restore,psql}` are executable and each prints major version `16`.
2. **Official PGDG `postgresql-client-16`:** Sets `DEBIAN_FRONTEND=noninteractive`, downloads `ACCC4CF8.asc` to `0600` temp file, imports with `gpg --batch --yes --no-tty --dearmor --output`, installs keyring (`0644`), removes temp key files, writes signed repo entry (`[signed-by=...]`), runs `apt-get update -qq` + `apt-get install -y --no-install-recommends postgresql-client-16`, and verifies all 3 binaries are major version `16`. On any failure, removes the temporary `pgdg.list` entry and falls back.
3. **Verified container-wrapper fallback (`postgis/postgis:16-3.4`):** Verifies `command -v docker` and `docker info` succeed before proceeding. Creates executable `0755` wrappers in `/tmp/pg16-bin/{pg_dump,pg_restore,psql}` running:
   - `exec docker run --rm --network host -i --user "$(id -u):$(id -g)" -e PGPASSWORD -e PGAPPNAME -v /tmp:/tmp postgis/postgis:16-3.4 <tool> "$@"`
   - Also mounts `-v "${TMPDIR}:${TMPDIR}"` when `TMPDIR` is set outside `/tmp`.
   - Verifies all 3 wrappers report PostgreSQL major version `16`.
4. **Explicit failure:** If neither native PGDG nor Docker fallback succeeds (or if only PostgreSQL 17+ is found), exits `1` with actionable diagnostics and never writes to `GITHUB_PATH`.

## 2. Security Guarantees

- No `/dev/tty` usage, no `curl | gpg` pipeline, no `--allow-unauthenticated`, no `[trusted=yes]`, no `AllowInsecureRepositories`.
- `PGPASSWORD` is forwarded by env name (`-e PGPASSWORD`), never as `-e PGPASSWORD=<value>` and never logged.
- `umask 077`, `mktemp -d`, `trap cleanup EXIT`, immediate removal of temp key material.
