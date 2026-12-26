# GEOBAL INTELLIGENCE — Operational Runbook

**Baseline:** Phase 25 Operational Engineering (`0.9.0-rc.1` pre-release; `v1.0.0` NOT eligible)  
**Last Updated:** 2026-12-26  
**Scope:** API (`geobal-api`), Background Worker (`geobal-worker`), CropVision (`geobal-cropvision`), Nginx Reverse Proxy, PostgreSQL 16 + PostGIS 3.4, Redis 7, S3-Compatible Object Storage, Prometheus Monitoring

> **Governance Status:** `16/16` operational blockers `OPEN` | `SEC-001` hold `ACTIVE` | `CROPVISION_MODEL_STATUS = NOT_TRAINED` | `CONTROLLED_PILOT = BLOCKED` | `PRODUCTION_GA = NO_GO`.

---

## 1. Service Health & Telemetry Endpoints

| Endpoint | Purpose | Expected Healthy Output | Exposure |
| --- | --- | --- | --- |
| `GET /health/live` | Process liveness probe | `200 {"status": "ok"}` | Public / LB |
| `GET /health/ready` | DB, Redis, S3 readiness | `200 {"status": "healthy"}` (`503` on outage) | Internal / LB |
| `GET /metrics` | Prometheus text exposition (`0.0.4`) | `200` low-cardinality metrics (`401` if `METRICS_TOKEN` mismatch; `404` if disabled) | **Internal only** (Nginx returns `403`) |

### Key Phase 25 Metric Families
- `geobal_storage_requests_total{operation,outcome}` — bounded streamed storage reads/integrity checks.
- `geobal_upload_admission_total{outcome}` — upload concurrency slot admission/rejection (`503 UPLOAD_OVERLOADED`).
- `geobal_durable_jobs_total{task_name,status}` — durable job lifecycle counters.
- `geobal_durable_job_reconciliation_backlog` — gauge of durable jobs requiring reconciliation.

### Telemetry Hooks (Honest Baseline)
- `SENTRY_DSN`: empty by default (`NOT_CONFIGURED`). If set without `sentry-sdk`, reported as `CONFIGURED_SDK_NOT_INSTALLED`.
- `OTEL_EXPORTER_OTLP_ENDPOINT`: empty by default (`NOT_CONFIGURED`). If set without `opentelemetry`, reported as `CONFIGURED_SDK_NOT_INSTALLED`.

---

## 2. Configuration, Storage & Upload Safeguards

1. **Secrets & Placeholders:** In `staging`/`production`, startup rejects placeholder credentials (`minio_dev_only`, `minio_dev_secret_change_me`, `dev_only_change_me`), invalid S3 bucket names, partial S3 credential pairs, and non-finite timeouts. `Settings.__repr__` redacts secrets.
2. **Bounded Storage Retrieval:** `S3ObjectStorageAdapter` disables redirects (`follow_redirects=False`), streams `64 KiB` chunks with pre-stream `Content-Length` enforcement, and verifies `SHA-256` in constant time. Missing digests in `staging`/`production` or mismatches fail closed with `503 STORAGE_INTEGRITY_ERROR` without invoking inference.
3. **Upload Admission:** Set `UPLOAD_MAX_IN_FLIGHT` explicitly (`1..64`; no production default assumed). Saturated requests return `503 UPLOAD_OVERLOADED` immediately while `/health/live` stays responsive.
4. **CropVision Process Isolation:** `CROPVISION_EXECUTION_MODE` defaults to `"process"`. Child workers receive a minimal secret-free environment (no `CROPVISION_SERVICE_TOKEN`), communicate over bounded length-prefixed JSON IPC (no `pickle`/shell), and are terminated/reaped on timeout.

---

## 3. Deployment & Rollback Procedure

1. Verify environment secrets (`GEOBAL_ENV=production`, `SECRET_KEY >= 32 chars`, `CORS_ORIGINS` allowlisted, S3 credentials set, `METRICS_TOKEN` configured, `UPLOAD_MAX_IN_FLIGHT` sized after real load testing).
2. Run encrypted v2.0 backup **before** any migration (`./infrastructure/database/backup.sh /var/backups/geobal`).
3. Apply migrations: `alembic upgrade head` (current head: `20261226_0003`, `43` application tables).
4. Start/roll out API, worker, CropVision, and Nginx containers (`mem_limit`, `cpus`, `pids_limit`, `read_only`, `cap_drop: ALL`, `no-new-privileges`, `uid=10001`). Verify `/health/ready` returns `200`.
5. **Rollback:** Revert container image tag; run `alembic downgrade -1` only if schema rollback is explicitly verified; otherwise restore the pre-migration encrypted dump via `./infrastructure/database/restore.sh <dump> --confirm-restore`.

