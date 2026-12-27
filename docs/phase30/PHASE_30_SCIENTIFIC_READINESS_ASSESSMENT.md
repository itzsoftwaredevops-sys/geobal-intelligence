# Phase 30 — Scientific Readiness Assessment

**Locked Status:** `CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED` | `REAL_WORLD_ACCURACY_VERIFIED = FALSE`  
**Owner Planning Baseline (`docs/phase23/PHASE_23_1_APPROVED_STRATEGY_BASELINE.md`):** `RESEARCH_PORTFOLIO = maize, rice, sorghum` | `INITIAL_AI_RESEARCH_CROP = maize` | `INITIAL_OPERATIONAL_STRATEGY = human-in-the-loop-first` | `PRODUCTION_DIAGNOSTIC_CLASSES = 0`

---

## 1. Scientific Engineering Foundation (Exists Today — Scaffolding Only)

Phase 26 documentation under `docs/phase26/` and `ml/` provides engineering contracts for:
- Dataset governance, datasheet template, provenance & licensing checklists.
- Annotation workflow & crop/disease taxonomy boundaries.
- Anti-leakage grouped splitting & SHA-256 manifest hashing.
- Reproducible training blueprint (`ml/training/`), CPU runtime lock (`ml/requirements-train.lock`), Torch/ONNX export & synthetic numerical parity (`PHASE26_TORCH_ONNX_MAX_ABS_DIFF=0.0` in Run `#68` — **establishes tested numerical equivalence only, NOT disease recognition capability**).
- Model card template, calibration/uncertainty/OOD design, unknown-class rejection, human-review routing, promotion gates, and rollback contracts.

**Non-Claims (Zero Fabricated Metrics):** Zero datasets acquired or licensed, zero models trained or promoted, zero real-world accuracy/precision/recall/F1/calibration metrics, zero agronomic effectiveness claims, zero field validations, and zero institutional endorsements.

## 2. Future Owner Decision Comparison — Scientific Pilot Track

| Criterion | Option A — Human-in-the-Loop Pilot | Option B — AI-Assisted Pilot |
| --- | --- | --- |
| **Promoted CropVision Model** | None (`NOT_TRAINED` explicitly displayed) | Required (validated, calibrated, independently evaluated) |
| **Primary Workflow** | Qualified agronomist manual triage & review in Operations Dashboard | Model screening + mandatory human review & uncertainty abstention |
| **Additional Blockers Required** | `AI-001`, `AI-004` (+ 10 non-AI upstream blockers & `PILOT-003`) | All of Option A **plus `AI-002` (dataset licensing/budget) and `AI-003` (GPU/training budget)** |
| **Cost / Timeline Profile** | Lower upfront data/compute cost; depends on reviewer staffing SLA | Higher upfront licensing, annotation, GPU, and independent evaluation effort |
| **Primary Scientific Risk** | Reviewer capacity bottleneck, subjective consistency | Domain shift, false reassurance, uncalibrated confidence, dataset bias |

**Recommended Sequence (Planning Only — No Selection Made):** Pursue **Option A (Human-in-the-Loop first)** to satisfy safety, data-governance, and field-workflow evidence before committing budget to **Option B (AI-Assisted)** on maize first, keeping rice and sorghum expansion evidence-gated. Explicit Project Owner selection and authorization remain required.
