# Phase 24F — Requirement Traceability & Findings Register

## 1. Phase 24F Review Findings (`P24-F01`–`P24-F08`)

| ID | Finding | Implementation / Resolution | Evidence Basis | Status |
|---|---|---|---|---|
| `P24-F01` | Unexpected `refs/remotes/origin/main` update (`fb59ba11`) | Live `ls-remote` & GitHub API confirmed authorized chain up to `4946f0fd` (Runs `#52`, `#53`, actor `itzsoftwaredevops-sys`); personal-repo API lacks independent push audit log | `git ls-remote`, `gh api`, reflog | `PARTIALLY_VERIFIED` (no security incident) |
| `P24-F02` | Live Redis 7 Lua execution unverified | Added `test_live_inference_rate_limiting.py` (`LR-01`–`LR-32`) wired into mandatory `redis-worker-reliability` CI job | Local skip/fail-closed checked; CI pending publication | `CI_PENDING` |
| `P24-F03` | Isolated CropVision runtime `CV-R03`–`CV-R10` unverified | Added `scripts/verify_cropvision_isolated_runtime.py` (`CV-R01`–`10`, `IRP-01`–`12`) wired into mandatory `supply-chain-security` CI job | `py_compile`/Ruff checked; CI pending publication | `CI_PENDING` |
| `P24-F04` | User quota key tenant-scoped rather than user-wide | Migrated keys to `rl:v1:infer:user:<user_id>` + `rl:v1:infer:tenant:<org_id>` (atomic standalone Redis 7, no global counter) | `test_p24_f04_cross_org_user_wide_quota_and_global_admin_no_bypass` | `RESOLVED_LOCAL` |
| `P24-F05` | Actual env-var string parsing unverified | Tightened canonical int/float parsers in API & CropVision; added clean subprocess env-var suite across all 4 envs | `test_p24_f05_subprocess_env_parsing_api_and_cropvision` | `RESOLVED_LOCAL` |
| `P24-F06` | Dev memory adapter active-identity capacity | Strict `max_quota_entries >= 2` validation, `quota_entry_count`, active-identity preservation, expired sweep, both-or-neither allocation | `test_memory_adapter_concurrency_and_bounded_sweep` | `RESOLVED_LOCAL` |
| `P24-F07` | Historical acceptance-criteria mapping incomplete | Mapped tracked repo sources below; noted unavailable external/untracked prompt-only IDs explicitly | Section 2 below | `DOCUMENTED` |
| `P24-F08` | CropVision observability coverage | Added `auth_rejected`, `active_workers`, `permits_released` counters & secret-safe structured logs (no new endpoints/deps) | `test_p24f_submit_failure_prestart_cancel_observability_and_503_classification` | `RESOLVED_LOCAL` |

## 2. Historical Requirement & Artifact Traceability

| Historical Reference | Source in Repo | Current Implementation | Verification Reference | Evidence Gap / Notes |
|---|---|---|---|---|
| Phase 24A.2.2 (CropVision Auth) | `services/cropvision/app/main.py`, `ml/inference/engine.py` | Pre-body ASGI constant-time token check, rotation, duplicate-header reject | `test_ml_pipeline.py`, `test_cropvision_admission.py`, `verify_cropvision_isolated_runtime.py` | Exact commit CI pending |
| Phase 24A.2.2.2 (API/ML Decoupling) | `services/api/app/core/config.py` | Self-contained URL/token validators; zero `ml.*` imports | `test_config_security.py` (`G12`, `ml_attempts=0`) | Preserved from `1d59ead9` |
| Phase 24A.2.4 (`SC-01` Unwaived Audit) | `.github/workflows/ci.yml` | All 4 lockfiles audited unwaived + filtered required gate + SBOMs + Trivy | `test_worker_observability_and_ci.py` (`SC01-T01`–`T18`) | Preserved unchanged |
| `OD-RP-01` / `OD-RP-01.1` / `OD-RP-02` / `OD-RP-05` | `docs/phase24/PHASE_24_RESOURCE_PROTECTION.md` | Atomic Lua fixed window (no TTL refresh), mandatory explicit prod config, fail-closed `503` | `test_inference_rate_limiting.py`, `test_live_inference_rate_limiting.py` | Live Redis CI pending |
| `CV-R01`–`CV-R10` | `docs/phase24/PHASE_24_SECURITY_VERIFICATION_MATRIX.md` | Build, pinned imports, engine/app import, ASGI boot, live/ready, auth, `/v1/infer`, rotation/redaction | `scripts/verify_cropvision_isolated_runtime.py` | Isolated CI pending |
| Consolidated `AC01`–`AC40` / Phase 24A.2.3.1 prompt-only IDs | Not individually enumerated in tracked repo files prior to Phase 24F | Covered functionally by `services/api/tests/*` and `docs/phase24/*` | `AC-F01`–`AC-F60` in final closure report | Individual historical `AC01`–`AC40` text not present in tracked docs; gap recorded honestly |
| `SEC-001` (`Pillow 13.0.0`, `GHSA-rr9w-vmjp-9cg9`) | `docs/phase24/track-a/` | `ImageMath` blocked, JPEG/PNG/WebP allowlist, EXIF strip, `SEC-001` hold | `test_pillow_security_controls.py` | Upstream advisory unchanged; hold `ACTIVE` |
