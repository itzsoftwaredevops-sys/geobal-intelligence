# GEOBAL INTELLIGENCE — Phase 26 Scientific Scope & Taxonomy (`26A`)

**Taxonomy Version:** `0.1.0-proposed` (`ml/taxonomy.py`)
**Production Supported Classes:** `()` (empty — none validated)

## 1. Proposed Research Scope (`OD-ML-01`)

| Crop ID | Display Name | Status | Production Supported |
| --- | --- | --- | --- |
| `maize` | Maize (Proposed Research Scope) | `PROPOSED_RESEARCH` | `false` |
| `rice` | Rice (Proposed Research Scope) | `PROPOSED_RESEARCH` | `false` |
| `sorghum` | Sorghum (Proposed Research Scope) | `PROPOSED_RESEARCH` | `false` |

Disease proposals (`*_proposed_healthy`, `*_proposed_stress_a`) are **synthetic research placeholders only** — NOT validated agronomic disease mappings or treatment recommendations. No fictional scientific citations or pesticide advice are included.

## 2. Fail-Closed Enforcement

- Duplicate `crop_id` / `disease_id` and invalid identifier formats are rejected at construction time.
- Unknown crops resolve to `UNSUPPORTED`; unregistered labels resolve to `UNKNOWN` with `production_eligible=False`.
- Version mismatch triggers `ValueError` via `check_taxonomy_compatibility()`.
- Any attempt to mark a `PROPOSED_RESEARCH` crop or class as `production_supported=True` raises `ValueError`.
- `validate_production_readiness()` rejects missing, unapproved, version-mismatched, or synthetic (`is_synthetic=True`) pathologist validation evidence.
