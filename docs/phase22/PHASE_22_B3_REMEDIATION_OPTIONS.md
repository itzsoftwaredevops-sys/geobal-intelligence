# PHASE 22 TRACK B3 — REMEDIATION OPTIONS ANALYSIS

**Project:** GEOBAL INTELLIGENCE
**Date:** 2026-12-24
**Advisory:** `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`, **UNFIXED UPSTREAM**)
**Governance Rule:** Owner approval required for `SEC-001`. Engineering does **not** self-approve risk acceptance.

---

## Option 1 — Upgrade Pillow (`BLOCKED_UPSTREAM`)

- **Patched PyPI release available?** **No.** Latest release on PyPI & GitHub is `13.0.0` (`2026-10-16`). Upstream PR `#10641` (`f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`) merged `2026-11-27` into `main` but has **not** shipped in any release.
- **Compatibility once released:** Monitor for `13.0.1` or `13.1.0` (or `14.x`). Verify Python `3.12`/`3.14` wheel availability, `torchvision==0.29.2+cpu` constraints, SHA-256 lock regeneration across 3 lockfiles (`api`, `cropvision`, `ml-train`), full pytest, CropVision/ML CI smoke tests, and removal of the single-ID `pip-audit` exception.
- **Do NOT install from an unpinned Git commit** in production lockfiles (breaks hash-pinned PyPI supply-chain assurance).

## Option 2 — Replace Pillow (`NOT RECOMMENDED`)

- Evaluated maintaining image decoding/normalization/EXIF stripping without Pillow (e.g., `opencv-python-headless`, `imageio`, `pyvips`/libvips, or raw C codecs).
- **Assessment:** High engineering and regression risk; `torchvision` in `ml/requirements-train.lock` transitively depends on Pillow anyway; `pyvips` introduces heavy native C libraries into minimal slim containers; `opencv-python-headless` expands binary surface and changes JPEG/WebP decoding behavior without eliminating native C codec CVEs.
- **Conclusion:** Replacing Pillow merely to turn `pip-audit` green would add unjustified supply-chain and maintenance risk.

## Option 3 — Narrow Temporary Containment (`IMPLEMENTED — NOT A FIX`)

- Current controls block `PIL.ImageMath` (zero usage + static audit rule + pytest) and block TIFF prior to Pillow decode (JPEG/PNG/WebP magic-byte allowlist), reinforced in B3 with `DecompressionBombWarning`-as-error and CropVision `413` enforcement.
- **Limitation:** Containment reduces exposure and blocks the documented exploit path, but does **not** remediate `pillow==13.0.0` or make the package vulnerability-free.

## Option 4 — Time-Bounded Temporary Risk Acceptance (`OWNER DECISION PACKAGE — UNSIGNED`)

- **Advisory & versions:** `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0` in `services/api/requirements.lock`, `services/cropvision/requirements.lock`, `ml/requirements-train.lock`).
- **Technical exposure:** Documented `DIV_I`/`MOD_I` TIFF exploit path unreachable; residual risk is **MODERATE / RESIDUAL** while an unfixed package remains installed.
- **Operational consequence if NOT accepted:** Controlled pilot & staging deployment remain hard-blocked (`SEC-001` Gate 1) until upstream publishes a patched Pillow release.
- **Monitoring requirement:** Monthly OSV/PyPI check per [PILLOW_ADVISORY_MONITORING_RUNBOOK.md](./PILLOW_ADVISORY_MONITORING_RUNBOOK.md), keeping unwaived `pip-audit` output visible on every CI run.
- **Recommended reassessment date:** **30 days from review (`2027-01-23`)**, auto-expiring **90 days from any owner signature**.
- **Automatic withdrawal triggers:** (1) Patched Pillow release published; (2) Active exploit / public PoC beyond documented `ImageMath` case; (3) Any change to upload allowlist/magic-byte validation; (4) Any new `PIL.ImageMath`, TIFF, or untrusted metadata parser usage; (5) New advisory on `pillow==13.0.0`.

## Recommendation (Non-Binding)

Select **Option 4 (Time-Bounded Risk Acceptance for Controlled Pilot ONLY, backed by Option 3 containment)** **if** the owner prioritizes pilot readiness before the next Pillow release, **or** hold deployments under **Option 1** until upstream ships a release containing PR `#10641`. **Either way, `SEC-001` remains `PENDING_OWNER_DECISION` until signed by the project owner.**
