# Pillow Advisory Monitoring Runbook (Zero-Cost)

**Project:** GEOBAL INTELLIGENCE
**Date:** 2026-12-24
**Scope:** Manual/CI-assisted monitoring for `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`) without paid services or unauthorized external schedules.

---

## 1. Monthly Review Cadence

Perform on the **1st business day of each month** (next due: **`2027-01-23`** / 30 days from Phase 22 B3) and before any pilot/beta/GA release gate:

1. Record exact locked Pillow versions in:
   - `services/api/requirements.lock`
   - `services/cropvision/requirements.lock`
   - `ml/requirements-train.lock`
2. Check authoritative upstream sources:
   - `https://api.osv.dev/v1/vulns/GHSA-rr9w-vmjp-9cg9` (inspect `affected[].ranges[].events` for any `fixed` event and check `modified` timestamp)
   - `https://github.com/advisories/GHSA-rr9w-vmjp-9cg9` (check `first_patched_version` and `severity`)
   - `https://pypi.org/pypi/pillow/json` (check latest version > `13.0.0`)
   - `https://github.com/python-pillow/Pillow/releases` (confirm PR `#10641` / commit `f1d7ae17` is listed in release notes)
3. Inspect the latest GitHub Actions `Supply-Chain Security` job log:
   - Confirm the **unwaived advisory** `pip-audit` step remains visible (never hidden or silenced).
   - Confirm the **required gated** `pip-audit` step ignores **only** `GHSA-rr9w-vmjp-9cg9` and still reports `0` new/fixable findings across all 4 lockfiles.
4. Record the review outcome (`STILL_UNFIXED`, `NEW_ADVISORY`, or `PATCH_AVAILABLE`) in the active phase security log and `SEC-001` record.

## 2. Upgrade Procedure When a Patched Release Ships

1. Confirm the release notes explicitly include PR `#10641` / `CVE-2026-137940` fix.
2. Regenerate SHA-256 hash-pinned locks for all 3 Pillow-containing environments (`services/api`, `services/cropvision`, `ml`) on Python 3.12 Linux CI (avoiding bloated local installs).
3. Remove `--ignore-vuln GHSA-rr9w-vmjp-9cg9` from `.github/workflows/ci.yml`.
4. Run full compatibility & regression suite: Ruff, MyPy, `security_audit.py`, `test_pillow_security_controls.py`, `test_observations_and_uploads.py`, full backend pytest, CropVision/ML CPU smoke tests, Hadolint, Trivy, and CycloneDX 1.6 SBOM regeneration.
5. Update `docs/phase19/OWNER_DECISION_REGISTER.md` (`SEC-001`), `V1_GO_NO_GO_CHECKLIST.md`, and `CHANGELOG.md`.

## 3. Prohibited Actions

- Never add a broad `pip-audit` ignore flag or hide the unwaived advisory output.
- Never deploy with a newly discovered exploit or second advisory without immediately triggering owner re-review.
- Do not enable paid monitoring SaaS or unapproved scheduled external webhooks.
