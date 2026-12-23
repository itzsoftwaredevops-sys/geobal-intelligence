# GEOBAL INTELLIGENCE — Dataset Governance Policy

**Phase:** Phase 17.2 — Workstream E
**Date:** 2026-12-23
**Status:** Policy Active — **0 datasets downloaded, 0 bytes committed to Git**
**Cross-Reference:** Builds on `docs/research/DATASET_DOCUMENTATION.md`.

---

## 1. Mandatory Pre-Acquisition Gates

No external or field dataset may be downloaded, ingested, or used for training until all five gates pass:
1. **License Verification:** Document exact license (`commercial_use_allowed`, `redistribution_allowed`, `attribution_text`). Reject ambiguous or non-commercial licenses for commercial production models.
2. **Storage & Cost Approval:** Explicit owner approval for storage location and budget (never download datasets onto constrained local developer laptops).
3. **Privacy & Consent Verification:** Field photographs require documented informed farmer consent, server-side EXIF/GPS stripping (`media.py`), and removal of identifying metadata before entering training storage.
4. **Exclusion of Synthetic / Demo Records:** Records marked `is_simulated = true` are **strictly prohibited** from entering training, validation, or external test splits.
5. **Provenance Registration:** Register SHA-256 manifest, geographic coverage, capture environment (`LAB` vs `FIELD_SMALLHOLDER`), season, and known class/lighting biases in `datasets` / `dataset_versions`.

---

## 2. Anti-Leakage Split Policy

- Random train/val/test splits are **prohibited** for agricultural imagery (same-plant, same-farm, or same-lighting duplicates inflate reported accuracy).
- Use `ml/datasets/splitting.py` with **`FARM_GROUPED`**, **`SESSION_GROUPED`**, or **`GEO_REGION_GROUPED`** boundaries.
- Maintain a **sealed, geographically independent field test set** never inspected during hyperparameter tuning or threshold selection.

---

## 3. Data Quality, Retention & Withdrawal

- Reject unreadable, unsupported (non-JPEG/PNG/WebP), or extreme-resolution files prior to processing.
- Record quality flags (`LOW_RESOLUTION`, `TOO_DARK`, `OVEREXPOSED_GLARE`, `BLURRY_MOTION_OR_FOCUS`, occlusion, multi-leaf ambiguity).
- Support farmer consent withdrawal: withdrawn image IDs must be logged in an exclusion manifest and omitted from all subsequent dataset versions and retraining runs.
