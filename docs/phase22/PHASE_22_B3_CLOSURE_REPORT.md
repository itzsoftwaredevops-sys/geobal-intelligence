# PHASE 22 TRACK B3 — CLOSURE REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B3 — Pillow Security Advisory Disposition & `SEC-001` Owner Decision Preparation
**Date:** 2026-12-24
**Final Verdict:** **`B — CONDITIONALLY VERIFIED`** *(Upstream vulnerability remains unfixed; `SEC-001` awaits owner decision.)*

---

## A. Initial & Final Commit SHAs
- **Initial SHA (`origin/main`):** `04aa8e2b448016dc42eadf20775b77b36a38daf9`
- **Final Local Commit SHA:** Created immediately after this report (local-only, **not pushed**; see `git log -1`)

## B. Working Tree Status
- `main...origin/main [ahead 1]`, clean after local commit (**not pushed**).

## C. Exact Dependency Versions
- `services/api/requirements.lock` (`api.Dockerfile`, `worker.Dockerfile`): `pillow==13.0.0` (direct, SHA-256 hash-pinned)
- `services/cropvision/requirements.lock` (`cropvision.Dockerfile`): `pillow==13.0.0` (direct, SHA-256 hash-pinned)
- `ml/requirements-train.lock`: `pillow==13.0.0` (direct + transitive via `torchvision==0.29.2+cpu`, SHA-256 hash-pinned)
- `infrastructure/docker/requirements-geo.lock`: no Pillow dependency
- Local `.venv`: Python `3.14.5`, pip `26.3.1`, Pillow `13.0.0`

## D. Advisory Verification Evidence (`2026-12-24T14:09:00Z`)
- See [PHASE_22_B3_ADVISORY_REASSESSMENT.md](./PHASE_22_B3_ADVISORY_REASSESSMENT.md).
- `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`MEDIUM`, CVSS v4.0 `AV:L/AC:H/AT:P/PR:N/UI:P/VC:N/VI:N/VA:H`): **open, unfixed in any released version** (`<= 13.0.0`, `first_patched_version: null`).
- PyPI & GitHub Releases latest: `13.0.0` (`2026-10-16`). Upstream PR `#10641` (`f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`) merged `2026-11-27` into `main`, unreleased.

## E. Exposure Assessment
- See [PHASE_22_B3_PILLOW_USAGE_AND_DEPENDENCY_INVENTORY.md](./PHASE_22_B3_PILLOW_USAGE_AND_DEPENDENCY_INVENTORY.md) and [PHASE_22_B3_EXPOSURE_AND_MITIGATION_ASSESSMENT.md](./PHASE_22_B3_EXPOSURE_AND_MITIGATION_ASSESSMENT.md).
- Runtime PIL usage strictly confined to [media.py](../../services/api/app/services/media.py) and [quality.py](../../ml/inference/quality.py). Zero `PIL.ImageMath`, `ImageOps`, `ImageFilter`, or untrusted EXIF parsing. TIFF blocked by magic-byte allowlist before Pillow.
- Hardened in B3: `Image.DecompressionBombWarning` promoted to error in `media.py` & `quality.py`; CropVision `/v1/infer` returns HTTP `413` instead of truncating oversized uploads.

## F. Remediation Options
- See [PHASE_22_B3_REMEDIATION_OPTIONS.md](./PHASE_22_B3_REMEDIATION_OPTIONS.md): (1) Upgrade Pillow — `BLOCKED_UPSTREAM`; (2) Replace Pillow — `NOT RECOMMENDED`; (3) Narrow Temporary Containment — `IMPLEMENTED (NOT A FIX)`; (4) Time-Bounded Risk Acceptance — unsigned owner decision package only.

## G. Tests & Audit Results
- `ruff check services/api ml/inference/quality.py`: `All checks passed!` (`exit 0`) *(pre-existing unrelated `RUF100` in `ml/datasets/splitting.py:99` untouched)*
- `mypy services/api/app`: `Success: no issues found in 76 source files` (`exit 0`)
- `python scripts/security_audit.py`: `SECURITY_AUDIT_SCANNED_FILES=231 FINDINGS=0` (`exit 0`)
- `pytest services/api/tests/test_pillow_security_controls.py services/api/tests/test_observations_and_uploads.py -v`: **`9 passed, 1 warning in 4.69s`** (`exit 0`)
- Prior full `pytest services/api/tests -q`: `130 passed, 1 skipped, 1 failed, 1 warning` (only `max_upload_bytes=16384` vs `64×64` 32-bit TIFF in new test; fixed and re-verified passing in targeted run — combined `131` passing, `1` skipped locally, `0` failing; full suite not re-run a second time after the 2-line test edit)
- `pip-audit` local: **skipped** (`pip-audit` not installed in local `.venv`); CI Run `#34` (`51591942311`) executed pinned `pip-audit==2.10.1` across all 4 lockfiles showing unwaived `Found 1 known vulnerability in 1 package` (Pillow `GHSA-rr9w-vmjp-9cg9`).
- Frontend checks: skipped (zero frontend files modified).

## H. Remaining Vulnerabilities
- **`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`** in `pillow==13.0.0` (unfixed upstream; remains visible in unwaived CI `pip-audit` step).

## I. `SEC-001` Status
- **`PENDING_OWNER_DECISION`** (unsigned; updated technical evidence and next reassessment date `2027-01-23` in [OWNER_DECISION_REGISTER.md](../phase19/OWNER_DECISION_REGISTER.md)).

## J. All 16 Owner Decisions
- `SEC-001`, `INF-001`, `DR-001`–`DR-005`, `AI-001`–`AI-004`, `LEG-001`–`LEG-002`, `PILOT-001`–`PILOT-003`: **ALL `16` `PENDING_OWNER_DECISION`** (`0` approved).

## K. Pilot & GA Status
- **`PILOT = BLOCKED`** | **`CONTROLLED PILOT AUTHORIZATION = DENIED`** | **`v1.0.0 GA = NO-GO`**.

## L. Explicit Authorization Requirements
- Owner signature required to choose `SEC-001` Option 4 (time-bounded risk acceptance) OR hold deployments under Option 1 until Pillow ships a patched release.
- Separate owner approval required to push `main` to GitHub, create tags/releases, or deploy.

## M. Recommended Next Phase
- Push Phase 22 B3 for live CI verification (upon approval), then proceed to **Phase 22 Track B4 (`INF-001` — Storage Provider & Off-Host Backups)** or **B5 (`DR-004` — Redis Durability + Live `lindex` Peek Test)**.
