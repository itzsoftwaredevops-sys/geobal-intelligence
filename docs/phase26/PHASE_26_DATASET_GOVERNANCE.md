# GEOBAL INTELLIGENCE — Phase 26 Dataset Governance (`26B` / `26C`)

**Implementation:** `ml/datasets/governance.py`, `ml/datasets/splitting.py`
**Phase 26 Dataset Policy:** `AUTHORIZED_SYNTHETIC_ONLY` (`OD-ML-02`, `OD-ML-03`)
**Near-Duplicate Detection:** `NOT_IMPLEMENTED_EXACT_SHA256_ONLY`

## 1. Manifest Contract & Rejection Rules

Every `DatasetRecord` records `record_id`, `relative_path`, `content_sha256`, `size_bytes`, `image_format`, `source_classification`, `provenance_ref`, `authorization_status`, `licensing_status`, `consent_status`, `annotation_status`, `proposed_crop_label`, `proposed_disease_label`, `source_group`, `geo_group`, `temporal_group`, `capture_metadata_class`, `partition`, `quality_status`, `is_synthetic`, and bounded `metadata` (max `32 KiB`).

`validate_dataset_manifest()` rejects:
- Missing provenance or unverified/rejected authorization status.
- Non-synthetic or real participant records when `allow_real_data=False`.
- Invalid 64-char SHA-256 digests, duplicate `record_id`, empty datasets, or size/digest mismatches against disk files.
- Formats outside `JPEG`, `PNG`, `WEBP` or magic-byte mismatches.
- External URLs (`http://`, `https://`, `ftp://`, `file://`, `s3://`, `gs://`, `az://`), path traversal (`..`), absolute paths, backslashes, or symlinks escaping the dataset root.

## 2. Leakage Prevention & Annotation Review

- `SplitManifest.assert_zero_leakage()` checks `group_id`, exact `content_sha256`, `source_group`, `temporal_group`, and `geo_group` overlap across `train`/`val`/`independent_test`.
- `validate_partition_integrity()` rejects conflicting explicit partitions and missing required group metadata.
- `assert_calibration_excludes_test()` blocks held-out test partition leakage into calibration or threshold tuning.
- `compute_synthetic_inter_annotator_agreement()` calculates pairwise raw agreement and Cohen's kappa flagged `synthetic_only=True`, `expert_validated=False`, requiring adjudication on disagreements.

## 3. Residual Limitations

- Only **exact** SHA-256 duplicate matching is implemented; perceptual/near-duplicate image hashing requires a future authorized dependency and review.
- No real farmer images, GPS coordinates, consent forms, or external dataset licenses were collected or reviewed.
