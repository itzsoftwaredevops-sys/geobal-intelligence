# Phase 24 — Consolidated Residual Risk Register

**Governance Posture:** `SEC_001_STATUS = OPEN` | `SEC_001_OPERATIONAL_HOLD = ACTIVE` | `16/16` operational blockers `OPEN` | `VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`.

| Risk ID | Risk Description | Current Mitigation | Verification Status | Required Future Action & Owner Gate |
|---|---|---|---|---|
| `RR-SEC-001` | `Pillow 13.0.0` `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9` (`ImageMath` TIFF DoS) | Zero `ImageMath`, strict JPEG/PNG/WebP allowlist, `SEC-001` hold | `HISTORICALLY_VERIFIED` (`R2`, no fresh query) | Upgrade lockfiles when verified stable release ships (`SEC-001`) |
| `RR-SEC-002` | CropVision route auth & rate limiting | Pre-body ASGI auth (`24A.2.2`) + bounded concurrency/stream guard (Phase 24) | `VERIFIED_SYNTHETIC` | Exact-commit CI + isolated runtime smoke + infra limits |
| `RR-SEC-004` | External PyTorch/TorchVision CPU wheels skipped by PyPI `pip-audit` (`SC-02`) | SHA-256 lockfile; no training authorized | `HISTORICALLY_VERIFIED` | Manual/OSV audit before any ML training (`AI-001`–`003`) |
| `RR-SEC-006` | Undiscovered native decoder flaws in JPEG/PNG/WebP (`Pillow 13.0.0`) | Size/dimension/pixel/bomb guards, EXIF strip, `SEC-001` hold | `OPEN` | Future process-level sandboxing (`Option F`) |
| `RR-P24-01` | Live Redis Lua execution, concurrent atomicity & TTL semantics unverified | Static script inspection, stub contract tests, zero-retry client config | `NOT_VERIFIED` | Authorized live Redis 7 verification (CI or staging) |
| `RR-P24-02` | Ambiguous Redis execution / mid-script failure partial accounting | Read-only checks before write, zero retries, fail-closed `503` | `VERIFIED_SYNTHETIC` | Documented conservative availability trade-off |
| `RR-P24-03` | Fixed-window boundary bursts (up to 2× across adjacent window edge) | Counter-creation-anchored fixed windows (`OD-RP-01.1`) | `VERIFIED_SYNTHETIC` | Re-evaluate sliding window/GCRA if workload requires |
| `RR-P24-04` | Redis Cluster compatibility unverified | Tenant hash-tag keys co-locate user+tenant keys | `NOT_VERIFIED` | Test against Redis Cluster before enabling cluster mode |
| `RR-P24-05` | Multi-process / multi-replica multiplication of CropVision concurrency | Documented `max_in_flight × workers × replicas`; API Redis quota bounds ingress | `NOT_VERIFIED` | Container resource limits & staging sizing (Phase 25) |
| `RR-P24-06` | Native Pillow/C execution uncancellable mid-call in Python threads | Worker-owned permit retained until thread exits | `VERIFIED_SYNTHETIC` | Process isolation for hard termination before trained model |
| `RR-P24-07` | Edge/proxy (`nginx.conf`), `/tmp` tmpfs (`64m`), Uvicorn flags & Redis durability | Application pre-body `Content-Length` + stream byte cap | `OPEN` | Separate Phase 25 infra hardening & alignment |
| `RR-P24-08` | Unvalidated production quota, concurrency & timeout values | Mandatory explicit env vars; zero prod defaults | `OPEN` | Synthetic workload benchmarking on staging (Phase 25) |
| `RR-P24-09` | API `upload_observation_image` still runs sync Pillow/S3 inside `async def` | Existing `30/300s` rate limit & `media.py` guards | `OPEN` | Offload upload processing in future maintenance pass |
| `RR-P24-10` | `CV-R03`–`CV-R10` isolated CropVision runtime unexecuted | Synthetic API-venv tests pass | `PREPARED_ONLY` | Separate authorized CI container smoke step |
| `RR-P24-11` | Production TLS, secret activation, off-host backup (`off_host_uploaded=false`), DR | Dev defaults fail closed in prod | `OPEN` | `INF-001`, `DR-001`–`005` |
| `RR-P24-12` | Untrained AI model (`NOT_TRAINED`), agronomic & legal gates | Honest `NOT_TRAINED` responses | `OPEN` | `AI-001`–`004`, `LEG-001`–`002`, `PILOT-001`–`003` |
