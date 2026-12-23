# GEOBAL INTELLIGENCE — Infrastructure & Object Storage Decision Matrix (Phase 19)

**Governing Decision ID:** `INF-001` (`PENDING_OWNER_DECISION`)
**Status:** Comparison & Recommendation Only — **No provider migration implemented; no account provisioned.**
**Verified Adapter Source:** [storage.py](../../services/api/app/adapters/storage.py) (`S3ObjectStorageAdapter`)
**Prior Evaluations:** [OBJECT_STORAGE_EVALUATION.md](../phase17_2/OBJECT_STORAGE_EVALUATION.md), [OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md](../phase18/OBJECT_STORAGE_FINAL_DECISION_PACKAGE.md)

---

## 1. Verified Technical Facts (Repository Inspection)

1. **`S3ObjectStorageAdapter`** ([storage.py](../../services/api/app/adapters/storage.py)) is a zero-bloat pure-Python AWS SigV4 client using `httpx` and `hmac` (no `boto3` dependency).
2. **Addressing style:** Strictly **path-style** (`{endpoint_url}/{bucket}/{key}`) — compatible with MinIO, Cloudflare R2, RustFS, and legacy AWS S3 endpoints; **virtual-hosted-style** (`{bucket}.{host}/{key}`) is not yet implemented for modern AWS S3 buckets.
3. **Presigning:** Supports `GET`, `PUT`, `HEAD`, `DELETE` with `expires_in` validated to `1..3600` seconds (`UNSIGNED-PAYLOAD`).
4. **Multipart upload:** **Not implemented** (single-shot `put_bytes` / `get_bytes` / `delete`; current `max_upload_bytes` in [config.py](../../services/api/app/core/config.py) is `10 MiB`, so single-shot `PUT` suffices for pilot crop photos).
5. **Health check:** Executes `HEAD .healthprobe` (requires credentials; treats `200`/`404` as reachable depending on adapter logic).
6. **Current Compose blocker:** [docker-compose.yml](../../docker-compose.yml) still references `minio/minio:latest` and `minio/mc:latest`, which returned Docker Hub `HTTP 404` during Phase 17 CI verification.
7. **Staging/Production guard:** [config.py](../../services/api/app/core/config.py) enforces non-empty S3 credentials when `geobal_env` is `staging` or `production`.

---

## 2. 16-Criterion Provider Comparison Matrix

> **Fact vs Estimate:** Technical API/license traits reflect verified public architecture and repository adapter inspection. Cost statements are **directional planning assumptions only** — **no binding quotations exist**.

| # | Criterion | **Cloudflare R2** *(Recommended: Pilot)* | **Managed AWS S3** *(Alternative: Prod/Enterprise)* | **RustFS** *(Self-Hosted Alt.)* | **MinIO AIStor** *(Commercial Alt.)* |
| --- | --- | --- | --- | --- | --- |
| 1 | **S3 API compatibility** | High (core S3 object/presign APIs; minor niche header diffs) | Canonical 100% reference | High (S3-compatible target; verify edge headers on staging) | High (MinIO enterprise lineage) |
| 2 | **Existing adapter compatibility** | Direct fit (path-style SigV4 works) | Needs optional virtual-hosted-style toggle for new buckets | Direct fit (path-style SigV4) | Direct fit (path-style SigV4) |
| 3 | **Presigned upload/download** | Supported (`GET`/`PUT`/`HEAD`/`DELETE`) | Supported (reference implementation) | Supported (verify `UNSIGNED-PAYLOAD` in CI/staging) | Supported |
| 4 | **Multipart support** | Supported by API (not yet in `storage.py`) | Supported by API (not yet in `storage.py`) | Verify on target release | Supported |
| 5 | **Encryption at rest** | Managed SSE-S3 / customer keys | SSE-S3, AWS KMS (SSE-KMS) | Requires disk/LUKS or SSE config | Enterprise KMS/SSE |
| 6 | **TLS in transit** | Managed TLS 1.2+/1.3 | Managed TLS 1.2+/1.3 | Operator-managed (Nginx/Caddy) | Operator-managed TLS |
| 7 | **Object versioning** | Verify feature scope/limits before GA | Mature native versioning + MFA delete | Check target release maturity | Native enterprise versioning |
| 8 | **Lifecycle policies** | Prefix/age expiration supported | Full tiering (IA/Glacier/expiration) | Limited / verify release maturity | Full ILM tiering |
| 9 | **Data residency** | Regional hints (EU/US/APAC; **no Nigeria in-country region**) | Many regions (e.g., `af-south-1` Cape Town, EU; **no Nigeria AZ**) | **Full operator control** (in-country VPS/DC possible) | **Full operator control** |
| 10 | **Reliability** | Managed multi-region HA SLA | Industry-leading 11-9s durability SLA | Operator-managed (depends on disks/nodes) | Operator-managed + vendor support |
| 11 | **Backup / recovery** | Requires periodic cross-provider sync/export | Native Cross-Region Replication (CRR) + Object Lock | Operator-managed snapshots/replication | Active-active / site replication |
| 12 | **Cost predictability** | **High** (zero egress fee removes bandwidth spikes) | Moderate (egress + Class A/B + KMS vary by traffic) | Infra-only (VPS/disk/ops labor; unpredictable ops cost) | **Unknown — requires live provider quotation** |
| 13 | **Free-tier availability** | Generous published dev/small-pilot free allowance *(verify live limits)* | Time-limited/small free tier *(verify live limits)* | Software open-source; **\$0 software**, host still costs | Commercial license; **requires live quotation** |
| 14 | **Operational complexity** | **Very low** (fully managed, no servers) | **Low–Moderate** (IAM/KMS policies to configure) | **High** (patching, HA, TLS, disks, monitoring) | **High** (ops + license procurement) |
| 15 | **Security controls** | Bucket-scoped API tokens, private buckets | Granular IAM, SCPs, KMS, CloudTrail, Object Lock | Depends on host hardening & IAM maturity | Enterprise IAM, audit, FIPS options |
| 16 | **Commercial licensing** | Managed SaaS ToS | Managed SaaS ToS | Apache-2.0 *(verify current repo license before adoption)* | Commercial subscription (**requires live quote**) |

