# GEOBAL INTELLIGENCE — Phase 26 Engineering Plan

**Phase:** 26 — AI/ML Engineering, Scientific Validation & Model Readiness (`26A`–`26J`)
**Protocol:** Accelerated Milestone Execution Protocol (`AMEP`)
**Authorized Budget:** `USD 0.00` (strict zero-spend)
**Baseline Commit:** `43943b80da1c7939611131d075aed600e853bfd8` (`main`, Phase 25 Run `#59` / `52023260411`)

## 1. Workstreams (`26A`–`26J`)

| Workstream | Objective | Primary Artifacts |
| --- | --- | --- |
| `26A` | Versioned proposed taxonomy & fail-closed validation | `ml/taxonomy.py` |
| `26B` | Dataset provenance, authorization & synthetic fixtures | `ml/datasets/governance.py` |
| `26C` | Anti-leakage splits, group isolation & annotation agreement | `ml/datasets/splitting.py`, `ml/datasets/governance.py` |
| `26D` | Bounded, CPU-only, reproducible training & PyTorch→ONNX smoke | `ml/training/train_cropvision.py` |
| `26E` | Strict evaluation, calibration, temperature scaling & uncertainty | `ml/evaluation/metrics.py`, `ml/evaluation/calibration.py` |
| `26F` | Synthetic robustness & fictional subgroup evaluation | `ml/evaluation/calibration.py` |
| `26G` | Model artifact manifest, bounded SHA-256 verification & format safety | `ml/artifacts.py`, `ml/inference/engine.py` |
| `26H` | Bounded synthetic CPU benchmark & serving safeguard preservation | `ml/artifacts.py` |
| `26I` | Fail-closed 20-criterion scientific promotion gate & governance schemas | `ml/governance.py` |
| `26J` | Isolated synthetic E2E-26 lifecycle & CI integration | `scripts/verify_phase26_ml_ci.py`, `.github/workflows/ci.yml` |

## 2. Explicit Governance & Scope Boundaries

- Synthetic fixtures only (`OD-ML-02`); zero real farmer data, external datasets, web scraping, or pretrained weights.
- `CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED` (`OD-ML-12`).
- `16/16` operational blockers remain `OPEN`; `SEC-001` hold remains `ACTIVE`.
- `CONTROLLED_PILOT = BLOCKED`, `PILOT_AUTHORIZATION = DENIED`, `PRODUCTION_GA = NO_GO`, `v1_0_0_release_eligible = false`.
- Zero dependency/lockfile changes, zero database migrations, zero deployments, zero tags, zero releases.
