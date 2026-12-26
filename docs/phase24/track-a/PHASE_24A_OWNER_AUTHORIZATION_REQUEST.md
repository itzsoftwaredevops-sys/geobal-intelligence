# Phase 24A — Owner Authorization Request (`CASE B`)

**Case Classification:** **`CASE B — NO VERIFIED STABLE PATCHED RELEASE`** (`PATCH_AVAILABILITY = R2`)
**Governance Reference:** `SEC-001` | **Status:** **`PROPOSED_NOT_AUTHORIZED`** (Prepared for Project Owner review; **not** self-approved)
**Date (UTC):** `2026-12-26`

---

## 1. Current Authoritative Situation

- **Advisory:** `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9` (`CWE-190`, CVSS v4.0 `5.7 MEDIUM` / v3.1 `4.7 MEDIUM`, availability `HIGH`) remains **published and unpatched in released Pillow `13.0.0`**.
- **Upstream Status (`R2`):** Fix PR `#10641` (commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`) was merged `2026-11-27` into `main` (`13.1.0.dev0`), **but no `13.1.0` or `13.0.1` stable release or prerelease exists** on PyPI or GitHub Releases as of `2026-12-26`.
- **Verified Compensating Controls:** Zero `PIL.ImageMath` usage, TIFF rejected pre-Pillow, `JPEG`/`PNG`/`WEBP` allowlist, bounded upload sizes, `25 MP` cap, `DecompressionBombWarning`-as-error, pure-pixel EXIF stripping, error sanitization, and API auth/RBAC/IDOR controls (`28/28` focused tests passed in Phase 24A).
- **Remaining Uncertainties:** Unpatched C extension in lockfiles; `services/cropvision` `/v1/infer` relies on unverified deployment network isolation; `ml/inference/quality.py` lacks explicit `MAX_DIM_PX` & MIME-equality cross-check; `torch`/`torchvision` CPU wheels are skipped by PyPI `pip-audit`; local `pip-audit` is unavailable.

---

## 2. Proposed Owner Decision (`PROPOSED_NOT_AUTHORIZED`)

### Decision Item 1 — Continue `SEC-001` Option A Operational Hold (Zero Spend)
- **Proposed Action:** Formally reaffirm continuation of `SEC-001` Option A (`SECURITY_OPERATIONAL_HOLD = ACTIVE`, `VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`, `SEC_001_OPERATIONAL_BLOCKER = OPEN`) pending a verified stable Pillow release (`R1`).
- **Authorized Monitoring (Manual, Zero Spend):** Re-check GHSA, OSV, PyPI, Pillow GitHub Releases, and NVD monthly (next recommended check: early January 2027 after Pillow's typical quarterly release window, and no later than `2027-01-23`) and before any pilot/GA gate.
- **Operational Restrictions Preserved:** No external image-processing deployment, no real farmer images, no vulnerability suppression expansion, no pilot authorization, no GA release.

### Decision Item 2 (Optional, Separate) — Defense-in-Depth Hardening (`Option C`)
If the owner chooses to reduce non-CVE hardening gaps *before* `13.1.0` ships, a **separate explicit authorization** is required covering:
- Adding `MAX_DIM_PX = 8192` and magic-byte-to-decoded-format MIME equality check in `ml/inference/quality.py` + regression test.
- Designing/adding internal authentication or rate-limiting boundary for `services/cropvision/app/main.py` (`POST /v1/infer`).
- Updating `.github/workflows/ci.yml` unwaived advisory step to scan all 4 lockfiles without halting at lockfile 1.
- **Prohibitions:** Still no Pillow version edit, no `--ignore-vuln` expansion, no push/deploy without separate approval.

### Decision Item 3 (Deferred Until `R1`) — Future Phase 24A.1 Patch Adoption
Do **not** authorize `pillow==13.1.0` yet. Once `R1` is independently verified, submit a separate **Phase 24A.1** authorization specifying exact version, 3 lockfiles (`api`, `cropvision`, `ml`), `--ignore-vuln GHSA-rr9w-vmjp-9cg9` removal, full CI/SBOM verification, rollback plan, and separate push authorization.

---

## 3. Explicit Prohibited Actions Reminder

Pending owner response: no dependency/lockfile edits, no unverified patches or `13.1.0.dev0` builds, no risk acceptance, no hold removal, no GitHub push, no tags/releases/deployments, no paid services, and no Phase 24B–H implementation.
