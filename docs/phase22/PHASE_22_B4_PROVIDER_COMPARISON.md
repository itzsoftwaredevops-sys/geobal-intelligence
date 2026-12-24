# Phase 22 Track B4 — Storage Provider Comparison Matrix

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4 — Workstream B
**Verification Date:** `2026-12-24`
**Decision Status:** `INF-001 = PENDING_OWNER_DECISION` *(No provider selected or purchased.)*

> **Pricing & Free-Tier Disclaimer:** Cloud pricing, free-tier allowances, and regional availability change without notice. **No free tier listed below is guaranteed permanently free.** Any exact bill or enterprise quotation that could not be verified for GEOBAL's final workload/region is marked **`COST_NOT_VERIFIED`**. Obtain a live provider quote or run the provider's official calculator before approving spend.

## 1. Required 7-Column Capability Matrix

| Capability | R2 | S3 | B2 | RustFS | Garage | Other |
| --- | --- | --- | --- | --- | --- | --- |
| **Provider / Model** | Cloudflare R2 (Managed) | Amazon S3 (Managed; e.g., `af-south-1`, `eu-west-1`) | Backblaze B2 (Managed) | RustFS `1.1.0` (Self-hosted) | Garage by Deuxfleurs (Self-hosted) | MinIO AIStor (Commercial) / Local FS (Dev/CI only) |
| **Official Docs / Repo** | https://developers.cloudflare.com/r2/ | https://docs.aws.amazon.com/s3/ | https://www.backblaze.com/docs/cloud-storage-s3-compatible-api | https://github.com/rustfs/rustfs | https://garagehq.deuxfleurs.fr/ | https://min.io/ / N/A (Local FS) |
| **License (Self-Hosted)** | Managed SaaS (N/A) | Managed SaaS (N/A) | Managed SaaS (N/A) | `Apache-2.0` (verified `2026-12-24`) | `AGPL-3.0` (verified `2026-12-24`; network-copyleft review required) | MinIO AIStor: commercial license (`COST_NOT_VERIFIED`); Local FS: repo code |
| **Upstream Health (`2026-12-24`)** | Active GA | Active GA (industry reference) | Active GA | Active; `1.1.0` stable published `2026-12-18`, `37,524` stars, not archived | Active; pushed `2026-12-21`, `5,079` stars, not archived | `minio/minio` GitHub **archived `2026-04-24`**; Docker Hub community tags `HTTP 404` |
| **S3 API Compatibility** | High (SigV4, multipart, presigned URLs, CORS, lifecycle) | 100% reference standard | High (SigV4, multipart, presigned URLs, lifecycle) | Broad (needs live smoke test against `S3ObjectStorageAdapter`) | Partial subset (core PUT/GET/multipart; stubs/501 on versioning/locking) | AIStor: 100% reference-grade; Local FS: non-S3 dev/CI only |
| **Addressing Style** | Virtual-hosted & path | Virtual-hosted preferred (`af-south-1` / modern buckets) | Virtual-hosted & path | Path & virtual-hosted | Path & virtual-hosted | AIStor: path & virtual; Local FS: filesystem path |
| **Object Versioning** | Supported (Bucket Versioning; verify parity per feature) | Full native + MFA Delete | Full native | Supported (verify `1.1.0` live) | **No** (not implemented / `501`) | AIStor: full native; Local FS: **No** |
| **Object Lock / WORM** | Limited vs AWS/B2 — verify compliance certification before relying on WORM | Full native (Governance, Compliance, Legal Hold) | Full native (Governance, Compliance, Legal Hold) | Supported (verify `1.1.0` live) | **No** | AIStor: full native; Local FS: **No** |
| **Lifecycle Policies** | Supported (expiration, storage class transitions) | Full (Intelligent-Tiering, Glacier, expiration) | Supported (lifecycle rules) | Supported (verify `1.1.0` live) | Basic expiration / limited | AIStor: full; Local FS: **No** |
| **Encryption at Rest & Transit** | Managed AES-256 + TLS | SSE-S3 / SSE-KMS (CMK) + TLS | SSE-B2 / SSE-C + TLS | Configurable (verify KMS integration) + reverse-proxy TLS | No native full SSE parity; reverse-proxy TLS required | AIStor: KMS/SSE + TLS; Local FS: OS disk only |
| **Data Residency / Africa** | Global namespace; EU/US location hints; **no Nigeria datacenter** | **`af-south-1` (Cape Town, South Africa)** + EU; **no Nigeria datacenter** | US West, US East, EU Central, Canada; **no Africa region** | Full operator control (depends on chosen VPS/on-prem host) | Full operator control (depends on chosen VPS/on-prem host) | AIStor: full control; Local FS: single host only (**unsafe for prod**) |
| **NDPA 2023 Cross-Border Review** | Required (`LEG-001`) | Required (`LEG-001`; Cape Town ≠ Nigeria) | Required (`LEG-001`) | Required if hosted outside Nigeria | Required if hosted outside Nigeria | Same host-jurisdiction rule |
| **Published Storage Pricing (`2026-12-24`)** | Standard `$0.015/GB-mo` (**scheduled `$0.0185/GB-mo`**: Jan 1, 2027 new PAYG / Mar 15, 2027 existing); IA `$0.01/GB-mo` | **`COST_NOT_VERIFIED`** *(region-specific; run AWS Pricing Calculator for `af-south-1`)* | `$6.95/TB-mo` (`$0.00695/GB-mo`), no min file size | Self-hosted infra + ops (`COST_NOT_VERIFIED`) | Self-hosted infra + ops (`COST_NOT_VERIFIED`) | AIStor: commercial quote (`COST_NOT_VERIFIED`); Local FS: N/A |
| **Published Egress Pricing (`2026-12-24`)** | **`$0/GB`** | Per-GB egress charges past free allowance (`COST_NOT_VERIFIED` exact tier) | Free up to `3×` avg monthly storage; `$0.01/GB` overage | Host/VPS bandwidth cost (`COST_NOT_VERIFIED`) | Host/VPS bandwidth cost (`COST_NOT_VERIFIED`) | Host/VPS bandwidth cost (`COST_NOT_VERIFIED`) |
| **API Operation Pricing** | Class A `$4.50/M`, Class B `$0.36/M`, deletes/aborts `$0` | Per-1,000 request fees (`COST_NOT_VERIFIED`) | Class A/B/C generally free (check current fair-use caps) | Self-hosted CPU/IOPS | Self-hosted CPU/IOPS | AIStor: infra + license |
| **Free Tier *(Not Permanently Free)*** | 10 GB/mo, 1M Class A, 10M Class B | Credit-based post-2025 onboarding (verify live) | 10 GB (verify current terms) | Open-source binary (infra billed separately) | Open-source binary (infra billed separately) | AIStor Free tier limits vary; Local FS N/A |
| **Operational Burden** | Very Low | Low | Low | Medium (patching, disk redundancy, TLS, monitoring) | Medium (cluster setup, monitoring, TLS) | AIStor: High (cluster + license); Local FS: **Prohibited for prod** |
| **GEOBAL Fit Summary** | **Recommended for Controlled Pilot** (`$0` egress, simple ops, SigV4 match) | **Best Regulated / WORM / Africa-Region Option** (`af-south-1`, SSE-KMS, Object Lock) | **Lowest-Cost Managed Backup Vault / WORM Candidate** (Object Lock + `$6.95/TB-mo`) | **Leading Self-Hosted MinIO Candidate** (`Apache-2.0`, `1.1.0`, needs live CI smoke test) | Lightweight dev/edge only; **not recommended** for immutable prod backups | AIStor: oversized/commercial for pilot; Local FS: **dev/CI only** |

