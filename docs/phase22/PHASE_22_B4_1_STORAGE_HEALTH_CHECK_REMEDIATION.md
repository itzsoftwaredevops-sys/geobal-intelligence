# Phase 22 Track B4.1 — Storage Health-Check Semantics Remediation

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4.1 — Workstream B
**Date:** `2026-12-24`
**Starting Commit:** `aed2224fb8156a192275cd9c7f4fd519515b1c89` (`aed2224`)
**Status:** Remediated locally & regression-tested (`INF-001` remains `PENDING_OWNER_DECISION`)

---

## 1. Root Cause & Previous Incorrect Behavior

`S3ObjectStorageAdapter.health_check()` previously issued `HEAD /{bucket}/healthprobe` and returned `ComponentStatus.HEALTHY` for **both HTTP `200` and HTTP `404`**. Because an S3-compatible endpoint can return `404` for a **missing bucket** as well as a **missing object**, a nonexistent bucket was falsely reported as `HEALTHY` (`"s3 bucket reachable"`).

## 2. New Backward-Compatible Design

1. **Extended `ComponentHealth` ([schemas.py](../../services/api/app/core/schemas.py)):**
   - Added three optional fields defaulting to `None`:
     - `endpoint_available: bool | None = None`
     - `bucket_ready: bool | None = None`
     - `reason: str | None = None`
   - Preserves 100% compatibility with existing callers (`health.py`, DB/cache checks, `/health/ready`).
2. **Real S3 `HeadBucket` Probe ([storage.py](../../services/api/app/adapters/storage.py)):**
   - Shared SigV4 signing logic via private `_sign_target_request()`.
   - Added `_bucket_target()` and `_presign_bucket_request()` issuing `HEAD /{bucket}` (path-style) or `HEAD /` on `{bucket}.{host}` (virtual-hosted-style).
   - Never treats HTTP `404` as `HEALTHY`.
3. **Local Adapter Alignment ([storage.py](../../services/api/app/adapters/storage.py)):**
   - `LocalFilesystemStorageAdapter.health_check()` populates `endpoint_available`, `bucket_ready`, and `reason` (`local_storage_ready` / `local_storage_unavailable`).

## 3. Exact Status Interpretation Matrix

| Condition | `status` | `endpoint_available` | `bucket_ready` | `reason` |
| --- | --- | --- | --- | --- |
| Credentials missing | `unavailable` | `null` | `false` | `credentials_not_configured` |
| HTTP `200` (`HeadBucket` ok) | `healthy` | `true` | `true` | `bucket_ready` |
| HTTP `404` (missing bucket) | `unavailable` | `true` | `false` | `bucket_not_found` |
| HTTP `401` (auth failed) | `unavailable` | `true` | `false` | `authentication_failed` |
| HTTP `403` (access denied / bad creds) | `unavailable` | `true` | `false` | `access_denied` |
| HTTP `500`–`599` | `unavailable` | `false` | `false` | `server_error` |
| Other `4xx` (`400`, `405`, etc.) | `unavailable` | `true` | `false` | `unexpected_client_error` |
| Other status (`204`, `307`, etc.) | `unavailable` | `true` | `false` | `unexpected_response` |
| `TimeoutException` | `unavailable` | `false` | `false` | `endpoint_timeout` |
| `ConnectError` / `NetworkError` | `unavailable` | `false` | `false` | `endpoint_unreachable` |
| `ProtocolError` / `DecodingError` | `unavailable` | `false` | `false` | `malformed_response` |
| Other `httpx.HTTPError` | `unavailable` | `false` | `false` | `transport_error` |

Missing-object operations (`head_object` returning `None`, `get_bytes` raising `HTTP_404`) are strictly decoupled from `health_check()` and do **not** make a valid bucket appear unhealthy.

## 4. Compatibility & Provider Caveats

- `/health/ready` now returns HTTP `503` with `endpoint_available: true, bucket_ready: false, reason: "bucket_not_found"` when the configured bucket is missing, and HTTP `200` when the bucket probe returns `200`.
- **Provider caveat (`NOT VERIFIED` live):** Some real S3-compatible providers return `403` rather than `404` when an IAM token lacks `s3:ListBucket` on `HeadBucket`, or return `301`/`307` on region mismatch. Both are honestly reported as `UNAVAILABLE` (`bucket_ready: false`) until verified against the owner-selected provider (`INF-001`).
