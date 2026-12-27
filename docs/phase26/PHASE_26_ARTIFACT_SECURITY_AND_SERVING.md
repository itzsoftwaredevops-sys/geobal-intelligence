# GEOBAL INTELLIGENCE — Phase 26 Artifact Security & Serving (`26G` / `26H`)

**Implementation:** `ml/artifacts.py`, `ml/inference/engine.py`
**Authenticity Note:** `SHA256_INTEGRITY_ONLY_NOT_PUBLISHER_AUTHENTICITY`

## 1. Model Artifact Manifest & Verification

`ModelArtifactManifest` records 19 metadata fields covering `artifact_id`, `architecture_id`, `model_version`, `artifact_format`, `artifact_relative_path`, `artifact_size_bytes`, `artifact_sha256`, `trusted_manifest_ref`, `dataset_version`, `dataset_provenance_status`, `taxonomy_version`, `training_config_id`, `training_run_id`, `evaluation_run_id`, `evaluation_evidence_class`, `runtime_compatibility`, `is_synthetic`, `promotion_status`, `review_status`, plus optional `hmac_signature_hex`.

`validate_and_verify_artifact()` enforces:
- Bounded manifest size (`64 KiB` default) and bounded artifact size (`50 MiB` default).
- Allowlisted formats only (`onnx`, `synthetic_linear_json`); forbidden extensions (`.pkl`, `.pck`, `.pt`, `.pth`, `.joblib`, `.dill`, `.bin`) rejected.
- Zero remote URLs, zero path traversal, zero symlink escapes outside `trusted_root`.
- Chunked SHA-256 verification with constant-time `hmac.compare_digest` against the trusted expected digest and optional HMAC signature check.
- Architecture and taxonomy version compatibility checks.
- Fail-closed rejection of `is_synthetic=True` artifacts when `allow_synthetic_for_test=False`.

`OnnxRuntimeInferenceBackend.verify_artifact_integrity()` is upgraded to bounded chunked SHA-256 reading and `hmac.compare_digest`.

## 2. Cryptographic Signing & Capacity Caveats

- SHA-256 digest matching proves integrity against a trusted reference, **not** independent publisher authenticity. Asymmetric artifact signing / PKI key management remains deferred to a future authorized phase.
- `run_synthetic_cpu_benchmark()` measures bounded wall-clock preprocessing + SHA-256 latency and `tracemalloc` peak Python memory on a synthetic `128x128` PNG only; it explicitly excludes neural model forward pass and network I/O and **must not** be used for production capacity, SLO, SLA, or quota sizing.
- All existing API Redis Lua quotas, CropVision service auth, credential rotation, pre-body auth, bounded concurrency, process isolation, upload admission, and storage integrity safeguards remain intact.
