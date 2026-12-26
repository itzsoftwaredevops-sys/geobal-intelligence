#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Disposable PostgreSQL 16 + PostGIS 3.4 Backup & Restore Drill (Phase 21.3).
#
# Refuses non-local/non-disposable hosts. Enforces PostgreSQL 16 client/server major-version
# compatibility, mandatory encryption, negative confirm/tamper checks, full relational/FK/PostGIS
# parity, source-DB immutability, temp plaintext cleanup, zero secret logging, wall-clock restore
# duration measurement, and guaranteed cleanup of disposable databases on EXIT.
#
# Usage:
#   PG_ADMIN_URL="postgresql://geobal_ci:ci_only_password@localhost:5432/postgres" \
#     bash infrastructure/database/run_backup_restore_drill.sh
set -euo pipefail
umask 077

if [[ -n "${PG_BIN_DIR:-}" ]]; then
  export PATH="${PG_BIN_DIR}:${PATH}"
fi

: "${PG_ADMIN_URL:?PG_ADMIN_URL must be set}"

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BACKUP_SCRIPT="${REPO_ROOT}/infrastructure/database/backup.sh"
RESTORE_SCRIPT="${REPO_ROOT}/infrastructure/database/restore.sh"
COMPAT_SCRIPT="${REPO_ROOT}/services/api/scripts/check_pg_compat.py"

# Strict local-only safety guard (D5)
if [[ ! "${PG_ADMIN_URL}" =~ @(localhost|127\.0\.0\.1|postgres)(:[0-9]+)?/ ]]; then
  echo "[drill] REFUSED: PG_ADMIN_URL must target a local disposable host (localhost/127.0.0.1/postgres)." >&2
  exit 2
fi

STAMP="$(date -u +%Y%m%d%H%M%S)"
SRC_DB="geobal_p21_drill_src_${STAMP}"
DST_DB="geobal_p21_drill_dst_${STAMP}"
if [[ ! "${SRC_DB}" =~ ^[a-z0-9_]+$ || ! "${DST_DB}" =~ ^[a-z0-9_]+$ ]]; then
  echo "[drill] ERROR: Invalid disposable database identifier." >&2
  exit 2
fi

TMP_DIR="$(mktemp -d)"
KEY_FILE="${TMP_DIR}/drill.key"
BACKUP_DIR="${TMP_DIR}/backups"
UNENC_DIR="${TMP_DIR}/unencrypted_attempt"
mkdir -p "${BACKUP_DIR}" "${UNENC_DIR}"
KEY_MATERIAL="$(head -c 32 /dev/urandom | base64 | tr -d '\n')"
printf '%s\n' "${KEY_MATERIAL}" > "${KEY_FILE}"
chmod 600 "${KEY_FILE}"

# Derive base URI without password for psql admin calls (never expose password in argv)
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
  unset PGPASSWORD DB_PASS SRC_URL DST_URL KEY_MATERIAL
}
trap cleanup EXIT

# Workstream A/B pre-flight client/server version diagnostics & strict PG 16 gate (D1-D4)
echo "[drill] Verifying PostgreSQL 16 client/server compatibility..."
echo "[drill] pg_dump path: $(command -v pg_dump || echo MISSING)"
pg_dump --version
pg_restore --version
psql --version
psql "${SAFE_ADMIN_URI}" -Atc "SELECT version();"
psql "${SAFE_ADMIN_URI}" -Atc "SHOW server_version;"
SERVER_VER_NUM="$(psql "${SAFE_ADMIN_URI}" -Atc "SHOW server_version_num;")"
echo "[drill] server_version_num=${SERVER_VER_NUM}"
psql "${SAFE_ADMIN_URI}" -Atc "SELECT PostGIS_Full_Version();" 2>/dev/null || echo "[drill] PostGIS not loaded in admin DB (verified in target DB after restore)"

PYTHON_BIN="$(command -v python3 || command -v python || echo "")"
if [[ -n "${PYTHON_BIN}" && -f "${COMPAT_SCRIPT}" ]]; then
  "${PYTHON_BIN}" "${COMPAT_SCRIPT}" --expected-major 16 --pg-admin-url "${PG_ADMIN_URL}"
