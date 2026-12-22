# GEOBAL INTELLIGENCE — Operational Runbook

**Version:** 0.9.0-rc.1 baseline (Phase 14)
**Last Updated:** 2026-12-23
**Scope:** API (`geobal-api`), Background Worker (`geobal-worker`), Nginx Reverse Proxy, PostgreSQL 16 + PostGIS 3.4, Redis 7, MinIO/S3 Object Storage, Prometheus Monitoring

---

## 1. Service Health & Telemetry Endpoints

| Endpoint | Purpose | Expected Healthy Output | Exposure |
| --- | --- | --- | --- |
| `GET /health/live` | Process liveness probe | `200 {"status": "ok"}` | Public / LB |
| `GET /health/ready` | DB, Redis, S3 readiness | `200 {"status": "healthy"}` (`503` on outage) | Internal / LB |
| `GET /metrics` | Prometheus text exposition (`0.0.4`) | `200` metrics (`401` if `METRICS_TOKEN` mismatch; `404` if disabled) | **Internal only** (Nginx returns `403`) |

### Telemetry Hooks (Honest Baseline)
- `SENTRY_DSN`: empty by default (`NOT_CONFIGURED`). If set without `sentry-sdk`, reported as `CONFIGURED_SDK_NOT_INSTALLED`.
- `OTEL_EXPORTER_OTLP_ENDPOINT`: empty by default (`NOT_CONFIGURED`). If set without `opentelemetry`, reported as `CONFIGURED_SDK_NOT_INSTALLED`.

---

## 2. Deployment & Rollback Procedure

1. Verify environment secrets (`GEOBAL_ENV=production`, `SECRET_KEY >= 32 chars`, `CORS_ORIGINS` strictly allowlisted, `S3_*` credentials set, `METRICS_TOKEN` configured).
2. Run backup **before** any migration (`./infrastructure/database/backup.sh /var/backups/geobal`).
3. Apply migrations: `alembic upgrade head`.
4. Start/roll out API & worker containers; verify `/health/ready` returns `200`.
5. **Rollback:** Revert container image tag to prior release; run `alembic downgrade -1` only if schema rollback is explicitly verified; otherwise restore pre-migration dump via `./infrastructure/database/restore.sh <dump> --confirm-restore`.

---

## 3. Backup & Restoration Drills

### PostgreSQL + PostGIS Production Backup
```bash
DATABASE_URL="postgresql://..." ./infrastructure/database/backup.sh /var/backups/geobal
```
Produces compressed custom-format `geobal_<timestamp>.dump` and `.sha256` integrity manifest.

### Safe Verified Restore (Requires Explicit Flag)
```bash
TARGET_DATABASE_URL="postgresql://..." ./infrastructure/database/restore.sh /var/backups/geobal/geobal_<timestamp>.dump --confirm-restore
```
Verifies SHA-256 **before** touching target DB and refuses execution without `--confirm-restore`.

### Automated Local Parity Drill
Run `pytest services/api/tests/test_production_hardening.py -k backup_and_restore` to validate online snapshot, SHA-256 verification, restore parity across all 40 tables, and tampered-backup rejection.

---

## 4. Incident Response Playbooks

### `ReadinessCheckFailed` (`/health/ready` returning `503`)
1. Inspect JSON response `components` (`database`, `cache`, `storage`) to identify the failing dependency.
2. Check PostgreSQL/PostGIS connectivity, Redis `PING`, and MinIO/S3 bucket credentials/reachability.
3. Confirm no recent secret rotation or network policy change blocked traffic.

### `High5xxErrorRate` (`> 2%` over 5m)
1. Query structured JSON logs filtered by `status_code >= 500` and correlate `request_id`.
2. Check upstream provider outages (Open-Meteo, Copernicus, LLM endpoint). Verify honest fallback (`503` / `FALLBACK_UNAVAILABLE`).

### `AuthRateLimitSpike` (`geobal_rate_limit_blocks_total` surge)
1. Verify Redis Lua rate limiter (`rl:*`) is functioning and Nginx `auth_limit` zone is active.
2. Inspect `audit_logs` for repeated failed login attempts; distinguish legitimate client retry loops from credential stuffing.
3. Coordinate IP blocking at WAF/CDN layer if abuse persists.

---

## 5. Alert Rules & SLO Baselines
See [prometheus.yml](file:///c:/Users/HP/geobal-intelligence/infrastructure/monitoring/prometheus.yml) and [alert_rules.yml](file:///c:/Users/HP/geobal-intelligence/infrastructure/monitoring/alert_rules.yml).
- **SLO Target (Availability):** `>= 99.5%` monthly API uptime during pilot.
- **SLO Target (Latency):** `p95 < 1.0s` for non-upload REST endpoints under normal load.
- **RPO / RTO Target (Production):** RPO `<= 24h` (daily encrypted dumps, tightening to WAL archiving before GA), RTO `<= 2h`.
