# Infrastructure Specification

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Deployment Standard:** Containerized, CPU-first development, cloud-portable production
**Last Updated:** 2026-12-22

---

## 1. Environment Inspection — Honest Local Host Assessment

Directly inspected on `2026-12-22` at `c:\Users\HP\geobal-intelligence`:

| Component | Observed Value | Engineering Impact |
| --- | --- | --- |
| **OS** | Windows 11 Pro (`10.0.22000`) | PowerShell 5.1 default shell; ensure LF line endings via `.gitattributes` for Linux containers. |
| **CPU** | Intel Core i5-10210U (4 cores / 8 logical threads) | Adequate for API, UI dev server, and lightweight CPU inference tests. |
| **RAM** | 7.78 GB total | Running full Docker Compose + Next.js + PostGIS + ML worker simultaneously will pressure memory. |
| **GPU** | Intel UHD Graphics (integrated, no CUDA) | CPU-only local dev; do not configure local GPU training dependencies. |
| **Free Disk (`C:\`)** | **1.41 GB free** | **CRITICAL BLOCKER** for Phase 1–2 installs (`node_modules`, Python venvs, Docker images). Must be expanded or offloaded before installing packages. |
| **Node / npm / pnpm** | Node `v24.19.0`, npm `11.17.0`, pnpm `12.8.1` | Ready for Phase 1 frontend work once disk space is cleared. |
| **Python** | `3.14.5` (`pip 26.1.1`) | Too new for several ML/geospatial wheels; target **Python 3.12** for backend/ML containers and venvs. |
| **Docker / Compose / psql / uv / WSL** | **Not installed** | Must either install after freeing disk space or point Phase 2 local dev at lightweight remote dev services. |

### Recommended Pragmatic Path for This Host
1. **Free ≥ 15–25 GB on `C:\`** (or move repo/caches to a secondary drive) before Phase 1 package installation.
2. **Use Python 3.12** via isolated virtual environment or container once provisioned.
3. **Keep core dev footprint small:** run `postgres-postgis` + `redis` + `api` + single frontend app selectively via Docker Compose profiles (`--profile core`, `--profile geo`, `--profile ml`), or use free/low-cost dev database instances only with explicit owner approval.

---

## 2. Environment Tiers

| Tier | Purpose | Data Rules | Infrastructure Profile |
| --- | --- | --- | --- |
| **Local Dev** | Engineering & automated tests | Local fixtures only (`is_simulated = true`) | Lightweight Docker Compose profiles or host venvs; MinIO S3 mock; CPU-only. |
| **Staging / Pilot** | Pre-release QA, agronomist validation, pilot cooperatives | Strict separation from prod; consented pilot data or labeled demo tenant | Managed PostgreSQL+PostGIS, Redis, S3, HTTPS, Sentry, automated backups. |
| **Production** | Global operational platform | Real consented records; zero simulated rows in default queries | Multi-AZ DB with WAL archiving, private subnets, WAF/TLS, autoscaled API & workers, immutable audit storage. |

---

## 3. Target Container Topology (Phase 2+)

Docker Compose service separation (single repository `docker-compose.yml` with profiles):

- `nginx` — Reverse proxy, TLS termination (staging/prod), security headers, upload body limits, `/api/v1` routing.
- `api` — FastAPI modular monolith (Python 3.12-slim).
- `worker` — Background task queue consumer (weather sync, alert dispatch, async reports).
- `geoagro-worker` — Optional profile (`geo`) containing GDAL/Rasterio/GeoPandas to isolate heavy native geospatial libraries.
- `cropvision` — Optional profile (`ml`) running CPU ONNX Runtime inference; returns `NOT_TRAINED` when no artifact is mounted.
- `postgres` — `postgis/postgis:16-3.4` with persistent named volume and healthcheck.
- `redis` — `redis:7-alpine` with append-only disabled for ephemeral cache / enabled if persistent queue required.
- `minio` — S3-compatible object storage for local development (bucket policy strictly private).

---

## 4. CI/CD Pipeline Design (GitHub Actions — Phase 2+)

Every pull request triggers:
1. **Frontend Checks:** `pnpm typecheck`, `pnpm lint`, unit tests, Next.js build, bundle budget check.
2. **Backend Checks:** `ruff check`, `mypy` (strict domain modules), `pytest` (unit + integration against ephemeral PostGIS & Redis service containers).
3. **Migration Check:** `alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head`.
4. **Security & Supply Chain:** `bandit`, `pip-audit`, `pnpm audit --prod`, secret scanning (`gitleaks`), Trivy container image scan (on Dockerfile changes).
5. **Docs & Contract Check:** OpenAPI schema diff check against `packages/api-contracts`.

Deployments and public releases remain strictly gated behind explicit human owner approval.

---

## 5. Observability & Health Checks

- **Structured Logging:** JSON logs containing `timestamp`, `level`, `service`, `request_id`, `organization_id` (hashed/UUID only, never PII/emails/tokens), `route`, `latency_ms`.
- **Health Probes:**
  - `GET /health/live` — confirms process event loop responds (no external deps).
  - `GET /health/ready` — checks PostgreSQL, Redis, and object storage connectivity (degrades cleanly if optional `cropvision` is unavailable).
- **Error Tracking & Tracing:** Sentry SDK (with PII scrubbing enabled) and OpenTelemetry exporters configured via env vars.

---

## 6. Backup & Disaster Recovery

- Automated daily `pg_dump` + continuous WAL archiving in staging/production stored in encrypted, versioned object storage in a separate region/bucket.
- S3 object versioning enabled for `crop_images` and `reports`.
- **Recovery Objectives (Target — to be validated in Phase 14 drill):**
  - RPO (Data loss window): ≤ 15 minutes (production WAL archiving).
  - RTO (Restoration time): ≤ 2 hours.
- **Verification Requirement:** A backup is not trusted until a documented clean-environment restore test passes (scheduled for Phase 14).
