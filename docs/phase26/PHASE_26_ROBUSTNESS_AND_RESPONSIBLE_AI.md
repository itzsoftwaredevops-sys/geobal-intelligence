# GEOBAL INTELLIGENCE — Phase 26 Robustness & Responsible AI (`26F`)

**Implementation:** `ml/evaluation/calibration.py`
**Classification:** `synthetic_robustness_only = True`, `field_validated = False`

## 1. Preserved Image & Security Controls (Phase 24A.2.1)

- `MAX_DIM_PX = 8192` enforced before pixel decode/conversion.
- Strict magic-byte format allowlist (`JPEG`, `PNG`, `WEBP`) with magic-byte-to-decoded-format consistency check.
- Animated GIFs rejected as `UNSUPPORTED_IMAGE_FORMAT`; corrupt bytes rejected as `UNREADABLE_IMAGE`; oversized dimensions rejected as `IMAGE_TOO_LARGE`.
- Pillow `PIL.ImageMath` remains banned repository-wide and enforced by `scripts/security_audit.py`.

## 2. Synthetic Robustness & Subgroup Contracts

- `evaluate_synthetic_robustness()` deterministically exercises valid JPEG/PNG/WebP, low-quality JPEG compression, Gaussian blur, dark/bright lighting, tiny resolution, corrupt bytes, spoofed magic header, truncated PNG, animated GIF, and oversized dimension inputs.
- `evaluate_subgroups()` computes per-subgroup counts and marks any group below `min_samples_per_group` as `INSUFFICIENT_SAMPLES` (metrics omitted as `None`). Evaluated groups are tagged `EVALUATED_SYNTHETIC_ONLY`.
- Fictional subgroup labels (`syn-bright`, `syn-dark`, `syn-dev-*`, `syn-region-*`) do **NOT** establish real-world fairness, demographic equity, or agronomic robustness.
