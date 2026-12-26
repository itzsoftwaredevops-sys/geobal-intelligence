#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Hardened PostgreSQL 16 + PostGIS 3.4 logical backup.
#
# Backup classification: LOGICAL backup (pg_dump custom format).
# NOT a physical backup, NOT PITR/WAL, and NOT uploaded off-host by this script.
#
# Security & reliability guarantees:
# - umask 077 (0600 artifacts)
# - Credentials passed via environment variable (never logged or in argv)
# - Temporary plaintext dump directory cleaned up via trap on EXIT/ERR
# - Mandatory AES-256-CBC PBKDF2 (600000 iter) encryption via externally supplied
#   BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE (refuses plaintext)
# - Verifies pg_dump, pg_restore, psql, and openssl availability before dumping
# - Enforces client/server PostgreSQL major-version compatibility before dumping
# - Verifies dump archive readability (pg_restore --list) before finalizing
# - Emits atomic .sha256 checksum and v2.0 HMAC-SHA256 authenticated .meta.json manifest
#   (Encrypt-then-MAC over ciphertext and canonical manifest payload; encryption_authenticated=false
#   records that AES-256-CBC itself is unauthenticated prior to the separate HMAC tag.)
#
# Owner/ACL policy (--no-owner --no-acl):
#   Logical dumps omit original role ownership and GRANT ACLs to ensure portable
#   restoration into isolated staging, DR, and CI databases with distinct roles.
#   Production role bindings and least-privilege grants MUST be re-applied from
#   infrastructure role-provisioning automation after restore.
#
# Usage:
#   DATABASE_URL="postgresql://..." BACKUP_ENCRYPTION_KEY_FILE=/path/to/key \
#     bash infrastructure/database/backup.sh [output_dir]
set -euo pipefail
umask 077

if [[ -n "${PG_BIN_DIR:-}" ]]; then
  export PATH="${PG_BIN_DIR}:${PATH}"
fi

BACKUP_DIR="${1:-./backups}"
: "${DATABASE_URL:?DATABASE_URL must be set}"

# Mandatory encryption gate: refuse to produce plaintext logical backups.
ENCRYPTION_MODE=""
if [[ -n "${BACKUP_ENCRYPTION_KEY_FILE:-}" ]]; then
  if [[ ! -f "${BACKUP_ENCRYPTION_KEY_FILE}" || ! -s "${BACKUP_ENCRYPTION_KEY_FILE}" ]]; then
    echo "[backup] ERROR: BACKUP_ENCRYPTION_KEY_FILE does not exist or is empty." >&2
    exit 1
  fi
  ENCRYPTION_MODE="file"
elif [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE:-}" ]]; then
  ENCRYPTION_MODE="env"
else
  echo "[backup] ERROR: Encryption is mandatory. Supply BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE." >&2
  exit 2
fi

for required_cmd in pg_dump pg_restore psql openssl; do
  if ! command -v "${required_cmd}" >/dev/null 2>&1; then
    echo "[backup] ERROR: Required utility not found in PATH: ${required_cmd}" >&2
    exit 1
  fi
done

parse_pg_major() {
  local raw="$1"
  if [[ "${raw}" =~ \(PostgreSQL\)[[:space:]]+([0-9]+) ]]; then
    echo "${BASH_REMATCH[1]}"
    return 0
  fi
  return 1
}

PG_DUMP_VERSION_RAW="$(pg_dump --version)"
PG_RESTORE_VERSION_RAW="$(pg_restore --version)"
PG_DUMP_MAJOR="$(parse_pg_major "${PG_DUMP_VERSION_RAW}" || echo "")"
PG_RESTORE_MAJOR="$(parse_pg_major "${PG_RESTORE_VERSION_RAW}" || echo "")"
if [[ -z "${PG_DUMP_MAJOR}" || -z "${PG_RESTORE_MAJOR}" ]]; then
  echo "[backup] ERROR: Unable to determine PostgreSQL client major version." >&2
  exit 1