---

## 4. Backup & Restoration Drills (v2.0 Encrypt-then-MAC)

### Encrypted PostgreSQL + PostGIS Backup
```bash
DATABASE_URL="postgresql://..." BACKUP_ENCRYPTION_KEY="..." ./infrastructure/database/backup.sh /var/backups/geobal
```
Produces encrypted dump (`AES-256-CBC` with `PBKDF2-600000`) plus a v2.0 `.meta.json` manifest containing `backup_id`, `ciphertext_hmac_sha256`, `manifest_hmac_sha256`, and `encryption_authenticated: false` (honestly noting CBC+HMAC rather than AEAD). Writes use atomic temp + `mv` with partial cleanup on `EXIT`.

### Safe Verified Restore
```bash
TARGET_DATABASE_URL="postgresql://..." BACKUP_ENCRYPTION_KEY="..." ./infrastructure/database/restore.sh /var/backups/geobal/geobal_<timestamp>.dump.enc --confirm-restore
```
- Verifies v2.0 HMACs **before** decrypting.
- Rejects wrong decryption keys and tampered `.meta.json` manifests.
- Refuses non-local target hosts unless `ALLOW_NONLOCAL_RESTORE=1` is explicitly set.

### Off-Host Backup & Production DR Status
- `external_off_host_backup_verified = false` — off-host object storage upload and production WAL/PITR archiving are **NOT** yet verified.

---

## 5. Durable Job Reconciliation & Redis Recovery

- Source of truth for durable async jobs is the PostgreSQL `durable_jobs` table (`20261226_0003`).
- `reconcile_durable_jobs(...)` uses optimistic `version` fencing to recover expired leases, dispatch `PENDING` jobs, re-enqueue due retries, and (with `requeue_queued=True`) rebuild volatile Redis queues after total queue loss.
- Isolated container AOF persistence is checked in CI (`scripts/verify_redis_aof_persistence_ci.py`), which does **not** certify managed HA Redis failover or production durability SLAs.

---

## 6. Incident Response Playbooks

### `ReadinessCheckFailed` (`/health/ready` returning `503`)
1. Inspect `components` (`database`, `cache`, `storage`).
2. Verify PostgreSQL/PostGIS connectivity, Redis `PING`, and S3-compatible bucket credentials/reachability.
3. Confirm no recent secret rotation or network policy change blocked traffic.

### `StorageIntegrityError` (`503 STORAGE_INTEGRITY_ERROR`)
1. Confirm `sha256_checksum` metadata matches the stored object; investigate unexpected mutation, truncation, or missing digest in `staging`/`production`.
2. Do **not** disable digest verification to restore traffic.

### `UploadOverloaded` (`503 UPLOAD_OVERLOADED`) or `CropVisionTimeout`
1. Inspect `geobal_upload_admission_total` and CropVision container CPU/memory/PIDs metrics.
2. Check for hung child inference workers or sustained abusive traffic; adjust `UPLOAD_MAX_IN_FLIGHT` only after empirical load testing.

### `High5xxErrorRate` (`> 2%` over 5m)
1. Filter structured JSON logs by `status_code >= 500` and correlate `request_id`.
2. Check upstream provider outages (Open-Meteo, Copernicus, LLM endpoint). Verify honest fail-closed fallbacks.

### `AuthRateLimitSpike` (`geobal_rate_limit_blocks_total` surge)
1. Verify Redis Lua rate limiter (`rl:*`) is functioning and Nginx `auth_limit` zone is active.
2. Inspect `audit_logs` for repeated failed logins; block abusive IPs at WAF/CDN if needed.

---

## 7. Alert Rules & Unverified Production Targets
See [prometheus.yml](file:///c:/Users/HP/geobal-intelligence/infrastructure/monitoring/prometheus.yml) and [alert_rules.yml](file:///c:/Users/HP/geobal-intelligence/infrastructure/monitoring/alert_rules.yml).
- **Proposed Pilot Targets (NOT yet verified in live deployment):** Availability `>= 99.5%`, REST `p95 < 1.0s` (non-upload), production RPO/RTO to be approved by owner after off-host backup and WAL/PITR drills are live.
