# GEOBAL INTELLIGENCE — Pilot, Public Beta & Production Deployment Plan

**Version:** 0.9.0-rc.1 preparation (Phase 15)
**Status:** Ready for Review — **NO deployment has been executed.**
**Last Updated:** 2026-12-23

---

## 1. Three-Tier Release Progression

GEOBAL strictly separates an invite-only field pilot from a public beta and full `v1.0.0` GA production launch:

| Tier | Target Tag | Audience & Scope | Mandatory Entry Gate |
| --- | --- | --- | --- |
| **Tier A — Controlled Pilot** | `v0.9.0-pilot.1` | 1–2 partner cooperatives, invite-only, explicit farmer consent. CropVision operates honestly in `NOT_TRAINED` (or shadow-only) mode with agronomist review. | Green live PostGIS CI (`base.py` fix), `pnpm`/`postcss` advisories resolved, live PG/PostGIS backup/restore drill, live Redis Lua check, Chrome/Android PWA QA, pilot consent ready, explicit owner deploy approval. |
| **Tier B — Public Beta** | `v0.9.5-beta.1` | Broader regional onboarding across Maize/Rice/Sorghum. | Tier A gates + NARS sign-off on KB/calendars/pest profiles + multi-node staging load test (`p95 < 1.0s`, `< 0.5%` errors) + `pip-audit`/container scan clean + external weather/EO license clearance. |
| **Tier C — Production GA** | `v1.0.0` | Full global production platform across Farmer, Operations, Command, and Research apps. | Tier B gates + independent external field-validated CropVision evaluation report + documented pilot outcomes + NDPA/GDPR/DPA legal sign-off + zero-downtime rollout & rollback drill + explicit owner release sign-off. |

---

## 2. Staging / Pilot Infrastructure & Secrets Checklist

- **Database:** PostgreSQL 16 + PostGIS 3.4 (managed or container); verify `postgis` and `pgcrypto` extensions and run `alembic upgrade head`.
- **Cache & Queue:** Redis 7 (private VPC only, password/TLS enabled in staging/prod).
- **Object Storage:** Private S3-compatible bucket (MinIO/S3/R2) — no public read ACLs; presigned URLs only (`S3_PRESIGN_TTL_SECONDS <= 900`).
- **Required Production Env Vars:**
  - `GEOBAL_ENV=staging` or `production`
  - `SECRET_KEY` (>= 32 random bytes; default placeholder rejected at boot)
  - `CORS_ORIGINS` (strict allowlist; wildcard `*` rejected at boot)
  - `COOKIE_SECURE=true` (automatic in staging/prod)
  - `METRICS_ENABLED=true` & `METRICS_TOKEN` (scraped internally by Prometheus; blocked externally by Nginx `403`)
  - `SENTRY_DSN` & `OTEL_EXPORTER_OTLP_ENDPOINT` (optional — install SDKs when provisioned)

---

## 3. Mandatory Pre-Pilot Live Verification Drills

1. **Live PostgreSQL/PostGIS Backup & Restore Drill:**
   ```bash
   DATABASE_URL="postgresql://..." ./infrastructure/database/backup.sh /var/backups/geobal
   TARGET_DATABASE_URL="postgresql://..." ./infrastructure/database/restore.sh /var/backups/geobal/<dump>.dump --confirm-restore
   ```
   Verify GiST indexes (`ix_farms_centroid_gist`, `ix_fields_boundary_gist`, etc.), 40-table row parity, SHA-256 tamper rejection, and record actual RTO/RPO.
2. **Live Redis 7 Lua Rate-Limiter Check:**
   Fire concurrent bursts against `POST /api/v1/auth/login` verifying atomic `INCR`+`EXPIRE`, `429 Retry-After`, and Nginx `auth_limit` enforcement.
3. **Multi-Node Staging Load Test:**
   ```bash
   python scripts/load_test.py --base-url https://<staging-host> --requests 500
   ```
   Verify `p95 < 1.0s`, `err < 0.5%`, and alert rules (`High5xxErrorRate`, `HighApiP95Latency`, `ReadinessCheckFailed`, `AuthRateLimitSpike`).
4. **Chrome & Android PWA Viewport QA (`360×740`, `1280×720`):**
   Confirm manifest installability, Service Worker precaching, offline reload, Canvas EXIF-stripping compression, `409` conflict resolution UI, and `OfflineStaleBanner` enforcement.
5. **External Integration Smoke Tests:**
   - **Open-Meteo:** Verify live forecast/history retrieval, CC BY 4.0 attribution, cache fallback, and stale flags.
   - **Copernicus Sentinel-2 / WaPOR:** Configure approved credentials in Python 3.12 geo container (`infrastructure/docker/requirements-geo.txt`) and verify SCL cloud masking (`< 40%` cloud / `>= 70%` valid pixels).

---

## 4. Rollback Plan

1. Revert API/worker/frontend container tags to the last verified immutable release tag.
2. Check `/health/ready` and `/metrics` until error rates stabilize.
3. Schema changes follow expand-and-contract so app rollback does not require destructive down-migrations. If data recovery is required, restore pre-migration `.dump` via `restore.sh --confirm-restore`.
4. If an ML model misbehaves in shadow/pilot, switch `CROPVISION_SERVICE_URL` off or roll back artifact hash to fall back cleanly to `MODEL_UNAVAILABLE` + human review queue.

---

## 5. Approval Gate Notice

Nothing in this plan authorizes pushing code, tagging releases, creating cloud resources, provisioning paid services, or deploying without explicit prior approval from the project owner.
