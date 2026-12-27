# Phase 30 — Historical Evidence Reconciliation

This document additively reconciles historical CI and Phase 29 documentation evidence **without rewriting any historical phase record**.

---

## 1. Historical CI Runs Verified Read-Only

| Run | ID | Head SHA | Status / Conclusion | Key Preserved Evidence | Classification |
| --- | --- | --- | --- | --- | --- |
| **CI `#68`** | `52095047216` | `eee87d89a1517201e944977c63a217dd71667a4c` | `completed/success` (`6/6` jobs, `2026-12-27T10:29:13Z`–`10:32:48Z`) | Artifact `geobal-supply-chain-sboms` (`id=17969844135`, `232,871` bytes, `expired=False`) | `VERIFIED_HISTORICAL_EVIDENCE` |
| **CI `#67`** | `52094357325` | `636627d4b535f3d57f391b5e15646468ef7e2527` | `completed/failure` (`5/6` passed; Frontend failed) | Preserved failure: `BROWSER-15` substring `clickButton("Confirm")` matched left-queue `Reviewed: CONFIRM` card after `BROWSER-14`; fixed in `eee87d8` via `clickExactButton` | `VERIFIED_HISTORICAL_EVIDENCE` |

## 2. Phase 29 Baseline Evidence Reconciliation (Run `#68`)

| Evidence Item | Phase 29 Baseline | Reconciliation Status | Qualification |
| --- | --- | --- | --- |
| Frontend tests | `37 passed` (`8` files) | `VERIFIED_HISTORICAL_EVIDENCE` | Extended to `38` tests in Phase 30 (`offline.test.ts` fix + `P30-OFF-01`) |
| Frontend builds | `4/4` (`103 kB` shared JS) | `VERIFIED_HISTORICAL_EVIDENCE` | Linux CI only; skipped locally due to ~318 MiB free RAM |
| Browser acceptance | `15/15` (`BROWSER-01`–`15`), `reviews_submitted: 1` | `VERIFIED_HISTORICAL_EVIDENCE` | Synthetic loopback API; `browser_upload_scope: "LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY"` |
| Backend pytest | `341 passed, 3 skipped, 1 warning` | `VERIFIED_HISTORICAL_EVIDENCE` | `3` skipped tests require `GEOBAL_LIVE_REDIS_URL` (executed in Redis CI job) |
| Static security audit | `270` files, `0` findings | `VERIFIED_HISTORICAL_EVIDENCE` | Regex/static rules only; not vulnerability absence |
| Synthetic benchmark | `420` requests (`PHASE28_BENCHMARK_VERIFIED=true`) | `VERIFIED_HISTORICAL_EVIDENCE` | Bounded synthetic in-process harness; not production capacity |
| Schema & GiST | `43` app tables, `8` GiST, Alembic `20261226_0003` | `VERIFIED_HISTORICAL_EVIDENCE` | Historical `0001` (`40`) → `0002` (`42`) → `0003` (`43`) verified |
| Backup manifest & DR | `v2.0`, `restore_seconds=1`, HMAC/tamper/key/target checks `true` | `VERIFIED_HISTORICAL_EVIDENCE` | Ephemeral tiny CI DB only; not production RPO/RTO |
| Redis runtime & quotas | `7.4.12`, `LR-01`–`LR-32`, `DRJ` reconciliation, AOF graceful restart | `VERIFIED_HISTORICAL_EVIDENCE` | Controlled graceful restart only; not abrupt power-loss/HA |
| CropVision / Isolation | `CV-R 10/10`, `IRP 12/12`, `ISO-28` | `VERIFIED_HISTORICAL_EVIDENCE` | Isolated CI runtime verification |
| Unwaived audits | `expected=4 visited=4 attempted=4 zero_exit=1 nonzero_exit=3 incomplete=0 aggregate_exit_code=1` | `VERIFIED_HISTORICAL_EVIDENCE` | Coverage complete; **NOT** vulnerability-free (`SEC-001` `ACTIVE`) |
| Production model | `NOT_TRAINED`, Torch/ONNX synthetic diff `0.0` | `VERIFIED_HISTORICAL_EVIDENCE` | Numerical parity only; zero disease recognition accuracy |

## 3. Phase 29 Documentation Reconciliation Notes (Additive)

1. **`P29-G01`–`P29-G60` Verbatim Definitions:** The original verbatim Phase 29 prompt text defining individual `P29-G01`–`P29-G60` labels is **`ORIGINAL_PROMPT_TEXT_NOT_ARCHIVED_IN_REPO`**. Phase 29's closure report summarized them in range groups; Phase 30 does **not** fabricate missing historical per-ID mappings.
2. **Blocker Shorthand Drift (Reconciled to Authoritative Phase 23 Briefs):**
   - `docs/phase29/PHASE_29_OPERATIONAL_BLOCKER_MATRIX.md` used informal shorthand for four IDs (`DR-003` "Incident Response", `DR-004` "Monitoring / Logging", `DR-005` "Backup Retention / Purge", `PILOT-002` "Localization & UX Field Check").
   - Authoritative definitions from `docs/phase23/PHASE_23_*_DECISION_BRIEF.md` and `PHASE_23_1_REMAINING_DECISION_REGISTER.md` are:
     - **`DR-003`**: Backup retention policy
     - **`DR-004`**: Redis Durability Strategy
     - **`DR-005`**: Recovery Ownership & RACI Matrix
     - **`PILOT-002`**: Pilot participant limits & rollback triggers
   - `PHASE_30_OPERATIONAL_BLOCKER_DECISION_MATRIX.md` restores the authoritative definitions verbatim without modifying `docs/phase29/`.
