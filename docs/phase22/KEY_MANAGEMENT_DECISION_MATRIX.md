# Key Management Decision Matrix (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-A`
**Date:** 2026-12-24
**Status:** `DECISION_SUPPORT_ONLY` — All options await explicit owner selection (`INF-001`, `DR-001`–`DR-005`).

---

## 1. Zero-Cost Self-Managed Options vs Paid KMS Options

| Criterion | Self-Managed: `openssl` AES-256-CBC (Current) | Self-Managed: `age` X25519 / ChaCha20-Poly1305 | Self-Managed: Python `cryptography` AES-256-GCM Envelope | Paid: Cloud KMS Envelope (AWS KMS / GCP KMS / Azure KV) | Paid: Dedicated Vault (Managed / Enterprise) |
| --- | --- | --- | --- | --- | --- |
| **Security properties** | Confidential; **no AEAD**; shared symmetric key | Strong AEAD + asymmetric (backup host holds public key only) | Strong AEAD + DEK/KEK separation; zero extra binary | Strong AEAD + hardware-backed HSM + IAM + CloudTrail audit | Strong AEAD + dynamic secrets + audit logs |
| **Implementation complexity** | Already implemented | Low–Medium (pin `age` binary + v2 metadata) | Medium (small chunked AEAD helper + tests) | Medium (provider SDK/API + IAM roles) | High (cluster ops + policies + unseal) |
| **Operational burden** | Low (manual key escrow) | Low–Medium (escrow private key offline) | Medium (manual KEK rotation & escrow) | Low (managed HSM & automatic rotation) | High (HA, upgrades, backups, unseal) |
| **Offline recovery capability** | Yes (with escrowed key file) | Excellent (offline identity file) | Yes (with escrowed KEK) | **Limited** (depends on cloud region/account access unless offline wrap exists) | **Limited** (depends on Vault quorum/unseal keys) |
| **Direct cost** | **\$0** | **\$0** | **\$0** | **Paid** (per-key/month + API request fees; live quote required) | **Paid** (compute/license; live quote required) |
| **Portability** | Very high (OpenSSL ubiquitous) | Very high (single static Go binary, open spec) | Very high (pure Python `cryptography` already locked) | Low–Medium (provider-specific KMS APIs) | High (self-hostable, API-driven) |
| **Rotation complexity** | High (full re-encryption or manual multi-key tracking) | Low (add new recipient public key to new backups) | Low (re-wrap DEKs; `key_id` tracking) | Very low (automated KMS rotation) | Very low (transit keyring rotation) |
| **DR implications** | Shared secret loss = total backup loss | Losing offline identity = total loss; asymmetric protects backup host compromise | Compromised backup host key can decrypt unless asymmetric wrapping used | Cloud account lockout or region outage can block restore | Vault outage blocks restore during crisis |

## 2. Owner Approval Dependencies

| Decision ID | Dependency on Key Management Choice | Current Status |
| --- | --- | --- |
| `INF-001` | Determines whether cloud-native KMS (e.g. AWS KMS with S3) is even applicable | `PENDING_OWNER_DECISION` |
| `DR-001` / `DR-002` | RPO/RTO targets govern whether offline manual key retrieval meets recovery time | `PENDING_OWNER_DECISION` |
| `DR-003` | Backup retention duration governs how long retired `key_id` decryption keys must be retained | `PENDING_OWNER_DECISION` |
| `DR-005` | Names dual-custodian key escrow owners and quarterly key-recovery drill responsibility | `PENDING_OWNER_DECISION` |

## 3. Preliminary Engineering Recommendation (Non-Binding)

- **Pilot / Zero-Spend Stage:** `age` (X25519 asymmetric AEAD) **or** Python `cryptography` chunked `AES-256-GCM` with offline escrow (keeps cost \$0 and separates backup writer from decryption key).
- **Production / Regulated Stage (post-`INF-001`):** Evaluate cloud KMS envelope encryption paired with an offline break-glass recovery copy if required by `DR-001`/`DR-002`/`LEG-001`.
