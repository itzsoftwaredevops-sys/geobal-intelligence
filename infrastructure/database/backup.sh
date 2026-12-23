#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Hardened PostgreSQL 16 + PostGIS 3.4 logical backup.
#
# Backup classification: LOGICAL backup (pg_dump custom format).
# NOT a physical backup, NOT PITR/WAL, and NOT uploaded off-host by this script.
#
# Security guarantees:
# - umask 077 (0600 artifacts)
# - Credentials passed via environment variable / temp 0600 PGPASSFILE (never logged)
# - Temporary plaintext dump directory cleaned up via trap on EXIT/ERR
# - Optional AES-256-CBC PBKDF2 encryption when BACKUP_ENCRYPTION_KEY_FILE or
#   BACKUP_ENCRYPTION_PASSPHRASE is externally supplied (no embedded secrets)
# - Verifies dump archive readability (pg_restore --list) before finalizing
# - Emits .sha256 checksum and .meta.json metadata manifest
#
# Usage: DATABASE_URL="postgresql://..." ./infrastructure/database/backup.sh [output_dir]
set -euo pipefail
umask 077

BACKUP_DIR="${1:-./backups}"
: "${DATABASE_URL:?DATABASE_URL must be set}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BASE_NAME="geobal_${TIMESTAMP}.dump"

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

TMP_DUMP="${TMP_DIR}/${BASE_NAME}"
mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

# Extract password into a 0600 env/PGPASSFILE helper so credentials never appear in argv.
SAFE_DB_URI="${DATABASE_URL}"
if [[ "${DATABASE_URL}" =~ ^([^:]+://)([^:@/]+):([^@]+)@(.+)$ ]]; then
  SCHEME="${BASH_REMATCH[1]}"
  DB_USER="${BASH_REMATCH[2]}"
  DB_PASS="${BASH_REMATCH[3]}"
  REST="${BASH_REMATCH[4]}"
  export PGPASSWORD="${DB_PASS}"
  SAFE_DB_URI="${SCHEME}${DB_USER}@${REST}"
fi

SCHEMA_VERSION="unknown"
if command -v psql >/dev/null 2>&1; then
  SCHEMA_VERSION="$(PGAPPNAME="geobal-backup-meta" psql -Atc "SELECT version_num FROM alembic_version LIMIT 1;" "${SAFE_DB_URI}" 2>/dev/null || echo "unknown")"
  [[ -z "${SCHEMA_VERSION}" ]] && SCHEMA_VERSION="unknown"
fi

echo "[backup] Starting logical custom-format pg_dump (${BASE_NAME})"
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

ENCRYPTED="false"
FINAL_FILE="${BACKUP_DIR}/${BASE_NAME}"

if [[ -n "${BACKUP_ENCRYPTION_KEY_FILE:-}" ]]; then
  if [[ ! -f "${BACKUP_ENCRYPTION_KEY_FILE}" ]]; then
    echo "[backup] ERROR: BACKUP_ENCRYPTION_KEY_FILE not found." >&2
    exit 1
  fi
  FINAL_FILE="${BACKUP_DIR}/${BASE_NAME}.enc"
  echo "[backup] Encrypting archive with externally supplied key file..."
  openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt \
    -in "${TMP_DUMP}" -out "${FINAL_FILE}" \
    -pass "file:${BACKUP_ENCRYPTION_KEY_FILE}"
  ENCRYPTED="true"
elif [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE:-}" ]]; then
  FINAL_FILE="${BACKUP_DIR}/${BASE_NAME}.enc"
  echo "[backup] Encrypting archive with externally supplied passphrase env var..."
  openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt \
    -in "${TMP_DUMP}" -out "${FINAL_FILE}" \
    -pass "env:BACKUP_ENCRYPTION_PASSPHRASE"
  ENCRYPTED="true"
else
  cp "${TMP_DUMP}" "${FINAL_FILE}"
  echo "[backup] WARNING: No encryption key supplied; artifact is PLAINTEXT logical backup." >&2
fi

chmod 600 "${FINAL_FILE}"

SHA_FILE="${FINAL_FILE}.sha256"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${FINAL_FILE}" > "${SHA_FILE}"
  DIGEST="$(awk '{print $1}' "${SHA_FILE}")"
else
  shasum -a 256 "${FINAL_FILE}" > "${SHA_FILE}"
  DIGEST="$(awk '{print $1}' "${SHA_FILE}")"
fi
chmod 600 "${SHA_FILE}"

SIZE_BYTES="$(wc -c < "${FINAL_FILE}" | tr -d ' ')"
META_FILE="${FINAL_FILE}.meta.json"
cat > "${META_FILE}" <<EOF
{
  "backup_type": "logical_pg_dump_custom",
  "artifact": "$(basename "${FINAL_FILE}")",
  "timestamp_utc": "${TIMESTAMP}",
  "schema_version": "${SCHEMA_VERSION}",
  "encrypted": ${ENCRYPTED},
  "sha256": "${DIGEST}",
  "size_bytes": ${SIZE_BYTES},
  "off_host_uploaded": false,
  "restore_verified": false
}
EOF
chmod 600 "${META_FILE}"

echo "[backup] Complete: $(basename "${FINAL_FILE}") (encrypted=${ENCRYPTED}, bytes=${SIZE_BYTES})"
echo "[backup] Checksum manifest: $(basename "${SHA_FILE}")"
echo "[backup] Metadata manifest: $(basename "${META_FILE}")"
