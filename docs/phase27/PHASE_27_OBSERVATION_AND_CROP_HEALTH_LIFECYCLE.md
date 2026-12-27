# GEOBAL INTELLIGENCE — Observation & Crop-Health Lifecycle (`27E`)

## Enforced Trust Boundary & Flow

`Frontend -> GeobalApiClient -> Authorized FastAPI API -> RBAC/Ownership -> Upload Admission -> Pillow Image Validation (MAX_DIM_PX=8192) -> Storage Integrity (SHA-256) -> Atomic Redis Quotas -> Private CropVision Auth & Process Isolation -> Honest NOT_TRAINED / Safe Unavailable Response`.

- `classifyCropHealthState()` maps `NOT_TRAINED` → `ANALYSIS_UNAVAILABLE_NOT_TRAINED`, `429` → `RATE_LIMITED`, `503` → `SERVICE_UNAVAILABLE`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED` → `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, and `PREDICTED` → `SCREENING_RESULT_ONLY`.
- `GeobalApiClient` rejects direct browser base URLs targeting port `8001` or `/v1/infer` (`INT-07`).
- Stored-byte tampering causes `/analyze` to fail closed with `503 STORAGE_INTEGRITY_ERROR` without invoking inference (`test_phase27_product_workflows.py`).
- `CROPVISION_PRODUCTION_MODEL_STATUS = NOT_TRAINED` remains strictly preserved. Zero fabricated disease predictions or treatment prescriptions exist.
