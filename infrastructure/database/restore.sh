#!/usr/bin/env bash
# GEOBAL INTELLIGENCE — Hardened PostgreSQL + PostGIS restore with checksum and version verification.
# Refuses destructive restore unless --confirm-restore is explicitly passed.
#
# Owner/ACL policy (--no-owner --no-acl):
#   Restores omit original role ownership and GRANT ACLs for portable recovery
#   into isolated staging, DR, and CI databases with distinct roles. Re-apply
#   least-privilege role bindings and GRANTs via infrastructure automation after restore.
#
# Usage:
#   TARGET_DATABASE_URL="postgresql://..." bash infrastructure/database/restore.sh <dump_file> --confirm-restore
# For encrypted (.enc) backups, supply BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE.
set -euo pipefail
umask 077

if [[ -n "${PG_BIN_DIR:-}" ]]; then
  export PATH="${PG_BIN_DIR}:${PATH}"
fi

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

# Target host safety guard: refuse non-local restore unless explicitly authorized.
if [[ ! "${TARGET_DATABASE_URL}" =~ @(localhost|127\.0\.0\.1|postgres)(:[0-9]+)?/ ]]; then
  if [[ "${ALLOW_NONLOCAL_RESTORE:-0}" != "1" ]]; then
    echo "[restore] REFUSED: Non-local TARGET_DATABASE_URL requires explicit ALLOW_NONLOCAL_RESTORE=1." >&2
    exit 2
  fi
fi

if ! command -v pg_restore >/dev/null 2>&1; then
  echo "[restore] ERROR: Required utility not found in PATH: pg_restore" >&2
  exit 1
fi

parse_pg_major() {
  local raw="$1"
  if [[ "${raw}" =~ \(PostgreSQL\)[[:space:]]+([0-9]+) ]]; then
    echo "${BASH_REMATCH[1]}"
    return 0
  fi
  return 1
}

PG_RESTORE_MAJOR="$(parse_pg_major "$(pg_restore --version)" || echo "")"
if [[ -z "${PG_RESTORE_MAJOR}" ]]; then
  echo "[restore] ERROR: Unable to determine pg_restore major version." >&2
  exit 1
fi

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
  unset PGPASSWORD SAFE_TARGET_URI DB_PASS MAC_KEY_HEX
}
trap cleanup EXIT

