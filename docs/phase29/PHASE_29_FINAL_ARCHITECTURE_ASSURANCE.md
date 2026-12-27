# Phase 29 — Final Architecture Assurance

**Baseline:** `dc56cd326676c495b89e0440952dc243782659f9` (verified ancestor; Phase 29 CI pending final commit)  
**Verdict Scope:** Engineering architecture consistency only — **not** production capacity or SLA certification.

---

## 1. System Topology

| Layer | Component | Verified Structure |
| --- | --- | --- |
| **Web Applications (`4`)** | `apps/farmer-web` (`:3001`), `apps/operations-dashboard` (`:3002`), `apps/institutional-console` (`:3003`), `apps/research-workspace` (`:3004`) | Next.js 15 / React / strict TypeScript consuming `@geobal/shared-types`, `@geobal/design-system`, `@geobal/localization`, `@geobal/ui`. |
| **Shared Packages (`4`)** | `shared-types`, `design-system`, `localization`, `ui` | Shared `GeobalApiClient` (`globalThis.fetch` receiver-safe binding fixed in Phase 28), memory-only `InMemorySessionStore`, 5-locale parity (`en`, `ha`, `yo`, `ig`, `fr`), WCAG contrast tests. |
| **Core API (`services/api`)** | FastAPI modular monolith | `18` API domains, `8` intelligence engine modules, standalone config decoupled from `ml/`, atomic Redis Lua rate limiting, Prometheus `/metrics` with token gate. |
| **Standalone ML Service (`services/cropvision`)** | Authenticated CPU-compatible inference boundary (`:8001`) | Service-auth fail-closed trust boundary (`ISO-28`), Pillow sanitization & quality gate, default `NOT_TRAINED` backend. |
| **Data & Messaging** | PostgreSQL 16 + PostGIS 3.4, Redis 7, S3-compatible object storage | Alembic head `20261226_0003` (`43` application tables, `8` PostGIS GiST indexes). |
| **Edge Proxy** | Nginx (`infrastructure/docker/nginx.conf`) | Hardened security headers, request bounds, proxy routing verified in CI (`INFRA_PROXY_CI_VERIFIED=true`). |

## 2. Boundary & Coupling Verification

- **Standalone API Config Decoupling:** `services/api/app/core/config.py` imports with `0` runtime `ml/` import attempts (re-verified in local Phase 29 checks).
- **Multi-Tenant Isolation:** Row-level organization scoping and farm-level RBAC enforced across routes; cross-tenant probes return `404` / `403` without record leakage.
- **Offline-to-Online Consistency:** Client `farmer-web` queues drafts with `Idempotency-Key` and owner binding; account switching skips drafts belonging to another account untouched (`BROWSER-08`).
- **Fail-Closed External Dependencies:** Unconfigured weather, satellite, LLM, and CropVision ML backends emit explicit `503` / `NOT_CONFIGURED` / `NOT_TRAINED` states rather than fabricated data.

## 3. Architectural Limitations (Pre-GA)

- No live multi-region deployment topology, CDN, managed database HA, or autoscaling validated (`INF-001`, `DR-001`–`DR-005` open).
- Off-host S3-compatible backup replication and external object storage provider selection remain pending (`INF-001`).
- No production GPU inference cluster or trained model registry deployed (`AI-001`–`AI-004` open).
