# Phase 24A — Remediation Options Analysis

**Governance Reference:** `SEC-001` | **Upstream Release State:** **`R2 — PATCH MERGED, NO VERIFIED STABLE RELEASE`**
**Analysis Date (UTC):** `2026-12-26` | **Planning Only — Zero Options Implemented in Phase 24A**

---

## 1. Comparative Options Matrix

| Option | Technical Feasibility | Security Benefit | Remaining Exposure | Compatibility / Lockfile / CI Impact | Ops / Resource / Cost Impact | Required Owner Authorization | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A — Adopt verified stable patched release (`pillow > 13.0.0`)** | **Not executable today (`R2`)** — no `13.1.0` or `13.0.1` release on PyPI or GitHub | Eliminates `CVE-2026-137940` cleanly & removes CI exception | Future/undiscovered CVEs only | Updates 3 lockfiles (`api`, `cropvision`, `ml`), removes `--ignore-vuln`, rebuilds SBOMs/images; rollback = revert PR | CI runner time only (`COST_NOT_VERIFIED` beyond public runner baseline) | Separate **Phase 24A.1** authorization once `R1` ships | **Deferred until `R1` verified** |
| **B — Maintain operational hold & monitor upstream** | **Immediate (`USD 0.00`)** | Zero deployed/external exposure; preserves existing compensating controls & unwaived audit visibility | `pillow==13.0.0` remains locked in dev/CI/source | Zero manifest, lockfile, code, or CI changes | Periodic manual check (`~15 min/review`); zero spend | Owner decision to continue `SEC-001` Option A hold | **`RECOMMENDED` under `R2`** |
| **C — Additional app-level defensive controls** *(e.g., `quality.py` `MAX_DIM_PX` + MIME match; CropVision internal auth/rate limit; unwaived audit loop)* | **High** (small, scoped code/CI edits) | Reduces defense-in-depth gaps beyond the blocked `ImageMath`/TIFF vector | Does **not** patch `pillow==13.0.0` C extension | Touches `ml/inference/quality.py`, `services/cropvision/app/main.py`, optional `ci.yml` + tests | Low engineering time; zero external spend | Separate explicit implementation authorization | **Optional complementary proposal** |
| **D — Architectural isolation or library replacement** *(e.g., replace Pillow or run sandboxed decoder subprocess)* | **Low-to-Medium** (major refactor) | Could reduce blast radius or remove Pillow from API | High regression risk; alternative decoders have their own CVEs | High impact across `media.py`, `quality.py`, `torchvision`, Dockerfiles, locks | Significant engineering/QA cost (*unquoted*) | Major architecture + budget authorization | **Not recommended** |
| **E — Temporary feature restriction / disable uploads** | **High** (config/route flag) | Eliminates runtime image decoding exposure completely if deployed | Still leaves `pillow==13.0.0` installed unless removed | Small route/config change; disrupts farmer upload UX | Minimal cost; blocks pilot upload workflow | Separate operational authorization (redundant while pilot is already `BLOCKED`) | **Fallback only** (pilot already blocked) |

---

## 2. Metadata Compatibility Projection for Future Pillow `13.1.0`

Based strictly on **public metadata** (no package downloaded or installed — `13.1.0` is unreleased):

- **Project Python Constraints:** `services/api/pyproject.toml` requires `>=3.12`; CI uses Python `3.12.16` Linux; local dev uses Python `3.14.5` Windows.
- **Upstream Pillow Requirement:** `13.0.0` PyPI `requires_python = ">=3.11"`; upstream `docs/releasenotes/13.1.0.rst` retains *"Pillow requires Python 3.11 or later"*.
- **Project Manifest Constraints:** All 3 manifests (`services/api/pyproject.toml:28`, `services/api/requirements.txt:17`, `services/cropvision/requirements.txt:4`, `ml/requirements-train.txt:10`) already specify **`pillow>=13.0.0,<14.0.0`**, which permits `13.1.0` without widening the major version range.
- **Dependency Stack:** FastAPI (`0.168.4`), PyTorch (`2.16.0+cpu`), TorchVision (`0.29.2+cpu`), ONNX Runtime (`1.32.0`), CropVision preprocessing, and Linux container builds.
- **OpenCV:** Not present in any project manifest/lockfile or local venv.
- **Compatibility Classification:**
  - Python / manifest range: **`METADATA_COMPATIBLE`** (projected from `13.1.0.rst` & `>=13.0.0,<14.0.0`).
  - Actual runtime compatibility across FastAPI, PyTorch/TorchVision, ONNX Runtime, CropVision, and Linux containers: **`RUNTIME_COMPATIBILITY_NOT_VERIFIED`** *(cannot be verified until a stable release ships and Phase 24A.1 is authorized).*

---

## 3. Recommended Strategy

**Option B** (continue `SEC-001` Option A operational hold + structured upstream monitoring) **optionally paired with a separately authorized Option C** (small defense-in-depth hardening of `quality.py` and `services/cropvision`), transitioning to **Option A** via a dedicated **Phase 24A.1** authorization as soon as Pillow publishes a verified stable patched release (`R1`).
