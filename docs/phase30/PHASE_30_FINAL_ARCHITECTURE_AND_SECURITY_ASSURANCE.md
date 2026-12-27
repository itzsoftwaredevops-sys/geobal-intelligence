# Phase 30 — Final Architecture and Security Assurance

## 1. System Topology & Trust Boundaries

- **Public Client Tier (`4` Next.js 15 Apps):** `farmer-web` (`:3001`), `operations-dashboard` (`:3002`), `institutional-console` (`:3003`), `research-workspace` (`:3004`) consuming `@geobal/shared-types`, `@geobal/design-system`, `@geobal/localization`, `@geobal/ui`.
- **API Gateway / Edge Proxy:** Nginx (`infrastructure/docker/nginx.conf`) — hardened security headers (`CSP`, `HSTS`, `no-store`), body/timeout limits (`INFRA_PROXY_CI_VERIFIED=true`).
- **Core Backend (`services/api`):** FastAPI modular monolith with `18` API domain routers (`advisor`, `alerts`, `auth`, `climate`, `crops`, `crop_growth`, `crop_health`, `diagnoses`, `farms`, `fields`, `geo`, `health`, `institutions`, `meta`, `ml`, `organizations`, `pest_risk`, `plant_health`, `reports`, `users` — `20` router modules total including `health` and `meta`). Standalone `config.py` decoupled from `ml/` (`ml_attempts=0`).
- **Private Inference Tier (`services/cropvision`):** Internal-only authenticated HTTP service (`:8001`), fail-closed constant-time service token validation, strict URL validation blocking direct frontend calls (`apiClient.ts` rejects `/v1/infer` and port `8001`), process-isolated inference (`ISO-28`, `CV-R 10/10`).
- **Data & Messaging Tier:** PostgreSQL 16 + PostGIS 3.4 (`43` application tables, `8` GiST indexes, Alembic `20261222_0001` → `20261223_0002` → `20261226_0003`), Redis 7 (`7.4.12` verified in CI) for atomic Lua rate limiting/quotas and queues, provider-neutral S3-compatible object storage adapter.
- **External Adapters (Fail-Closed Default):** Open-Meteo (weather), Copernicus Sentinel-2 / FAO WaPOR (EO satellite), optional OpenAI-compatible LLM explanation adapter — all return honest `PROVIDER_UNAVAILABLE` / `NOT_CONFIGURED` / `503` when unconfigured.

## 2. Security Control Preservation Checklist

| Control Domain | Verified Preservation Status |
| --- | --- |
| Auth, Argon2id, JWT + refresh reuse revocation, TOTP MFA, 8-role RBAC | Preserved (`0` production edits) |
| Tenant isolation & farm ownership IDOR (`404`/`403`) | Preserved + `BROWSER-08`/`14`/`15` |
| Memory-only frontend session store + sensitive payload key rejection | Preserved + `BROWSER-02` + `P28-SEC-05` |
| CropVision service token (constant-time compare), strict URL & TLS rules | Preserved (`ISO-28`, `CV-R 10/10`) |
| Auth before multipart parsing, magic-byte & decoded-format check, 25 MP / 10 MiB caps, TIFF blocked pre-Pillow, zero `PIL.ImageMath`, EXIF strip | Preserved (`SEC-001` compensating controls intact) |
| Atomic user/tenant quotas, Redis fail-closed (`429`/`503`), process isolation & timeout disposal | Preserved (`IRP 12/12`, `LR-01`–`LR-32`) |
| Secret-safe observability, privacy-conscious metrics, `k=10` / `0.5°` export anonymity, CSV-injection neutralization | Preserved |
| `NOT_TRAINED` model safeguards, `ANOMALY_NOT_DISEASE_CONFIRMATION`, WHO Class Ia/Ib & dosage advisory guardrails | Preserved |

## 3. Supply-Chain Security Preservation

- **4 Pinned Python Lockfiles (unchanged):** `services/api/requirements.lock`, `services/cropvision/requirements.lock`, `infrastructure/docker/requirements-geo.lock`, `ml/requirements-train.lock`.
- **JS Package Manager (unchanged):** `pnpm@12.30.1` (`--frozen-lockfile`).
- **Audit Orchestration Preserved:** Required filtered gate (with existing narrow `GHSA-rr9w-vmjp-9cg9` exception) + complete unwaived 4-lockfile advisory audit (`expected=4 visited=4 attempted=4 zero_exit=1 nonzero_exit=3 incomplete=0 aggregate_exit_code=1` in Run `#68`), CycloneDX 1.6 SBOMs, Hadolint, Trivy, container hardening & Nginx proxy checks.
- **Honest Interpretation:** Complete audit **execution coverage** is NOT vulnerability remediation. **`SEC-001` remains `OPEN` with hold `ACTIVE`.** Zero suppressions added, zero fresh external advisory reassessments performed.

## 4. Upload Scope Qualification (Verbatim)

`browser_upload_scope: "LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY"`
