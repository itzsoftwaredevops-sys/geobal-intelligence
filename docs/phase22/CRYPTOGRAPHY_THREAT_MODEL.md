# Backup Cryptography Threat Model (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-A`
**Date:** 2026-12-24
**Scope:** Logical PostgreSQL/PostGIS backups (`backup.sh` / `restore.sh`), manifests, encryption keys, and temporary restore files.

---

## 1. Threat Matrix

| ID | Threat | Attack Vector | Current Status (v1 CBC + `.sha256`) | Target Mitigation (v2 AEAD ADR-001) | Residual Risk |
| --- | --- | --- | --- | --- | --- |
| `TM-01` | **Passive storage read** | Bucket/disk exposure of `.dump.enc` | Mitigated by AES-256-CBC (if key is strong/secret) | Mitigated by AES-256-GCM or ChaCha20-Poly1305 | Key compromise retroactively exposes archived backups |
| `TM-02` | **Dual-file tampering** | Attacker replaces both `.dump.enc` and `.sha256` | **VULNERABLE** — SHA-256 sidecar is unkeyed and co-located | Mitigated by AEAD authentication tag + AAD bound to `key_id`/`schema_version` + object-lock immutability | Attacker with write access to both storage and key can forge backups |
| `TM-03` | **Backup host compromise (key leakage)** | Malware reads symmetric `BACKUP_ENCRYPTION_KEY_FILE` | **VULNERABLE** — same key encrypts & decrypts | Mitigated by asymmetric (`age` X25519) or KMS `Encrypt`-only IAM role | Host can still read live DB while compromised |
| `TM-04` | **Nonce / IV reuse** | Repeated salt/nonce under same AES-GCM key | N/A for CBC (`-salt` random per run) | Per-backup random 256-bit DEK + monotonic `uint64` chunk index in nonce | Implementation bug could break AEAD; prevented by CSPRNG + unit tests |
| `TM-05` | **Format downgrade (`v2` → `v1`)** | Attacker alters metadata to force legacy CBC parser | N/A (only v1 exists today) | Explicit `format_version` allowlist + policy flag refusing `v1` once migrated | Operational misconfiguration could temporarily re-enable v1 |
| `TM-06` | **Truncated or reordered chunks** | Partial write or malicious splicing | Partially caught by `.sha256` (if untampered) and `pg_restore --list` | Caught cryptographically via `chunk_index` + `is_last` AAD flag | Availability loss if no redundant off-host copy exists |
| `TM-07` | **Key loss / ransomware** | Single key lost or deleted | **HIGH RISK** — zero escrow/rotation automation | Dual-custodian offline escrow + WORM/versioned off-host bucket (`INF-001`) + periodic restore drills (`DR-005`) | Total permanent loss if both escrow custodians fail |
| `TM-08` | **Temporary plaintext exposure** | Crash leaves plaintext `.dump` on disk | Partially mitigated (`umask 077`, `mktemp -d`, `trap EXIT`) | Stream `pg_dump` directly into encryptor / use `tmpfs` with `O_NOFOLLOW` | `SIGKILL` or power loss before `trap EXIT` leaves temp files on non-volatile disk |
| `TM-09` | **Credential leak via logs/argv** | Secret passed on CLI or printed in CI | Mitigated (`PGPASSWORD` env, `file:`/`env:` OpenSSL, `unset`, redaction) | Preserve identical env/file contract; never log DEKs/KEKs | Core dump or host-level `/proc/<pid>/environ` inspection by root |

## 2. Explicit Governance Note

- No cryptography migration or key generation was executed in Phase 22 Track A.
- Production risk acceptance for current logical backup posture remains governed by `DR-001`–`DR-005` and `INF-001` (`PENDING_OWNER_DECISION`).
