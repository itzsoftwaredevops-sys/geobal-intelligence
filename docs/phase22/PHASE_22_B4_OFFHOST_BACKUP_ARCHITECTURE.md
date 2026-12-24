# Phase 22 Track B4 — Off-Host Backup Architecture

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4 — Workstream E
**Date:** 2026-12-24
**Implementation Reference:** [offhost_backup.py](../../services/api/app/services/offhost_backup.py)
**Encryption Scope:** Existing `backup.sh` / `restore.sh` encryption format is **unchanged**. AEAD v2 migration remains governed by [ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md](./ADR_001_BACKUP_AUTHENTICATED_ENCRYPTION.md) and `DR-005`.

---

## 1. Design Principles

1. **Upload ≠ Durable Backup:** Receiving HTTP `200` on `PUT` or `CompleteMultipartUpload` proves only transport acceptance — **never** integrity, completeness, or recoverability.
2. **Object Existence ≠ Recoverability:** A `HEAD` response confirming an object exists does **not** prove decryption succeeds or PostgreSQL/PostGIS restores cleanly.
3. **Encryption Mandatory Before Egress:** Plaintext artifacts (`encrypted != True` or missing `encryption_algorithm`) are strictly refused before any remote call.
4. **Zero False Success States:** Partial failure, missing manifest, checksum mismatch, metadata mismatch, download corruption, or failed restore verification transitions strictly to `FAILED` — never `REMOTE_OBJECT_VERIFIED` or `RESTORE_VERIFIED`.
5. **Credential Redaction Everywhere:** URLs, `X-Amz-Signature`, `X-Amz-Credential`, `AKIA*` keys, and secret/password pairs are scrubbed from every error summary and log record.

## 2. Explicit 7-State Lifecycle Machine

```mermaid
stateDiagram-v2
    [*] --> LOCAL_BACKUP_CREATED
    LOCAL_BACKUP_CREATED --> LOCAL_BACKUP_ENCRYPTED: encrypted=true & algorithm present
    LOCAL_BACKUP_ENCRYPTED --> LOCAL_CHECKSUM_VERIFIED: SHA-256 matches .sha256 & .meta.json
    LOCAL_CHECKSUM_VERIFIED --> REMOTE_UPLOAD_PENDING: remote keys validated
    REMOTE_UPLOAD_PENDING --> REMOTE_UPLOAD_COMPLETE: upload succeeded OR verified duplicate reused
    REMOTE_UPLOAD_COMPLETE --> REMOTE_OBJECT_VERIFIED: HEAD metadata + manifest + downloaded SHA-256 match
    REMOTE_OBJECT_VERIFIED --> RESTORE_VERIFIED: isolated restore_verifier returned True
    LOCAL_BACKUP_CREATED --> FAILED
    LOCAL_BACKUP_ENCRYPTED --> FAILED
    LOCAL_CHECKSUM_VERIFIED --> FAILED
    REMOTE_UPLOAD_PENDING --> FAILED
    REMOTE_UPLOAD_COMPLETE --> FAILED
    REMOTE_OBJECT_VERIFIED --> FAILED
```

| State | Meaning | Flags Allowed |
| --- | --- | --- |
| `LOCAL_BACKUP_CREATED` | Local backup artifact entry received | `off_host_uploaded=False`, `remote_verified=False`, `restore_verified=False` |
| `LOCAL_BACKUP_ENCRYPTED` | Manifest confirms `encrypted=true` & non-empty algorithm | Same |
| `LOCAL_CHECKSUM_VERIFIED` | Local artifact SHA-256 matches both `.sha256` and `.meta.json` | Same |
| `REMOTE_UPLOAD_PENDING` | Remote key validation complete; duplicate check & upload starting | Same |
| `REMOTE_UPLOAD_COMPLETE` | Artifact (single-part or multipart) and manifest uploaded (or verified duplicate reused) | `off_host_uploaded=True`, `remote_verified=False`, `restore_verified=False` |
| `REMOTE_OBJECT_VERIFIED` | Remote `HEAD`, object metadata, manifest JSON, and downloaded artifact SHA-256 all matched | `off_host_uploaded=True`, `remote_verified=True`, `restore_verified=False` |
| `RESTORE_VERIFIED` | Isolated disposable restore callback returned `True` | `off_host_uploaded=True`, `remote_verified=True`, `restore_verified=True` |
| `FAILED` | Terminal failure at any stage; redacted `error_summary` populated | `restore_verified=False` always |

