# GEOBAL INTELLIGENCE — Agronomic Expert Validation Protocol

**Phase:** Phase 17.2 — Workstream E
**Date:** 2026-12-23
**Status:** Protocol Active — **Pending NARS / Certified Agronomist Engagement**
**Cross-Reference:** Builds on `docs/research/MODEL_EVALUATION.md` and `docs/research/EXPERT_VALIDATION_CHECKLIST.md`.

---

## 1. Crop Disease Model Validation Requirements (CropVision)

Before any candidate model may move from `STAGING` (shadow mode) to `PRODUCTION`, independent evaluation on **real smallholder field photographs** (excluded from training) must document:

1. **Crop-specific class coverage & imbalance analysis** (per-crop Maize, Rice, Sorghum support counts and prevalence).
2. **Mandatory metrics** (computed on the sealed external test set):
   - Per-class **Precision** and **Recall** (highlighting high-consequence false negatives).
   - **Macro F1** (primary classification metric preventing majority-class masking).
   - Per-class **Confusion Matrix** (explicitly tracking nutrient-deficiency vs pathogen look-alikes).
   - **Calibration** (Expected Calibration Error / Brier score) & **confidence reliability** curves.
   - **Out-of-distribution (OOD) / unknown-class rejection rate** (non-crop, blurry, unseen pest/disease images).
   - **Robustness across image quality & environment** (lighting: bright sun, shade, overcast; phone camera tier; growth stage; soil background).
   - **Inference latency** (CPU p50/p95 ms) and ONNX artifact size (`<= 15 MB` for optional mobile gate).
3. **False-positive / false-negative harm review** conducted with qualified agronomists.
4. **Uncertainty behavior:** Predictions below calibrated thresholds must emit `UNCERTAIN_HUMAN_REVIEW_REQUIRED` and route to extension review — never a definitive diagnosis.

---

## 2. Advisory & Rule-Based Engine Validation Requirements

Applies to `PlantHealth`, `PestRisk`, `CropGrowth`, `AgroAdvisor`, and `FoodSecurity`:
- **Grounded sources only:** Every agronomic recommendation, crop calendar window, height envelope, pest profile, and KB article (`geobal-kb-2026.12-draft`, 5 locales: `en`/`ha`/`yo`/`ig`/`fr`) must cite verified FAO, CGIAR/IITA, or national agricultural research institute (NARS) guidance.
- **Zero unverified chemical dosages:** No automated engine or LLM explanation may invent pesticide dosages, spray intervals, tank mixes, or banned/POP substances (Rotterdam/Stockholm conventions).
- **Mandatory disclaimers & escalation:** LLM outputs are strictly explanatory summaries of grounded facts — **never** validated scientific predictions. High-severity or ambiguous cases escalate to qualified extension officers / agronomists.
- **Dual-reviewer sign-off:** Require independent review by at least **two certified agronomists** (adjudicating disagreements) plus native-speaker review for `ha`, `yo`, `ig`, and `fr` translations before removing `DRAFT_PENDING_NARS_VALIDATION`.

---

## 3. Promotion & Rollback Gate

- `STAGING` → `PRODUCTION` requires: completed external field report + written agronomist sign-off + `GLOBAL_ADMIN` MFA approval + explicit owner authorization.
- Instant rollback to `MODEL_UNAVAILABLE` + human review queue must remain operational if post-deployment drift or unsafe false negatives occur.
