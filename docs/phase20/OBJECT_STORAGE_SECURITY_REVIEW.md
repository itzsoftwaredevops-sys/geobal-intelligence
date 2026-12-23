# GEOBAL INTELLIGENCE — Object Storage Security Review (Phase 20, Workstream F)

**Adapter:** [storage.py](../../services/api/app/adapters/storage.py) (`S3ObjectStorageAdapter`, `LocalFilesystemStorageAdapter`)
**Configuration:** [config.py](../../services/api/app/core/config.py)
**Governing Owner Decision:** `INF-001` (`PENDING_OWNER_DECISION` — **no provider selected; `docker-compose.yml` MinIO images intentionally untouched**)

## 1. Security Findings & Fixes Applied
1. **Real bug fixed — `health_check()` probe key:** Previously called `self.presign_url(".healthprobe", ...)`, which conflicted with `_SAFE_KEY_RE` (rejects leading `.`). Updated to `"healthprobe"`.
2. **Real security leak fixed — `health_check()` error detail:** Previously returned `detail=str(exc)` on `httpx.HTTPError`, which could leak the presigned URL containing `X-Amz-Signature` and `X-Amz-Credential` into `/health/ready` responses. Fixed to return `detail=f"s3 probe failed ({type(exc).__name__})"`.
3. **Configurable addressing style (`S3_ADDRESSING_STYLE=path|virtual`):** Defaults to `"path"` (zero breaking change). `"virtual"` validates DNS-safe bucket names and builds `{scheme}://{bucket}.{netloc}/{encoded_key}` for modern AWS S3 compatibility.
4. **TLS enforcement in staging/production:** Added `s3_verify_tls: bool = True`. Staging/production startup validation now rejects `http://` `S3_ENDPOINT_URL` and rejects `S3_VERIFY_TLS=False`.
5. **Hardened key & upload validation:** `validate_object_key()` now rejects null bytes, control chars, `..`, `//`, `\`, leading `/`, and lengths `> 512`. `put_bytes()` rejects empty `content_type` and enforces `max_object_bytes`.
6. **Deterministic SigV4 signing:** Added optional `now: datetime | None = None` on `presign_url` for deterministic test verification. RFC 3986 safe quoting (`/-_.~` for keys, `-_.~` for canonical query params).

## 2. Unresolved Items (Intentionally Out of Phase 20 Scope)
- **MinIO Docker Hub `HTTP 404`:** `docker-compose.yml` still references `minio/minio:latest` and `minio/mc:latest`. Replacement awaits owner decision `INF-001`.
- **Multipart upload (`> 10 MiB`):** Not implemented because current product limit (`max_upload_bytes = 10 MiB`) is served cleanly by single-shot `PUT`.
- **Live provider integration testing:** Only local filesystem storage and mocked HTTP/SigV4 unit tests were executed. Real bucket testing against Cloudflare R2 / AWS S3 / approved self-hosted store remains **Gate 3 (`NOT VERIFIED`)**.

## 3. Verification
Covered in [test_storage_and_backup_hardening.py](../../services/api/tests/test_storage_and_backup_hardening.py).
