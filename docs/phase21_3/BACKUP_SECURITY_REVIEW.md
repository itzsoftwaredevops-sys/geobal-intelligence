# BACKUP SECURITY REVIEW

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3
**Date:** 2026-12-24

## 1. Security Control Assessment

| Control | Status | Evidence |
| --- | --- | --- |
| Mandatory encryption at rest | `PASS` | `backup.sh` refuses missing key/passphrase with exit `2` (verified via live `bash` test); plaintext fallback removed |
| Encryption algorithm | `PASS` | OpenSSL AES-256-CBC with PBKDF2 (`600000` iterations) and random salt |
| Integrity verification ordering | `PASS` | `restore.sh` runs `sha256sum -c` BEFORE decryption (`openssl enc -d`) and before `pg_restore` |
| Credential exposure prevention | `PASS` | `sanitize_pg_uri()` strips password; scripts pass password via `PGPASSWORD` env only and `unset PGPASSWORD` immediately and inside `cleanup` trap |
| Destructive restore confirmation | `PASS` | `restore.sh` refuses execution without `--confirm-restore` (exit `2`) |
| Temp file permissions & cleanup | `PASS` | `umask 077`, `mktemp -d`, `chmod 600` on artifacts/keys, `trap cleanup EXIT` |
| Non-suppression of restore errors | `PASS` | `--exit-on-error`, `set -euo pipefail`, zero `transaction_timeout` filtering or `sed` rewriting |
| Static security scanner | `PASS` | `scripts/security_audit.py` scanned `227` files with `0` findings |
| Authenticated encryption (AEAD) | `NOT APPLICABLE` / Risk noted | OpenSSL `enc -aes-256-cbc` relies on detached SHA-256 manifest rather than AES-GCM/age AEAD; acceptable for current logical backup script, evaluate KMS-backed AEAD before production |
| Off-host immutability & PITR | `BLOCKED` | No approved production object-storage provider (`INF-001`); `"off_host_uploaded": false` |
| Role/ACL re-application after `--no-owner --no-acl` | `BLOCKED` | Documented policy; automated least-privilege role provisioning required before production |
| Residual platform risk (`SEC-001`) | `BLOCKED` | Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` remains unfixed upstream in `pillow==13.0.0` (owner decision pending) |
