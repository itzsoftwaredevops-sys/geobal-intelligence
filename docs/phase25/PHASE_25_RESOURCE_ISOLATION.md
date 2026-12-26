# GEOBAL INTELLIGENCE — Phase 25 Resource Isolation

## 1. CropVision Subprocess Isolation (`services/cropvision/app/worker_process.py`)

- Introduces `ProcessIsolatedInferenceSupervisor` using length-prefixed JSON + raw image bytes over `stdin`/`stdout` (**NO `pickle`, NO shell invocation, NO secret environment forwarding**).
- `_minimal_child_env()` strips all non-essential environment variables (e.g., `CROPVISION_SERVICE_TOKEN` is never forwarded) and ensures only the nearest `ml/` root is added to `PYTHONPATH`.
- Enforces hard timeout termination (`terminate -> wait -> kill -> wait/reap`), pipe closure, malformed IPC rejection, payload byte limits (`max_upload_bytes`), and a consecutive-failure circuit breaker (`max_consecutive_failures`).
- `services/cropvision/app/main.py` defaults to `execution_mode="process"` when no custom in-process backend is injected, and preserves standalone `importlib.util.spec_from_file_location` compatibility.
- CI executes `ISO-28` inside `geobal-cropvision:ci` to prove real Linux child subprocess execution, timeout kill, and reaping.
- **Honest Caveat:** Subprocess isolation prevents hung Python threads from pinning the ASGI process, but it is **NOT** a complete OS sandbox; container cgroups (`mem_limit`, `cpus`, `pids_limit`), read-only rootfs, `cap_drop: ALL`, `no-new-privileges`, and host seccomp remain required defense-in-depth layers.

## 2. Bounded API Upload Processing (`services/api/app/services/upload_admission.py`)

- `UploadProcessingController` enforces an immediate non-blocking concurrency cap (`UPLOAD_MAX_IN_FLIGHT`, `1..64`) with zero unbounded wait queue.
- Unauthorized requests are rejected (`401`) before consuming any upload slot.
- Saturated requests fail closed immediately with `503 UPLOAD_OVERLOADED` while the ASGI event loop remains responsive for `/health/live`.
- Heavy upload processing runs off the event loop with compensating storage deletion on database commit errors.
- Lifespan shutdown drains/stops the upload controller cleanly.
- All upload admission outcomes emit low-cardinality counters (`geobal_upload_admission_total{outcome=...}`).

## 3. Bounded Storage Retrieval & Integrity (`services/api/app/adapters/storage.py`)

- `S3ObjectStorageAdapter` disables HTTP redirects (`follow_redirects=False`) and uses streamed `GET` retrieval (`64 KiB` chunks) with pre-stream `Content-Length` enforcement, truncation detection, incremental `SHA-256`, and constant-time `hmac.compare_digest`.
- `LocalFilesystemStorageAdapter` mirrors bounded chunked reading and constant-time digest verification.
- `analyze_observation` enforces missing-digest rejection in `staging`/`production` and fails closed with `503 STORAGE_INTEGRITY_ERROR` / `STORAGE_UNAVAILABLE` without calling inference.
