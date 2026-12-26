# Phase 24F — Residual Risk Register & Operational Blockers

**Governance Posture:** `SEC-001` hold **`ACTIVE`** | **`16 / 16`** operational blockers **`OPEN`** (`0` closed) | Controlled Pilot **`BLOCKED`** | Production GA **`NO_GO`** | `v1.0.0` Eligible **`false`** | CropVision Model **`NOT_TRAINED`**.

## 1. Technical & Operational Residual Risks (Section 56)

| Category | Residual Risks Remaining Open After Phase 24F |
|---|---|
| Redis & Quota Semantics | Lua script runtime errors do not guarantee rollback; fixed-window boundary bursts (up to 2× across adjacent window edges); production key cardinality unmeasured; Redis Cluster behavior unverified (standalone Redis 7 atomic multi-key used); Redis production durability (AOF/RDB), eviction policy, and failover unverified. |
| Capacity & Concurrency | Production quota, concurrency, and timeout values are not validated or selected; multi-worker and multi-replica concurrency multiplication (`max_in_flight × workers × replicas`); container CPU/RAM sizing unverified. |
| Runtime & Isolation | Native C/Pillow execution inside Python threads cannot be forcibly terminated on timeout; thread offloading is not process isolation; native decoder resource amplification risk remains; existing synchronous API upload processing (`upload_observation_image`) not yet offloaded. |
| Edge & Network | Reverse-proxy (`nginx.conf`) body/timeout limits, socket-level buffering, multipart spooling, production TLS, network isolation, credential provisioning, and coordinated service-token rotation remain unverified. |
| Supply Chain | Historical `Pillow 13.0.0` advisory (`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`) remains unfixed/unreassessed (`SEC-001` `ACTIVE`); PyTorch/TorchVision CPU wheels remain outside PyPI `pip-audit` coverage. |
| Storage, DR, AI & Legal | External S3-compatible provider (`INF-001`), off-host encrypted backup upload (`off_host_uploaded=false`), production DR (`DR-001`–`005`), untrained AI model & agronomic validation (`AI-001`–`004`), legal/privacy review (`LEG-001`–`002`), and pilot approvals (`PILOT-001`–`003`) remain open. |

## 2. All 16 Operational Blockers (`OPEN`)

`SEC-001`, `INF-001`, `DR-001`, `DR-002`, `DR-003`, `DR-004`, `DR-005`, `AI-001`, `AI-002`, `AI-003`, `AI-004`, `LEG-001`, `LEG-002`, `PILOT-001`, `PILOT-002`, `PILOT-003`.

## 3. Proposed Phase 25 Readiness Scope (Not Authorized)

- **Zero-spend local engineering:** Offload sync API upload processing, finalize process-isolation design, refine operational runbooks and critical job reconciliation specs.
- **Ephemeral CI verification:** Extend container/DR/proxy tests where zero-cost runners allow.
- **External infrastructure / paid / owner-gated:** Storage provider selection (`INF-001`), off-host encrypted backups & DR (`DR-001`–`005`), Redis persistence/TLS/failover, container/Nginx sizing, secret provisioning, legal/privacy reviews (`LEG-001`–`002`), agronomic validation & datasets (`AI-001`–`004`), pilot approvals (`PILOT-001`–`003`), and upstream `Pillow` remediation (`SEC-001`).
