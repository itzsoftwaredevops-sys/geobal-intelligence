# Phase 22 Track B4 — `INF-001` Owner Decision Package

**Decision ID:** `INF-001`
**Decision Title:** Select S3-Compatible Object Storage Provider & Local Compose Replacement
**Date Prepared:** `2026-12-24`
**Decision Owner:** `PROJECT OWNER`
**Current Status:** **`PENDING_OWNER_DECISION`** *(No provider selected, no account created, no funds committed.)*

---

## 1. Decision Summary

GEOBAL INTELLIGENCE requires an approved S3-compatible object storage provider for (a) private crop photographs and generated reports, (b) live `DELETE /me` media cleanup verification, and (c) encrypted off-host PostgreSQL/PostGIS backups. `docker-compose.yml` currently references `minio/minio:latest` and `minio/mc:latest`, both returning `HTTP 404` on Docker Hub (`2026-12-24`).

## 2. Why This Decision Cannot Be Deferred

- Live S3 integration testing (`PUT`, `GET`, `HEAD`, `DELETE`, presigned URLs, multipart, IAM scoping) is blocked until a bucket exists.
- Off-host backups remain disabled (`off_host_uploaded: false` in `backup.sh`); single-host loss destroys local snapshots.
- Privacy deletion (`DELETE /me`) cannot verify live object-storage cleanup or retry recovery.
- Controlled Pilot Gates 2, 3, and 5 remain blocked.

## 3. Verified Technical Baseline (`2026-12-24`)

- [storage.py](../../services/api/app/adapters/storage.py): Pure-Python AWS SigV4 (`AWS4-HMAC-SHA256`) over `httpx` (**no `boto3`**); supports **both `path` and `virtual` addressing**, TLS verification (`https://` enforced in staging/prod), bucket/key validation, `head_object()`, validated `x-amz-meta-*`, `expected_sha256` verification, opt-in transient retry, and multipart upload APIs (`create`/`upload_part`/`complete`/`abort`).
- [offhost_backup.py](../../services/api/app/services/offhost_backup.py): 7-state verification coordinator (`LOCAL_BACKUP_CREATED` → `RESTORE_VERIFIED` / `FAILED`) with secret redaction, multipart abort, and retention boundary enforcement.
- Zero MinIO-specific Python APIs exist in the codebase.

## 4. Available Options

| Option | Provider | Role | Status |
| --- | --- | --- | --- |
| **Option 1** | **Cloudflare R2** | Managed S3-compatible (global namespace, `$0` egress) | **Recommended for Controlled Pilot** |
| **Option 2** | **Amazon S3 (`af-south-1` or `eu-west-1`)** | Managed hyperscaler reference S3 + Object Lock WORM + SSE-KMS | Primary Alternative (regulated/Africa-region) |
| **Option 3** | **Backblaze B2** | Managed S3-compatible + Object Lock WORM + `$6.95/TB-mo` | Low-Cost Backup Vault Alternative |
| **Option 4** | **RustFS `1.1.0` (`Apache-2.0`)** | Self-hosted S3-compatible container | Recommended Local Compose MinIO Replacement |
| **Option 5** | **Garage (`AGPL-3.0`)** | Self-hosted edge S3 subset | Not recommended for prod backups (no Object Lock/versioning) |
| **Option 6** | **MinIO AIStor** | Commercial enterprise S3 | Oversized / commercial license (`COST_NOT_VERIFIED`) |

*(Local filesystem storage is explicitly prohibited for production or off-host backups.)*

## 5. Recommended Option & Rationale

- **Pilot Primary Media + Initial Off-Host Backup:** **Option 1 — Cloudflare R2**, paired with **separate buckets and scoped API tokens** for media vs encrypted backups, due to lowest operational burden, `$0` egress on repeated smallholder photo/report reads, and native SigV4 compatibility.
- **If Strict WORM / Compliance Object Lock or Africa-Region Hosting Is Required:** Choose **Option 2 — Amazon S3 (`af-south-1` Cape Town)** or use **Option 3 — Backblaze B2** as a dedicated encrypted WORM backup vault (3-2-1 separation).
- **Local Docker Compose Replacement:** Approve **Option 4 — digest-pinned `rustfs/rustfs:1.1.0`** (with a small Python S3 bucket-init script replacing `mc`) **OR** remove broken `minio` services and default local dev to `STORAGE_BACKEND=local`.

## 6. Alternatives Comparison Summary

See full 7-column comparison table and official URLs in [PHASE_22_B4_PROVIDER_COMPARISON.md](./PHASE_22_B4_PROVIDER_COMPARISON.md) and MinIO analysis in [PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md](./PHASE_22_B4_MINIO_REPLACEMENT_ASSESSMENT.md).

## 7. Security & Compliance Implications

- **In transit:** `https://` and `S3_VERIFY_TLS=True` already enforced in staging/production (`config.py`).
- **At rest:** Provider SSE-AES256/SSE-KMS + client-side backup encryption before upload (AEAD v2 pending `DR-005`).
- **Least privilege:** Separate IAM/API tokens for (a) app media bucket, (b) backup writer, (c) backup verifier, and (d) retention pruner.
- **Private only:** No public bucket listing or public URLs; short-lived presigned URLs (`1..3600s`, reports `300s`).
- **WORM / Immutability:** Verify Compliance/Governance Object Lock availability on the selected provider before committing to ransomware-resistant retention targets.

## 8. Data Residency & Legal Implications (`LEG-001`)

- **None of R2, S3 (`af-south-1`), or B2 operate a Nigerian datacenter.**
- `af-south-1` (Cape Town, South Africa) offers continental proximity only — **still a cross-border transfer under Nigeria's NDPA 2023**.
- Legal counsel review (`LEG-001`) and Data Processing Agreement (DPA) verification are required before storing real farmer PII or field imagery on any provider.

