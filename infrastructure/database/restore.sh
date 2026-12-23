#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Hardened PostgreSQL + PostGIS restore with checksum verification.
# Refuses destructive restore unless --confirm-restore is explicitly passed.
#
# Usage:
#   TARGET_DATABASE_URL="postgresql://..." ./infrastructure/database/restore.sh <dump_file> --confirm-restore
# For encrypted (.enc) backups, supply BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE.
set -euo pipefail
umask 077

DUMP_FILE="${1:-}"
CONFIRM_FLAG="${2:-}"
: "${TARGET_DATABASE_URL:?TARGET_DATABASE_URL must be set}"

if [[ -z "${DUMP_FILE}" || ! -f "${DUMP_FILE}" ]]; then
  echo "[restore] ERROR: Backup artifact not found." >&2
  exit 1
fi

SHA_FILE="${DUMP_FILE}.sha256"
if [[ ! -f "${SHA_FILE}" ]]; then
  echo "[restore] ERROR: Missing checksum manifest for backup artifact." >&2
  exit 1
fi

echo "[restore] Verifying SHA-256 checksum..."
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum -c "${SHA_FILE}"
else
  shasum -a 256 -c "${SHA_FILE}"
fi

if [[ "${CONFIRM_FLAG}" != "--confirm-restore" ]]; then
  echo "[restore] REFUSED: Pass --confirm-restore to authorize destructive restore." >&2
  exit 2
fi

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

RESTORE_INPUT="${DUMP_FILE}"
if [[ "${DUMP_FILE}" == *.enc ]]; then
  RESTORE_INPUT="${TMP_DIR}/decrypted.dump"
  if [[ -n "${BACKUP_ENCRYPTION_KEY_FILE:-}" ]]; then
    if [[ ! -f "${BACKUP_ENCRYPTION_KEY_FILE}" ]]; then
      echo "[restore] ERROR: BACKUP_ENCRYPTION_KEY_FILE not found." >&2
      exit 1
    fi
    echo "[restore] Decrypting archive with externally supplied key file..."
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 \
      -in "${DUMP_FILE}" -out "${RESTORE_INPUT}" \
      -pass "file:${BACKUP_ENCRYPTION_KEY_FILE}"
  elif [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE:-}" ]]; then
    echo "[restore] Decrypting archive with externally supplied passphrase env var..."
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 \
      -in "${DUMP_FILE}" -out "${RESTORE_INPUT}" \
      -pass "env:BACKUP_ENCRYPTION_PASSPHRASE"
  else
    echo "[restore] ERROR: Encrypted archive requires BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE." >&2
    exit 1
  fi
  chmod 600 "${RESTORE_INPUT}"
fi

echo "[restore] Verifying archive readability (pg_restore --list)..."
pg_restore --list "${RESTORE_INPUT}" >/dev/null

SAFE_TARGET_URI="${TARGET_DATABASE_URL}"
if [[ "${TARGET_DATABASE_URL}" =~ ^([^:]+://)([^:@/]+):([^@]+)@(.+)$ ]]; then
  SCHEME="${BASH_REMATCH[1]}"
  DB_USER="${BASH_REMATCH[2]}"
  DB_PASS="${BASH_REMATCH[3]}"
  REST="${BASH_REMATCH[4]}"
  export PGPASSWORD="${DB_PASS}"
  SAFE_TARGET_URI="${SCHEME}${DB_USER}@${REST}"
fi

echo "[restore] Restoring archive into target database..."
PGAPPNAME="geobal-restore" pg_restore \
  --clean \
  --if-exists \
  --no-owner \
  --no-acl \
  --exit-on-error \
  --dbname="${SAFE_TARGET_URI}" \
  "${RESTORE_INPUT}"
unset PGPASSWORD SAFE_TARGET_URI DB_PASS

echo "[restore] Restore complete. Verify PostGIS_Full_Version(), GiST indexes, row counts, alembic current, and /health/ready."
