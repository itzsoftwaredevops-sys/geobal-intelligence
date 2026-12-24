# Phase 22 Track B4 — Current Storage Architecture Audit

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4 — Storage Provider & Off-Host Backup Architecture
**Date:** 2026-12-24
**Baseline Commit:** `1d4df8c69f2d0774353a650724bdc39d51e2aacc` (`main == origin/main`)
**CI Baseline:** GitHub Actions Run [`#36` / `51602955973`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51602955973) (`success`)
**Owner Decision:** `INF-001` = **`PENDING_OWNER_DECISION`**

---

## 1. Executive Audit Summary

GEOBAL INTELLIGENCE already implements a clean, vendor-neutral, pure-Python AWS SigV4 (`AWS4-HMAC-SHA256`) storage abstraction in [storage.py](../../services/api/app/adapters/storage.py) with **zero `boto3` dependency** and **zero MinIO-specific Python API calls**.

### Correction to Historical Phase Summary
Historical prompts described `S3ObjectStorageAdapter` as supporting path-style addressing only. Direct inspection of `storage.py` at baseline `1d4df8c` confirms that **both `path` and `virtual` addressing styles were already implemented** in Phase 20 (via `S3_ADDRESSING_STYLE`, defaulting to `"path"`).

## 2. Current-State Storage Architecture Diagram

```mermaid
flowchart LR
    API["FastAPI API\n(services/api)"] --> CFG["Settings\n(config.py)"]
    CFG --> PROTO["ObjectStorageBackend\nProtocol"]
    PROTO --> S3["S3ObjectStorageAdapter\n(Pure-Python SigV4 + httpx)"]
    PROTO --> LOCAL["LocalFilesystemStorageAdapter\n(Dev/CI Only)"]
    S3 -->|"Path or Virtual-Hosted\nHTTPS enforced in staging/prod"| TARGET["Unselected S3 Provider\n(INF-001 PENDING)"]
    COMPOSE["docker-compose.yml\n(minio/minio:latest,\nminio/mc:latest)"] -. "HTTP 404\n(Docker Hub 2026-12-24)" .-> S3
    BKP["infrastructure/database/backup.sh\n(pg_dump + AES-256-CBC + SHA-256)"] --> LOCALBKP["Local Disk Artifact\n(.dump.enc, .sha256, .meta.json)"]
    LOCALBKP -. "off_host_uploaded: false\n(No live uploader yet)" .-> COORD["OffHostBackupCoordinator\n(Phase 22 B4 State Machine)"]
    COORD -. "Requires approved\nS3 bucket (INF-001)" .-> TARGET
```

## 3. Baseline Component Audit & Phase 22 B4 Hardening

