# PHASE 22 TRACK B3 — PILLOW ADVISORY REASSESSMENT

**Project:** GEOBAL INTELLIGENCE
**Advisory IDs:** `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`
**Verification Timestamp (UTC):** `2026-12-24T14:09:00Z`
**Status:** **`OPEN — UNFIXED UPSTREAM IN ANY RELEASED VERSION`**

---

## 1. Authoritative Source Evidence

| Source | URL | Key Findings (Verified `2026-12-24`) |
| --- | --- | --- |
| **OSV.dev API** | https://api.osv.dev/v1/vulns/GHSA-rr9w-vmjp-9cg9 | `id: GHSA-rr9w-vmjp-9cg9`, `aliases: ["CVE-2026-137940"]`, `published: 2026-12-22T00:26:04Z`, `modified: 2026-12-22T00:45:13.627279936Z`, `withdrawn: null`, `introduced: 0`, `last_affected: 13.0.0`, no `fixed` event |
| **GitHub Advisory DB** | https://github.com/advisories/GHSA-rr9w-vmjp-9cg9 | `severity: medium`, `updated_at: 2026-12-22T00:26:07Z`, `vulnerable_version_range: <= 13.0.0`, `first_patched_version: null`, `withdrawn_at: null` |
| **NVD Reference** | https://nvd.nist.gov/vuln/detail/CVE-2026-137940 | Cross-referenced by both OSV.dev and GHSA |
| **Pillow Upstream Advisory** | https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9 | Source advisory linked by OSV.dev and GHSA |
| **Pillow GitHub Releases** | https://github.com/python-pillow/Pillow/releases/tag/13.0.0 | Latest released tag: **`13.0.0`** (`2026-10-16T22:37:44Z`) |
| **PyPI Metadata** | https://pypi.org/pypi/pillow/json | Latest released version: **`13.0.0`** (recent: `12.0.0`, `12.1.0`, `12.1.1`, `12.2.0`, `12.3.0`, `13.0.0`) |
| **Upstream Fix PR** | https://github.com/python-pillow/Pillow/pull/10641 | *"Avoid overflow in ImageMath I mode division and modulo by -1"* — merged `2026-11-27T02:23:52Z`, commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`, **not yet included in any released PyPI version** |

All authoritative sources **agree** — zero discrepancies observed.

## 2. Technical Mechanism & Severity

- **CVSS v4.0:** `CVSS:4.0/AV:L/AC:H/AT:P/PR:N/UI:P/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N` (`MEDIUM`).
- **Root cause:** `src/_imagingmath.c:86,89,125-126` (`DIV_I`/`MOD_I` over `INT32`) checks `v2 != 0` but omits `INT32_MIN / -1` and `INT32_MIN % -1` overflow guards, triggering a hardware divide exception (`SIGFPE`).
- **Input vector documented by upstream PoC:** Mode-`"I"` signed 32-bit image obtainable from a crafted TIFF (`SampleFormat=2`, `BitsPerSample=32`, `src/PIL/TiffImagePlugin.py:198`), passed to `PIL.ImageMath` division/modulo with operand `-1`.
- **Does upstream recommend a mitigation?** No separate official workaround beyond avoiding the vulnerable `ImageMath` `DIV_I`/`MOD_I` operation or upgrading once a release containing PR `#10641` ships.

## 3. Reachability & Limitations Assessment

- **GEOBAL `ImageMath` reachability:** **NOT reachable** in current repository code — zero `PIL.ImageMath` imports or calls exist in `services/` or `ml/` (enforced by both `scripts/security_audit.py` and pytest).
- **GEOBAL TIFF reachability:** **Blocked prior to Pillow decoding** via strict magic-byte allowlist (JPEG, PNG, WebP only) in both `services/api/app/services/media.py` and `ml/inference/quality.py`.
- **Confidence & limitation:** High confidence that the *documented* `GHSA-rr9w-vmjp-9cg9` exploit path is unreachable today. However, **this does not certify `pillow==13.0.0` free of other unknown or future decoder defects**; `GHSA-rr9w-vmjp-9cg9` remains formally **unfixed** until a PyPI release containing `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` is published, locked, and verified in CI.