RESTORE_INPUT="${DUMP_FILE}"
if [[ "${DUMP_FILE}" == *.enc ]]; then
  if ! command -v openssl >/dev/null 2>&1; then
    echo "[restore] ERROR: Required utility not found in PATH: openssl" >&2
    exit 1
  fi
  RESTORE_INPUT="${TMP_DIR}/decrypted.dump"
  MAC_KEY_HEX=""
  if [[ -n "${BACKUP_ENCRYPTION_KEY_FILE:-}" ]]; then
    if [[ ! -f "${BACKUP_ENCRYPTION_KEY_FILE}" || ! -s "${BACKUP_ENCRYPTION_KEY_FILE}" ]]; then
      echo "[restore] ERROR: BACKUP_ENCRYPTION_KEY_FILE does not exist or is empty." >&2
      exit 1
    fi
    MAC_KEY_HEX="$(printf 'geobal-backup-hmac-v2\n' | cat - "${BACKUP_ENCRYPTION_KEY_FILE}" | openssl dgst -sha256 -r | awk '{print $1}')"
  elif [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE:-}" ]]; then
    MAC_KEY_HEX="$(printf 'geobal-backup-hmac-v2\n%s' "${BACKUP_ENCRYPTION_PASSPHRASE}" | openssl dgst -sha256 -r | awk '{print $1}')"
  else
    echo "[restore] ERROR: Encrypted archive requires BACKUP_ENCRYPTION_KEY_FILE or BACKUP_ENCRYPTION_PASSPHRASE." >&2
    exit 1
  fi

  # Verify v2.0 Encrypt-then-MAC HMAC-SHA256 over ciphertext and manifest BEFORE decrypting.
  META_FILE="${DUMP_FILE}.meta.json"
  if [[ -f "${META_FILE}" ]]; then
    PY_BIN="$(command -v python3 || command -v python || echo "")"
    if [[ -n "${PY_BIN}" ]]; then
      MANIFEST_VER="$("${PY_BIN}" -c "import json,sys; d=json.load(open(sys.argv[1],'r',encoding='utf-8')); print(d.get('manifest_version','1.0'))" "${META_FILE}" 2>/dev/null || echo "INVALID")"
      if [[ "${MANIFEST_VER}" == "INVALID" ]]; then
        echo "[restore] ERROR: Backup metadata manifest is malformed JSON." >&2
        exit 1
      fi
      if [[ "${MANIFEST_VER}" == "2.0" ]]; then
        ACTUAL_CT_HMAC="$(openssl dgst -sha256 -mac HMAC -macopt "hexkey:${MAC_KEY_HEX}" -r "${DUMP_FILE}" | awk '{print $1}')"
        CANON_PAYLOAD="$("${PY_BIN}" -c "import json,sys; d=json.load(open(sys.argv[1],'r',encoding='utf-8')); print('|'.join([str(d['backup_id']),str(d['artifact']),str(d['timestamp_utc']),str(d['schema_version']),str(d['pg_dump_version']),str(d['server_version']),str(d['encryption_algorithm']),str(d['sha256']),str(d['size_bytes']),str(d['ciphertext_hmac_sha256'])]))" "${META_FILE}")"
        EXPECTED_CT_HMAC="$("${PY_BIN}" -c "import json,sys; print(json.load(open(sys.argv[1],'r',encoding='utf-8'))['ciphertext_hmac_sha256'])" "${META_FILE}")"
        EXPECTED_MF_HMAC="$("${PY_BIN}" -c "import json,sys; print(json.load(open(sys.argv[1],'r',encoding='utf-8'))['manifest_hmac_sha256'])" "${META_FILE}")"
        ACTUAL_MF_HMAC="$(printf '%s' "${CANON_PAYLOAD}" | openssl dgst -sha256 -mac HMAC -macopt "hexkey:${MAC_KEY_HEX}" -r | awk '{print $1}')"
        if [[ "${ACTUAL_CT_HMAC}" != "${EXPECTED_CT_HMAC}" ]]; then
          echo "[restore] ERROR: Ciphertext HMAC-SHA256 verification failed." >&2
          exit 1
        fi
        if [[ "${ACTUAL_MF_HMAC}" != "${EXPECTED_MF_HMAC}" ]]; then
          echo "[restore] ERROR: Manifest HMAC-SHA256 verification failed." >&2
          exit 1
        fi
        echo "[restore] Manifest v2.0 HMAC-SHA256 verified."
      else
        echo "[restore] Legacy manifest v${MANIFEST_VER} detected (no HMAC tag)."
      fi
    fi
  fi
  unset MAC_KEY_HEX

  if [[ -n "${BACKUP_ENCRYPTION_KEY_FILE:-}" ]]; then
    echo "[restore] Decrypting archive with externally supplied key file..."
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 \
      -in "${DUMP_FILE}" -out "${RESTORE_INPUT}" \
      -pass "file:${BACKUP_ENCRYPTION_KEY_FILE}"
  else
    echo "[restore] Decrypting archive with externally supplied passphrase env var..."
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 \
      -in "${DUMP_FILE}" -out "${RESTORE_INPUT}" \
      -pass "env:BACKUP_ENCRYPTION_PASSPHRASE"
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

if command -v psql >/dev/null 2>&1; then
  SERVER_VERSION_NUM="$(PGAPPNAME="geobal-restore-check" psql -Atc "SHOW server_version_num;" "${SAFE_TARGET_URI}" 2>/dev/null || echo "")"
  if [[ ! "${SERVER_VERSION_NUM}" =~ ^[0-9]{6,}$ ]]; then
    echo "[restore] ERROR: Failed to query target PostgreSQL server_version_num." >&2
    exit 1
  fi
  SERVER_MAJOR="$((SERVER_VERSION_NUM / 10000))"
  if [[ "${PG_RESTORE_MAJOR}" != "${SERVER_MAJOR}" ]]; then
    echo "[restore] ERROR: PostgreSQL major-version mismatch (pg_restore=${PG_RESTORE_MAJOR}, server=${SERVER_MAJOR})." >&2
    exit 1
  fi
fi

echo "[restore] Restoring archive into target database (pg_restore_major=${PG_RESTORE_MAJOR})..."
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