| Area | Pre-B4 Baseline (`1d4df8c`) | Risk / Gap Identified | Safe Zero-Spend B4 Action |
| --- | --- | --- | --- |
| **Bucket Validation** | `validate_bucket_name()` called only when `addressing_style == "virtual"` | Invalid bucket names could slip through in `path` mode | Enforced `validate_bucket_name()` for **both** `path` and `virtual` styles |
| **Object Key Safety** | `validate_object_key()` blocks `..`, `//`, `\`, leading `/`, null/control chars, > 512 chars | Safe | Preserved unchanged |
| **Addressing Style** | `path` (default) and `virtual` already supported | None (historical summary corrected) | Preserved + verified against loopback SigV4 mock |
| **TLS Enforcement** | `config.py` enforces `https://` and `S3_VERIFY_TLS=True` in `staging`/`production` | Safe | Preserved + re-verified |
| **Object Inspection** | Only `health_check()` (`HEAD healthprobe`); no `head_object()` | Cannot verify remote backup `Content-Length`, `ETag`, or `x-amz-meta-*` | Added `head_object()` returning `None` on `404` or structured metadata on `200` |
| **Object Metadata** | `put_bytes()` sent only `Content-Type` | Cannot stamp encryption/SHA-256 metadata on remote objects | Added validated optional `metadata` dict (`x-amz-meta-*`) with CR/LF rejection |
| **Download Integrity** | `get_bytes()` returned raw bytes | Caller had to verify digest manually | Added optional `expected_sha256` verification raising `ValueError` on mismatch |
| **Multipart Uploads** | Single-shot `PUT` only (`max_object_bytes = 50 MiB`) | Insufficient for large DB dumps > 50 MiB or flaky links | Added pure-Python SigV4 `create_multipart_upload`, `upload_part`, `complete_multipart_upload`, `abort_multipart_upload` |
| **Transient Retries** | Single HTTP attempt per call | Transient `503`/timeout aborts backup uploads immediately | Added opt-in `max_retries` (default `0`) + exponential backoff for `{429,500,502,503,504}` & timeouts |
| **Secret Redaction** | `health_check()` and `put/get/delete` hide `str(exc)` | Good baseline; new backup module needed matching protection | Preserved + added `redact_storage_secrets()` in [offhost_backup.py](../../services/api/app/services/offhost_backup.py) |
| **Off-Host Backup** | `backup.sh` always emits `"off_host_uploaded": false`, `"restore_verified": false` | Single-host loss destroys local backups | Built pure-Python 7-state `OffHostBackupCoordinator` (live upload awaits `INF-001`) |
| **Versioning / WORM / Lifecycle** | Not configured in code | Requires selected provider bucket policy & `DR-003` | Documented as provider-level prerequisites in `INF-001` package |
| **Compose MinIO Images** | `docker-compose.yml` lines `45–80` reference `minio/minio:latest` and `minio/mc:latest` | Live `HTTP 404` on Docker Hub (`2026-12-24`); upstream repo archived | Preserved unchanged pending `INF-001`; assessed in [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](./PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md) |

## 4. Environment & Configuration Inventory (`.env.example`)

From [.env.example](../../.env.example):
- `STORAGE_BACKEND=s3` (`s3 | local`)
- `S3_ENDPOINT_URL=http://localhost:9000` (dev default only; must be `https://` in staging/production)
- `S3_REGION=us-east-1`
- `S3_BUCKET=geobal-private-media`
- `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY` (placeholder dev values only)
- `LOCAL_STORAGE_DIR=./.local_storage`
- `MAX_UPLOAD_BYTES=10485760` (10 MiB crop-image limit; distinct from adapter's `max_object_bytes = 50 MiB`)
- `REPORT_PRESIGN_TTL_SECONDS=300`
- Note: `.env.example` does **not** yet list `S3_ADDRESSING_STYLE` or `S3_VERIFY_TLS` (safe to add when `INF-001` selects the provider).

## 5. Remaining Pre-Provider Gaps

1. No live S3 provider account, bucket, IAM policy, or KMS key exists yet (`INF-001 = PENDING_OWNER_DECISION`).
2. Existing `backup.sh` still outputs local-only artifacts (`off_host_uploaded: false`) until wired to an approved off-host bucket and AEAD encryption decision (`DR-005`).
3. Object versioning, lifecycle expiration (`DR-003`), Object Lock/WORM, and cross-region replication cannot be configured without provider selection.
4. `docker-compose.yml` still contains broken `minio/minio:latest` and `minio/mc:latest` image tags (`HTTP 404`).
5. **New B4 Finding — `httpx` INFO Request Logging:** While `geobal.storage` logs strictly redacted metadata (`operation`, `error_type`), `httpx`'s default `INFO` logger emits full presigned URLs (including `X-Amz-Credential` and `X-Amz-Signature`) during requests. Set `logging.getLogger("httpx").setLevel(logging.WARNING)` before connecting live production/pilot S3 buckets.
6. **New B4 Finding — `health_check()` `404` Ambiguity:** `health_check()` treats HTTP `404` on `HEAD /bucket/healthprobe` as `HEALTHY` (assuming missing probe object rather than missing bucket). On live provider cutover, verify bucket existence separately via scoped provisioning checks (`head_object` / `ListBucket` or bucket-region header).
