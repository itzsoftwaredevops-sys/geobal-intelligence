# Phase 24A — Compensating Control Verification

**Governance Reference:** `SEC-001` | **Verification Date (UTC):** `2026-12-26`
**Focused Test Run Executed (Phase 24A, Python `3.14.5`, Windows):**
`pytest -v tests/test_pillow_security_controls.py tests/test_observations_and_uploads.py tests/test_storage_logging_and_health_remediation.py tests/test_rbac_and_idor.py` → **`28 passed, 1 warning in 25.03s`** (exit `0`).

> **Note:** No new tests were created and no existing fixtures or controls were modified in Phase 24A. Full backend `pytest` results are recorded separately in [PHASE_24A_VERIFICATION_REPORT.md](./PHASE_24A_VERIFICATION_REPORT.md).

---

## 1. Compensating Control Verification Matrix

| # | Control Name | Implementation Location | Protected Entry Point(s) | Existing Regression Test(s) | Observed Result (`2026-12-26`) | Gaps / Limitations | Control Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **JPEG/PNG/WebP format allowlist & TIFF block pre-Pillow** | `services/api/app/services/media.py:36-44,60-65`; `ml/inference/quality.py:21-27,66-73` | API upload, `quality.py`, CropVision `/v1/infer` | `test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision`; `test_reject_unsupported_formats_and_malformed_payloads` | `PASSED` | Synthetic TIFF/SVG/GIF/BMP payloads only | **`VERIFIED_BY_EXISTING_TEST`** |
| 2 | **Magic-byte & decoded format validation** | `media.py:71-76,97-102`; `quality.py:79-86` | API upload, `quality.py`, CropVision | `test_reject_decompression_bomb_warning_and_error_and_format_mismatch` | `PASSED` | `quality.py` checks allowlists independently; does **not** enforce magic-byte-to-decoded-format MIME equality | **`PARTIALLY_VERIFIED`** |
| 3 | **Upload size enforcement (`413`)** | `crop_health.py:296`; `media.py:54-58`; `services/cropvision/app/main.py:60-65` | API upload (`max_upload_bytes`), CropVision (`10 MiB`) | `test_observations_idempotency_secure_upload_exif_strip_and_not_trained`; `test_cropvision_rejects_oversized_upload_with_413` | `PASSED` | Bounded read (`+1` byte) prevents unbounded RAM allocation; reverse-proxy body limits not live | **`VERIFIED_BY_EXISTING_TEST`** |
| 4 | **Dimension & pixel count limits** | `media.py:13,15-16,77-94`; `quality.py:11,87-95` | API upload (`32..8192 px`, `<=25M px`), `quality.py` (`<=25M px`) | `test_reject_dimension_and_pixel_limit_violations` | `PASSED` (mocked large dims) | `quality.py` lacks explicit `MAX_DIM_PX = 8192` guard | **`PARTIALLY_VERIFIED`** |
| 5 | **Decompression bomb warning-as-error** | `media.py:68-69,125-126`; `quality.py:76-77,108-109` | API upload, `quality.py`, CropVision | `test_reject_decompression_bomb_warning_and_error_and_format_mismatch` | `PASSED` (mocked warning & error) | Simulated via `unittest.mock.patch`, not a real bomb image | **`VERIFIED_BY_EXISTING_TEST`** |
| 6 | **Malformed image rejection** | `media.py:121-131`; `quality.py:105-116` | API upload, `quality.py`, CropVision | `test_reject_unsupported_formats_and_malformed_payloads` | `PASSED` | Covers truncated JPEG/PNG/WebP headers; cannot cover arbitrary decoder fuzzing | **`VERIFIED_BY_EXISTING_TEST`** |
| 7 | **EXIF/GPS/XMP/polyglot stripping via pure pixel re-encode** | `media.py:104-119` | API upload | `test_observations_idempotency_secure_upload_exif_strip_and_not_trained` | `PASSED` (zero EXIF verified) | Re-encodes to `RGB`/`RGBA` only (never mode `I`); PNG alpha path not separately fuzzed | **`VERIFIED_BY_EXISTING_TEST`** |
| 8 | **Zero `PIL.ImageMath` usage enforcement** | `scripts/security_audit.py:21-24` (`PY_PIL_IMAGEMATH`) | Repository Python source tree | `test_no_pil_imagemath_usage_in_repository`; `test_security_audit_detects_prohibited_imagemath_pattern` | `PASSED` | Regex-based check (does not inspect dynamic `importlib` or compiled C extensions) | **`VERIFIED_BY_EXISTING_TEST`** |
| 9 | **Error sanitization & reject-before-storage-write** | `media.py:51-131`; `crop_health.py:320-322` | API upload | `test_validation_rejects_before_storage_write_and_error_hides_secrets`; `test_storage_logging_and_health_remediation.py` (`18/18`) | `PASSED` | Storage `put_bytes` spy confirmed uncalled on rejected TIFF; no path/secret leaked | **`VERIFIED_BY_EXISTING_TEST`** |
| 10 | **Authentication, MFA, RBAC & cross-tenant isolation** | `crop_health.py:280-285,379-400` | API upload & presigned URL endpoints | `test_cross_tenant_idor_returns_404_and_mfa_gate_enforced`; `test_observations_idempotency_secure_upload_exif_strip_and_not_trained` | `PASSED` | **CropVision `/v1/infer` has no built-in route auth/rate limit** — relies on unverified deployment isolation | **`PARTIALLY_VERIFIED`** |
| 11 | **Unwaived vulnerability advisory visibility** | `.github/workflows/ci.yml:233-240` | CI Supply-Chain Security job | Historical Run `#46` (`51921320553`) unwaived step | `VERIFIED_HISTORICALLY` (not re-run locally) | `pip-audit` not installed locally (`NOT_VERIFIED` locally) | **`VERIFIED_BY_STATIC_INSPECTION_ONLY`** |

---

## 2. Proposed Future Regression Tests (Not Created in Phase 24A)

Requires separate owner authorization (e.g., Phase 24A defensive hardening task):

1. `quality.py` test confirming explicit `MAX_DIM_PX` rejection and magic-byte-to-decoded-format mismatch rejection (after implementing parity guards in `quality.py`).
2. `services/cropvision` internal-auth / gateway header enforcement test (if service-level authentication is added beyond network isolation).
3. Dynamic-import / alias evasion check enhancement in `scripts/security_audit.py` for `ImageMath` (e.g., `getattr` / `importlib`).
