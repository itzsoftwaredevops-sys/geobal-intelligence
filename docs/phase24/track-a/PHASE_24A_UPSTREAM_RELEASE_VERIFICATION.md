# Phase 24A — Upstream Patch and Release Verification

**Governance Reference:** `SEC-001` | **Package:** `pillow` (PyPI)
**Verified Date (UTC):** `2026-12-26T09:59:42Z`–`2026-12-26T10:01:28Z`
**Formal Classification:** **`R2 — PATCH MERGED, NO VERIFIED STABLE RELEASE`**

---

## 1. Twelve-State Upstream Remediation Lifecycle

| # | Lifecycle State | Current Status (`2026-12-26`) | Evidence |
| --- | --- | --- | --- |
| 1 | Advisory published | **YES** | `GHSA-rr9w-vmjp-9cg9` (`2026-12-22`), `CVE-2026-137940` (`2026-11-27`), OSV (`2026-12-22`) |
| 2 | Advisory updated | **YES** | `CVE-ORG` updated `2026-12-01T19:38:21Z`; `GHSA` updated `2026-12-22T00:26:07Z`; `OSV` modified `2026-12-22T00:45:13Z` |
| 3 | Advisory withdrawn | **NO** | `withdrawn_at: null` (GHSA), `withdrawn: null` (OSV), `state: PUBLISHED` (CVE.org) |
| 4 | Patch proposed | **YES** | [PR #10641](https://github.com/python-pillow/Pillow/pull/10641) opened `2026-11-27T00:02:56Z` |
| 5 | Patch merged | **YES** | PR `#10641` merged `2026-11-27T02:23:52Z`; commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (`src/_imagingmath.c`, `Tests/test_imagemath_lambda_eval.py`); `milestone: null` |
| 6 | Patch included in a tagged release | **NO** | Latest tag on GitHub is `13.0.0` (`2026-10-16T22:37:44Z`); no `13.0.1` or `13.1.0` tag exists |
| 7 | Stable patched release published | **NO** | Latest GitHub Release is `13.0.0`; `docs/releasenotes/13.1.0.rst` on `main` is still a draft containing `:cve:`YYYY-XXXXX`: TODO` |
| 8 | Prerelease containing the patch | **NO** | No prerelease tag or draft release published on GitHub or PyPI |
| 9 | Patched package available on PyPI | **NO** | Latest PyPI release is `13.0.0` (`2026-10-16T22:15:24Z`); no `13.0.1` or `13.1.0` exists |
| 10 | Patched package compatible with project runtime | **NOT_VERIFIED** *(metadata-level projection only; see Options Analysis)* | No released artifact exists to verify |
| 11 | Patched package installed in GEOBAL INTELLIGENCE | **NO** | Locked and locally installed version remains `pillow==13.0.0` |
| 12 | Patched package verified in GEOBAL INTELLIGENCE | **NO** | `PROJECT_VULNERABILITY_REMEDIATION = NOT_EXECUTED` |

---

## 2. PyPI Release & Compatibility Metadata (Read-Only)

Latest published release on PyPI (`https://pypi.org/pypi/pillow/json`, retrieved `2026-12-26T09:59:42Z`):

- **Version:** `13.0.0` (uploaded `2026-10-16T22:15:24.672561Z`, `yanked: false`, `yanked_reason: null`)
- **Requires-Python:** `>=3.11` (matches upstream `docs/releasenotes/13.1.0.rst` note: *"Pillow requires Python 3.11 or later"*)
- **Published Wheel Coverage (`13.0.0`, 83 files):**
  - `cp312` `manylinux` `x86_64`: `1` wheel (matches CI Python `3.12.16` Linux)
  - `cp312` `win_amd64`: `1` wheel
  - `cp314` `win_amd64`: `2` wheels (matches local Windows Python `3.14.5`)
- **Recent Release Cadence Observed on PyPI:** `12.0.0` (`2025-10-15`), `12.1.0` (`2026-01-02`), `12.1.1` (`2026-02-11`), `12.2.0` (`2026-04-01`), `12.3.0` (`2026-07-01`), `13.0.0` (`2026-10-16`) — indicating an upcoming quarterly release window around early January 2027 (projection only, **not** a guarantee or release commitment).

### Upstream `main` Branch Development State

- `src/PIL/_version.py` on `main`: `__version__ = "13.1.0.dev0"`
- `docs/releasenotes/13.1.0.rst` on `main`: Draft notes exist; includes placeholder `:cve:`YYYY-XXXXX`: TODO` and notes Python `>=3.11` requirement and Android wheel updates for Python 3.13+.
- **No wheels, source distributions, or unofficial patches were downloaded or installed.**

---

## 3. Classification & Required Posture

- **`PATCH_AVAILABILITY = R2 — PATCH MERGED, NO VERIFIED STABLE RELEASE`**
- Because PR `#10641` is merged only on `main` (`13.1.0.dev0`) with no tagged or PyPI-published stable release, **no verified upgrade target exists today**.
- Required posture per Phase 24A governance: maintain `SECURITY_OPERATIONAL_HOLD = ACTIVE`, execute **CASE B** owner authorization request (hold continuation + upstream monitoring plan), and defer Phase 24A.1 patch adoption until `R1` is independently verified.
