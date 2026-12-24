# ADR-001 — Backup Authenticated Encryption & Key Management Strategy

**Project:** GEOBAL INTELLIGENCE
**Workstream:** Phase 22 Track A (`P22-A`)
**Status:** `PROPOSED — EVALUATION ONLY` *(Zero encryption code or production key changes authorized in Phase 22 Track A)*
**Date:** 2026-12-24
**Related Owner Decisions:** `INF-001`, `DR-001`–`DR-005` (all `PENDING_OWNER_DECISION`)

---

## 1. Current State Audit ([backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh))

| Property | Current Verified Implementation | Security Assessment |
| --- | --- | --- |
| Cipher | `openssl enc -aes-256-cbc` | Confidentiality only; **unauthenticated** block cipher mode |
| Key derivation | `PBKDF2` (`-pbkdf2 -iter 600000 -salt`) | Strong offline brute-force resistance for high-entropy keys |
| Mandatory encryption | Exits `2` if neither `BACKUP_ENCRYPTION_KEY_FILE` nor `BACKUP_ENCRYPTION_PASSPHRASE` is set | Enforced since Phase 21.3 |
| Integrity manifest | Detached SHA-256 sidecar (`<artifact>.sha256`) | Detects accidental corruption; **not** independent authenticity |
| Verification order | `sha256sum -c` runs **before** `openssl enc -d` and `pg_restore` | Good fail-fast ordering |
| Metadata manifest | `<artifact>.meta.json` (`backup_type`, `schema_version`, `pg_dump_version`, `server_version`, `encrypted`, `sha256`, `size_bytes`, `off_host_uploaded`, `restore_verified`) | Missing `format_version`, `cipher`, `kdf`, `kdf_iterations`, and `key_id` |
| Temp plaintext handling | `mktemp -d`, `umask 077`, `chmod 600`, `trap cleanup EXIT` | Local temp disk exposure minimized; not RAM-backed |
| Off-host storage | `"off_host_uploaded": false` | Pending `INF-001` |

### Security Property Distinction

- **Confidentiality:** Provided by AES-256-CBC when the key/passphrase is strong and secret.
- **Integrity (accidental corruption):** Provided by detached SHA-256 sidecar.
- **Authenticity (adversarial tampering):** **NOT provided** by CBC + co-located `.sha256`. An attacker with write access to the backup directory/bucket can modify both `<artifact>.enc` and `<artifact>.sha256` (or swap in an older/crafted ciphertext) without failing the checksum check.
- **Availability:** Depends on off-host replication, versioning/immutability (`INF-001`), and key recovery survivability.

## 2. Decision Candidates Evaluated

1. **AES-256-GCM (Chunked AEAD with AAD — Recommended for KMS/Enterprise environments):**
   - Native authenticated encryption (`128-bit` GCM tag per chunk + framing AAD binding `format_version`, `schema_version`, `key_id`, `chunk_index`, and `is_last`).
   - Supported in Python `cryptography` (`AESGCM`) — already installed in `services/api/requirements.lock`!
   - Nonce uniqueness is **critical**: `AES-256-GCM` completely breaks confidentiality and authenticity on nonce reuse. Chunked streaming must derive a unique per-backup random 256-bit DEK or 96-bit base nonce XORed with monotonic `uint64` chunk index.
2. **ChaCha20-Poly1305 / `age` (Recommended zero-cost CLI/offline option):**
   - Modern AEAD immune to AES hardware timing differences; `age` provides streaming chunked ChaCha20-Poly1305 (`64 KiB` chunks), explicit versioned header, SSH/X25519 public-key encryption (backup host never needs the decryption private key!), and zero external paid services.
   - Requires adding/pinning the `age` binary (or Python `cryptography` `ChaCha20Poly1305`) in container images and CI — subject to future approved migration phase.
3. **Existing AES-256-CBC (Legacy compatibility ONLY):**
   - **Not recommended** for new encryption designs due to lack of built-in authentication and padding-oracle risks if exposed to decryption oracles. Retain **read-only decrypt support** in `restore.sh` solely for historical `format_version: 1` archives during a future transition window.
4. **Encrypt-then-MAC (`AES-256-CBC` + `HMAC-SHA256`):**
   - Technically sound when keys are properly separated (`HKDF`) and MAC covers IV + ciphertext + header, but adds bespoke construction risk relative to standard AEAD (`AES-256-GCM` / `ChaCha20-Poly1305`). Only consider if legacy OpenSSL-only FIPS constraints forbid AEAD.
5. **Envelope Encryption (DEK / KEK Separation):**
   - Recommended architecture regardless of KMS choice: generate a fresh CSPRNG 256-bit **DEK** per backup; encrypt the backup stream with the DEK using chunked AEAD; encrypt/wrap only the DEK with the **KEK** (passphrase/X25519 offline key or optional KMS). Enables zero-re-encryption key rotation (re-wrap DEKs only) and limits blast radius if a single DEK leaks.
6. **Optional Cloud KMS Integration (Owner-Approved Paid Path):**
   - AWS KMS / GCP Cloud KMS / Azure Key Vault / HashiCorp Vault wrapping per-backup DEKs. Adds audit logs, IAM separation, and automatic rotation, but introduces ongoing cloud cost, provider coupling, and offline-DR dependency (mitigated by keeping an escrow break-glass recovery plan).

## 3. Recommended Target Architecture (For Future Approved Phase)

- Adopt **Format v2** envelope encryption:
  - Per-backup random 256-bit DEK + chunked **AEAD** (`ChaCha20-Poly1305` via `age` OR `AES-256-GCM` via Python `cryptography`) with AAD binding `format_version`, `backup_id`, `schema_version`, `key_id`, `chunk_index`, and `final_chunk` flag.
  - Extend `.meta.json` with: `format_version` (`2`), `cipher` (`aes-256-gcm-chunked` or `age-v1`), `kdf` (`pbkdf2-sha256` / `scrypt` / `x25519` / `kms`), `kdf_iterations`, `key_id`, and detached/embedded MAC or signature verification.
  - **Key separation:** Distinct keys for backup encryption vs application `SECRET_KEY` vs JWT signing; separate writer (public key or KMS `Encrypt`) from restorer (private key or KMS `Decrypt`).
  - **Key rotation:** Every new backup uses a fresh DEK and current `key_id`; KEK rotation updates `key_id` for new backups (and optionally re-wraps stored DEKs) while retaining retired decryption keys in an offline vault until backup retention (`DR-003`) expires.
  - **Key loss:** Unrecoverable by design — requires dual-custodian offline recovery escrow tested during scheduled DR drills (`DR-005`).
  - **Backward compatibility & migration:** `restore.sh` dispatches explicitly on `format_version` (`1` = legacy OpenSSL AES-256-CBC, `2` = AEAD). Reject **unknown** format versions and disallow silent downgrade when policy requires `v2`.
  - **Temp plaintext handling:** Prefer `tmpfs` (RAM-backed) or stdin streaming (`pg_dump | encrypt`) during future v2 implementation to avoid writing plaintext dumps to persistent disk.
  - **Failure modes:** Wrong key, truncated stream, reordered/duplicated chunk, modified AAD, or missing `key_id` MUST abort non-zero before invoking `pg_restore`.

## 4. Non-Authorization Statement

This ADR is an architectural evaluation only. **Zero changes** were made to `infrastructure/database/backup.sh` or `infrastructure/database/restore.sh` encryption formats, ciphers, or keys in Phase 22 Track A. Implementation requires a separate approved engineering phase after `INF-001` and `DR-001`–`DR-005` decisions.
