# Decision Package — `SEC-001`: Pillow Security Advisory Disposition

**Authoritative Register:** [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)
**Phase:** 22 Track B9 — Workstream B9.2
**Date:** `2026-12-25`

---

## 1. Decision Statement
Determine the official disposition for unfixed upstream Pillow vulnerability **`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`** in `pillow==13.0.0` before any staging, pilot, or production deployment may proceed.

## 2. Current State
- **Authoritative Status:** **`PENDING_OWNER_DECISION`** *(unsigned — no risk acceptance granted)*.
- **Readiness Classification:** `READY_FOR_OWNER_REVIEW` *(review readiness ≠ approval)*.
- **Vulnerability status:** **OPEN / UNFIXED** in released `pillow==13.0.0`. Zero `pip-audit` or Trivy findings are suppressed.

## 3. Evidence (`LOCAL_VERIFIED` + `EXTERNAL_DOCUMENTED`, `2026-12-25`)
1. **Advisory facts:** `CWE-190` integer overflow / hardware exception (`SIGFPE` DoS) in `PIL.ImageMath` (`DIV_I` and `MOD_I` operators in `src/_imagingmath.c`) when signed 32-bit `INT32_MIN` (`-2147483648`) is divided/modulated by `-1` — typically reachable via a crafted mode-`I` TIFF input passed to `ImageMath`. Upstream PR `#10641` merged `2026-11-27` (unreleased as of prior `2026-12-24` PyPI check; live tracker feeds continue listing `<= 13.0.0` affected).
2. **Exact lockfile pins verified (`2026-12-25`):**
   - `services/api/requirements.lock:413` → `pillow==13.0.0` (SHA-256 hash-pinned)
   - `services/cropvision/requirements.lock:34` → `pillow==13.0.0` (SHA-256 hash-pinned)
   - `ml/requirements-train.lock:1622` → `pillow==13.0.0` (SHA-256 hash-pinned)
   - `infrastructure/docker/requirements-geo.lock` → absent
3. **Actual PIL usage & attack-path audit:**
   - Runtime PIL code is strictly confined to [media.py](../../services/api/app/services/media.py) and [quality.py](../../ml/inference/quality.py).
   - **Format allowlist:** Magic bytes strictly permit `JPEG`, `PNG`, and `WEBP` only — **TIFF is blocked before Pillow opens bytes**.
   - **Bomb & pixel limits:** `Image.MAX_IMAGE_PIXELS = 25_000_000`, `32–8192px`, `10 MiB` upload cap (`413` enforced in both API and CropVision `/v1/infer`), `Image.DecompressionBombWarning` promoted to error.
   - **EXIF handling:** `media.py` copies raw decoded pixels via `Image.frombytes`, stripping EXIF, GPS, XMP, and polyglots.
   - **`ImageMath` exposure:** **`0` occurrences** across repository (`PY_PIL_IMAGEMATH` rule in `scripts/security_audit.py` + `test_no_pil_imagemath_usage_in_repository`).
   - **Remaining uncertainty:** Undiscovered decoder flaws in `pillow==13.0.0` cannot be ruled out while upstream remains unpatched; local `pip-audit` is not installed (historical CI Run `#34` reported unwaived `Found 1 known vulnerability in 1 package`).

## 4. Missing Evidence
- Published patched Pillow release (`>13.0.0`) on PyPI / GitHub Releases.
- Fresh CI `pip-audit` + Trivy scan on current `HEAD` (`3cabd51`+).
- Legal/insurer confirmation if temporary risk acceptance requires formal sign-off (`LEG-001`).

## 5. Options & 7-Dimension Evaluation

