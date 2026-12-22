#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Safe PostgreSQL + PostGIS restore with SHA-256 verification.
# Refuses destructive restore unless --confirm-restore is explicitly passed.
# Usage: TARGET_DATABASE_URL="postgresql://..." ./infrastructure/database/restore.sh <dump_file> --confirm-restore
set -euo pipefail

DUMP_FILE="${1:-}"
CONFIRM_FLAG="${2:-}"
TARGET_URL="${TARGET_DATABASE_URL:?TARGET_DATABASE_URL must be set}"

if [[ -z "${DUMP_FILE}" || ! -f "${DUMP_FILE}" ]]; then
  echo "[restore] ERROR: Dump file not found: ${DUMP_FILE}" >&2
  exit 1
fi

SHA_FILE="${DUMP_FILE}.sha256"
if [[ ! -f "${SHA_FILE}" ]]; then
  echo "[restore] ERROR: Missing checksum manifest: ${SHA_FILE}" >&2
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

echo "[restore] Restoring ${DUMP_FILE} into target database..."
pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error --dbname="${TARGET_URL}" "${DUMP_FILE}"
echo "[restore] Restore complete. Run alembic current and /health/ready to verify."
