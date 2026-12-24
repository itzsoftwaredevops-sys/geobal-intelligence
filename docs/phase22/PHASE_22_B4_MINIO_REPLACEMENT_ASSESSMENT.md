# Phase 22 Track B4 — MinIO Replacement Assessment

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4 — Workstream C
**Verification Date:** `2026-12-24`
**`docker-compose.yml` Modified?** **`NO`** *(Preserved unchanged pending owner approval under `INF-001`.)*

---

## 1. Exact Compose References Audited

From [docker-compose.yml](../../docker-compose.yml) (lines `45–80`):
- Line `47`: `minio:` -> `image: minio/minio:latest` (`profiles: ["core", "edge"]`, port `127.0.0.1:9000` / `9001`, healthcheck `/minio/health/live`).
- Line `67`: `minio-init:` -> `image: minio/mc:latest` (`profiles: ["core", "edge"]`, runs `mc alias set`, `mc mb --ignore-existing`, `mc anonymous set none`).
- Zero MinIO-specific SDKs or APIs exist in Python application code (`services/api` and `services/cropvision`). Only `docker-compose.yml` references `minio/*`.

## 2. Live Upstream Availability Evidence (`2026-12-24`)

Direct read-only checks executed on `2026-12-24`:
- `https://hub.docker.com/v2/repositories/minio/minio/tags/latest` -> **`HTTP 404`**
- `https://hub.docker.com/v2/repositories/minio/mc/tags/latest` -> **`HTTP 404`**
- `gh api repos/minio/minio` -> **`"archived": true`**, `"license": "AGPL-3.0"`, `"pushed_at": "2026-04-24T17:54:39Z"`

**Conclusion:** The existing Compose `minio` and `minio-init` services are **non-functional** and unmaintained upstream. They cannot be pulled cleanly in local dev, CI, or staging environments.

## 3. Candidate Replacement Comparison

| Criterion | RustFS (`rustfs/rustfs`) | Garage (`deuxfleurs-org/garage`) | MinIO AIStor | Local FS (`STORAGE_BACKEND=local`) |
| --- | --- | --- | --- | --- |
| **Upstream Status (`2026-12-24`)** | Active, stable `1.1.0` (`2026-12-18`), `37,524` stars | Active, pushed `2026-12-21`, `5,079` stars | Commercial product (active) | Built into repo |
| **License** | **`Apache-2.0`** (permissive) | **`AGPL-3.0`** (network copyleft review needed) | Commercial license (`COST_NOT_VERIFIED`) | Project license |
| **S3 Feature Parity** | Broad (buckets, multipart, versioning, WORM — **verify `1.1.0` live**) | Partial (no Object Lock, no full versioning) | Reference-grade | Not S3 (no presigned HTTP, no multi-node) |
| **Operational Complexity** | Medium (single binary/container, digest pin required) | Medium (cluster layout init needed) | High (commercial license + cluster ops) | Very Low (dev/CI only) |
| **Bucket Init Replacement** | Standard S3 `CreateBucket` / AWS CLI / Python init helper (replaces `mc`) | Garage CLI / Admin API | `mc` commercial binary | N/A |
| **Suitability for Compose Dev/CI** | **Best self-hosted candidate** after live CI smoke test | Acceptable for basic dev only; weak backup parity | Disproportionate for dev/pilot | Safe **only** for single-node dev/unit tests |
| **Suitability for Production** | Possible for self-hosted/on-prem after hardening & backup drills | **Not recommended** (no Object Lock/versioning) | Viable only with approved budget & SLA | **Prohibited** |

## 4. Recommended Replacement Strategy (Pending `INF-001`)

1. **For Production / Controlled Pilot:** Prefer a managed S3-compatible provider (**Cloudflare R2**, **Amazon S3 `af-south-1`**, or **Backblaze B2**) rather than self-hosting object storage for a small pilot team.
2. **For Local Docker Compose (`core` / `edge` profiles):** Once `INF-001` approves replacing the broken `minio` services, choose one of:
   - **Option A (Recommended):** Replace `minio/minio:latest` with a **digest-pinned `rustfs/rustfs:1.1.0@sha256:...`** image and replace `minio-init` (`mc`) with a tiny Python/S3 bucket-init container, gated by a live CI smoke test running all 24 contract checks.
   - **Option B (Zero-Container Dev Default):** Default local dev to `STORAGE_BACKEND=local` and remove broken `minio` profiles from Compose (leaving S3 tests on managed staging or CI loopback mock).
3. **Why Not Modified Now:** Per Phase 22 Track B4 governance rules, `docker-compose.yml` was intentionally left untouched so no unapproved replacement is introduced before owner sign-off on `INF-001`.
