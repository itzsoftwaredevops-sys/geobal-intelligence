# GEOBAL INTELLIGENCE — Phase 25 Infrastructure Contract

**Status:** Engineering contract implemented and verified via unit tests and ephemeral CI checks.  
**External Provider Compatibility:** `NOT VERIFIED` (`external_storage_provider_verified = false`).

## 1. Configuration Hardening (`services/api/app/core/config.py`)

- `upload_max_in_flight: int | None` — strict integer bounded to `1..64`; no unvalidated production capacity default is assumed.
- `s3_timeout_seconds` — finite float bounded to `0.2..60.0`.
- `redis_socket_timeout_seconds` — finite float bounded to `0.2..30.0`.
- S3 endpoint & bucket checks — DNS bucket regex validation, explicit HTTP(S) scheme check, and rejection of partial credential pairs (`access_key` without `secret_key` or vice versa).
- Production-like placeholder rejection — rejects `minio_dev_only`, `minio_dev_secret_change_me`, and `dev_only_change_me` in `staging`/`production`.
- `Settings.__repr__` redacts sensitive fields so exception logs and tracebacks never echo secrets.
- Zero runtime dependency on `ml.*` (standalone API import preserved).

## 2. `.env.example`

- Added empty placeholders for `UPLOAD_MAX_IN_FLIGHT=` and `CROPVISION_EXECUTION_MODE=` without inventing production sizing defaults.

## 3. Container & Reverse-Proxy Contract (`docker-compose.yml`, `infrastructure/docker/nginx.conf`)

- Interpolated runtime limits added to compose services: `mem_limit`, `cpus`, `pids_limit`, and `stop_grace_period`.
- Two bridge networks introduced for local segmentation: `geobal_edge` (`nginx`, `api`) and `geobal_internal` (`postgres`, `redis`, `minio`, `minio-init`, `api`, `worker`, `cropvision`).
  - **Honest Caveat:** `geobal_internal` omits `internal: true` so existing `127.0.0.1` developer loopback port bindings remain functional across Docker Engine versions. Production environments MUST enforce private VPC subnets and network policies.
- Nginx edge proxy (`nginx:1.30-alpine-slim` pinned by digest) enforces `client_max_body_size 11m;`, `client_body_timeout 30s;`, `proxy_connect_timeout 5s;`, `proxy_send_timeout 30s;`, and returns `403` on `/metrics`.
- `minio/minio:latest` and `minio/mc:latest` remain flagged with the Phase 17 supply-chain warning (Docker Hub HTTP 404); no unapproved fork was substituted.
