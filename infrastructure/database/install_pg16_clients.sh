#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Non-interactive PostgreSQL 16 client installer & verified fallback.
#
# Resolves CI Run 51567424989 (gpg: cannot open '/dev/tty' / curl exit 23):
# - Downloads the official PostgreSQL signing key to a temporary 0600 file.
# - Validates the download is non-empty and imports via gpg --batch --yes --no-tty --dearmor.
# - Installs the keyring atomically (0755 dir, 0644 keyring readable by _apt), verifies it
#   exists and is readable, and immediately deletes temporary key material.
# - Never disables APT signature verification or uses unauthenticated APT options.
# - If PGDG update/install fails or postgresql-client-16 is unavailable (e.g. newer Ubuntu),
#   falls back to verified postgis/postgis:16-3.4 container wrappers after checking Docker.
# - Refuses any client utility whose major version is not exactly 16.
#
# Usage:
#   bash infrastructure/database/install_pg16_clients.sh
set -euo pipefail
umask 077

PG16_NATIVE_BIN_DIR="${PG16_NATIVE_BIN_DIR:-/usr/lib/postgresql/16/bin}"
PG16_WRAP_DIR="${PG16_WRAP_DIR:-/tmp/pg16-bin}"
PG16_DOCKER_IMAGE="${PG16_DOCKER_IMAGE:-postgis/postgis:16-3.4}"
PGDG_KEY_URL="${PGDG_KEY_URL:-https://www.postgresql.org/media/keys/ACCC4CF8.asc}"
PGDG_KEYRING_DIR="${PGDG_KEYRING_DIR:-/usr/share/postgresql-common/pgdg}"
PGDG_KEYRING="${PGDG_KEYRING:-${PGDG_KEYRING_DIR}/apt.postgresql.org.gpg}"
PGDG_LIST="${PGDG_LIST:-/etc/apt/sources.list.d/pgdg.list}"
OS_RELEASE_FILE="${OS_RELEASE_FILE:-/etc/os-release}"
PG16_SUDO="${PG16_SUDO-sudo}"

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

run_priv() {
  if [[ -n "${PG16_SUDO}" ]]; then
    "${PG16_SUDO}" "$@"
  else
    "$@"
  fi
}

verify_pg16_bin_dir() {
  local dir="$1"
  local tool out
  for tool in pg_dump pg_restore psql; do
    if [[ ! -x "${dir}/${tool}" ]]; then
      return 1
    fi
    if ! out="$("${dir}/${tool}" --version 2>/dev/null)"; then
      return 1
    fi
    if [[ ! "${out}" =~ \(PostgreSQL\)[[:space:]]+16(\.[0-9]+)*([^0-9]|$) ]]; then
      echo "[pg16-install] Rejecting ${dir}/${tool}: unexpected version '${out}'" >&2
      return 1
    fi
  done
  return 0
}

install_pg16_via_pgdg() {
  local tmp_asc="${TMP_DIR}/ACCC4CF8.asc"
  local tmp_gpg="${TMP_DIR}/apt.postgresql.org.gpg"
  local codename=""
  local created_list="false"

  export DEBIAN_FRONTEND=noninteractive

  if ! command -v curl >/dev/null 2>&1 || ! command -v gpg >/dev/null 2>&1; then
    echo "[pg16-install] Installing prerequisite tools (curl, ca-certificates, gnupg)..."
    run_priv apt-get update -qq || {
      echo "[pg16-install] WARN: apt-get update failed while installing prerequisites." >&2
      return 1
    }
    run_priv apt-get install -y --no-install-recommends curl ca-certificates gnupg || {
      echo "[pg16-install] WARN: Failed to install prerequisite tools." >&2
      return 1
    }
  fi

  echo "[pg16-install] Downloading official PGDG signing key to temporary file..."
  curl -fsSL --retry 3 --retry-delay 2 -o "${tmp_asc}" "${PGDG_KEY_URL}" || {
    echo "[pg16-install] WARN: Failed to download PGDG signing key from ${PGDG_KEY_URL}." >&2
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }
  if [[ ! -s "${tmp_asc}" ]]; then
    echo "[pg16-install] WARN: Downloaded PGDG signing key file is empty." >&2
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  fi
  chmod 600 "${tmp_asc}" || {
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }

  echo "[pg16-install] Importing PGDG signing key in non-interactive batch mode..."
  gpg --batch --yes --no-tty --dearmor --output "${tmp_gpg}" "${tmp_asc}" || {
    echo "[pg16-install] WARN: Non-interactive gpg --dearmor failed." >&2
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }
  if [[ ! -s "${tmp_gpg}" ]]; then
    echo "[pg16-install] WARN: Dearmored PGDG keyring file is empty." >&2
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  fi
  chmod 600 "${tmp_gpg}" || {
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }

  run_priv install -d -m 0755 "${PGDG_KEYRING_DIR}" || {
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }
  run_priv install -m 0644 "${tmp_gpg}" "${PGDG_KEYRING}" || {
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  }
  if [[ ! -s "${PGDG_KEYRING}" || ! -r "${PGDG_KEYRING}" ]]; then
    echo "[pg16-install] WARN: Installed PGDG keyring missing or unreadable: ${PGDG_KEYRING}" >&2
    rm -f "${tmp_asc}" "${tmp_gpg}"
    return 1
  fi
  rm -f "${tmp_asc}" "${tmp_gpg}"

  if [[ -r "${OS_RELEASE_FILE}" ]]; then
    codename="$(grep -E '^VERSION_CODENAME=' "${OS_RELEASE_FILE}" | head -n 1 | cut -d= -f2- | tr -d '"')"
  fi
  if [[ -z "${codename}" ]]; then
    echo "[pg16-install] WARN: Unable to determine OS VERSION_CODENAME from ${OS_RELEASE_FILE}." >&2
    return 1
  fi

  local repo_line="deb [signed-by=${PGDG_KEYRING}] https://apt.postgresql.org/pub/repos/apt ${codename}-pgdg main"
  printf '%s\n' "${repo_line}" | run_priv tee "${PGDG_LIST}" >/dev/null || {
    echo "[pg16-install] WARN: Failed to write ${PGDG_LIST}." >&2
    return 1
  }
  created_list="true"

  echo "[pg16-install] Installing postgresql-client-16 from PGDG (${codename}-pgdg)..."
  if ! run_priv apt-get update -qq; then
    echo "[pg16-install] WARN: apt-get update failed for ${codename}-pgdg." >&2
    [[ "${created_list}" == "true" ]] && run_priv rm -f "${PGDG_LIST}" || true
    return 1
  fi
  if ! run_priv apt-get install -y --no-install-recommends postgresql-client-16; then
    echo "[pg16-install] WARN: postgresql-client-16 unavailable or failed to install for ${codename}." >&2
    [[ "${created_list}" == "true" ]] && run_priv rm -f "${PGDG_LIST}" || true
    return 1
  fi
  return 0
}

