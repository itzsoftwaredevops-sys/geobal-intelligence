# Phase 24A — Remediation Execution & Monitoring Plan

**Governance Reference:** `SEC-001` | **Current Release State:** **`R2 — PATCH MERGED, NO VERIFIED STABLE RELEASE`**
**Plan Date (UTC):** `2026-12-26`
**Execution Status:** **Planning only — NO stage, schedule, automation, or dependency change is executed or authorized.**

---

## 1. Primary Plan Under `R2` — Zero-Cost Upstream Monitoring Plan

No background monitoring services, scheduled jobs, webhooks, or subscriptions are created in Phase 24A.

- **Authoritative Sources to Check:**
  1. `https://github.com/advisories/GHSA-rr9w-vmjp-9cg9` (`first_patched_version`, `severity`, `withdrawn_at`)
  2. `https://api.osv.dev/v1/vulns/GHSA-rr9w-vmjp-9cg9` (`affected[].ranges[].events` for `fixed` event, `modified`)
  3. `https://pypi.org/pypi/pillow/json` (new stable release `>13.0.0`, `yanked`, `requires_python`, wheel availability)
  4. `https://github.com/python-pillow/Pillow/releases` (release notes confirming PR `#10641` / `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` / `CVE-2026-137940`)
  5. `https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2026-137940` (transition from `Awaiting Analysis`)
- **Suggested Review Cadence:** Monthly on the 1st business day (aligns with [PILLOW_ADVISORY_MONITORING_RUNBOOK.md](../../phase22/PILLOW_ADVISORY_MONITORING_RUNBOOK.md); additionally recommended right after Pillow's typical early-January quarterly release window, e.g., `2027-01-04` and `2027-01-23`), plus before any pilot/GA gate.
- **Review Triggers:** Any of the 10 reassessment triggers listed in [PHASE_24A_RESIDUAL_RISK_REGISTER.md](./PHASE_24A_RESIDUAL_RISK_REGISTER.md).
- **Accountable Role:** Security / DevSecOps Lead (Project Owner approves state changes).
- **Evidence Recording Procedure:** Record UTC timestamp, source URLs, exact release/version string, and classification (`R1`–`R6`) in a dated security review note without modifying historical Phase 24A records.
- **Patch-Adoption Decision Criteria (Transition `R2 → R1`):** All four must hold simultaneously: (1) non-prerelease, non-yanked release `>13.0.0` on PyPI, (2) matching GitHub tag/release notes referencing PR `#10641` / `CVE-2026-137940`, (3) `cp312` manylinux `x86_64` & `cp314` Windows wheels available, and (4) GHSA/OSV updated or release source verified to contain commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`.

---

## 2. Future 16-Stage Patch Adoption Plan (Dormant Until `R1` + Owner Auth)

Every stage below is currently **`NOT_AUTHORIZED`**:

| Stage | Activity | Gate / Verification |
| --- | --- | --- |
| 1 | Exact version and authoritative patch verification | Confirm `R1` criteria above on PyPI + GitHub + GHSA/OSV |
| 2 | Explicit Project Owner Phase 24A.1 implementation authorization | Written scope, exact version, files, and budget ceiling |
| 3 | Controlled dependency update in authorized manifests | Update `pyproject.toml` / `requirements*.txt` only if needed (`>=13.x.y,<14.0.0`) |
| 4 | Reproducible lockfile regeneration and SHA-256 hash pinning | Regenerate `api`, `cropvision`, and `ml` locks on Python `3.12` Linux |
| 5 | Dependency compatibility and import checks | Verify `fastapi`, `torch`, `torchvision`, `onnxruntime`, `CropVision` imports |
| 6 | Existing image-processing regression tests | Run `test_pillow_security_controls.py` & `test_observations_and_uploads.py` |
| 7 | Separately authorized additional security tests | Optional `quality.py` parity & `cropvision` auth tests if approved |
| 8 | Backend Ruff, MyPy, `security_audit.py`, and full pytest | Explicit `--config-file pyproject.toml` + `--no-incremental` |
| 9 | CropVision and ML CPU compatibility verification | `CROPVISION_IMPORTS_OK` + `ML_CPU_SMOKE_OK` |
| 10 | Unwaived dependency vulnerability audit | Remove `--ignore-vuln GHSA-rr9w-vmjp-9cg9`; require `0` known CVEs on all 4 locks |
| 11 | Container and SBOM verification (where authorized) | Hadolint `3/3`, Trivy `3/3`, regenerated CycloneDX 1.6 SBOMs |
| 12 | Scoped local remediation commit | Explicit paths only (`security(pillow): ...`) |
| 13 | Separate exact-commit GitHub push authorization | Never bundled into Phase 24A.1 local auth |
| 14 | Exact-commit remote CI verification | All `6/6` required jobs `SUCCESS` on exact SHA |
| 15 | Independent security evidence review | Reconcile unwaived audit, Trivy, SBOM, and tests |
| 16 | Separate owner decision concerning `SEC-001` operational hold | Explicit decision; hold stays `ACTIVE` until signed off |

- **Rollback Strategy (if any stage 3–14 fails):** Revert the Phase 24A.1 lockfile/manifest commit, retain `pillow==13.0.0` with existing compensating controls, and keep `SECURITY_OPERATIONAL_HOLD = ACTIVE`.
- **Resource & Cost Assessment:** Python `3.12` Linux lockfile regeneration and full builds must execute on CI runners (not local `2.872 GiB` Windows disk); incremental spend = `COST_NOT_VERIFIED` beyond public GitHub runner eligibility.