## 9. Cost Analysis & Uncertainty Disclosure

> **Free tiers are NOT permanently free.** Verify live pricing before approving spend.

- **Cloudflare R2 (`2026-12-24`):** Standard `$0.015/GB-mo` (**scheduled increase to `$0.0185/GB-mo`**: Jan 1, 2027 new PAYG / Mar 15, 2027 existing PAYG); Class A `$4.50/M`; Class B `$0.36/M`; `$0` egress; 10 GB monthly free tier. At pilot scale (`~10–25 GB` illustrative), total monthly spend is expected to remain minimal — exact invoice: **`COST_NOT_VERIFIED`** pending final volume & `DR-003` retention.
- **Backblaze B2 (`2026-12-24`):** `$6.95/TB-mo` (`$0.00695/GB-mo`); free egress up to `3×` average monthly storage (`$0.01/GB` overage); 10 GB free tier. Exact invoice: **`COST_NOT_VERIFIED`**.
- **Amazon S3 (`af-south-1` / `eu-west-1`):** **`COST_NOT_VERIFIED`** (run AWS Pricing Calculator with actual GB, GET/PUT counts, KMS requests, and egress).
- **RustFS / Garage / MinIO AIStor:** **`COST_NOT_VERIFIED`** (requires VPS/storage/bandwidth/ops sizing, plus commercial license quote for AIStor).

## 10. Operational Implications

- Managed providers (R2, S3, B2) eliminate cluster patching, RAID/erasure disk replacement, and uptime pager burden for storage.
- Self-hosted RustFS requires backup/redundancy of the storage host itself — storing database backups on the same VPS as PostgreSQL violates off-host failure isolation.
- Keep separate buckets for `media` and `postgres-backups` so a media app key compromise cannot read/delete database backups.

## 11. Migration & Engineering Effort

- **Application code:** Already ready (zero `boto3`, path/virtual addressing, `head_object`, metadata, SHA-256 verify, retry, multipart upload).
- **Post-approval work (~1–2 engineering days):**
  1. Provision private buckets, scoped credentials (in secret manager, never Git), versioning, and lifecycle rules.
  2. Configure `.env` / deployment secrets (`S3_ENDPOINT_URL`, `S3_REGION`, `S3_ADDRESSING_STYLE`, `S3_BUCKET`).
  3. Run live 24-item S3 compatibility smoke test against a non-production test bucket.
  4. Wire `backup.sh` output to `OffHostBackupCoordinator` and execute a live encrypted upload → download → SHA-256 → isolated PG 16 restore drill.
  5. Update `docker-compose.yml` only per approved Option 4 / Option B decision.

## 12. Compatibility & Verification Status

- Unit & loopback SigV4 mock S3 contract tests: see [PHASE_22_B4_STORAGE_COMPATIBILITY_REPORT.md](./PHASE_22_B4_STORAGE_COMPATIBILITY_REPORT.md).
- **Real provider compatibility (R2 / S3 / B2 / RustFS / Garage): `NOT VERIFIED`** (no cloud account or local Docker daemon authorized).

## 13. Risks of Selecting Each Option

- **R2:** No Nigeria/Africa datacenter pin; scheduled Jan/Mar 2027 storage rate adjustment; verify WORM Object Lock compliance suitability before production.
- **S3 (`af-south-1`):** Higher per-GB egress costs; Cape Town ≠ Nigeria residency; complex IAM/KMS setup if misconfigured.
- **B2:** No Africa region; egress overage past `3×` stored volume (`$0.01/GB`).
- **RustFS:** Self-hosted operational responsibility; `1.1.0` requires live GEOBAL smoke test and independent disk durability.

## 14. Risks of Delaying This Decision

- Zero off-host backup protection (single-host disaster loses all local dumps).
- Blocked `DELETE /me` live object-deletion testing.
- Broken `docker-compose.yml` `minio` / `minio-init` profiles (`HTTP 404`).
- Controlled Pilot remains **`BLOCKED`**.

## 15. Required Owner Approvals (Explicit Checklist)

- [ ] **Primary provider & region/jurisdiction:** R2 / S3 (`af-south-1` or `eu-west-1`) / B2 / RustFS
- [ ] **Dedicated off-host backup bucket provider** (same vendor separate bucket vs cross-vendor WORM vault)
- [ ] **Local Docker Compose MinIO disposition:** digest-pinned `rustfs/rustfs:1.1.0` vs `STORAGE_BACKEND=local`
- [ ] **Monthly spending cap** (with explicit billing alerts)
- [ ] **Alignment with pending decisions:** `DR-001`, `DR-003`, `DR-005`, `LEG-001`

## 16. Dependencies on Other Open Decisions

- `DR-001` (pilot RPO/RTO) and `DR-002` (prod RPO/RTO)
- `DR-003` (backup retention & lifecycle expiration window)
- `DR-005` (backup encryption algorithm — AEAD v2 & key management)
- `LEG-001` (NDPA 2023 cross-border data transfer & DPA approval)
- `PILOT-001` (pilot cohort size driving storage/egress budget)

## 17. Decision Sign-Off Block

```text
Decision ID:        INF-001
Approval Status:    PENDING_OWNER_DECISION
Selected Provider:  [ ] Cloudflare R2   [ ] Amazon S3 (region: ________)
                    [ ] Backblaze B2    [ ] RustFS 1.1.0 (self-hosted)
Compose MinIO Fix:  [ ] rustfs/rustfs:1.1.0 digest-pinned   [ ] local-only dev
Approved Spend Cap: ________________________ / month
Decision Owner:     ________________________________________
Signature / Date:   ________________________________________
```
