# ENCRYPTED BACKUP VERIFICATION REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24

## 1. Encryption Controls Implemented in [backup.sh](../../infrastructure/database/backup.sh)

| Control | Implementation | Verification Status |
| --- | --- | --- |
| Mandatory encryption | Exits `2` before dumping if neither `BACKUP_ENCRYPTION_KEY_FILE` (existing non-empty file) nor `BACKUP_ENCRYPTION_PASSPHRASE` is provided. Plaintext fallback removed. | `PASS` (live `bash` exit-2 test in `test_pg_backup_compatibility.py`) |
| Cipher & KDF | `openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt` | `PASS` (static + prior CI Run `51562208726` encrypted output `128864` bytes) |
| Key handling | Passed via `file:` or `env:` (never argv literal); `KEY_MATERIAL` unset in `cleanup` | `PASS` (static + drill leak check) |
| Restrictive permissions | `umask 077`, `chmod 700 "${BACKUP_DIR}"`, `chmod 600` on `.enc`, `.sha256`, `.meta.json` | `PASS` (static) |
| Integrity manifest | SHA-256 checksum file (`<artifact>.sha256`) | `PASS` (verified in CI Run `51562208726`) |
| Metadata manifest | `<artifact>.meta.json` records `backup_type`, `artifact`, `timestamp_utc`, `schema_version`, `pg_dump_version`, `server_version`, `encrypted: true`, `sha256`, `size_bytes`, `off_host_uploaded: false`, `restore_verified: false` | `PASS` (static); live PG 16 run `NOT VERIFIED` pending push |
| Temp plaintext cleanup | `mktemp -d` + `trap cleanup EXIT`; drill checks zero `*.dump` in `BACKUP_DIR` | `PASS` (static); live PG 16 run `NOT VERIFIED` pending push |

## 2. Classification & Limitations

- Artifact type: **Logical backup** (`pg_dump --format=custom --compress=9`).
- **NOT** a physical base backup, **NOT** WAL/PITR, and **NOT** uploaded off-host (`"off_host_uploaded": false`).
- Backup encryption key management (KMS / Vault / rotation) remains pending owner decision (`DR-001`–`DR-005`, `INF-001`).
