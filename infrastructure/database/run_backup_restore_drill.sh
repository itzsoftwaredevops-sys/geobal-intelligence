#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Disposable PostgreSQL 16 + PostGIS 3.4 Backup & Restore Drill (Phase 21).
#
# Refuses non-local/non-disposable hosts. Creates two uniquely named temporary databases
# (src and dst), exercises backup.sh + encrypted archive verification + negative tamper/confirm
# checks + restore.sh into dst, verifies full relational & PostGIS parity, records wall-clock
# restore duration, and drops both disposable databases on EXIT.
#
# Usage:
#   PG_ADMIN_URL="postgresql://geobal_ci:ci_only_password@localhost:5432/postgres" \
#     ./infrastructure/database/run_backup_restore_drill.sh
set -euo pipefail
umask 077

: "${PG_ADMIN_URL:?PG_ADMIN_URL must be set}"

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BACKUP_SCRIPT="${REPO_ROOT}/infrastructure/database/backup.sh"
RESTORE_SCRIPT="${REPO_ROOT}/infrastructure/database/restore.sh"

# Strict local-only safety guard
if [[ ! "${PG_ADMIN_URL}" =~ @(localhost|127\.0\.0\.1|postgres)(:[0-9]+)?/ ]]; then
  echo "[drill] REFUSED: PG_ADMIN_URL must target a local disposable host (localhost/127.0.0.1/postgres)." >&2
  exit 2
fi

STAMP="$(date -u +%Y%m%d%H%M%S)"
SRC_DB="geobal_p21_drill_src_${STAMP}"
DST_DB="geobal_p21_drill_dst_${STAMP}"
TMP_DIR="$(mktemp -d)"
KEY_FILE="${TMP_DIR}/drill.key"
BACKUP_DIR="${TMP_DIR}/backups"
mkdir -p "${BACKUP_DIR}"
head -c 32 /dev/urandom | base64 > "${KEY_FILE}"
chmod 600 "${KEY_FILE}"