## 3. End-to-End 14-Step Off-Host Backup Sequence

1. **Create Local Backup** (`backup.sh`): `pg_dump` (PG 16 custom format) creates local snapshot.
2. **Encrypt Locally** (`backup.sh`): Encrypt snapshot using approved cipher (currently AES-256-CBC PBKDF2-SHA256; AEAD v2 pending `DR-005`).
3. **Generate Local Checksum & Manifest**: Write `.dump.enc.sha256` and `.dump.enc.meta.json` (`encrypted: true`, `encryption_algorithm`, `sha256`, `size_bytes`, `schema_version`).
4. **Refuse Plaintext**: `OffHostBackupCoordinator` checks `encrypted is True` and non-empty `encryption_algorithm`.
5. **Verify Local Integrity**: Re-compute SHA-256 of `.dump.enc` and match against both `.sha256` and `.meta.json`.
6. **Validate Remote Keys**: Construct and validate object key (`<prefix>/<name>`) and manifest key (`<prefix>/<name>.meta.json`) via `validate_object_key()`.
7. **Duplicate-Upload Check**: Probe remote object + manifest via `head_object` and manifest `get_bytes`; if identical `sha256`, `size_bytes`, and `encryption_algorithm` already exist, set `duplicate_reused=True` and skip redundant upload (still proceeding to full verification!).
8. **Upload Encrypted Artifact**: Single-part `put_bytes` (with `x-amz-meta-encrypted`, `encryption`, `sha256`, `size_bytes`) if `<= multipart_threshold_bytes`, else SigV4 multipart upload (`create_multipart_upload` -> `upload_part` -> `complete_multipart_upload`).
9. **Abort Incomplete Multipart**: On any part failure, invoke `abort_multipart_upload` so no orphaned parts incur hidden storage charges, record `multipart_aborted`, and transition to `FAILED`.
10. **Upload Remote Manifest**: Write `.meta.json` with `off_host_uploaded: true` and **`restore_verified: false`** (never pre-stamped!).
11. **Verify Remote Metadata (`HEAD`)**: Confirm both encrypted object and manifest exist, `content_length` matches, and `x-amz-meta-encrypted`, `encryption`, and `sha256` match.
12. **Verify Remote Manifest & Download Digest**: Fetch manifest JSON + encrypted object bytes, validate manifest fields, and verify downloaded SHA-256 matches `local_sha256`. Only then advance to `REMOTE_OBJECT_VERIFIED`.
13. **Execute Isolated Restore Drill**: Write downloaded artifact to disposable temp dir and invoke `restore_verifier` (in production/CI: decrypt + `pg_restore` into isolated PG 16 DB + FK/GiST/SRID parity checks). Only on `True` advance to `RESTORE_VERIFIED`.
14. **Apply Retention Policy Safely**: `select_expired_backups()` preserves entries at exact `age == retention_days` boundary and enforces `min_retain_count` floor; `prune_expired_backups()` reports every remote deletion failure honestly (`all_deleted=False`).

## 4. Security & Governance Boundaries

- **Live uploads currently blocked:** Pending `INF-001` (bucket selection), `DR-001` (pilot RPO/RTO), `DR-003` (retention period), and `DR-005` (encryption key management / AEAD decision).
- **Separate credentials recommended:** Backup writer IAM credentials should be write-only (`PutObject`, `AbortMultipartUpload`, `GetObject`/`HeadObject` for verification via separate verifier role where supported); deletion/pruning should require a distinct lifecycle/retention role — and WORM/Object Lock where compliance requires ransomware resistance.
- **No silent deletion claims:** If any remote `DELETE` fails during retention pruning, `RetentionPruneResult.all_deleted` is `False` and every failed key is surfaced with a redacted error.
- **No `backup.sh` changes in Phase 22 B4:** Live CLI integration between `backup.sh` and `OffHostBackupCoordinator` is deferred until `INF-001` and `DR-005` are approved.
