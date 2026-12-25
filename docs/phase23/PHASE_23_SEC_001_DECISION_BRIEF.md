# Phase 23 Decision Brief — `SEC-001`: Pillow Vulnerability Disposition

**Review Sequence:** **`#3 of 8`** | **Readiness:** `READY_FOR_OWNER_REVIEW` | **Register Status:** **`PENDING_OWNER_DECISION`**

---

- **Decision ID:** `SEC-001`
- **Decision title:** Temporary Disposition for `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`)
- **Executive summary:** Choose whether to hold external image-processing deployments until Pillow ships a patched release, consider narrowly scoped time-limited conditional risk acceptance, evaluate replacement, or defer pending new evidence.
- **Business justification:** Unresolved security advisory hard-blocks controlled pilot Gate 1 (`PILOT_AUTHORIZATION_MATRIX.md`).
- **Current implementation state:** `pillow==13.0.0` SHA-256 hash-pinned in `services/api/requirements.lock`, `services/cropvision/requirements.lock`, and `ml/requirements-train.lock`. Runtime PIL confined to `media.py` & `quality.py`. **Vulnerability is NOT fixed; mitigations reduce reachability only.** Zero `pip-audit`/Trivy suppressions.
- **Verified technical evidence:** [SEC_001_PILLOW_OWNER_DECISION_PACKAGE.md](../phase22/SEC_001_PILLOW_OWNER_DECISION_PACKAGE.md), [PHASE_22_B3_CLOSURE_REPORT.md](../phase22/PHASE_22_B3_CLOSURE_REPORT.md), `2026-12-25` public advisory check (`CWE-190`, `INT32_MIN / -1` `SIGFPE` DoS in `PIL.ImageMath` `DIV_I`/`MOD_I` via crafted mode-`I` TIFF; PR `#10641` merged `2026-11-27`, unreleased).
- **Evidence limitations:** Local `pip-audit` not installed; historical CI Run `#34` showed unwaived `Found 1 known vulnerability in 1 package`. Unknown/undiscovered decoder flaws cannot be ruled out.
- **Dependencies:** Upstream for `PILOT-003` (Gate 1) & non-production deployment; aligns with `DR-005` & `LEG-001`.
- **Available alternatives:**
  - **Option A:** Defer affected external image-processing operations until a verified patched Pillow release (`>13.0.0`) ships.
  - **Option B:** Narrowly scoped, **time-limited conditional risk acceptance** backed by documented compensating controls (exact scope, monitoring, expiry, revocation triggers, reassessment, responsible owner, prohibited use cases).
  - **Option C:** Evaluate a separately authorized patched fork/backport or alternative image-processing library.
  - **Option D:** Defer decision pending new advisory/release evidence.
- **Benefits and disadvantages:** **Option A** = zero deployed exposure (schedule delay); **Option B** = preserves upload UX under strict containment (leaves known DoS advisory present); **Option C** = high maintenance/new CVE risk.
- **Financial implications:** Internal monitoring hours for A/B/D; substantial engineering/QA cost for C (*unquoted*).
- **Security implications:** Mitigated `ImageMath` + TIFF path ≠ remediated vulnerability; residual DoS/decoder risk remains in `pillow==13.0.0`.
- **Privacy implications:** `media.py` EXIF/GPS/XMP stripping remains critical and must be regression-tested under any Option B/C path.
- **Operational implications:** Unwaived CI audit reporting stays active; monthly OSV/PyPI check required (next due `2027-01-23`).
- **Agricultural safety implications:** Availability impact only (DoS could delay crop photo uploads if an unrelated crash vector existed); no diagnostic accuracy impact.
- **Recommended option (`PROPOSED — NOT OWNER APPROVED`):** **Option B** (strictly pilot-only, 30-day reassessment / 90-day auto-expiry, auto-invalidated upon official patch or public exploit) **OR Option A** if zero unpatched runtime risk is mandated. **Option C not recommended.**
- **Justification:** Known `ImageMath` + mode-`I` TIFF vector is completely blocked pre-Pillow (`JPEG`/`PNG`/`WEBP` allowlist, zero `ImageMath`), yet owner must explicitly choose risk tolerance vs deployment hold.
- **Residual risks:** Unpatched C-extension image decoder remains in runtime dependency tree.
- **Conditions precedent (if Option B chosen):** Exact scope = `services/api` + `services/cropvision` + `ml` `pillow==13.0.0`; controls = magic-byte allowlist, TIFF block, `25 MP` & `10 MiB` caps, `DecompressionBombWarning`-as-error, `PY_PIL_IMAGEMATH` audit rule; monitoring = monthly PyPI/OSV; expiry = `90` days from signature; revocation = patch release, public PoC/exploit, or any PIL API change; owner = explicit named owner; prohibited = untrusted TIFF or `ImageMath` calls.
- **Required verification gates:** Fresh CI `pip-audit` + Trivy on release commit; full lockfile bump + SBOM rebuild once patch ships.
- **Reversibility:** High for A/B/D; medium for C.
- **Rollback strategy:** Revoke acceptance immediately → revert to Option A (block external uploads / hold deployment).
- **Consequences of deferral:** Gate 1 stays `BLOCKED`; no staging/pilot deployment allowed.
- **Consequences of rejection:** If Option B rejected, Option A applies automatically (wait for upstream patch).
- **Authorization boundaries:** **Does NOT** patch dependencies, suppress `pip-audit`/Trivy, authorize deployment, or accept risk on the owner's behalf.
- **Expiry or reassessment conditions:** Auto-expires **90 days** after signature (or immediately on official release/exploit).
- **Explicit owner response template:** Use [PHASE_23_OWNER_RESPONSE_TEMPLATE.md](./PHASE_23_OWNER_RESPONSE_TEMPLATE.md) (`Decision ID: SEC-001`).

---

## Phase 23.1 Owner Decision Addendum (`2026-12-25`)

- **Selected Option:** **`Option A`** — Security-first operational hold.
- **Supersession Notice:** **The historical recommendation above favoring Option B (time-limited conditional risk acceptance) is HISTORICAL and SUPERSEDED by the owner's explicit Option A decision.** Formal vulnerability risk acceptance is **`NOT_AUTHORIZED`** (`UNSIGNED`).
- **Separated Statuses:** `OWNER_DECISION_OUTCOME: APPROVE_WITH_CONDITIONS` | `PLANNING_AUTHORIZATION: AUTHORIZED_WITH_CONDITIONS` | `IMPLEMENTATION_AUTHORIZATION: NOT_AUTHORIZED` | `OPERATIONAL_VERIFICATION: NOT_VERIFIED` | `OPERATIONAL_BLOCKER: OPEN` | `DECISION_RECORD_STATUS: RECORDED`.
- **Owner Role / Date / Budget:** `Project Owner` | `2026-12-25` | `$0 — no spend authorized`.
- **Explicit Instruction:** *"No other owner decision, GitHub push or deployment is authorized. Record this decision subject to governance validation."*
- **Key Boundary:** Preserve compensating controls & unwaived `pip-audit`/Trivy visibility; no dependency edits, unverified patches, external exposure of affected image processing, or remediation claims. Full record: [PHASE_23_OWNER_DECISION_SESSION_RECORD.md](./PHASE_23_OWNER_DECISION_SESSION_RECORD.md).