### Brief Reference Notes on Other Alternatives
- **Google Cloud Storage (GCS):** Managed enterprise S3-compatible XML interoperability mode (HMAC keys); viable alternative if the owner adopts GCP for PostgreSQL/Cloud Run, though native AWS S3/R2 SigV4 compatibility is slightly tighter.
- **Garage:** Lightweight AGPLv3/Apache-compatible self-hosted S3 store suitable for small geo-distributed clusters; higher operational overhead than R2 and lacks enterprise IAM depth of AWS S3. Note licensing compliance before commercial redistribution.

---

## 3. Cost Assumptions & Live Quotation Disclaimer

No provider quotes have been fetched or contracted. Any budgeting must use explicit assumptions and be validated against live pricing pages or formal vendor quotes:

- **Illustrative pilot assumptions (aligned with `PILOT-002` ≤ 50 farmers, ≤ 100 fields):**
  - Stored volume: `~5–25 GB` compressed JPEG/WebP crop photos + JSON metadata + backups (estimates only).
  - Monthly Class A writes (`PUT`/`LIST`/`DELETE`): `< 50,000` requests.
  - Monthly Class B reads (`GET`/`HEAD`): `< 250,000` requests.
  - Monthly egress (agronomist review + exports + backup pull): `10–50 GB`.
- **Verified structural pricing difference:** Cloudflare R2 removes per-GB internet egress fees, whereas Managed AWS S3 bills egress per GB outside CloudFront/free allowances.
- **Unknown pricing (marked explicitly):** MinIO AIStor annual license fees, AWS S3 `af-south-1` vs `eu-west-1` exact unit rates, enterprise support tiers, and Nigerian in-country DC hosting for RustFS **all require a live provider quotation** before owner budget approval.

---

## 4. Recommendation & Alternative

- **Recommended Option (Controlled Pilot):** **Cloudflare R2** — lowest operational burden, direct compatibility with the existing pure-Python SigV4 path-style adapter, zero egress surprises during agronomist review and mobile photo retrieval, and fastest path to closing Gates 2 and 3.
- **Primary Alternative (Production / Strict Residency / Enterprise Compliance):** **Managed AWS S3** (e.g., `eu-west-1` or `af-south-1`, subject to `LEG-001` NDPA 2023 cross-border transfer ruling) — canonical S3 API, Object Lock (WORM), CRR, and granular KMS/IAM audit trails.
- **Sovereign Self-Hosted Alternative:** **RustFS** — only if `LEG-001` legally mandates Nigeria in-country storage and the owner funds dedicated SRE capacity (`DR-005`).

---

## 5. Migration Implications, Required Tests & Rollback

### Code & Configuration Changes Required *After* `INF-001` Approval
1. Replace `minio/minio:latest` and `minio/mc:latest` references in [docker-compose.yml](../../docker-compose.yml) (e.g., approved self-hosted S3 container for local dev or pure local-disk backend in dev/CI).
2. If **AWS S3** is chosen, add optional `S3_ADDRESSING_STYLE=virtual|path` setting in [config.py](../../services/api/app/core/config.py) and [storage.py](../../services/api/app/adapters/storage.py).
3. If objects > `10 MiB` are later added (e.g., raw GeoTIFFs or model checkpoints), implement multipart upload in `storage.py`.
4. Provision private bucket, block public access, enable encryption at rest, attach lifecycle expiration matching `DR-003`, and generate least-privilege access keys in secrets manager (never in Git).

### Mandatory Verification Tests (Gate 3)
- `GET /health/ready` reports `storage: healthy`.
- Presigned `PUT` upload of valid JPEG/PNG/WebP succeeds; expired/tampered signature returns `403`.
- Presigned `GET` download verifies exact SHA-256 byte parity.
- Object deletion removes key and subsequent `GET` returns `404`.
- Path-traversal keys (`../`, `\`, leading `/`) remain rejected by `validate_object_key`.
- Unauthenticated direct bucket listing/read returns `403`.
- Bucket lifecycle/versioning configuration verified via provider CLI or console audit screenshot.

### Rollback Strategy
- Maintain `STORAGE_BACKEND` env toggle (`s3` vs fallback approved secondary bucket/provider).
- Prior to cutover from any future active bucket, enable dual-write or bucket-to-bucket sync verified by SHA-256 manifest checksums.
- Keep old bucket read-only during rollback window (`≥ 30 days`) before decommissioning.
- **Owner approval required:** Final provider choice, region/residency approval, and credential provisioning authorization remain **`PENDING_OWNER_DECISION`** under `INF-001`.
