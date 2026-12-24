# Phase 22 Track B4.1 — Presigned URL Logging Remediation

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B4.1 — Workstream A
**Date:** `2026-12-24`
**Starting Commit:** `aed2224fb8156a192275cd9c7f4fd519515b1c89` (`aed2224`)
**Status:** Remediated locally & regression-tested (`INF-001` remains `PENDING_OWNER_DECISION`)

---

## 1. Root Cause

During Phase 22 Track B4 contract testing, `httpx`'s default `INFO` logger emitted full request URLs (`HTTP Request: <METHOD> http://...?X-Amz-Credential=...&X-Amz-Signature=...`) directly to structured JSON stdout logs. While `geobal.storage` logged only redacted `operation` and `error_type` fields, unconfigured `httpx`/`httpcore` loggers and unredacted string values/tracebacks in `JsonLogFormatter` created a presigned-URL exposure risk.

## 2. Exact Implementation Changes

1. **Centralized URL Redaction ([logging.py](../../services/api/app/core/logging.py)):**
   - Added `redact_presigned_urls(text: str) -> str`, case-insensitively redacting raw (`=`) and URL-encoded (`%3D`/`%3d`) query parameter values (multiple params per URL, bounded by `&`, `%26`, `;`, whitespace, quotes, or end-of-string) for: `X-Amz-Signature`, `X-Amz-Credential`, `X-Amz-Security-Token`, `X-Amz-SignedHeaders`, `AWSAccessKeyId`, `Signature`, `X-Goog-Signature`, `X-Goog-Credential`, `access_token`, `refresh_token`, `token`, `auth`, `authorization`, `sig`, `secret`, `key`, `passphrase`, and `password`.
   - Also redacts `Authorization:` headers and `AKIA*`/`ASIA*` access key IDs, gracefully handles malformed URLs via regex scrubbing, and preserves non-secret diagnostic context (scheme, host, path, HTTP status, error type).
2. **Safe HTTP Client Logger Threshold ([logging.py](../../services/api/app/core/logging.py) & [storage.py](../../services/api/app/adapters/storage.py)):**
   - Added `ensure_safe_http_client_logging()`, raising `httpx` and `httpcore` loggers to `logging.WARNING` whenever set to `NOTSET` or below `WARNING`, while preserving stricter thresholds (e.g., `ERROR`/`CRITICAL`) and operational warnings.
   - Invoked from both `configure_logging()` (API/worker startup) and `S3ObjectStorageAdapter.__init__()` (standalone adapter usage).
3. **Defense-in-Depth Formatter Redaction ([logging.py](../../services/api/app/core/logging.py)):**
   - Applied `redact_presigned_urls()` to string values inside `_redact()`, to `payload["message"]`, and to formatted `payload["exception"]` tracebacks in `JsonLogFormatter.format()`.
4. **Centralized Reuse ([offhost_backup.py](../../services/api/app/services/offhost_backup.py)):**
   - Updated `redact_storage_secrets()` to delegate presigned URL/param/key redaction to `redact_presigned_urls()` while keeping full-URL `[REDACTED_URL]` and key-value secret scrubbing intact.

## 3. Trade-Offs & Limitations

- Raising `httpx` and `httpcore` to `WARNING` suppresses per-request `INFO` HTTP client access lines (including non-S3 adapters such as weather/satellite/LLM). Warning and error visibility remain intact, and application-level request/adapter logs continue emitting safe structured diagnostics.
- **Boundary:** Tests cover synthetic credentials/tokens against an in-process loopback server and `JsonLogFormatter`. Real cloud-provider SDK/proxy logging behavior (e.g., reverse-proxy access logs or APM agents outside Python logging) remains **`NOT VERIFIED`**.
