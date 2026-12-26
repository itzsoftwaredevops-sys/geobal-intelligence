# Phase 24A — Supply-Chain Security Gate Reconciliation

**Governance Reference:** `SEC-001` | **Historical CI Evidence:** Run `#46` (ID `51921320553`, commit `6bea09b1b12227093e5bf92f08b85fdbdd4b105e`)
**CI URL:** https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51921320553
**Local Scanner Check (`2026-12-26`):** `pip-audit` and `cyclonedx-bom` are **NOT installed** in `services/api/.venv` (`LOCAL_FRESH_PIP_AUDIT = NOT_VERIFIED`).

---

## 1. Four-Way Governance Separation (Mandatory)

| Category | Actual Status (`2026-12-26`) | Meaning |
| --- | --- | --- |
| **A. Unwaived Vulnerability Finding** | **`OPEN` (`1` finding: `pillow 13.0.0` `CVE-2026-137940`)** | Advisory step in CI explicitly surfaces the unfixed upstream CVE without hiding it. |
| **B. Required Filtered CI Gate** | **`PASS` (historical Run `#46`)** | Uses narrow `--ignore-vuln GHSA-rr9w-vmjp-9cg9` on the 3 Pillow lockfiles only; catches any *other* new CVE. |
| **C. Formal Owner Risk Acceptance** | **`NOT_AUTHORIZED`** | The CI `--ignore-vuln` flag is **NOT** owner risk acceptance. `SEC-001` Option A selected operational hold instead. |
| **D. Actual Vulnerability Remediation** | **`NOT_EXECUTED`** | `pillow==13.0.0` remains locked and installed; no stable patched release exists (`R2`). |

---

## 2. Run `#46` Supply-Chain Security Step Reconciliation (Historical Evidence)

| Step (`.github/workflows/ci.yml`) | Historical Result (Run `#46`) | Exact Scope / Exception | Coverage Limitations |
| --- | --- | --- | --- |
| **Unwaived advisory `pip-audit`** (`ci.yml:233-240`) | Executed (`continue-on-error`); exited `1` on API lock | **No ignores** — runs on all 4 lockfiles | Flagged `pillow 13.0.0 CVE-2026-137940` (stops at first failing lockfile under `bash -e`) |
| **Required filtered `pip-audit`** (`ci.yml:242-249`) | `PASS` | Ignores **only** `GHSA-rr9w-vmjp-9cg9` on `services/api`, `services/cropvision`, `ml`; **no ignore** on `geo` | `torch 2.16.0+cpu` and `torchvision 0.29.2+cpu` skipped (*"Dependency not found on PyPI and could not be audited"*) |
| **CropVision & Geo lock/import smoke** | `CROPVISION_IMPORTS_OK`; `GEO_IMPORTS_OK` | Hash-pinned `--require-hashes --no-deps`, Python `3.12.16` Linux | Runtime smoke only |
| **ML CPU lock & smoke** | `ML_CPU_SMOKE_OK` (`torch=2.16.0+cpu`, `torchvision=0.29.2+cpu`, `onnx=1.24.0`, `ort=1.32.0`, `sklearn=1.10.0`, `mlflow=3.19.0`, `pillow=13.0.0`) | CPU-only PyTorch wheel index | No training accuracy or dataset validation |
| **Hadolint (`3` Dockerfiles)** | `3/3 PASS` | `api`, `worker`, `cropvision` Dockerfiles | Static Dockerfile linting only |
| **Trivy (`3` images)** | `3/3 PASS` (`0` fixable `CRITICAL/HIGH`) | `geobal-api:ci`, `geobal-worker:ci`, `geobal-cropvision:ci` (`debian 12.15`) | Filters to **`CRITICAL,HIGH` fixable** only — does **not** report unfixed `MEDIUM` CVEs like `CVE-2026-137940` |
| **SBOM artifacts** | Uploaded (`geobal-supply-chain-sboms`, ID `17901581802`, `232,899` bytes, `sha256:905df161302d5d8e76f23b0f774d8c8b4b50bd4b03e4eff68a84df6cdbad7d6c`) | 4 Python CycloneDX 1.6 SBOMs + 3 Trivy container CycloneDX SBOMs | Expires `2027-01-25T08:26:56Z`; not downloaded locally in Phase 24A |

---

## 3. Existing CI Exception Observation & Local Constraints

- **Exception Scope:** Narrowly scoped to `--ignore-vuln GHSA-rr9w-vmjp-9cg9` only. **Not modified, expanded, or removed in Phase 24A.**
- **Minor Unwaived-Step Observation (for future CI improvement proposal only):** Because the advisory step uses `bash -e` sequentially across 4 commands, when `services/api/requirements.lock` exits `1` on Pillow, the remaining 3 lockfiles are not printed inside that unwaived step (they are still audited in the subsequent required filtered step).
- **Zero-Vulnerability Claims Prohibited:** Do **not** claim "zero known vulnerabilities" from the passing filtered gate or Trivy fixable `CRITICAL/HIGH` scan.
- **Fresh Local Audit:** `NOT_VERIFIED` — `pip-audit` is not installed in the constrained local Windows environment (`2.872 GiB` free), and installing tools is prohibited in Phase 24A.