configure_pg16_docker_wrappers() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "[pg16-install] ERROR: Docker CLI not found; cannot use ${PG16_DOCKER_IMAGE} client fallback." >&2
    return 1
  fi
  if ! docker info >/dev/null 2>&1; then
    echo "[pg16-install] ERROR: Docker daemon unavailable; cannot use ${PG16_DOCKER_IMAGE} client fallback." >&2
    return 1
  fi

  echo "[pg16-install] Configuring pinned PostgreSQL 16 container wrappers (${PG16_DOCKER_IMAGE}) in ${PG16_WRAP_DIR}..."
  mkdir -p "${PG16_WRAP_DIR}" || return 1
  chmod 0755 "${PG16_WRAP_DIR}" || return 1

  local tool
  for tool in pg_dump pg_restore psql; do
    cat > "${PG16_WRAP_DIR}/${tool}" <<WRAP
#!/usr/bin/env bash
set -euo pipefail
if [[ -n "\${TMPDIR:-}" && "\${TMPDIR}" != /tmp && "\${TMPDIR}" != /tmp/* && -d "\${TMPDIR}" ]]; then
  exec docker run --rm --network host -i --user "\$(id -u):\$(id -g)" -e PGPASSWORD -e PGAPPNAME -v /tmp:/tmp -v "\${TMPDIR}:\${TMPDIR}" "${PG16_DOCKER_IMAGE}" "${tool}" "\$@"
fi
exec docker run --rm --network host -i --user "\$(id -u):\$(id -g)" -e PGPASSWORD -e PGAPPNAME -v /tmp:/tmp "${PG16_DOCKER_IMAGE}" "${tool}" "\$@"
WRAP
    chmod 0755 "${PG16_WRAP_DIR}/${tool}" || return 1
  done
  return 0
}

SELECTED_DIR=""
if verify_pg16_bin_dir "${PG16_NATIVE_BIN_DIR}"; then
  echo "[pg16-install] Found verified native PostgreSQL 16 clients in ${PG16_NATIVE_BIN_DIR}."
  SELECTED_DIR="${PG16_NATIVE_BIN_DIR}"
elif install_pg16_via_pgdg && verify_pg16_bin_dir "${PG16_NATIVE_BIN_DIR}"; then
  echo "[pg16-install] Installed and verified native PostgreSQL 16 clients in ${PG16_NATIVE_BIN_DIR}."
  SELECTED_DIR="${PG16_NATIVE_BIN_DIR}"
else
  echo "[pg16-install] Falling back to pinned ${PG16_DOCKER_IMAGE} client wrappers..." >&2
  if configure_pg16_docker_wrappers && verify_pg16_bin_dir "${PG16_WRAP_DIR}"; then
    SELECTED_DIR="${PG16_WRAP_DIR}"
  else
    echo "[pg16-install] ERROR: Neither native PGDG postgresql-client-16 nor Docker ${PG16_DOCKER_IMAGE} wrapper fallback succeeded." >&2
    echo "[pg16-install] Action: Verify PGDG availability for this runner OS or ensure Docker daemon can run ${PG16_DOCKER_IMAGE}." >&2
    exit 1
  fi
fi

if [[ -n "${GITHUB_PATH:-}" ]]; then
  printf '%s\n' "${SELECTED_DIR}" >> "${GITHUB_PATH}"
fi
echo "SELECTED_PG16_BIN_DIR=${SELECTED_DIR}"
for tool in pg_dump pg_restore psql; do
  "${SELECTED_DIR}/${tool}" --version
done
