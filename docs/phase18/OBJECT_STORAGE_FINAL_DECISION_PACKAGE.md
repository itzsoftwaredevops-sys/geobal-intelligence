# Object Storage Final Decision Package

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 18 — Workstream B
**Date:** 2026-12-23
**Baseline Commit:** `abbb40c085b2fdd812a87fdeea2ee3c223bee6a1`
**Decision Status:** **`OWNER APPROVAL REQUIRED` — NO PROVIDER ADOPTED** *(No account created, no paid service subscribed, and `docker-compose.yml` MinIO references intentionally preserved unchanged pending approval.)*
**Cross-Reference:** Builds on `docs/phase17_2/OBJECT_STORAGE_EVALUATION.md`.

---

## 1. Existing Storage Implementation Audit (`services/api/app/adapters/storage.py`)

| Capability | Current Implementation | Provider Impact |
| --- | --- | --- |
| Adapter Protocol | `ObjectStorageBackend` (`health_check`, `put_bytes`, `get_bytes`, `delete`, `presign_url`) | Clean abstraction; zero vendor SDK lock-in |
| S3 Client | Pure-Python AWS SigV4 (`AWS4-HMAC-SHA256`) over `httpx` (**no `boto3`**) | Lightweight, fast startup, works with any SigV4 S3 API |
| Addressing Style | **Path-style only** (`/{bucket}/{object_key}`) | Works on R2, RustFS, Garage, MinIO; AWS S3 recommends virtual-hosted style for new buckets |
| Presigned URLs | `GET`, `PUT`, `HEAD`, `DELETE`; TTL `1..3600s` (default `900s`, reports `300s`) | Compatible across all evaluated S3 providers |
| Upload Mode | Single-shot `PUT` (`max_upload_bytes` = `10 MB`) | Multipart upload is **not yet implemented** (not required while upload cap <= 10 MB) |
| Health Probe | Presigned `HEAD .healthprobe` (accepts HTTP `200` or `404`) | Verify scoped token permissions on chosen provider |
| Config Env Vars | `S3_ENDPOINT_URL`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_PRESIGN_TTL_SECONDS`, `S3_TIMEOUT_SECONDS` | Cutover requires env config only (plus optional `S3_ADDRESSING_STYLE` toggle for AWS S3) |
| Local Fallback | `LocalFilesystemStorageAdapter` (path-traversal guarded) | Dev/CI only; **never** multi-node production |

---

## 2. Candidate Comparison (13 Required Criteria)

| Criterion | Cloudflare R2 | Managed AWS S3 | RustFS (`rustfs/rustfs`) | MinIO AIStor | GCS (S3 Interop) |
| --- | --- | --- | --- | --- | --- |
| **S3 Compatibility** | High (core S3 API) | Reference standard (100%) | Broad (buckets, multipart, versioning, WORM) | Reference standard (100%) | Good (HMAC XML API subset) |
| **Presigned URL Compatibility** | Yes (`region=auto`) | Yes | Yes (needs live smoke test) | Yes | Yes (HMAC keys required) |
| **Path-Style Addressing** | Supported | Legacy / verify per region (add virtual-host toggle) | Supported | Supported | Supported |
| **Object Versioning** | Limited / verify GA parity | Full native + MFA Delete | Supported | Full native | Full native |
| **Lifecycle Management** | Supported | Full (Glacier, Intelligent-Tiering) | Supported | Full | Full |
| **Encryption** | Managed AES-256 + TLS | SSE-S3 / SSE-KMS (CMK) + TLS | Configurable (verify KMS) + reverse-proxy TLS | Full KMS/SSE + native TLS | Google-managed / CMEK + TLS |
| **Access Control** | Bucket-scoped API tokens | Granular IAM + bucket policies | IAM-style policies | Full IAM / STS | IAM / HMAC service accounts |
| **Backup & Recovery** | Cross-bucket sync / `rclone` | Native CRR / AWS Backup / Object Lock | Erasure coding + S3 sync | Site replication / Object Lock | Dual-region / Object Versioning |
| **Operational Complexity** | Very Low | Low | Medium (self-hosted ops/patching) | High (cluster + license mgmt) | Low |
| **Data Residency** | Jurisdiction hints (EU/US; no Africa pin) | **Strong** (`af-south-1` Cape Town, EU) | **Full control** (in-country VPS/on-prem) | **Full control** | Regional (`europe-*`, etc.; no Nigeria region) |
| **Pricing Model** *(illustrative — verify live)* | Storage + ops; **\$0 egress** | Storage + ops + **egress fees** | Self-hosted infra cost only | Self-hosted infra + **annual license** | Storage + ops + **egress fees** |
| **Vendor Lock-In** | Low (standard S3 + \$0 exit egress) | Low–Medium (standard S3; egress exit fee) | Low (`Apache-2.0`, standard S3) | Medium (commercial license / admin lock) | Medium (HMAC interop limits) |
| **Production Support** | Commercial SLA plans | Enterprise AWS Support | Community / commercial emerging | Enterprise AIStor SLA | Enterprise GCP Support |

*(Note: `dxflrs/garage` was also assessed in Phase 17.2 — `AGPL-3.0`, lacks native object versioning and SSE-at-rest; excluded from primary production shortlist.)*

---

## 3. Recommended & Alternative Options

- **Recommended Option (Pilot & Production):** **Managed Cloudflare R2** for cost-efficient pilot and general production workloads where **\$0 egress** materially lowers smallholder photo download and report export costs — **OR Managed AWS S3 (`af-south-1` or `eu-west-1`)** if institutional/NDPA agreements mandate **in-region residency, SSE-KMS CMKs, or native Object Lock WORM compliance**.
- **Alternative Option (Self-Hosted / Local Docker Compose):** **RustFS (`rustfs/rustfs`, `Apache-2.0`)** — only after passing a dedicated live integration smoke test against `S3ObjectStorageAdapter` (`health_check`, `put_bytes`, `get_bytes`, `delete`, `presign_url`).

---

## 4. Cost Assumptions *(Illustrative Only — Verify Live Vendor Pricing Before Approval)*

- Pilot baseline assumption (1–2 cooperatives, ~200–500 farmers, compressed JPEGs `~150–300 KB` each, 5k–25k images + small JSON/CSV/GeoJSON exports): total active storage is expected to stay well under `10–25 GB` during pilot.
- **Warning:** AWS S3 and GCS charge per-GB egress for repeated photo/report downloads; Cloudflare R2 has zero egress charges. Final budgets require live vendor pricing lookup at procurement time.

---

## 5. Migration Requirements & Risks

- **Minimal code change:** Zero `boto3` addition needed. For AWS S3, add one optional config flag (`S3_ADDRESSING_STYLE=virtual|path`, default `path`).
- **Risks:**
  - Unverified `HEAD .healthprobe` status codes under scoped R2/RustFS credentials.
  - Lack of multipart upload if max upload limit ever rises above `10 MB` (e.g., raw GeoTIFFs — which should use dedicated raster storage, not `media.py`).
  - Missing automated retention/deletion propagation across backup replicas.

---

## 6. Owner Approval Required & Post-Approval Plan

**Owner Approval Checklist:**
- [ ] Select **staging/production provider**: Cloudflare R2 / Managed AWS S3 (region?) / RustFS.
- [ ] Confirm **data-residency, KMS, and Object Lock** requirements for Nigeria pilot cohorts.
- [ ] Choose **local Docker Compose replacement** for unreachable `minio/minio`: `rustfs/rustfs` (digest-pinned after smoke test) or `STORAGE_BACKEND=local`.

**Implementation Plan (Executed Only After Approval):**
1. Provision private non-public bucket with TLS, encryption-at-rest, versioning (where supported), and scoped least-privilege credentials (stored strictly in secret manager, never Git).
2. Add optional `S3_ADDRESSING_STYLE=virtual|path` if AWS S3 is chosen, plus live integration smoke test (`health_check`, `put_bytes`, `get_bytes`, `presign_url`, `delete`, `404` probe).
3. Update `docker-compose.yml` only if self-hosted RustFS or `local` default is approved.
4. Execute accidental-deletion & SHA-256 reconciliation drill before opening pilot onboarding.