else
  SERVER_MAJOR="$((SERVER_VER_NUM / 10000))"
  if [[ "${SERVER_MAJOR}" != "16" ]]; then
    echo "[drill] FAIL: Expected PostgreSQL server major 16, got ${SERVER_MAJOR}" >&2
    exit 1
  fi
fi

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

# Negative test 0: missing encryption key MUST fail safely (Workstream E)
echo "[drill] Negative test 0: backup without encryption key must refuse (exit 2)..."
set +e
DATABASE_URL="${SRC_URL}" BACKUP_ENCRYPTION_KEY_FILE="" BACKUP_ENCRYPTION_PASSPHRASE="" bash "${BACKUP_SCRIPT}" "${UNENC_DIR}" >/dev/null 2>&1
NO_KEY_EXIT=$?
set -e
if [[ "${NO_KEY_EXIT}" -ne 2 ]]; then
  echo "[drill] FAIL: expected exit 2 without encryption key, got ${NO_KEY_EXIT}" >&2
  exit 1
fi
if [[ -n "$(find "${UNENC_DIR}" -mindepth 1 -print -quit)" ]]; then
  echo "[drill] FAIL: unencrypted backup attempt created unexpected files" >&2
  exit 1
fi

echo "[drill] Executing encrypted backup..."
DATABASE_URL="${SRC_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${BACKUP_SCRIPT}" "${BACKUP_DIR}"
ENC_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name '*.dump.enc' | head -n 1)"
test -s "${ENC_FILE}"
test -s "${ENC_FILE}.sha256"
test -s "${ENC_FILE}.meta.json"
grep -q '"encrypted": true' "${ENC_FILE}.meta.json"
grep -q '"manifest_version": "2.0"' "${ENC_FILE}.meta.json"
grep -q '"encryption_authenticated": false' "${ENC_FILE}.meta.json"
grep -q '"manifest_mac_algorithm": "hmac-sha256"' "${ENC_FILE}.meta.json"
grep -q '"schema_version": "20261226_0003"' "${ENC_FILE}.meta.json"
grep -q '"off_host_uploaded": false' "${ENC_FILE}.meta.json"
grep -q '"pg_dump_version": "16\.' "${ENC_FILE}.meta.json"
grep -q '"server_version": "16\.' "${ENC_FILE}.meta.json"

# Confirm zero stray plaintext .dump artifacts remain in BACKUP_DIR (D30)
if [[ -n "$(find "${BACKUP_DIR}" -maxdepth 1 -name '*.dump' -print -quit)" ]]; then
  echo "[drill] FAIL: plaintext .dump file found in backup directory" >&2
  exit 1
fi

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

echo "[drill] Negative test 3: wrong encryption key must fail HMAC verification..."
WRONG_KEY="${TMP_DIR}/wrong.key"
printf '%s\n' "wrong-drill-key-material-00000000" > "${WRONG_KEY}"
chmod 600 "${WRONG_KEY}"
set +e
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${WRONG_KEY}" bash "${RESTORE_SCRIPT}" "${ENC_FILE}" --confirm-restore >/dev/null 2>&1
WRONG_KEY_EXIT=$?
set -e
if [[ "${WRONG_KEY_EXIT}" -eq 0 ]]; then
  echo "[drill] FAIL: wrong encryption key was not rejected" >&2
  exit 1
fi

echo "[drill] Negative test 4: tampered manifest metadata must fail HMAC verification..."
BAD_META_DUMP="${TMP_DIR}/badmeta.dump.enc"
cp "${ENC_FILE}" "${BAD_META_DUMP}"
awk -v f="${BAD_META_DUMP}" '{print $1 "  " f}' "${ENC_FILE}.sha256" > "${BAD_META_DUMP}.sha256"
python3 -c '
import json, pathlib, sys
src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
data = json.loads(src.read_text(encoding="utf-8"))
data["schema_version"] = "99999999_evil"
dst.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
' "${ENC_FILE}.meta.json" "${BAD_META_DUMP}.meta.json"
set +e
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${RESTORE_SCRIPT}" "${BAD_META_DUMP}" --confirm-restore >/dev/null 2>&1
BAD_META_EXIT=$?
set -e
if [[ "${BAD_META_EXIT}" -eq 0 ]]; then
  echo "[drill] FAIL: tampered metadata manifest was not rejected" >&2
  exit 1
