# Production Object Storage Evaluation & Architecture Recommendation

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 17.2 — Workstream B
**Date:** 2026-12-23
**Baseline Commit:** `7db8237678da209b8cdc6d31f1a91a634ed2baef`
**Adoption Status:** **NO PROVIDER ADOPTED — `OWNER APPROVAL REQUIRED`** *(No cloud account provisioned, no paid service subscribed, and `docker-compose.yml` MinIO references intentionally unchanged until owner approval.)*

---

## 1. Current Application Storage Architecture Audit

Inspected `services/api/app/adapters/storage.py`:
- **Protocol:** `ObjectStorageBackend` (`health_check`, `put_bytes`, `get_bytes`, `delete`, `presign_url`).
- **S3 Adapter (`S3ObjectStorageAdapter`):** Zero-bloat **pure-Python AWS SigV4 path-style client** built on `httpx` + `hmac`/`hashlib` (no `boto3` dependency).
  - Canonical URI uses path-style addressing: `/{bucket}/{object_key}`.
  - Supports presigned `GET`, `PUT`, `HEAD`, `DELETE` (`expires_in` `1..3600` seconds; default `900s`).
  - `put_bytes()` performs single-shot HTTP `PUT` (**multipart upload is NOT currently implemented**, consistent with the 10 MB crop-image upload cap).
  - Health probe sends presigned `HEAD .healthprobe` (accepts HTTP `200` or `404` as healthy).
  - Configured via `S3_ENDPOINT_URL`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`.
- **Local Adapter (`LocalFilesystemStorageAdapter`):** Contained directory store with path-traversal validation (`validate_object_key` + `is_relative_to`) for development and automated tests only.
- **Metadata & Integrity:** Uploaded crop images persist `object_key`, `mime_type`, `size_bytes`, and `sha256_hash` in PostgreSQL (`crop_images`). Bucket versioning, lifecycle policies, encryption-at-rest, and cross-region replication are **infrastructure-layer controls** not yet enforced by application code.
- **Blocker Trigger:** Docker Hub returns `HTTP 404` for `minio/minio` and `minio/mc` after MinIO archived/removed community Docker Hub images.

---

## 2. Candidate Evaluation Matrix (16 Criteria)

| Criterion | Cloudflare R2 | Managed AWS S3 | RustFS (`rustfs/rustfs`) | Garage (`dxflrs/garage`) | MinIO AIStor |
| --- | --- | --- | --- | --- | --- |
| **S3 API Compatibility** | High (core S3 subset) | Reference standard (100%) | Broad (buckets, multipart, versioning, IAM, WORM) | Minimalist (core S3; limited headers) | Reference standard (100%) |
| **`boto3` / SigV4 Compatibility** | Yes (`region=auto`, path-style works) | Yes (note: AWS deprecating legacy path-style on some new buckets — verify/add virtual-host toggle if needed) | Yes (path-style SigV4) | Yes (path-style SigV4) | Yes |
| **Presigned PUT & GET** | Supported (up to 7 days) | Supported (up to 7 days) | Supported (verify `expires_in` & `HEAD` probe in staging) | Supported (basic SigV4) | Supported |
| **Multipart Upload** | Supported | Supported | Supported | Supported | Supported |
| **Bucket Versioning** | Limited / check current GA parity | Full native versioning + MFA Delete | Supported | **Not supported** (stubs only) | Full native versioning |
| **Lifecycle Policies** | Supported (expiration, IA transition) | Full (expiration, Glacier, Intelligent-Tiering) | Supported | Partial / minimal | Full |
| **Encryption at Rest** | Automatic (AES-256) | SSE-S3 / SSE-KMS (CMK) | Configurable (verify KMS integration) | **Not supported** natively (requires disk-level LUKS) | Full KMS / SSE |
| **TLS** | Enforced (HTTPS edge) | Enforced (HTTPS) | Reverse-proxy / native TLS | Reverse-proxy / native TLS | Native TLS |
| **Object Retention / Deletion** | Expiration rules / bucket locks | S3 Object Lock (WORM), retention | WORM / compliance mode | Basic delete only | Object Lock (WORM) |
| **Replication & Backup** | Sippy / cross-bucket copy / rclone | Native CRR / SRR / AWS Backup | Erasure coding + S3 sync | Built-in geo-replication | Site replication |
| **Region Availability** | Global edge + jurisdiction hints (EU/US) | Global (`eu-west-1`, `af-south-1`, etc.) | Self-hosted anywhere | Self-hosted anywhere | Self-hosted / cloud |
| **Data Residency** | Jurisdiction hints (no Africa-specific pinning yet) | **Strong** (`af-south-1` Cape Town, EU regions) | **Full control** (in-country VPS/on-prem) | **Full control** (in-country VPS/on-prem) | **Full control** |
| **Operational Complexity** | Very Low (managed) | Low (managed IAM/KMS) | Medium (self-hosted ops & patching) | Low–Medium (single Rust binary, no etcd) | High (commercial license & cluster ops) |
| **Licensing** | Commercial SaaS | Commercial SaaS | **Apache-2.0** (commercial-friendly) | **AGPL-3.0** (SaaS copyleft review required) | Commercial (AIStor license required) |
| **Pricing Model** | Storage + ops; **\$0 egress** | Storage + ops + **egress fees** | Self-hosted infra cost only | Self-hosted infra cost only | Self-hosted infra + **annual license** |
| **Exit Strategy / Portability** | High (`rclone` / S3 sync; zero egress penalty) | High (standard S3; egress fee applies on exit) | High (standard S3) | Medium (data extractable; missing versioning) | Medium (proprietary admin/license lock) |

---

## 3. Technical Compatibility Findings

- **No `boto3` migration needed:** `S3ObjectStorageAdapter` uses standard AWS SigV4 (`AWS4-HMAC-SHA256`) and works with Cloudflare R2, RustFS, Garage, and MinIO without adding heavy SDK dependencies.
- **AWS S3 path-style caveat:** `S3ObjectStorageAdapter.presign_url()` currently builds path-style URLs (`/{bucket}/{key}`). If **Managed AWS S3** is chosen, add an optional `S3_ADDRESSING_STYLE=virtual|path` setting before production cutover.
- **Cloudflare R2 caveat:** Set `S3_REGION=auto`, verify `HEAD .healthprobe` behavior returns `200`/`404` under scoped API tokens, and verify bucket-level versioning/backup export requirements.
- **Self-hosted caveat:** `Garage` lacks native object versioning and SSE-at-rest; **`RustFS` (`Apache-2.0`)** is a stronger self-hosted candidate for local/staging S3 parity, subject to live integration testing against `S3ObjectStorageAdapter` (`health_check`, `put_bytes`, `get_bytes`, `delete`, `presign_url`).

---

## 4. Recommended Two-Tier Architecture (Pending Owner Approval)

1. **Staging & Production:** **Managed S3-compatible storage** — either **Cloudflare R2** (lowest cost, \$0 egress for farmer photo downloads and report exports) or **Managed AWS S3** (`af-south-1` / `eu-west-1` if strict regional data residency, KMS CMK, Object Lock, or native bucket versioning is mandated by institutional partners or NDPA/GDPR reviews).
2. **Local Development & Containerized CI:** Replace broken Docker Hub MinIO image **only after owner approval** with either `STORAGE_BACKEND=local` (already default in CI) or a digest-pinned, verified **Apache-2.0 `rustfs/rustfs`** container tested against `S3ObjectStorageAdapter`.

---

## 5. Migration Implications & Owner Decision Questions

No irreversible changes are required once approved — migrating only changes `S3_*` environment variables (plus optional `S3_ADDRESSING_STYLE=virtual` for AWS S3) and, if needed, Compose image references.

**Decisions Required from Owner:**
1. Which **staging/production provider** is approved: Cloudflare R2, Managed AWS S3 (region?), or self-hosted RustFS?
2. Are **strict African/EU data-residency guarantees** or **SSE-KMS customer-managed keys** legally required for initial pilot cohorts (Nigeria / West Africa)?
3. Do institutional partners require **immutable object versioning / WORM retention** for audit compliance?
4. For **local Docker Compose development**, approve replacing unreachable `minio/minio` with `rustfs/rustfs` (after integration smoke test) or defaulting Compose to `STORAGE_BACKEND=local`?
