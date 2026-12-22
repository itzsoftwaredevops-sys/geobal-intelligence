# Machine Learning & AI Strategy

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Current Trained Models:** **NONE (`NOT_TRAINED`)**
**Last Updated:** 2026-12-22

---

## 1. Scientific Integrity Principles

1. **No Fake AI:** No rule-based stub, random score, or hardcoded label may ever be disguised as a trained ML prediction. When no validated model is loaded, services **must** return `NOT_TRAINED` or `MODEL_UNAVAILABLE`.
2. **Uncertainty as a First-Class Output:** Agricultural imagery captured on smallholder phones frequently contains glare, blur, shadows, mixed crops, weeds, or unseen conditions. Models must support calibrated probabilities, confidence thresholds, and unknown-class / out-of-distribution (OOD) rejection returning `UNCERTAIN_HUMAN_REVIEW_REQUIRED`.
3. **Human-in-the-Loop:** AI assists screening and triage; qualified agronomists confirm diagnoses and authorize recommendations.
4. **Decoupled Training & Inference:** Local developer laptops (CPU-only, `7.78 GB RAM`) never run large training jobs. Inference uses compact CPU-compatible **ONNX Runtime** artifacts.

---

## 2. 11-Stage ML Lifecycle

```mermaid
flowchart TD
    S1["1. Data Acquisition (License Verified)"] --> S2["2. Data Validation (Quality, Dupes, Integrity)"]
    S2 --> S3["3. Expert Annotation & Review"]
    S3 --> S4["4. Dataset Versioning & Anti-Leakage Splits"]
    S4 --> S5["5. Model Training (Tracked in MLflow)"]
    S5 --> S6["6. Internal Validation & Threshold Tuning"]
    S6 --> S7["7. Independent Test Set Evaluation"]
    S7 --> S8["8. Bias, Calibration & Field-Domain Generalization"]
    S8 --> S9["9. Model Registry & SHA-256 Artifact Hash"]
    S9 --> S10["10. Staged Deployment (Shadow / Pilot)"]
    S10 --> S11["11. Production Monitoring & Drift Alerts"]
    S11 -->|"Feedback / Verified Corrections"| S2
```

---

## 3. Initial Crop Scope & Candidate Architectures (`CropVision`)

Target initial crops:
1. **Maize** (*Zea mays*)
2. **Rice** (*Oryza sativa* / *Oryza glaberrima*)
3. **Sorghum** (*Sorghum bicolor*)

Exact disease/pest class taxonomies will be locked in Phase 5 **only after** dataset license verification and agronomic expert review.

| Task | Candidate Architecture | Deployment Target | Notes |
| --- | --- | --- | --- |
| Crop & Disease Screening | `MobileNetV3` / `EfficientNet-B0/B2` | ONNX Runtime CPU (and optional mobile) | Strong accuracy-to-latency ratio for low-resource devices. |
| Symptom / Lesion Localization | Lightweight `YOLO`-family detector | Server CPU/GPU worker | Deferred until bounding-box annotated datasets are verified. |
| Severity Estimation | Segmentation or calibrated ordinal head | Server worker | Requires expert-graded severity labels. |
| Image Quality Gate | OpenCV Laplacian blur + exposure/resolution checks | API / Client pre-check | Deterministic, zero training required; rejects unusable photos before inference. |

### Anti-Leakage Splitting Policy (Mandatory)
- **Random image-level splits are prohibited** because multiple photos of the same leaf/plant/plot inflate test metrics artificially.
- Splits must group by **farm / plot / plant / collection session / geographic region** (stored in `dataset_versions.split_strategy`).
- Maintain an immutable **independent external test set** (ideally real-field photographs collected in distinct geographies/seasons from training data).

---

## 4. `PestRisk` & `CropGrowth` Modeling Approach

- Start with transparent, interpretable agronomic risk models (degree-day/humidity/rainfall windows linked to crop growth stage and historical pest reports) before introducing complex black-box ensembles.
- Every output must record `model_version`, `provenance_class`, `confidence`, and explicit `limitations` (e.g., sparse local trap observations).

---

## 5. `AgroAdvisor` Hybrid Safety Architecture

GEOBAL strictly prohibits open-ended autonomous LLM prescriptions. Every advisory response traverses five ordered layers:

```mermaid
flowchart LR
    Q["User Query + Farm/Crop/Weather Context"] --> L1["Layer 1: Validated Agronomic Rules"]
    L1 --> L2["Layer 2: Curated Knowledge Retrieval (FAO / NARS)"]
    L2 --> L3["Layer 3: Predictive Outputs (CropVision / PestRisk / Climate)"]
    L3 --> L4["Layer 4: LLM Explanation & Translation (Strict Grounding)"]
    L4 --> L5{"Safety & Policy Gate"}
    L5 -- "Safe & Grounded" --> OUT["Multilingual Response + Citations"]
    L5 -- "Uncertain / High-Risk / Chemical Query" --> ESC["Escalate to Human Agronomist / Refuse Invented Dosage"]
```

### Hard Safety Rules for LLMs
1. **Never** invent pesticide/fungicide/herbicide names, chemical mixes, or dosages. Any chemical reference must quote an expert-verified, country-approved regulatory record verbatim.
2. **Never** issue a definitive diagnosis without an `EXPERT_CONFIRMED` database record.
3. Preserve uncertainty phrases when summarizing AI screening or satellite anomalies.
4. Cite retrieved knowledge source identifiers and rule versions in `advisory_sessions.cited_sources`.
5. Support complete offline fallback via the curated local rule/knowledge library when no LLM or network is reachable.
