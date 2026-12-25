# Phase 23 Decision Brief — `INF-001`: Storage Infrastructure Provider

**Review Sequence:** **`#2 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `INF-001`
- **Decision title:** Object Storage Provider & Local Docker Compose Replacement
- **Executive summary:** Select a candidate S3-compatible object storage provider for pilot media + encrypted off-host backups, and choose the replacement strategy for broken `docker-compose.yml` `minio/*` (`HTTP 404`) references.
- **Business justification:** Unblocks live S3 compatibility testing, `DELETE /me` live blob-cleanup verification, encrypted off-host backups (`off_host_uploaded: false`), and Compose reliability.
- **Current implementation state:** Pure-Python SigV4 `S3ObjectStorageAdapter` (`path`+`virtual`, `HeadBucket`, multipart, SHA-256, `redact_presigned_urls()`) and 7-state `OffHostBackupCoordinator` implemented locally; `docker-compose.yml` still references `minio/minio:latest` & `minio/mc:latest` (`HTTP 404`).
- **Verified technical evidence:** [INF_001_STORAGE_PROVIDER_DECISION_PACKAGE.md](../phase22/INF_001_STORAGE_PROVIDER_DECISION_PACKAGE.md), [PHASE_22_B4_1_CLOSURE_REPORT.md](../phase22/PHASE_22_B4_1_CLOSURE_REPORT.md), `docker-compose.yml:45-75`.
- **Evidence limitations:** **Zero** live cloud provider integration tests (`VERIFIED_LIVE_EXTERNAL = 0`). Pricing reflects prior public snapshots (`COST_NOT_VERIFIED`). Local filesystem is **dev/CI only** — prohibited for production/off-host backups.
- **Dependencies:** Constrained by `LEG-001` (residency — none of R2/S3 `af-south-1`/B2 have a Nigerian datacenter); upstream for `DR-001`, `DR-003`, `LEG-002` (vendor DPA), `AI-002`, and `PILOT-003`.
- **Available alternatives:** **Cloudflare R2** (pilot media + separate backup bucket), **AWS S3** (`af-south-1`/`eu-west-1` enterprise IAM/KMS/WORM), **Backblaze B2** (low-cost WORM backup vault), **RustFS `1.1.0`** (local Compose replacement), **Garage** (limited WORM/versioning — not recommended prod), **MinIO AIStor** (commercial quote — oversized), **Local FS** (dev/CI only).
- **Benefits and disadvantages:** Managed providers (R2/S3/B2) eliminate storage-cluster pager duty; R2 offers lowest egress & ops complexity (`4.30` proposed score); AWS S3 leads IAM/KMS/Object Lock (`4.20`); self-hosted RustFS/Garage add host durability risk.
- **Financial implications:** Storage base + Class A/B ops + egress + optional KMS/license (*no fabricated quotes; `COST_NOT_VERIFIED`*). Provider selection does **NOT** approve spend.
- **Security implications:** Requires private buckets, separate scoped tokens (media vs backup), TLS (`https://` + `S3_VERIFY_TLS=True`), short-lived presigned URLs, and B4.1 `redact_presigned_urls()`.
- **Privacy implications:** Cross-border transfer applies to R2, S3 (`af-south-1`), and B2 — requires `LEG-001` + DPA (`LEG-002`) before real farmer imagery enters any bucket.
- **Operational implications:** Enables true off-host backup isolation and removes broken `HTTP 404` Compose images once separately authorized to edit `docker-compose.yml`.
- **Agricultural safety implications:** Preserves auditability and reliable retrieval of submitted crop photos for human agronomist triage.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** Retain **Cloudflare R2** as proposed controlled-pilot primary candidate (separate media & backup buckets), **AWS S3 / Backblaze B2** if strict WORM Object Lock is mandated, and **`rustfs/rustfs:1.1.0`** (or `STORAGE_BACKEND=local`) for local Compose MinIO replacement.
- **Justification:** Best balance of zero-egress predictability, operational simplicity, and pure-Python SigV4 compatibility — subject to live smoke test and `LEG-001` clearance.
- **Residual risks:** Vendor outage, cross-border transfer restrictions, unverified live S3 compatibility, WORM tier verification.
- **Conditions precedent:** Separate owner authorizations for account creation, budget cap, credential generation, bucket creation, real upload, and production adoption.
- **Required verification gates:** Live 24-item S3 compatibility smoke test + encrypted off-host upload → download → SHA-256 → isolated PG 16 restore drill.
- **Reversibility:** High before data accumulates (env/endpoint swap via S3 API); medium once large versioned/WORM archives exist.
- **Rollback strategy:** Repoint `S3_ENDPOINT_URL`/`S3_BUCKET` to secondary S3-compatible target after verified mirror sync; retain `local` for dev/CI.
- **Consequences of deferral:** Zero off-host backup protection, broken Compose `minio/*`, blocked `DELETE /me` live check, blocked `PILOT-003`.
- **Consequences of rejection:** Cannot enable cloud media or off-host backups; pilot remains `BLOCKED`.
- **Authorization boundaries:** Selecting a provider candidate **does NOT authorize** account creation, budget spend, credential generation, bucket creation, `docker-compose.yml` edits, real uploads, or production adoption.
- **Expiry or reassessment conditions:** Reassess if `LEG-001` mandates Nigerian-only hosting, pricing shifts materially, or live smoke test fails.
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: INF-001`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option A`** — Cloudflare R2-first hybrid architecture *(planning/candidate selection only)*.
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Local dev/CI filesystem remains permissible; RustFS remains a future evaluation candidate; no cloud account, bucket, credentials, uploads, `docker-compose.yml` changes, or provider activation authorized. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
