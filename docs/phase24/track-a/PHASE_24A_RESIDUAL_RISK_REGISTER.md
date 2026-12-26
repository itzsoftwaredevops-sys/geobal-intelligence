# Phase 24A — Residual Risk Register

**Governance Reference:** `SEC-001` | **Register Date (UTC):** `2026-12-26`
**Posture:** `SEC_001_OPERATIONAL_BLOCKER = OPEN` | `SECURITY_OPERATIONAL_HOLD = ACTIVE` | `VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`

> **Scoring Note:** No invented quantitative risk scores are used. Authoritative severity (`CVSS v4.0 5.7 MEDIUM` / `v3.1 4.7 MEDIUM`) is cited strictly from CVE.org/GHSA/NVD; all other impact labels are explicitly qualitative.

---

## 1. Residual Risk Register

| Risk ID | Advisory / Ref | Affected Component | Exposure Description | Existing Controls | Evidence Quality | Uncertainty & Impact | Operational Restriction | Proposed Remediation & Verification | Accountable Role | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `RR-SEC-001` | `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9` | `services/api`, `services/cropvision`, `ml` (`pillow==13.0.0`) | Known `CWE-190` `SIGFPE` DoS in `PIL.ImageMath` `DIV_I`/`MOD_I` via mode-`I` TIFF. **Authoritative severity: CVSS v4.0 `5.7 MEDIUM` / v3.1 `4.7 MEDIUM` (availability `HIGH`).** | Zero `ImageMath` (`PY_PIL_IMAGEMATH`); strict `JPEG`/`PNG`/`WEBP` magic-byte allowlist; TIFF rejected pre-Pillow; pixel/size limits | High (authoritative advisories + existing tests) | Unpatched C extension remains in dependency tree; no released fix yet (`R2`) | Hold external image processing & pilot; no real farmer images | Upgrade all 3 locks via Phase 24A.1 once `R1` ships; remove `--ignore-vuln`; re-run full CI | Project Owner / Security Lead | **`OPEN`** |
| `RR-SEC-002` | Internal finding (Phase 24A) | `services/cropvision/app/main.py:55-80` (`POST /v1/infer`) | No built-in route-level authentication or rate limiting; relies on external/deployment network isolation | `10 MiB` upload cap (`413`); magic-byte allowlist; `25 MP` cap | Static inspection + `413` test only | **Qualitative:** Direct exposure if misconfigured onto a public network could allow unauthenticated CPU/decoder DoS | Must remain internal-only; no live deployment authorized | Separately authorize internal service auth / gateway rate limiting + deployment network test | Platform / Security Lead | **`OPEN`** |
| `RR-SEC-003` | Internal finding (Phase 24A) | `ml/inference/quality.py:64-120` | Missing explicit `MAX_DIM_PX = 8192` guard and magic-byte-to-decoded-format MIME equality check (unlike `media.py`) | `25 MP` cap; independent magic-byte and `img.format` allowlists; `DecompressionBombWarning`-as-error | Static inspection + partial test | **Qualitative:** Minor parity gap on extreme aspect-ratio inputs (`1 x 25M px`) or spoofed polyglot headers matching another allowed format | Pre-sanitized via `media.py` on API path; unverified on direct CropVision call | Separately authorize adding `MAX_DIM_PX` & MIME-match checks + unit tests | Backend / ML Engineer | **`OPEN`** |
| `RR-SEC-004` | Supply-chain gap | `ml/requirements-train.lock` (`torch 2.16.0+cpu`, `torchvision 0.29.2+cpu`) | PyPI-based `pip-audit` skips external PyTorch wheel-index packages (*"Dependency not found on PyPI"*) | SHA-256 hash-pinned lockfile; CPU-only index; Run `#46` ML smoke test | Historical CI log (Run `#46`) | **Qualitative:** Unknown advisories affecting those wheel versions would not be flagged by PyPI `pip-audit` | No datasets/training authorized (`DATASETS_ACQUIRED = 0`, `MODELS_TRAINED = 0`) | Periodically verify PyTorch/TorchVision security advisories manually or via OSV before any training | ML / DevSecOps Lead | **`OPEN`** |
| `RR-SEC-005` | Verification limitation | Local Windows dev & container runtime | `pip-audit`, `cyclonedx-bom`, Docker images, and live runtime containers not verified locally in Phase 24A | Historical Run `#46` CI evidence + local Ruff/MyPy/pytest/`security_audit.py` | Local + historical CI | **Qualitative:** Time gap since Run `#46` and unverified live runtime environment | No production deployment or pilot authorized | Re-verify via fresh remote CI on exact remediation commit | DevSecOps Lead | **`OPEN`** |
| `RR-SEC-006` | General decoder surface | `pillow==13.0.0` (JPEG/PNG/WebP C decoders) | Unknown/undiscovered memory or DoS flaws in permitted decoders cannot be ruled out | Bounded uploads, `25 MP` / `8192 px` (API), `DecompressionBombWarning`-as-error, EXIF-stripping re-encode | Defensive controls only | **Qualitative:** Inherent residual risk of any native image parser handling untrusted inputs | Operational hold active; no real farmer images | Keep Pillow updated on verified releases; consider future sandboxing for production scale | Security Architect | **`OPEN`** |

---

## 2. Mandatory Operational Restrictions (Active)

- No external exposure of affected image-processing operations without separate owner authorization.
- No real farmer image processing.
- No controlled pilot authorization (`CONTROLLED_PILOT = BLOCKED`, `CONTROLLED_PILOT_AUTHORIZATION = DENIED`).
- No production deployment (`V1_0_0_GA = NO_GO`).
- No formal vulnerability risk acceptance (`VULNERABILITY_RISK_ACCEPTANCE = NOT_AUTHORIZED`).
- No removal of `SEC-001` operational hold (`SECURITY_OPERATIONAL_HOLD = ACTIVE`).

---

## 3. Reassessment Triggers (All 10 Mandatory)

Re-open `SEC-001` reassessment immediately upon any of:
1. Verified stable patched Pillow release publication (`>13.0.0`, e.g., `13.1.0` on PyPI + GitHub Releases).
2. Advisory modification (`GHSA-rr9w-vmjp-9cg9`, `CVE-2026-137940`, OSV, or NVD completing primary analysis).
3. Advisory withdrawal.
4. Newly documented affected functionality beyond `PIL.ImageMath` / mode-`I` TIFF.
5. New exploitability evidence or public exploit targeting permitted formats (`JPEG`/`PNG`/`WEBP`).
6. Any dependency change affecting `pillow`, `torchvision`, or image codecs.
7. Any image-processing source change (`media.py`, `quality.py`, `services/cropvision`).
8. Any new external input exposure path.
9. Controlled pilot readiness review (`PILOT-003`).
10. Production release readiness review (`V1_0_0_GA`).
