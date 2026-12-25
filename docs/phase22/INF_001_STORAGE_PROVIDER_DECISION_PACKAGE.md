# Decision Package — `INF-001`: Object Storage Provider & Compose Replacement

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.3
**Date:** `2026-12-25`

---

## 1. Decision Statement
Select an S3-compatible object storage provider (primary media + off-host encrypted backups) and approve the replacement strategy for broken `docker-compose.yml` `minio/minio:latest` and `minio/mc:latest` (`HTTP 404`) references.

## 2. Current State
- **Authoritative Status:** **`PENDING_OWNER_DECISION`** *(no provider chosen, no account created, no bucket provisioned, no backup uploaded)*.
- **Readiness Classification:** `READY_FOR_OWNER_REVIEW` *(review readiness ≠ approval)*.
- Local filesystem storage is **strictly dev/CI only** — prohibited for production or off-host backups.

## 3. Evidence (`LOCAL_VERIFIED` + `EXTERNAL_DOCUMENTED`)
- [storage.py](../../services/api/app/adapters/storage.py) (`9bdd946`): Pure-Python AWS SigV4 (`httpx` + `hmac`, zero `boto3`), **both `path` and `virtual` addressing**, `HeadBucket` readiness (`endpoint_available`/`bucket_ready`/`reason`), `head_object()`, validated `x-amz-meta-*`, `expected_sha256`, opt-in retries, multipart APIs, and centralized `redact_presigned_urls()` + `httpx`/`httpcore` `WARNING` logging.
- [offhost_backup.py](../../services/api/app/services/offhost_backup.py): 7-state off-host verification coordinator (`off_host_uploaded: false` in `backup.sh`).
- [PHASE_22_B4_PROVIDER_COMPARISON.md](./PHASE_22_B4_PROVIDER_COMPARISON.md) & [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](./PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md): Official docs checked `2026-12-24`; **live integration = `NOT_VERIFIED` for all cloud providers**.

## 4. Missing Evidence
- Live provider compatibility smoke test (24-item S3 check on real bucket).
- Live encrypted off-host upload → download → SHA-256 → isolated PG 16 restore drill.
- Written legal counsel opinion on cross-border transfer (`LEG-001` — none of R2, S3 `af-south-1`, or B2 have a Nigerian datacenter).
- Live provider quotations reflecting actual `DR-003` retention & egress volume (`COST_NOT_VERIFIED`).

## 5. Candidate Assessment Across 18 Dimensions (7 Candidates)

| Dimension | **Cloudflare R2** | **AWS S3 (`af-south-1` / `eu-west-1`)** | **Backblaze B2** | **RustFS `1.1.0`** | **Garage (`AGPL-3.0`)** | **MinIO AIStor** | **Local FS (Dev Only)** |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Regional availability | Global (no NG DC) | `af-south-1` (ZA) / EU (no NG DC) | US / EU (no NG/AF DC) | Self-hosted host | Self-hosted host | Self-hosted host | Single host only |
| Data residency (NG) | Cross-border | Cross-border | Cross-border | Host-dependent | Host-dependent | Host-dependent | N/A |
| Regulatory/contractual | Standard DPA (`LEG-001`) | Enterprise DPA/BAA/ISO (`LEG-001`) | Standard DPA (`LEG-001`) | Self-managed | Self-managed | Commercial contract | **Prohibited prod** |
| Encryption | SSE + TLS | SSE-AES256 / SSE-KMS + TLS | SSE + TLS | Host/app-managed | Host/app-managed | Enterprise KMS | OS disk only |
| Access control | Scoped API tokens | Granular IAM + SCP | Scoped App Keys | S3 IAM subset | Basic keys | Enterprise IAM | OS perms only |
| Versioning | Verify tier/rules | Full native | Full native | Verify `1.1.0` | **Limited/absent** | Full native | None |
| Object deletion | S3 `DELETE` | S3 `DELETE` + version delete | S3 `DELETE` + hide | S3 `DELETE` | S3 `DELETE` | S3 `DELETE` | `unlink` |
| Retention / WORM | Bucket locks (verify compliance tier) | Object Lock (Compliance/Gov) | Object Lock (WORM) | Verify maturity | **No Object Lock** | Object Lock | None |
| Lifecycle policies | Supported | Rich native rules | Supported | Basic | Limited | Full native | None |
| Auditability | Dashboard/logs (verify tier) | CloudTrail / S3 access logs | Event logs | App/proxy logs | Basic | Enterprise audit | None |
| Backup integration | Separate bucket + token | Separate bucket + KMS + Cross-Region | Ideal WORM vault | Needs separate host | Weak for backups | Separate cluster | **Violates off-host** |
| Recovery | Managed multi-AZ | Managed 11x9s + CRR | Managed multi-AZ | Manual RAID/host | Manual cluster | Manual/enterprise | **Total host loss** |
| Cost predictability | High (zero egress; rate change noted B4) | Low–Medium (egress/KMS fees) | High (3× free egress) | VPS + ops hours | VPS + ops hours | High license quote | N/A |
| Vendor lock-in | Low (S3 API) | Medium (KMS/IAM features) | Low (S3 API) | Low (Apache-2.0) | Low (AGPL-3.0) | High (commercial) | None |
| Operational burden | **Very Low** | Low–Medium | **Very Low** | High | Medium–High | High | N/A |
| Service maturity | High | **Highest** | High | Emerging (`1.1.0`) | Niche edge | Enterprise | Dev only |
| SigV4 adapter compat | `NOT_VERIFIED` live | `NOT_VERIFIED` live | `NOT_VERIFIED` live | `NOT_VERIFIED` live | `NOT_VERIFIED` live | `NOT_VERIFIED` live | `LOCAL_VERIFIED` |
| URL/credential leak risk | Managed w/ B4.1 redaction | Managed w/ B4.1 redaction | Managed w/ B4.1 redaction | Same | Same | Same | No presigned URL |

