# Phase 22 Track B4 — Storage Compatibility Report (24-Item Contract Matrix)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4 — Workstream D
**Date:** `2026-12-24`
**Test Suite:** [test_storage_compatibility_and_offhost_backup.py](../../services/api/tests/test_storage_compatibility_and_offhost_backup.py)
**Environment Limitation:** Local Docker CLI is **not installed** on this Windows host, and **no cloud storage account or paid service is authorized** (`INF-001 = PENDING_OWNER_DECISION`). Therefore, all HTTP contract checks ran against an **in-process loopback AWS SigV4 mock server (`127.0.0.1:0`)** with zero external network calls.

> **Honesty Boundary:** Passing loopback mock S3 tests validates GEOBAL's pure-Python SigV4 client, error handling, retry logic, multipart protocol formatting, and backup verification state machine. It does **NOT** verify real cloud provider quirks (Cloudflare R2, Amazon S3, Backblaze B2, RustFS, or Garage).

## 1. Full 24-Item S3 Compatibility Contract Matrix

| # | Contract Item | Unit Test | Loopback Mock S3 (`127.0.0.1:0`) | Real Provider (R2 / S3 / B2 / RustFS / Garage) | Notes / Caveats |
| --- | --- | --- | --- | --- | --- |
| 1 | Path-style addressing | `PASS` | `PASS` | `NOT VERIFIED` | Default `S3_ADDRESSING_STYLE="path"` |
| 2 | Virtual-hosted-style addressing | `PASS` | `PASS` | `NOT VERIFIED` | Verified real `Host: <bucket>.127.0.0.1:<port>` + SigV4 |
| 3 | SigV4 canonical signature validation | `PASS` | `PASS` | `NOT VERIFIED` | Valid accepted; tampered signature rejected (`403`) |
| 4 | Presigned `PUT` upload | `PASS` | `PASS` | `NOT VERIFIED` | Uses `UNSIGNED-PAYLOAD` |
| 5 | Presigned `GET` download | `PASS` | `PASS` | `NOT VERIFIED` | Verified round-trip bytes |
| 6 | Presigned `HEAD` probe | `PASS` | `PASS` | `NOT VERIFIED` | See caveat on `health_check()` `404` below |
| 7 | Presigned `DELETE` removal | `PASS` | `PASS` | `NOT VERIFIED` | `204` accepted |
| 8 | Presigned URL expiry enforcement | `PASS` | `PASS` | `NOT VERIFIED` | Expired URL (`now - 30s`, TTL `1s`) rejected `403` |
| 9 | Missing bucket handling | N/A | `PASS` (with caveat) | `NOT VERIFIED` | `put_bytes` raises `OSError("HTTP_404")`; **`health_check()` treats any `404` as `HEALTHY`** |
| 10 | Missing object handling | N/A | `PASS` | `NOT VERIFIED` | `head_object -> None`; `get_bytes -> OSError("HTTP_404")` |
| 11 | Permission denied (`403`) handling | N/A | `PASS` | `NOT VERIFIED` | Raises redacted `OSError("s3 get_bytes failed (HTTP_403)")` |
| 12 | Oversized object rejection | `PASS` | `PASS` | `NOT VERIFIED` | Rejects `> max_object_bytes` before HTTP call |
| 13 | Multipart upload initiation | N/A | `PASS` | `NOT VERIFIED` | `POST ?uploads=`, regex XML parse (no XXE) |
| 14 | Multipart part upload | N/A | `PASS` | `NOT VERIFIED` | `PUT ?partNumber=N&uploadId=ID`, validates `1..10000` |
| 15 | Multipart upload completion | N/A | `PASS` | `NOT VERIFIED` | `POST ?uploadId=ID`, XML-escaped `<Part>` payload |
| 16 | Multipart abort and cleanup | N/A | `PASS` | `NOT VERIFIED` | `DELETE ?uploadId=ID`, removes in-flight upload |
| 17 | Transient `503`/network retry | N/A | `PASS` | `NOT VERIFIED` | Opt-in `max_retries` (default `0`); tested 2× `503` recovery |
| 18 | Timeout handling | N/A | `PASS` | `NOT VERIFIED` | Clean redacted `OSError("...ReadTimeout")` |
| 19 | Duplicate upload / idempotency | N/A | `PASS` | `NOT VERIFIED` | Overwrite idempotent; coordinator reuses verified duplicate |
| 20 | Duplicate delete / idempotency | N/A | `PASS` | `NOT VERIFIED` | `DELETE` on missing object accepts `404` cleanly |
| 21 | Object metadata (`x-amz-meta-*`) & `Content-Type` | N/A | `PASS` | `NOT VERIFIED` | Preserved and returned lowercase via `head_object()` |
| 22 | Checksum (`expected_sha256`) verification | `PASS` | `PASS` | `NOT VERIFIED` | Matching digest passes; mismatch raises `ValueError` |
| 23 | Credential & presigned-URL redaction | `PASS` | `PASS` (with caveat) | `NOT VERIFIED` | `geobal.storage` & `OffHostBackupCoordinator` redact fully; **`httpx` INFO logger emits raw URLs unless set to `WARNING`** |
| 24 | TLS enforcement in staging/production | `PASS` | N/A (unit config) | `NOT VERIFIED` | `Settings` rejects `http://` & `S3_VERIFY_TLS=False` |

