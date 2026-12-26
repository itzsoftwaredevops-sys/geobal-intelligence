# Phase 24 — Resource Protection Architecture & Configuration Contract

## 1. End-to-End Protected Inference Flow

1. Client → Nginx Edge Proxy (unchanged; infrastructure tuning deferred to Phase 25).
2. API Authentication (`get_auth_context`: verified JWT + active non-revoked session).
3. API RBAC & Ownership (`require_farm_access(..., "observations:write", write=True)` → `404`/`403` on unauthorized/cross-tenant).
4. **API Atomic Quota Admission (`enforce_inference_rate_limits`):**
   - Keys (tenant hash-tagged for future Redis Cluster slot co-location; cluster not verified):
     - `rl:v1:infer:{<organization_id>}:user:<user_id>`
     - `rl:v1:infer:{<organization_id>}:tenant`
   - No global quota implemented.
   - Executed strictly **before** `storage.get_bytes(...)` and `inference_backend.predict(...)`.
   - Outcomes: `ADMITTED` (both counters incremented atomically), `HTTP 429 RATE_LIMITED` (ceiling `Retry-After` from blocking `PTTL`, zero mutation), `HTTP 503 ADMISSION_UNAVAILABLE` (`Cache-Control: no-store`, no fabricated `Retry-After`, no downstream calls).
5. Authorized Storage Retrieval & Existing Image Validation (`media.py` / `quality.py`, unchanged).
6. Authenticated API → CropVision Request (`HttpInferenceClient`, `X-CropVision-Service-Token`, `follow_redirects=False`, `trust_env=False`, `0` retries; maps `429`/`503` to `MODEL_UNAVAILABLE` + `INFERENCE_OVERLOADED`).
7. **CropVision Middleware Ordering (LIFO Registration):**
   - Outer: `_CropVisionAuthMiddleware` (pre-body constant-time token check + rotation + exact `GET /health/live` & `/health/ready` exemptions).
   - Inner: `_CropVisionAdmissionMiddleware` (config check → shutdown check → strict `Content-Length` check → immediate non-blocking permit acquisition → streaming byte counter wrapping `receive()`).
8. **Dedicated Bounded Thread-Pool Offloading:** Blocking Pillow/inference executes in `ThreadPoolExecutor(max_workers=max_in_flight)`.
9. **Worker-Owned Permit Lifecycle (`_InferencePermit`):** Single-release idempotent guard transferred to worker thread before submission. Client disconnect, coroutine cancellation, or execution timeout **never** releases a permit while the underlying worker thread continues running.
10. **Graceful Lifespan Shutdown:** Sets `shutting_down = True` (rejects new work `503`), awaits tracked active futures up to `shutdown_drain_seconds`, shuts down executor with `wait=False, cancel_futures=True`.

## 2. Configuration Contract (No Unvalidated Production Defaults)

| Setting | Scope | Validation & Environment Policy |
|---|---|---|
| `INFERENCE_RATE_LIMIT_USER_MAX` | API | Strict positive int (`1..1_000_000` technical bound); mandatory in `demo`/`staging`/`production` |
| `INFERENCE_RATE_LIMIT_USER_WINDOW_SECONDS` | API | Strict positive int (`1..86_400` technical bound); mandatory in `demo`/`staging`/`production` |
| `INFERENCE_RATE_LIMIT_TENANT_MAX` | API | Strict positive int (`1..1_000_000` technical bound); mandatory in `demo`/`staging`/`production` |
| `INFERENCE_RATE_LIMIT_TENANT_WINDOW_SECONDS` | API | Strict positive int (`1..86_400` technical bound); mandatory in `demo`/`staging`/`production` |
| `INFERENCE_ADMISSION_BACKEND` | API | `redis` or `memory`; `memory` prohibited in `demo`/`staging`/`production` |
| `CROPVISION_MAX_IN_FLIGHT` | CropVision | Strict positive int (`1..64` technical bound); missing/invalid → `503` |
| `CROPVISION_MAX_UPLOAD_BYTES` | CropVision | Default `10 MiB` (`1024..52_428_800`) |
| `CROPVISION_MAX_REQUEST_BODY_BYTES` | CropVision | Mandatory explicit (`upload_limit..upload_limit+1 MiB`); missing/invalid → `503` |
| `CROPVISION_EXECUTION_TIMEOUT_SECONDS` | CropVision | Optional finite (`0 < t <= 120`) |
| `CROPVISION_SHUTDOWN_DRAIN_SECONDS` | CropVision | Optional finite (`0 <= t <= 60`, default `0.0`) |

## 3. Known Technical Limitations

- **Redis Lua non-rollback:** Lua isolates concurrent commands but does not auto-roll back earlier writes on a mid-script runtime error; all predictable checks run read-only first, and clients never retry ambiguous failures.
- **Native thread termination:** Python threads running C-extension Pillow decoding cannot be forcibly killed on timeout; process isolation is deferred to future architecture.
- **Multi-process/replica capacity:** In-process CropVision concurrency multiplies as `max_in_flight × workers × replicas`.
- **Development memory adapter:** In-process, thread-safe, resets on restart, bounded by `max_quota_entries` (`10,000` default) with expired-key sweep; never used as production fallback.
- **Fixed-window boundary bursts:** Counter-creation-anchored fixed windows allow boundary bursts up to 2× limit across adjacent window edges.
