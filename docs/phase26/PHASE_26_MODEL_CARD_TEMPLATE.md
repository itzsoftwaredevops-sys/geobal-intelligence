# GEOBAL INTELLIGENCE — Model Card Template (Phase 26I)

> **TEMPLATE ONLY — NO TRAINED PRODUCTION MODEL EXISTS (`CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED`).**

- **Model ID / Version:** `<UNASSIGNED>`
- **Architecture:** `<mobilenet_v3_small | efficientnet_b0 | TBD>`
- **Taxonomy Version:** `<e.g., 0.1.0-proposed — must be SCIENTIFICALLY_VALIDATED for production>`
- **Intended Crops & Regions:** `<PENDING qualified agronomic validation>`
- **Out-of-Scope Uses:** Real-world diagnosis, chemical/pesticide prescriptions, unreviewed deployment, non-allowlisted crops.
- **Training Dataset Version & Provenance:** `<dataset_id@version | license_ref | consent_ref>`
- **Split Strategy & Anti-Leakage Digest:** `<FARM_GROUPED | GEO_GROUPED | SESSION_GROUPED | PLANT_GROUPED | sha256>`
- **Held-Out Evaluation Evidence:** `<accuracy, balanced_accuracy, macro_f1, weighted_f1, ECE, Brier, reliability bins>`
- **Calibration Partition & Temperature:** `<partition=val | T=... — NEVER independent_test>`
- **Uncertainty & OOD Policy:** `<min_confidence, max_entropy_ratio, OOD method & known limitations>`
- **Subgroup & Robustness Summary:** `<device, lighting, region, crop; flag INSUFFICIENT_SAMPLES>`
- **Artifact Integrity & Authenticity:** `<sha256 | signature/key_id | runtime compatibility>`
- **Approvals:**
  - Qualified Agronomist / Plant Pathologist: `<PENDING>`
  - Security Review (`SEC-001`): `<PENDING — HOLD ACTIVE>`
  - Project Owner Authorization: `<PENDING — DENIED>`
- **Rollback Trigger & Fallback:** `NotTrainedInferenceBackend` (`FAIL_CLOSED_MODEL_UNAVAILABLE`).