## 2. Two Real Findings Surfaced During Contract Testing

1. **`httpx` Default `INFO` Logging Leaks Presigned URLs:** Although `geobal.storage` logs only `{"operation": ..., "error_type": ...}`, `httpx`'s own logger logs full `HTTP Request: <METHOD> <URL>` strings (containing `X-Amz-Credential` and `X-Amz-Signature`) at `INFO` level. **Action before live pilot:** set `logging.getLogger("httpx").setLevel(logging.WARNING)` in API/worker logging initialization.
2. **`health_check()` `404` Missing-Bucket Ambiguity:** `S3ObjectStorageAdapter.health_check()` treats HTTP `404` on `HEAD /bucket/healthprobe` as `HEALTHY` (intended for an empty reachable bucket). A nonexistent bucket also returns `404` on our mock (and on providers returning `NoSuchBucket` `404`). **Action before live pilot:** verify bucket existence independently during provisioning/smoke tests.

## 3. Off-Host Backup Verification Scenarios (Workstream F — 16 Scenarios)

All 16 synthetic-fixture scenarios executed in [test_storage_compatibility_and_offhost_backup.py](../../services/api/tests/test_storage_compatibility_and_offhost_backup.py):
1. Happy path through all 7 explicit states (`LOCAL_BACKUP_CREATED` → `RESTORE_VERIFIED`)
2. Upload failure (HTTP `500` → `FAILED`, `off_host_uploaded=False`)
3. Upload timeout (`ReadTimeout` → `FAILED`, redacted error)
4. Interrupted multipart upload (part 2 fails → `abort_multipart_upload`, zero orphaned uploads)
5. Transient `503` retry recovery → `RESTORE_VERIFIED`
6. Duplicate upload reuse (re-verifies remote digest without redundant PUT)
7. Remote object missing during verification → `FAILED` (`remote_verified=False`)
8. Remote manifest missing during verification → `FAILED` (`remote_verified=False`)
9. Local & remote checksum mismatch → `FAILED`
10. Wrong remote `x-amz-meta-*` metadata → `FAILED`
11. Download corruption (bytes altered on `GET`) → `FAILED`
12. Encryption metadata mismatch / unencrypted artifact refused → `FAILED`
13. Isolated restore verification returning `False` → `FAILED` (`remote_verified=True`, `restore_verified=False`)
14. Retention boundary (`age == retention_days` kept; `min_retain_count` floor enforced)
15. Remote deletion failure during retention prune (`HTTP 500` → `all_deleted=False`)
16. Credential redaction & no false success state after partial failure
