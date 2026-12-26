# Phase 24 — Release Preparation & Exact-Commit CI Handoff

## 1. Release Eligibility Statement

- **Version Bumps / Tags / Releases:** **NONE** performed. Provisional future tag candidate: `v0.9.0-rc.2` (**`PROPOSED_NOT_AUTHORIZED`**, subject to exact-commit remote CI and Owner approval).
- **`v1.0.0` GA Eligibility:** **`NO_GO`** (`false`).
- **Controlled Pilot:** **`BLOCKED`** (`DENIED`).
- **Operational Blockers:** **`16 / 16 OPEN`** (`SEC-001`, `INF-001`, `DR-001`–`005`, `AI-001`–`004`, `LEG-001`–`002`, `PILOT-001`–`003`).
- **`SEC-001` Operational Hold:** **`ACTIVE`**.

## 2. Deployment Configuration Prerequisites (Placeholders Only)

Before any future `demo`, `staging`, or `production` startup, operators must explicitly supply:
- `INFERENCE_RATE_LIMIT_USER_MAX`, `INFERENCE_RATE_LIMIT_USER_WINDOW_SECONDS`
- `INFERENCE_RATE_LIMIT_TENANT_MAX`, `INFERENCE_RATE_LIMIT_TENANT_WINDOW_SECONDS`
- `REDIS_URL` (`redis://`, `rediss://`, or `unix://`)
- `CROPVISION_SERVICE_URL` (`https://` outside dev loopback) & `CROPVISION_SERVICE_TOKEN` (`>= 24` ASCII chars)
- `CROPVISION_MAX_IN_FLIGHT` & `CROPVISION_MAX_REQUEST_BODY_BYTES`
- Optional: `CROPVISION_EXECUTION_TIMEOUT_SECONDS`, `CROPVISION_SHUTDOWN_DRAIN_SECONDS`

**Do not** deploy using unvalidated placeholder values.

## 3. Required Next Gates Before Phase 25

1. **Exact-Commit Synchronization & Remote CI Verification (Requires Separate Owner Authorization):** Push local Phase 24 commits on `main` to `origin/main` and verify all 6 existing CI jobs (`Backend`, `PostgreSQL Migration Lifecycle`, `PostgreSQL Encrypted Backup & Restore`, `Live Redis 7`, `Frontend`, `Supply-Chain Security`), preserving historical Runs `#50` and `#51`.
2. **Live Redis 7 Lua Verification (Requires Separate Authorization):** Execute real Redis 7 integration tests validating multi-key Lua atomicity, concurrent calls, `PTTL` preservation, wrong-type/missing-TTL rejection, and zero mutation on `429`.
3. **Isolated CropVision Container Runtime Smoke (`CV-R03`–`CV-R10`):** Requires separate `.github/workflows/ci.yml` authorization.
4. **Phase 25 — Infrastructure & Operational Readiness (Not Yet Authorized):** Storage provider selection (`INF-001`), Redis persistence/durability, Nginx `client_max_body_size` / timeouts, container CPU/RAM limits, off-host backup verification (`DR-001`–`005`), synthetic workload benchmarking, and legal/agronomic gates (`LEG-001`–`002`, `AI-001`–`004`).