# Derive base URI without password for psql admin calls
ADMIN_URI="${PG_ADMIN_URL}"
if [[ "${PG_ADMIN_URL}" =~ ^([^:]+://)([^:@/]+):([^@]+)@([^/]+)/(.+)$ ]]; then
  SCHEME="${BASH_REMATCH[1]}"
  DB_USER="${BASH_REMATCH[2]}"
  DB_PASS="${BASH_REMATCH[3]}"
  HOST_PORT="${BASH_REMATCH[4]}"
  ADMIN_DB="${BASH_REMATCH[5]}"
  export PGPASSWORD="${DB_PASS}"
  SAFE_ADMIN_URI="${SCHEME}${DB_USER}@${HOST_PORT}/${ADMIN_DB}"
  SRC_URL="${SCHEME}${DB_USER}:${DB_PASS}@${HOST_PORT}/${SRC_DB}"
  ALEMBIC_SRC_URL="postgresql+psycopg://${DB_USER}:${DB_PASS}@${HOST_PORT}/${SRC_DB}"
  DST_URL="${SCHEME}${DB_USER}:${DB_PASS}@${HOST_PORT}/${DST_DB}"
  SAFE_SRC_URI="${SCHEME}${DB_USER}@${HOST_PORT}/${SRC_DB}"
  SAFE_DST_URI="${SCHEME}${DB_USER}@${HOST_PORT}/${DST_DB}"
else
  echo "[drill] ERROR: PG_ADMIN_URL must be in postgresql://user:pass@host:port/db form." >&2
  exit 2
fi

cleanup() {
  set +e
  psql "${SAFE_ADMIN_URI}" -v ON_ERROR_STOP=0 -c "DROP DATABASE IF EXISTS \"${SRC_DB}\" WITH (FORCE);" >/dev/null 2>&1 || true
  psql "${SAFE_ADMIN_URI}" -v ON_ERROR_STOP=0 -c "DROP DATABASE IF EXISTS \"${DST_DB}\" WITH (FORCE);" >/dev/null 2>&1 || true
  rm -rf "${TMP_DIR}"
  unset PGPASSWORD DB_PASS SRC_URL DST_URL
}
trap cleanup EXIT

echo "[drill] Creating disposable databases: ${SRC_DB}, ${DST_DB}"
psql "${SAFE_ADMIN_URI}" -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${SRC_DB}\";"
psql "${SAFE_ADMIN_URI}" -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${DST_DB}\";"

echo "[drill] Migrating source database to head..."
(cd "${REPO_ROOT}/services/api" && DATABASE_URL="${ALEMBIC_SRC_URL}" alembic upgrade head)

echo "[drill] Seeding synthetic relational + PostGIS spatial records..."
psql "${SAFE_SRC_URI}" -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO users (id, email, full_name, password_hash, preferred_language, mfa_enabled, status, is_simulated, created_at, updated_at)
VALUES ('11111111-1111-1111-1111-111111111111', 'drill@example.invalid', 'Drill User', 'placeholder', 'en', false, 'ACTIVE', true, NOW(), NOW());
INSERT INTO organizations (id, name, slug, org_type, country_code, timezone, status, is_simulated, created_at, updated_at)
VALUES ('22222222-2222-2222-2222-222222222222', 'Drill Coop', 'drill-coop', 'COOPERATIVE', 'NG', 'UTC', 'ACTIVE', true, NOW(), NOW());
INSERT INTO farms (id, organization_id, owner_user_id, name, country_code, admin_region, centroid, is_simulated, created_at, updated_at)
VALUES ('33333333-3333-3333-3333-333333333333', '22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'Drill Farm', 'NG', 'Kano', ST_GeomFromEWKT('SRID=4326;POINT(8.52 12.0)'), true, NOW(), NOW());
INSERT INTO fields (id, organization_id, farm_id, name, boundary, is_simulated, created_at, updated_at)
VALUES ('44444444-4444-4444-4444-444444444444', '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333', 'Drill Plot', ST_GeomFromEWKT('SRID=4326;POLYGON((8.5 12.0,8.51 12.0,8.51 12.01,8.5 12.01,8.5 12.0))'), true, NOW(), NOW());
INSERT INTO observations (id, organization_id, farm_id, field_id, submitted_by, observed_at, location, notes, sync_source, is_simulated, created_at, updated_at)
VALUES ('55555555-5555-5555-5555-555555555555', '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444444', '11111111-1111-1111-1111-111111111111', NOW(), ST_GeomFromEWKT('SRID=4326;POINT(8.505 12.005)'), 'Drill note', 'ONLINE', true, NOW(), NOW());
INSERT INTO crop_images (id, organization_id, observation_id, object_key, sha256_hash, mime_type, width_px, height_px, size_bytes, quality_status, captured_at, is_simulated)
VALUES ('66666666-6666-6666-6666-666666666666', '22222222-2222-2222-2222-222222222222', '55555555-5555-5555-5555-555555555555', 'orgs/drill/img.png', 'abc123', 'image/png', 64, 64, 128, 'PENDING', NOW(), true);
SQL

echo "[drill] Executing encrypted backup..."
DATABASE_URL="${SRC_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${BACKUP_SCRIPT}" "${BACKUP_DIR}"
ENC_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name '*.dump.enc' | head -n 1)"
test -s "${ENC_FILE}"
test -s "${ENC_FILE}.sha256"
test -s "${ENC_FILE}.meta.json"
grep -q '"encrypted": true' "${ENC_FILE}.meta.json"
grep -q '"schema_version": "20261223_0002"' "${ENC_FILE}.meta.json"
grep -q '"off_host_uploaded": false' "${ENC_FILE}.meta.json"

echo "[drill] Negative test 1: restore without --confirm-restore must refuse (exit 2)..."
set +e
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${RESTORE_SCRIPT}" "${ENC_FILE}" >/dev/null 2>&1
NO_CONFIRM_EXIT=$?
set -e
if [[ "${NO_CONFIRM_EXIT}" -ne 2 ]]; then
  echo "[drill] FAIL: expected exit 2 without --confirm-restore, got ${NO_CONFIRM_EXIT}" >&2
  exit 1
fi

echo "[drill] Negative test 2: tampered copy must fail SHA-256 verification..."
TAMPERED="${TMP_DIR}/tampered.dump.enc"
cp "${ENC_FILE}" "${TAMPERED}"
awk -v f="${TAMPERED}" '{print $1 "  " f}' "${ENC_FILE}.sha256" > "${TAMPERED}.sha256"
printf 'X' >> "${TAMPERED}"
set +e
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${RESTORE_SCRIPT}" "${TAMPERED}" --confirm-restore >/dev/null 2>&1
TAMPER_EXIT=$?
set -e
if [[ "${TAMPER_EXIT}" -eq 0 ]]; then
  echo "[drill] FAIL: tampered backup was not rejected" >&2
  exit 1
fi
DST_EMPTY_CNT="$(psql "${SAFE_DST_URI}" -Atc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public';")"
if [[ "${DST_EMPTY_CNT}" != "0" ]]; then
  echo "[drill] FAIL: target DB not empty after rejected tampered restore (tables=${DST_EMPTY_CNT})" >&2
  exit 1
fi

echo "[drill] Restoring encrypted backup into isolated target ${DST_DB}..."
START_TS="$(date +%s)"
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${RESTORE_SCRIPT}" "${ENC_FILE}" --confirm-restore
END_TS="$(date +%s)"
RESTORE_SECONDS="$((END_TS - START_TS))"

echo "[drill] Verifying source vs restored parity (row counts + PK sets + spatial SRIDs/WKT)..."
for tbl in users organizations farms fields observations crop_images; do
  SRC_CNT="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COUNT(*) FROM ${tbl};")"
  DST_CNT="$(psql "${SAFE_DST_URI}" -Atc "SELECT COUNT(*) FROM ${tbl};")"
  if [[ "${SRC_CNT}" != "${DST_CNT}" ]]; then
    echo "[drill] FAIL: count mismatch on ${tbl}: src=${SRC_CNT} dst=${DST_CNT}" >&2
    exit 1
  fi
  SRC_PKS="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COALESCE(string_agg(id::text, ',' ORDER BY id), '') FROM ${tbl};")"
  DST_PKS="$(psql "${SAFE_DST_URI}" -Atc "SELECT COALESCE(string_agg(id::text, ',' ORDER BY id), '') FROM ${tbl};")"
  if [[ "${SRC_PKS}" != "${DST_PKS}" ]]; then
    echo "[drill] FAIL: primary-key set mismatch on ${tbl}" >&2
    exit 1
  fi