## 2. Key Sources Checked (`2026-12-24`)

- Cloudflare R2 pricing & API docs: https://developers.cloudflare.com/r2/pricing/ and https://developers.cloudflare.com/r2/api/s3/api/
- Amazon S3 docs & pricing: https://docs.aws.amazon.com/s3/ and https://aws.amazon.com/s3/pricing/
- Backblaze B2 pricing, S3 API, Object Lock: https://www.backblaze.com/cloud-storage/pricing and https://www.backblaze.com/docs/cloud-storage-s3-compatible-api
- RustFS GitHub API (`rustfs/rustfs`): `Apache-2.0`, latest release `1.1.0` (`2026-12-18T22:58:00Z`), `37,524` stars, `archived: false`
- Garage GitHub API (`deuxfleurs-org/garage`): `AGPL-3.0`, pushed `2026-12-21T11:18:29Z`, `5,079` stars, `archived: false`
- MinIO GitHub API (`minio/minio`): `AGPL-3.0`, **`archived: true`**, `pushed_at: 2026-04-24T17:54:39Z`
- Docker Hub v2 API: `minio/minio:latest` -> **`HTTP 404`**, `minio/mc:latest` -> **`HTTP 404`**

## 3. Known Verification Uncertainties

1. **No live provider API tests were executed** (zero cloud accounts / zero spend authorized). All compatibility findings for R2, S3, B2, RustFS, and Garage are documentation-based until `INF-001` authorizes a test bucket or CI container smoke test.
2. **Exact production invoices are `COST_NOT_VERIFIED`**, because final photo counts, backup size growth, retention windows (`DR-003`), replication copies, and AWS `af-south-1` vs `eu-west-1` rates depend on pending owner decisions (`DR-001`–`DR-003`, `PILOT-001`).
3. **NDPA 2023 cross-border residency obligations** require legal review under `LEG-001` regardless of whether R2, S3 (`af-south-1`), or B2 is selected, because none of those managed candidates operate a Nigerian datacenter.