fi
PG_DUMP_VERSION="${PG_DUMP_VERSION_RAW#pg_dump (PostgreSQL) }"
PG_DUMP_VERSION="${PG_DUMP_VERSION%% *}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BASE_NAME="geobal_${TIMESTAMP}.dump"

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
  if [[ "${BACKUP_FINALIZED:-false}" != "true" ]]; then
    rm -f "${FINAL_FILE:-}" "${SHA_FILE:-}" "${META_FILE:-}" "${TMP_SHA:-}" "${TMP_META:-}"
  fi
  unset PGPASSWORD SAFE_DB_URI DB_PASS MAC_KEY_HEX
}
trap cleanup EXIT

TMP_DUMP="${TMP_DIR}/${BASE_NAME}"
BACKUP_FINALIZED="false"
mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

# Extract password into env so credentials never appear in argv.
SAFE_DB_URI="${DATABASE_URL}"
if [[ "${DATABASE_URL}" =~ ^([^:]+://)([^:@/]+):([^@]+)@(.+)$ ]]; then
  SCHEME="${BASH_REMATCH[1]}"
  DB_USER="${BASH_REMATCH[2]}"
  DB_PASS="${BASH_REMATCH[3]}"
  REST="${BASH_REMATCH[4]}"
  export PGPASSWORD="${DB_PASS}"
  SAFE_DB_URI="${SCHEME}${DB_USER}@${REST}"
fi

SERVER_VERSION_NUM="$(PGAPPNAME="geobal-backup-meta" psql -Atc "SHOW server_version_num;" "${SAFE_DB_URI}" 2>/dev/null || echo "")"
SERVER_VERSION="$(PGAPPNAME="geobal-backup-meta" psql -Atc "SHOW server_version;" "${SAFE_DB_URI}" 2>/dev/null || echo "unknown")"
if [[ ! "${SERVER_VERSION_NUM}" =~ ^[0-9]{6,}$ ]]; then
  echo "[backup] ERROR: Failed to query PostgreSQL server_version_num." >&2
  exit 1
fi
SERVER_MAJOR="$((SERVER_VERSION_NUM / 10000))"

if [[ "${PG_DUMP_MAJOR}" != "${SERVER_MAJOR}" || "${PG_RESTORE_MAJOR}" != "${SERVER_MAJOR}" ]]; then
  echo "[backup] ERROR: PostgreSQL major-version mismatch (pg_dump=${PG_DUMP_MAJOR}, pg_restore=${PG_RESTORE_MAJOR}, server=${SERVER_MAJOR})." >&2
  exit 1
fi

SCHEMA_VERSION="$(PGAPPNAME="geobal-backup-meta" psql -Atc "SELECT version_num FROM alembic_version LIMIT 1;" "${SAFE_DB_URI}" 2>/dev/null || echo "unknown")"
[[ -z "${SCHEMA_VERSION}" ]] && SCHEMA_VERSION="unknown"

echo "[backup] Starting logical custom-format pg_dump (${BASE_NAME}, pg_major=${SERVER_MAJOR})"
PGAPPNAME="geobal-backup" pg_dump \
  --format=custom \
  --compress=9 \
  --no-owner \
  --no-acl \
  --dbname="${SAFE_DB_URI}" \
  --file="${TMP_DUMP}"
unset PGPASSWORD SAFE_DB_URI DB_PASS

echo "[backup] Verifying archive table of contents (pg_restore --list)..."
pg_restore --list "${TMP_DUMP}" >/dev/null

FINAL_FILE="${BACKUP_DIR}/${BASE_NAME}.enc"
SHA_FILE="${FINAL_FILE}.sha256"
META_FILE="${FINAL_FILE}.meta.json"
TMP_SHA="${TMP_DIR}/$(basename "${SHA_FILE}")"
TMP_META="${TMP_DIR}/$(basename "${META_FILE}")"
if [[ "${ENCRYPTION_MODE}" == "file" ]]; then
  echo "[backup] Encrypting archive with externally supplied key file..."
  openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt \
    -in "${TMP_DUMP}" -out "${FINAL_FILE}" \
    -pass "file:${BACKUP_ENCRYPTION_KEY_FILE}"
  # Domain-separated MAC key derived strictly in memory from external key file.
  MAC_KEY_HEX="$(printf 'geobal-backup-hmac-v2\n' | cat - "${BACKUP_ENCRYPTION_KEY_FILE}" | openssl dgst -sha256 -r | awk '{print $1}')"
else
  echo "[backup] Encrypting archive with externally supplied passphrase env var..."
  openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt \
    -in "${TMP_DUMP}" -out "${FINAL_FILE}" \
    -pass "env:BACKUP_ENCRYPTION_PASSPHRASE"
  MAC_KEY_HEX="$(printf 'geobal-backup-hmac-v2\n%s' "${BACKUP_ENCRYPTION_PASSPHRASE}" | openssl dgst -sha256 -r | awk '{print $1}')"
fi
ENCRYPTED="true"

chmod 600 "${FINAL_FILE}"

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${FINAL_FILE}" > "${TMP_SHA}"
  DIGEST="$(awk '{print $1}' "${TMP_SHA}")"
else
  shasum -a 256 "${FINAL_FILE}" > "${TMP_SHA}"
  DIGEST="$(awk '{print $1}' "${TMP_SHA}")"
fi
chmod 600 "${TMP_SHA}"
mv -f "${TMP_SHA}" "${SHA_FILE}"

SIZE_BYTES="$(wc -c < "${FINAL_FILE}" | tr -d ' ')"
BACKUP_ID="bkp_${TIMESTAMP}_${DIGEST:0:12}"
CIPHERTEXT_HMAC="$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:${MAC_KEY_HEX}" -r "${FINAL_FILE}" | awk '{print $1}')"
ARTIFACT_NAME="$(basename "${FINAL_FILE}")"
MANIFEST_CANONICAL="${BACKUP_ID}|${ARTIFACT_NAME}|${TIMESTAMP}|${SCHEMA_VERSION}|${PG_DUMP_VERSION}|${SERVER_VERSION}|aes-256-cbc-pbkdf2-sha256|${DIGEST}|${SIZE_BYTES}|${CIPHERTEXT_HMAC}"
MANIFEST_HMAC="$(printf '%s' "${MANIFEST_CANONICAL}" | openssl dgst -sha256 -mac HMAC -macopt "hexkey:${MAC_KEY_HEX}" -r | awk '{print $1}')"
unset MAC_KEY_HEX

cat > "${TMP_META}" <<EOF
{
  "manifest_version": "2.0",
  "backup_id": "${BACKUP_ID}",
  "backup_type": "logical_pg_dump_custom",
  "artifact": "${ARTIFACT_NAME}",
  "timestamp_utc": "${TIMESTAMP}",
  "schema_version": "${SCHEMA_VERSION}",
  "pg_dump_version": "${PG_DUMP_VERSION}",
  "server_version": "${SERVER_VERSION}",
  "encrypted": ${ENCRYPTED},
  "encryption_algorithm": "aes-256-cbc-pbkdf2-sha256",
  "encryption_authenticated": false,
  "manifest_mac_algorithm": "hmac-sha256",
  "ciphertext_hmac_sha256": "${CIPHERTEXT_HMAC}",
  "manifest_hmac_sha256": "${MANIFEST_HMAC}",
  "sha256": "${DIGEST}",
  "size_bytes": ${SIZE_BYTES},
  "off_host_uploaded": false,
  "restore_verified": false
}
EOF
chmod 600 "${TMP_META}"
mv -f "${TMP_META}" "${META_FILE}"
BACKUP_FINALIZED="true"

echo "[backup] Complete: ${ARTIFACT_NAME} (backup_id=${BACKUP_ID}, manifest_version=2.0, encrypted=${ENCRYPTED}, bytes=${SIZE_BYTES})"
echo "[backup] Checksum manifest: $(basename "${SHA_FILE}")"
echo "[backup] Metadata manifest: $(basename "${META_FILE}")"