## 6. Proposed Weighted Comparison Model *(All Weights `PROPOSED — NOT APPROVED`)*

| Criterion | Proposed Weight | Justification | R2 (1–5) | AWS S3 (1–5) | B2 (1–5) | RustFS (1–5) | Garage (1–5) | AIStor (1–5) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Security, IAM & WORM | `25%` | Protects farmer photos & ransomware backup integrity | 4 | **5** | 4 | 3 | 2 | **5** |
| Ops Simplicity & Maturity | `25%` | Small team; avoid self-hosted storage pager risk | **5** | 4 | **5** | 2 | 2 | 3 |
| Cost Predictability | `20%` | Zero-egress critical for smallholder photo/report reads | **5** | 3 | 4 | 3 | 3 | 1 |
| Adapter & Backup Fit | `15%` | Pure-Python SigV4 + off-host 3-2-1 readiness | 4 | **5** | 4 | 3 | 2 | 4 |
| Residency / Legal Fit | `15%` | All cloud options cross-border (`LEG-001` required) | 3 | **4** | 3 | 4 | 4 | 4 |
| **Weighted Total** | **`100%`** | *Illustrative only — owner may re-weight* | **`4.30`** | **`4.20`** | **`4.10`** | **`2.85`** | **`2.45`** | **`3.40`** |

*(Local filesystem excluded from production scoring — dev/CI only.)*

## 7. Options Summary, Benefits, Risks & Rejection Reasons
- **Option 1 — Cloudflare R2** (pilot media + separate backup bucket): lowest ops & egress cost. Risk: verify WORM compliance tier & cross-border transfer (`LEG-001`).
- **Option 2 — AWS S3 (`af-south-1` / `eu-west-1`)**: strongest enterprise IAM/KMS/Object Lock/CloudTrail. Risk: egress/KMS cost unpredictability.
- **Option 3 — Backblaze B2**: strong low-cost WORM backup vault (3-2-1 pairing with R2/S3). Risk: egress overage past 3× storage.
- **Option 4 — RustFS `1.1.0`**: viable **local Compose** replacement for broken `minio/*`. Rejected as primary prod storage due to self-hosted durability/ops burden.
- **Rejected for prod:** **Garage** (missing Object Lock/full versioning), **MinIO AIStor** (oversized commercial license), **Local FS** (zero off-host protection).

## 8. Costs / Resource Categories *(`COST_NOT_VERIFIED` — No Fabricated Prices)*
- Managed storage base fee + Class A/B request ops + egress/bandwidth + optional KMS/CloudTrail + VPS/ops labor (if self-hosted) + commercial license (AIStor). Verify live provider calculators against actual `DR-003` volume before approving spend.

## 9. Dependencies
- Upstream for `DR-001`, `DR-003`, `AI-002` (dataset bucket), `PILOT-003` (Gates 2, 3, 5); constrained by `LEG-001` (cross-border residency).

## 10. Reversibility
High across S3-compatible providers (bucket sync + env config swap); medium once large WORM backup archives accumulate.

## 11. Recommended Option *(Advisory Only — NOT Approved)*
**Cloudflare R2** for controlled-pilot primary media + separate backup bucket (**OR** **AWS S3** / **Backblaze B2** if strict Object Lock WORM or Africa-region `af-south-1` is prioritized by `LEG-001`), plus **`rustfs/rustfs:1.1.0`** (or `STORAGE_BACKEND=local`) to fix broken Compose `minio/*`.

## 12. Conditions
- Separate buckets & least-privilege tokens for media vs encrypted backups; private-only access; `https://` + `S3_VERIFY_TLS=True`.
- Pass live 24-item compatibility smoke test + encrypted off-host backup/restore drill **before** any farmer data enters bucket.
- Preserve B4.1 `HeadBucket` & `redact_presigned_urls()` controls.

## 13. Owner Approval Field
`OWNER SIGNATURE / SELECTED PROVIDER & COMPOSE OPTION: _______________________ (PENDING / UNSIGNED)`

## 14. Decision Date Field
`DECISION DATE: PENDING — NOT YET DECIDED`

## 15. Decision Evidence Reference
- [PHASE_22_B4_INF001_OWNER_DECISION_PACKAGE.md](./PHASE_22_B4_INF001_OWNER_DECISION_PACKAGE.md), [PHASE_22_B4_1_CLOSURE_REPORT.md](./PHASE_22_B4_1_CLOSURE_REPORT.md), [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md).
- **Decision Status:** **`PENDING_OWNER_DECISION`**
