#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — PostgreSQL 16 + PostGIS 3.4 compressed backup with SHA-256 manifest.
# Usage: DATABASE_URL="postgresql://..." ./infrastructure/database/backup.sh [output_dir]
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
DB_URL="${DATABASE_URL:?DATABASE_URL must be set}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/geobal_${TIMESTAMP}.dump"
SHA_FILE="${OUT_FILE}.sha256"

mkdir -p "${BACKUP_DIR}"
echo "[backup] Starting custom-format pg_dump to ${OUT_FILE}"
pg_dump --format=custom --compress=9 --no-owner --no-acl --dbname="${DB_URL}" --file="${OUT_FILE}"

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${OUT_FILE}" > "${SHA_FILE}"
else
  shasum -a 256 "${OUT_FILE}" > "${SHA_FILE}"
fi

echo "[backup] Backup complete: ${OUT_FILE}"
echo "[backup] Checksum written: ${SHA_FILE}"