done

SRC_WKT="$(psql "${SAFE_SRC_URI}" -Atc "SELECT ST_SRID(centroid) || '|' || ST_AsText(centroid) FROM farms WHERE id='33333333-3333-3333-3333-333333333333';")"
DST_WKT="$(psql "${SAFE_DST_URI}" -Atc "SELECT ST_SRID(centroid) || '|' || ST_AsText(centroid) FROM farms WHERE id='33333333-3333-3333-3333-333333333333';")"
if [[ "${SRC_WKT}" != "${DST_WKT}" ]]; then
  echo "[drill] FAIL: farm centroid mismatch: src=${SRC_WKT} dst=${DST_WKT}" >&2
  exit 1
fi
SRC_POLY="$(psql "${SAFE_SRC_URI}" -Atc "SELECT ST_SRID(boundary) || '|' || ST_AsText(boundary) FROM fields WHERE id='44444444-4444-4444-4444-444444444444';")"
DST_POLY="$(psql "${SAFE_DST_URI}" -Atc "SELECT ST_SRID(boundary) || '|' || ST_AsText(boundary) FROM fields WHERE id='44444444-4444-4444-4444-444444444444';")"
if [[ "${SRC_POLY}" != "${DST_POLY}" ]]; then
  echo "[drill] FAIL: field boundary mismatch: src=${SRC_POLY} dst=${DST_POLY}" >&2
  exit 1
fi

SRC_REV="$(psql "${SAFE_SRC_URI}" -Atc "SELECT version_num FROM alembic_version LIMIT 1;")"
DST_REV="$(psql "${SAFE_DST_URI}" -Atc "SELECT version_num FROM alembic_version LIMIT 1;")"
if [[ "${SRC_REV}" != "${DST_REV}" ]]; then
  echo "[drill] FAIL: alembic_version mismatch: src=${SRC_REV} dst=${DST_REV}" >&2
  exit 1
fi

psql "${SAFE_DST_URI}" -Atc "SELECT PostGIS_Full_Version();" >/dev/null
DST_GIST="$(psql "${SAFE_DST_URI}" -Atc "SELECT COUNT(*) FROM pg_indexes WHERE indexdef ILIKE '%USING gist%';")"
if [[ "${DST_GIST}" != "8" ]]; then
  echo "[drill] FAIL: expected 8 GiST indexes on restored DB, got ${DST_GIST}" >&2
  exit 1
fi
echo "[drill] PASS: schema_version=${DST_REV} restore_seconds=${RESTORE_SECONDS} gist_indexes=${DST_GIST}"
cat "${ENC_FILE}.meta.json"