| Option | Security Impact | Functional Impact | Operational Complexity | Maintenance Implications | Residual Risk | Conditions | Reversibility |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A — Temporary Time-Bounded Risk Acceptance** | Keeps known DoS advisory present; relies on documented containment (NOT a fix) | Zero disruption to uploads/quality gate | Low | Monthly OSV/PyPI check (`2027-01-23`), 90d auto-expiry | **Moderate / Residual** | Signed record, unwaived CI audit, auto-invalidate on patch/exploit | High (revoke immediately) |
| **B — Remove / Isolate Pillow** | Eliminates Pillow from API/CropVision runtime (requires alternative decoder, e.g., `libvips`/OpenCV) | High rewrite/regression risk for EXIF strip & quality gate | High | New C-library supply-chain surface to monitor | Unknown (new library CVEs) | Full security/QA regression & container rebuild | Medium (refactor revert) |
| **C — Apply Upstream Patch (Reviewed Backport)** | Addresses `INT32_MIN / -1` if cherry-picked cleanly | Potential ABI/build mismatch vs PyPI wheels | Very High | Unofficial forked wheel maintenance, hash/SBOM burden | Moderate (fork drift) | Reproducible source build, SBOM update, security review | Medium (revert to PyPI) |
| **D — Wait for Supported Fixed Release (Hold Deployments)** | Zero exposure in deployed prod/pilot until patched | **Blocks** staging/pilot image deployment | Low | Periodic PyPI monitoring until release | Zero prod exposure (delayed schedule) | Keep `PILOT = BLOCKED` until patched release passes CI | High |

## 6. Benefits
- **Option A** unblocks controlled-pilot engineering progression once other gates close while keeping vulnerability visibility transparent.
- **Option D** eliminates any deployed exposure to unfixed `pillow==13.0.0`.

## 7. Risks
- **Do NOT claim mitigations "fix" `CVE-2026-137940`.**
- Accepting Option A without auto-expiration risks normalizing unpatched dependencies.
- Waiting under Option D delays pilot validation indefinitely if upstream release slips.

## 8. Costs / Resource Categories *(No Fabricated Prices)*
- **Option A / D:** Internal security-monitoring engineering hours only.
- **Option B / C:** Substantial engineering, QA, and container-supply-chain maintenance effort (*unquoted*).

## 9. Dependencies
- Upstream for `PILOT-003` (Gate 1); interacts with `LEG-001` (proportionate security controls) and `DR-005` (security owner).

## 10. Reversibility
High for **A** and **D**; medium for **B** and **C** (dependency/refactor rollback).

## 11. Recommended Option *(Advisory Only — NOT Approved)*
**Option A** (strictly **time-bounded** temporary acceptance for controlled pilot only, `30`-day reassessment / `90`-day expiry, auto-invalidated upon official Pillow release) **OR** **Option D** if owner prefers zero unpatched runtime dependencies. **Options B and C are NOT recommended** because the vulnerable `ImageMath` + mode-`I` TIFF vector is completely unreachable under current controls.

## 12. Conditions
- Zero `PIL.ImageMath` usage enforced by CI static audit.
- Strict `JPEG`/`PNG`/`WEBP` allowlist, TIFF blocked pre-Pillow, `25 MP` & `10 MiB` caps preserved.
- `pip-audit` / Trivy continue reporting `GHSA-rr9w-vmjp-9cg9` unwaived in CI logs.
- Immediate lockfile bump + SBOM regeneration + CI rerun once official patched Pillow ships.

## 13. Owner Approval Field
`OWNER SIGNATURE / SELECTED OPTION (A / B / C / D): _______________________ (PENDING / UNSIGNED)`

## 14. Decision Date Field
`DECISION DATE: PENDING — NOT YET DECIDED`

## 15. Decision Evidence Reference
- [PHASE_22_B3_CLOSURE_REPORT.md](./PHASE_22_B3_CLOSURE_REPORT.md), [PILLOW_ADVISORY_MONITORING_RUNBOOK.md](./PILLOW_ADVISORY_MONITORING_RUNBOOK.md), [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md).
- **Decision Status:** **`PENDING_OWNER_DECISION`**
