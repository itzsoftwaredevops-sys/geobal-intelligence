# Phase 29 — Scientific & AI/ML Governance Assurance

**CropVision Production Model Status:** **`NOT_TRAINED`** (unchanged)  
**Real-World Datasets Downloaded / Trained:** **`0`**  
**Clinical / Agronomic Accuracy Claims:** **NONE**

---

## 1. Enforced Scientific & Responsible AI Controls

| Control Area | Enforced Mechanism | Status |
| --- | --- | --- |
| **Honest Default Inference** | CropVision API and UI default to explicit `NOT_TRAINED` / `MODEL_UNAVAILABLE` states rather than simulated predictions. | Verified (`BROWSER-05`, backend tests) |
| **Diagnosis Provenance Separation** | `POSSIBLE_SYMPTOM` / `AI_SCREENING` / `UNCERTAIN` strictly separated from `EXPERT_CONFIRMED` / `REJECTED` reviews. | Verified (backend + `BROWSER-14`/`15`) |
| **Satellite Anomaly Honesty** | GeoAgro vegetation drops carry mandatory `ANOMALY_NOT_DISEASE_CONFIRMATION` disclaimer and SCL cloud-mask thresholds (`< 40%` cloud, `>= 70%` valid pixels). | Verified |
| **Simulated Data Labeling** | Demo records carry explicit `is_simulated = true` badge/flag and are excluded from institutional production aggregates. | Verified |
| **Pesticide & Advisory Safety** | Two-stage guardrails reject WHO Class Ia/Ib banned chemicals, POPs, unverified dosages, and unconfirmed authoritative claims; escalates to qualified agronomist review. | Verified (backend red-team tests) |
| **ML Engineering Parity** | Reproducible CPU smoke test (`ML_CPU_SMOKE_OK`, `torch=2.16.0+cpu`, `pillow=13.0.0`) and Torch/ONNX numerical parity (`PHASE26_TORCH_ONNX_MAX_ABS_DIFF=3e-08`) verified on synthetic tensor inputs only. | Historical Run `#66` (re-verify in CI) |

## 2. Pending Scientific & Validation Gates (`AI-001`–`AI-004`, `PILOT-001`, `PILOT-002`)

- **Dataset Licensing & Provenance (`AI-002`, `LEG-001`):** No licensed real-world Maize/Rice/Sorghum dataset approved or ingested.
- **Model Training & Promotion (`AI-003`):** Anti-leakage grouped splitting, confusion-matrix/Macro-F1/calibration/OOD promotion gates exist as code only; **zero** models trained or promoted.
- **Agronomic / NARS Expert Validation (`AI-001`, `AI-004`):** Draft Nigerian (`NG`) crop calendars, height envelopes, heuristic pest-risk weights (`pestrisk-heuristic-v1.0`), composite food-security formula (`foodsecurity-composite-v1.0`), and 5-locale advisory KB texts require qualified NARS/agronomist sign-off.
- **Field Validation (`PILOT-001`, `PILOT-002`):** Zero smallholder field trials executed; no consent/ethics approvals granted.
