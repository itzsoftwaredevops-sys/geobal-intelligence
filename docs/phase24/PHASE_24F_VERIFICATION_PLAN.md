# Phase 24F — Verification Plan & CI Integration Architecture

**Baseline HEAD Entering Phase 24F:** `4946f0fd506dc6d5acd64b2d8a3019f12007e01a`  
**Original Phase 24 Baseline:** `1d59ead9014a7a3dd23aaa52064addd23bc17d5c`  
**Budget:** `USD 0.00` (existing `ubuntu-latest` public-repository GitHub Actions runners only)

## 1. Remote Reference Reconciliation (F1)

- Local `HEAD` and live `origin/main` both matched `4946f0fd506dc6d5acd64b2d8a3019f12007e01a` (**CASE C** — exact authorized Phase 24 chain).
- Local reflog recorded pushes for `fb59ba11` (`2026-12-26 21:34:06 +0100`, Run `#52` / `52004923302`) and `4946f0fd` (`2026-12-26 21:50:45 +0100`, Run `#53` / `52006855208`, `6/6` jobs `success`).
- Workflow actor and triggering actor reported by GitHub API: `itzsoftwaredevops-sys`.
- Provenance classification: `PARTIALLY_VERIFIED` (exact authorized chain and owner workflow actor; personal repository API does not provide an independent push audit log). No security incident detected.

## 2. Targeted Security Corrections (F2)

- **`P24-F04` (User Quota Identity):** Migrated inference quota keys from tenant-scoped user keys (`rl:v1:infer:{<org>}:user:<user>` / `rl:v1:infer:{<org>}:tenant`) to user-wide (`rl:v1:infer:user:<user>`) + tenant-wide (`rl:v1:infer:tenant:<org>`). Standalone Redis 7 evaluates both keys atomically in one Lua script without cluster hash tags; no global third dimension added. Multi-org users cannot multiply personal quota, and `GLOBAL_ADMIN` has no bypass.
- **`P24-F05` (Environment Parsing):** Tightened integer and float parsers in API `config.py` and CropVision `main.py` to reject leading zeros, signs, scientific notation, `NaN`/`inf`, booleans, and out-of-range values, verified via clean subprocess env-var tests across `development`/`demo`/`staging`/`production`.
- **`P24-F06` (Development Memory Capacity):** `InMemoryCacheAdapter` strictly validates `max_quota_entries >= 2` (rejects `bool`), exposes `quota_entry_count`, sweeps expired entries prior to allocation, never evicts active quota entries, enforces both-or-neither allocation, and fails closed on exhaustion. Process-local development use only.
- **Cancellation & Permit Ownership (Section 21):** `submit_work` checks shutdown/executor under lock and adds a done callback releasing the idempotent permit if a queued future is cancelled before worker startup, while never releasing a permit while native worker code executes.
- **Bounded 503 Classification (Section 23):** CropVision emits explicit bounded `error_code` values (`INFERENCE_NOT_CONFIGURED`, `INFERENCE_SHUTTING_DOWN`, `INFERENCE_OVERLOADED`); `HttpInferenceClient` maps only allowlisted codes and falls back to `INFERENCE_SERVICE_UNAVAILABLE` without echoing upstream bodies.
- **`P24-F08` (CropVision Observability):** Added `auth_rejected`, `active_workers`, and `permits_released` counters and secret-safe structured logs for timeout/cancel/rejection events with zero new endpoints or dependencies.

## 3. Live Redis 7 Verification Architecture (F3)

- Test suite: `services/api/tests/test_live_inference_rate_limiting.py` (`LR-01`–`LR-32`).
- Executes against the existing ephemeral `redis:7-alpine` CI service inside job `redis-worker-reliability` with `GEOBAL_REQUIRE_LIVE_REDIS="1"` (fails closed if URL missing or unreachable).
- Uses production `RedisCacheAdapter` and `_INFERENCE_QUOTA_LUA`, dedicated `geobal:p24f:{ns}:` keys, bounded concurrency barriers, and explicit per-key cleanup (zero `FLUSHALL`).
- `LR-30` wraps real Redis execution to simulate a lost post-execution reply (labeled synthetic transport fault injection against real Redis).

## 4. Isolated CropVision Runtime Architecture (F4)

- Harness: `scripts/verify_cropvision_isolated_runtime.py` (Python stdlib + Docker CLI only; zero host Python mounts).
- Reuses `geobal-cropvision:ci` inside job `supply-chain-security` with no Dockerfile changes and no `continue-on-error`.
- Verifies `CV-R01`–`CV-R10` and `IRP-01`–`IRP-12`, including in-container ASGI `receive_calls == 0`, fake-worker saturation, unconfigured/invalid-config `503`, rotation, raw HTTP/1.1 chunked `413`, upload-limit `413`, invalid `<svg>` handling, `NOT_TRAINED`, secret redaction across responses and container logs, and clean shutdown.

## 5. Exact-Commit CI Execution Status

At commit time of this document, the new Phase 24F candidate CI run has **not yet executed**. Actual final CI run ID, job results, and evidence markers are reported directly in the final Phase 24F IDE closure report upon completion.
