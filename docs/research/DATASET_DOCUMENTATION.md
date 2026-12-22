# Dataset Documentation & Governance

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Downloaded Datasets in Repository:** **NONE (0 bytes)**
**Last Updated:** 2026-12-22

---

## 1. Governance Policy

- No dataset may be downloaded or committed to Git without:
  1. Verifying exact license terms (commercial vs non-commercial, redistribution, attribution).
  2. Recording provenance, geographic coverage, capture conditions, and known biases.
  3. Obtaining explicit owner approval for storage and cost impact (critical given current host `C:\` has only **1.41 GB free**).
- Raw datasets and derived image tensors are permanently excluded via `.gitignore` (`ml/datasets/raw/`, `ml/datasets/processed/`). Only manifests, checksums, and documentation live in Git.

---

## 2. Candidate Dataset Registry (Pre-Acquisition)

| Dataset | Crops Covered | Capture Type | License Verification Status | Known Domain-Shift & Bias Risks |
| --- | --- | --- | --- | --- |
| **PlantVillage** | Maize, others (check Rice/Sorghum gaps) | Lab / uniform background | `PENDING_LICENSE_VERIFICATION_AND_APPROVAL` | Severe lab-to-field domain shift; uniform backgrounds cause models to overfit lighting/background and drop sharply on real farms. |
| **PlantDoc** | Multiple (verify Maize/Rice coverage) | Web-scraped real-world photos | `PENDING_LICENSE_VERIFICATION_AND_APPROVAL` | Noisy labels, varied camera quality, missing geolocation and agronomic confirmation metadata. |
| **CGIAR / IITA / FAO Open Research Datasets** | Potential Maize, Rice, Sorghum (region-specific) | Field research plots | `PENDING_LICENSE_VERIFICATION_AND_APPROVAL` | Must check dataset-specific access agreements, attribution rules, and crop/region coverage. |
| **GEOBAL Pilot Field Observations** | Maize, Rice, Sorghum (target) | Smartphone real-field capture | `NOT_YET_COLLECTED` (requires consent & SOP) | Requires standardized framing guide, GPS anonymization, and agronomist labeling before training. |

---

## 3. Required Dataset Provenance Schema

Every registered dataset version (`datasets` + `dataset_versions` tables) must document:

- `dataset_name`, `version_tag`, `source_url_or_origin`, `retrieved_date`
- `license_name`, `commercial_use_allowed`, `redistribution_allowed`, `attribution_text`, `verified_by`
- `crops_covered`, `class_taxonomy` (mapped to canonical `condition_code`)
- `capture_environment` (`LAB`, `GREENHOUSE`, `FIELD_CONTROLLED`, `FIELD_SMALLHOLDER`, `MIXED`)
- `geographic_regions` & `collection_seasons`
- `labeling_method` (`EXPERT_VERIFIED`, `PCR_OR_LAB_CONFIRMED`, `CROWD_LABELED`, `WEB_SCRAPED`)
- `manifest_hash_sha256` & `split_strategy` (`FARM_GROUPED`, `GEO_GROUPED`, `SESSION_GROUPED`)
- `known_limitations` & `excluded_samples_log`

---

## 4. Annotation Standard Operating Procedure (Phase 5+)

- Target dual-annotator review with certified agronomist adjudication on disagreements.
- Capture minimum metadata: crop species, suspected condition, confidence of annotator, growth stage, severity grade, image quality issue flags (blur, glare, occlusion, multi-leaf), and background type.
- Separate consented **training** photos from **research-restricted** farmer records.

---

## 5. Synthetic / Demo Data Governance

Any sample records seeded for UI development or demonstrations (e.g., demo farmer farms, fake NDVI series, example alerts) must:
- Carry `is_simulated = true` in the database.
- Never enter ML training, validation, or evaluation pipelines.
- Be clearly marked `SIMULATED` in dashboards and exported reports.
