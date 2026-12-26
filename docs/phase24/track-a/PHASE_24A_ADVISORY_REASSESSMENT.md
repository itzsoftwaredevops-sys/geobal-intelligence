# Phase 24A — Authoritative Advisory Reassessment

**Governance Reference:** `SEC-001` | **Vulnerability Identifiers:** `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9`
**Project Affected Dependency:** `pillow==13.0.0` (historical & currently locked/installed)
**Fresh Public Retrieval Window (UTC):** `2026-12-26T09:59:42Z`–`2026-12-26T10:01:28Z`

---

## 1. Authoritative Public Source Verification Matrix

| Source ID | Organization | Exact Source URL | Retrieval (UTC) | Published / Modified | Status | Affected Range | Patched Range | Severity / Scoring | CWE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `GHSA` | GitHub Advisory Database | https://github.com/advisories/GHSA-rr9w-vmjp-9cg9 | `2026-12-26T09:59:42Z` | Pub: `2026-12-22T00:26:04Z` / Upd: `2026-12-22T00:26:07Z` | Published (`withdrawn_at: null`) | `<= 13.0.0` | `null` (none released) | `medium`; CVSS v4.0 **`5.7`** (`CVSS:4.0/AV:L/AC:H/AT:P/PR:N/UI:P/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`) | `CWE-190` |
| `OSV` | OSV.dev | https://api.osv.dev/v1/vulns/GHSA-rr9w-vmjp-9cg9 | `2026-12-26T10:01:28Z` | Pub: `2026-12-22T00:26:04Z` / Mod: `2026-12-22T00:45:13.627279936Z` | Published (`withdrawn: null`) | `introduced: 0`, `last_affected: 13.0.0` | None (no `fixed` event) | CVSS v4.0 vector matches GHSA (`5.7` via GHSA) | `CWE-190` (alias `CVE-2026-137940`) |
| `PILLOW-GH` | python-pillow/Pillow | https://github.com/python-pillow/Pillow (PR `#10641`, commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`, releases/tags) | `2026-12-26T09:59:42Z`–`10:01:28Z` | PR merged `2026-11-27T02:23:52Z`; latest release `13.0.0` (`2026-10-16T22:37:44Z`) | Fix merged on `main` (`13.1.0.dev0`) | `13.0.0` (latest release) | Unreleased (no `13.1.0` tag/release) | N/A (source repository) | N/A |
| `PYPI` | Python Package Index | https://pypi.org/project/Pillow/ (`https://pypi.org/pypi/pillow/json`) | `2026-12-26T09:59:42Z` | Latest `13.0.0` (`2026-10-16T22:15:24.672561Z`) | Active (`yanked: false`) | `13.0.0` is latest published | None on PyPI | N/A (package index) | N/A |
| `CVE-ORG` | CVE Program (CNA: `AISLE`) | https://www.cve.org/CVERecord?id=CVE-2026-137940 (`cveawg.mitre.org/api/cve/CVE-2026-137940`) | `2026-12-26T09:59:42Z` | Res: `2026-11-27T13:36:18.214Z` / Pub: `2026-11-27T13:43:54.744Z` / Upd: `2026-12-01T19:38:21.156Z` | `PUBLISHED` | `0` to `lessThan: "13.1.0"` | Claims `< 13.1.0` affected | CVSS v4.0 **`5.7 MEDIUM`**; CVSS v3.1 **`4.7 MEDIUM`** (`CVSS:3.1/AV:L/AC:H/PR:N/UI:R/S:U/C:N/I:N/A:H`) | `CWE-190` |
| `NVD` | NIST NVD API 2.0 | https://nvd.nist.gov/vuln/detail/CVE-2026-137940 | `2026-12-26T09:59:42Z` | Pub: `2026-11-27T14:17:05.010` / Mod: `2026-12-01T20:18:55.787` | `Awaiting Analysis` | Mirrors CNA (pending NVD CPE analysis) | Pending NVD analysis | Secondary CVSS v4.0 **`5.7 MEDIUM`** (source: `AISLE` CNA) | `CWE-190` |

---

## 2. Technical Vulnerability Summary (Defensive Overview)

- **Class:** `CWE-190` (*Integer Overflow or Wraparound*) causing a hardware divide exception (`SIGFPE`) denial-of-service crash.
- **Affected Component:** Pillow C extension `src/_imagingmath.c` — macros `DIV_I` (line 86) and `MOD_I` (line 89), instantiated over `INT32` (lines 125–126). The macros guard against zero divisors (`v2 != 0`) but omit checking `INT32_MIN` (`-2147483648`) divided or modulo by `-1`.
- **Reported Input Vector:** Mode `I` (signed 32-bit integer) pixel data obtainable from crafted TIFF input (`src/PIL/TiffImagePlugin.py:198`, `SampleFormat=2`, `BitsPerSample=32`), subsequently evaluated by `PIL.ImageMath` integer division or modulo with `-1`.
- **Impact (Authoritative Scoring):** Availability impact `HIGH` (process crash / `SIGFPE`); Confidentiality `NONE`; Integrity `NONE`.
- **Upstream Fix Reference:** PR `#10641` — *"Avoid overflow in ImageMath I mode division and modulo by -1"* — merge commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (`2026-11-27T02:23:51Z`), modifying `src/_imagingmath.c` and `Tests/test_imagemath_lambda_eval.py`.
- **No exploit payloads or vulnerability-triggering images were constructed or executed during Phase 24A.**

---

## 3. Source Discrepancy & Reconciliation

| Conflicting Claim | Source(s) | Authoritative Reality (`2026-12-26`) | Resolution / Hierarchy |
| --- | --- | --- | --- |
| "Affected before `13.1.0`" / "Fixed in Pillow `13.1.0`" | `CVE-ORG` (`lessThan: "13.1.0"`), NVD secondary summaries, third-party aggregators | Pillow `13.1.0` **has not been released**. Latest PyPI release and latest GitHub release/tag are both **`13.0.0`** (`2026-10-16`). Upstream `main` is `13.1.0.dev0`. | **Reconciled:** `CVE-ORG` specifies the *target* release boundary for merged PR `#10641`, not proof of package availability. PyPI, Pillow GitHub Releases/Tags, GHSA (`first_patched_version: null`), and OSV (`last_affected: 13.0.0`) are authoritative for package release state. |
| NVD analysis completeness | `NVD` (`vulnStatus: "Awaiting Analysis"`) | NVD has not yet completed primary CPE/CVSS enrichment. | Marked **pending**; rely on GHSA, OSV, and CVE.org CNA (`AISLE`) with NVD re-checked on next review. |

---

## 4. Verification Limitations

- Upstream advisories and metadata were inspected read-only at `2026-12-26T09:59:42Z`–`10:01:28Z`; status can change when Pillow publishes its next release.
- Upstream source fix commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` was inspected for metadata/files only — not audited for secondary edge cases or built locally.
- Historical Phase 22/23 findings are preserved intact; this reassessment confirms the upstream release remains unpublished as of `2026-12-26`.
- **`ADVISORY_STATUS = PUBLISHED_OPEN_UNPATCHED_IN_RELEASED_PILLOW`**
- **`SEC_001_OPERATIONAL_BLOCKER = OPEN`** | **`SECURITY_OPERATIONAL_HOLD = ACTIVE`** | **`VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`**