fi

echo "[drill] Negative test 5: unsafe non-local restore target must be refused (exit 2)..."
set +e
TARGET_DATABASE_URL="postgresql://user:pass@prod.example.invalid:5432/geobal" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" ALLOW_NONLOCAL_RESTORE="0" bash "${RESTORE_SCRIPT}" "${ENC_FILE}" --confirm-restore >/dev/null 2>&1
UNSAFE_EXIT=$?
set -e
if [[ "${UNSAFE_EXIT}" -ne 2 ]]; then
  echo "[drill] FAIL: expected exit 2 for non-local target without override, got ${UNSAFE_EXIT}" >&2
  exit 1
fi

# Capture source fingerprint before restore to confirm immutability (D33)
SRC_BEFORE=""
for tbl in users organizations farms fields observations crop_images; do
  CNT="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COUNT(*) FROM ${tbl};")"
  PKS="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COALESCE(string_agg(id::text, ',' ORDER BY id), '') FROM ${tbl};")"
  SRC_BEFORE="${SRC_BEFORE}${tbl}:${CNT}:${PKS};"
done

echo "[drill] Restoring encrypted backup into isolated target ${DST_DB}..."
START_TS="$(date +%s)"
TARGET_DATABASE_URL="${DST_URL}" BACKUP_ENCRYPTION_KEY_FILE="${KEY_FILE}" bash "${RESTORE_SCRIPT}" "${ENC_FILE}" --confirm-restore
END_TS="$(date +%s)"
RESTORE_SECONDS="$((END_TS - START_TS))"

echo "[drill] Verifying source vs restored parity (row counts + PK sets + FK join + spatial SRIDs/WKT)..."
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

# Foreign-key relational join check across all 6 restored tables (D22)
DST_FK_JOIN="$(psql "${SAFE_DST_URI}" -Atc "SELECT COUNT(*) FROM crop_images ci JOIN observations o ON ci.observation_id = o.id JOIN fields fld ON o.field_id = fld.id JOIN farms f ON fld.farm_id = f.id JOIN organizations org ON f.organization_id = org.id JOIN users u ON f.owner_user_id = u.id;")"
if [[ "${DST_FK_JOIN}" != "1" ]]; then
  echo "[drill] FAIL: expected FK join count 1 on restored DB, got ${DST_FK_JOIN}" >&2
  exit 1
fi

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

# Verify source DB remained unchanged after restore & negative tests (D33)
SRC_AFTER=""
for tbl in users organizations farms fields observations crop_images; do
  CNT="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COUNT(*) FROM ${tbl};")"
  PKS="$(psql "${SAFE_SRC_URI}" -Atc "SELECT COALESCE(string_agg(id::text, ',' ORDER BY id), '') FROM ${tbl};")"
  SRC_AFTER="${SRC_AFTER}${tbl}:${CNT}:${PKS};"
done
if [[ "${SRC_BEFORE}" != "${SRC_AFTER}" ]]; then
  echo "[drill] FAIL: source database mutated during backup/restore drill" >&2
  exit 1
fi

# Verify zero stray plaintext .dump files exist after restore (D30)
if [[ -n "$(find "${BACKUP_DIR}" -maxdepth 1 -name '*.dump' -print -quit)" ]]; then
  echo "[drill] FAIL: stray plaintext .dump file remained after restore" >&2
  exit 1
fi

# Verify key material was not emitted into metadata manifest (D31)
if grep -qF "${KEY_MATERIAL}" "${ENC_FILE}.meta.json"; then
  echo "[drill] FAIL: encryption key leaked into metadata manifest" >&2
  exit 1
fi

echo "[drill] PASS: schema_version=${DST_REV} restore_seconds=${RESTORE_SECONDS} fk_join=${DST_FK_JOIN} gist_indexes=${DST_GIST} src_unchanged=true"
echo "DR_MANIFEST_VERSION=2.0"
echo "DR_HMAC_VERIFIED=true"
echo "DR_WRONG_KEY_REJECTED=true"
echo "DR_MANIFEST_TAMPER_REJECTED=true"
echo "DR_UNSAFE_TARGET_REJECTED=true"
cat "${ENC_FILE}.meta.json"
