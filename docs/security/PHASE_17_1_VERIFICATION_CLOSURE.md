# Phase 17.1 — Supply-Chain Verification & Security Closure

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 17.1 — Supply-Chain Verification & Security Closure
**Date:** 2026-12-23
**Branch:** `main`
**Starting Commit:** `0bd164591fc067682d313c04706b3510fcf8997e`
**Final Verdict:** **B — CONDITIONALLY VERIFIED** *(All four Python 3.12 Linux lockfiles are now SHA-256 hash-pinned, audited, and backed by CycloneDX 1.6 SBOMs; Pillow defense-in-depth hardening and automated regression guards are active; CI's invalid `trivy-action@0.30.0` tag is fixed locally; live PostGIS/Backend & Frontend CI already passed on `0bd1645`. Conditionality reflects unexecuted CI `supply-chain-security` run pending push approval, unfixed upstream Pillow `GHSA-rr9w-vmjp-9cg9`, and the open MinIO Docker Hub replacement decision.)*

---

## 1. Baseline & Runtime Verification

- **Repository / Branch / HEAD:** `main...origin/main` at `0bd164591fc067682d313c04706b3510fcf8997e` (clean working tree).
- **Versions:** `git 2.55.0.windows.2`, Node `v24.19.0`, `pnpm 12.30.1`, `Python 3.14.5`, `pip 26.3.1`.
- **Disk free (`C:\`):** `2,169,298,944` bytes (~`2.02 GB`). Avoided installing Docker Desktop, CUDA wheels, or duplicate Python 3.12 runtimes (`uv --no-python-downloads`).
- **External audit/SBOM/locking toolchain (isolated scratch venv outside repo):** `uv 0.14.0`, `pip-audit 2.10.1`, `cyclonedx-bom 9.0.2`.

---

## 2. Complete Hash-Pinned Python 3.12 Linux Lockfiles & SBOM Inventory

All four lockfiles were compiled for **`--python-version 3.12 --python-platform x86_64-unknown-linux-gnu --generate-hashes --strip-extras`** using `uv 0.14.0` (`--no-python-downloads`), eliminating Windows `sys_platform == "win32"` marker leakage (`tzdata`, `pywin32`) and excluding all unrelated local `.venv` packages (`docforum-escrow`, `stellar-sdk`, `mnemonic`, `PyNaCl`, `xdrlib3`, `requests-sse`, `ast_serialize`).

| Dependency Group | Source Manifest | Hash-Pinned Lockfile | Packages | Bad / CUDA Deps | CycloneDX 1.6 SBOM | SBOM Bytes |
| --- | --- | --- | ---: | ---: | --- | ---: |
| **API & Worker** | `services/api/requirements-docker.txt` | `services/api/requirements.lock` | `39` | `0` | `docs/security/sbom/api-python-sbom.cdx.json` | `210,751` |
| **CropVision** | `services/cropvision/requirements.txt` | `services/cropvision/requirements.lock` | `19` | `0` | `docs/security/sbom/cropvision-python-sbom.cdx.json` | `75,384` |
| **Geospatial** | `infrastructure/docker/requirements-geo.txt` | `infrastructure/docker/requirements-geo.lock` *(new)* | `15` | `0` | `docs/security/sbom/geo-python-sbom.cdx.json` | `87,530` |
| **ML Training (CPU)** | `ml/requirements-train.txt` (`pytorch.org/whl/cpu`) | `ml/requirements-train.lock` *(new)* | `98` | `0` | `docs/security/sbom/ml-train-python-sbom.cdx.json` | `647,759` |

Key ML pins verified in `ml/requirements-train.lock`: `torch==2.16.0+cpu`, `torchvision==0.29.2+cpu`, `onnx==1.24.0`, `onnxruntime==1.32.0`, `scikit-learn==1.10.0`, `mlflow==3.19.0`, `numpy==2.5.5`, `pillow==13.0.0` (zero `nvidia-*` or `triton` packages).

All three Dockerfiles (`api.Dockerfile`, `worker.Dockerfile`, `cropvision.Dockerfile`) and the CI `backend` job now enforce `pip install --require-hashes --no-deps -r requirements.lock`.

---

## 3. Vulnerability Audit Results (`pip-audit` & Normalized OSV)

| Lockfile | `pip-audit` Unwaived | `pip-audit` Gated | OSV Normalized Batch (`171` entries) |
| --- | --- | --- | --- |
| `services/api/requirements.lock` | `1` (`pillow==13.0.0` `CVE-2026-137940`, exit `1`) | **`0` (`1 ignored`, exit `0`)** | `1` (`GHSA-rr9w-vmjp-9cg9`) |
| `services/cropvision/requirements.lock` | `1` (`pillow==13.0.0` `CVE-2026-137940`, exit `1`) | **`0` (`1 ignored`, exit `0`)** | `1` (`GHSA-rr9w-vmjp-9cg9`) |
| `infrastructure/docker/requirements-geo.lock` | **`0` (exit `0`)** | **`0` (no ignores, exit `0`)** | **`0`** |
| `ml/requirements-train.lock` | `1` (`pillow==13.0.0` `CVE-2026-137940`, exit `1`)* | **`0` (`1 ignored`, exit `0`)*** | `1` (`GHSA-rr9w-vmjp-9cg9`) |

*\*`pip-audit` skips `torch==2.16.0+cpu` and `torchvision==0.29.2+cpu` because `+cpu` local suffixes are absent from PyPI; normalized OSV queries on `torch==2.16.0` and `torchvision==0.29.2` confirmed **`0` vulnerabilities**.*

---

## 4. Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` Investigation & Defense-in-Depth

- **Advisory Status (re-verified 2026-12-23):** Still **unfixed upstream**. `pillow==13.0.0` remains the latest release on PyPI; OSV `modified: 2026-12-22T00:45:13Z`, `last_affected: 13.0.0`, severity `MODERATE`. Affects `PIL.ImageMath` integer divide/modulo on crafted mode-`I` TIFFs (`INT32_MIN / -1`).
- **Source Audit:** Repository grep confirmed **zero** `PIL.ImageMath` imports or calls across `services/` and `ml/`.
- **Defense-in-Depth Fix Applied (`ml/inference/quality.py`):** Previously `assess_image_quality()` called `Image.open()` directly without magic-byte filtering or `Image.MAX_IMAGE_PIXELS` enforcement (creating an indirect exposure if TIFF bytes hit `services/cropvision` `/v1/infer`). Added `Image.MAX_IMAGE_PIXELS = 25_000_000`, strict JPEG/PNG/WebP magic-byte rejection **before** `Image.open()`, post-open `(img.format or "").upper() in {"JPEG", "PNG", "WEBP"}` verification, pixel-count cap, and `Image.DecompressionBombError` handling.
- **Automated Regression Guards Added:**
  - `services/api/tests/test_observations_and_uploads.py::test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision` (real mode-`I` `INT32_MIN` TIFF, little-endian & big-endian TIFF magic headers rejected by both API sanitizer and CropVision quality assessor; valid JPEG/PNG/WebP accepted).
  - `services/api/tests/test_observations_and_uploads.py::test_no_pil_imagemath_usage_in_repository`.
  - `scripts/security_audit.py` rule `PY_PIL_IMAGEMATH` matching actual `PIL` `ImageMath` imports/attribute usage (`212` files scanned, `0` findings).
- **Residual Risk & Reassessment:** Exception remains restricted strictly to `GHSA-rr9w-vmjp-9cg9` on lockfiles containing `pillow==13.0.0` (unwaived audit stays visible in CI). Owner: Backend/Security. Reassess immediately upon Pillow `13.0.1+` / `13.1.0` release and remove `--ignore-vuln GHSA-rr9w-vmjp-9cg9` once patched.

---

## 5. GitHub Actions CI Evidence & Fixes

### Observed Run on `0bd1645` (`51267581843`, `2026-12-23T06:37:12Z`)
- `✓ Backend (Ruff, MyPy, PostGIS Migrations, Pytest)` — **PASSED** (`1m25s`, ID `158364329336`), confirming `services/api/requirements.lock` on Ubuntu Python 3.12 + **live PostgreSQL 16 / PostGIS 3.4** `alembic upgrade head → downgrade base → upgrade head` + full `pytest`.
- `✓ Frontend (Typecheck, Lint, Test, Build)` — **PASSED** (`1m15s`, ID `158364329830`).
- `X Supply-Chain Security (pip-audit, Hadolint, Trivy, SBOM)` — **FAILED at `Set up job`** (`2s`, ID `158364329867`) with `Unable to resolve action aquasecurity/trivy-action@0.30.0`.

### Fixes Applied Locally in `.github/workflows/ci.yml` (Pending Approved Push)
- Fixed `aquasecurity/trivy-action@0.30.0` → **`aquasecurity/trivy-action@v0.36.0`** (verified via GitHub API, published `2026-04-22`).
- Updated `hadolint/hadolint-action@v3.1.0` → **`hadolint/hadolint-action@v3.5.0`** (`2026-08-24`).
- Pinned Trivy SBOM image to **`aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36`**.
- Added `--require-hashes` to CI `backend` job and `supply-chain-security` audits across all 4 lockfiles (zero ignores on `requirements-geo.lock`).
- Added Python 3.12 Linux installation, `pip check`, and native import smoke tests for `cropvision` and `geo` lockfiles.
- Added `docker compose --profile core --profile edge --profile ml config -q` validation.
- Added explicit `permissions: { contents: read }` on `supply-chain-security` and uploaded all 4 Python + 3 container CycloneDX SBOMs.

*(Note: The updated CI workflow has **not** executed yet on GitHub Actions; push requires explicit owner approval.)*

---

## 6. MinIO Object Storage Decision Matrix

Docker Hub returns `HTTP 404` for `minio/minio` and `minio/mc` after MinIO archived/removed community Docker Hub images. No unapproved fork was substituted and no paid subscription was activated.

| Option | Distribution / Availability | License | S3 Compatibility | Maintenance / Security | Operational Complexity | Status / Recommendation |
| --- | --- | --- | --- | --- | --- | --- |
| **Managed S3 / Cloudflare R2** | Cloud SaaS (no image pull) | Commercial (free tiers vary) | Full / High (AWS SDK, presigned URLs, multipart, lifecycle) | Vendor-managed patching | Low | **Recommended for Staging / Production** (pending owner cost/data-residency approval) |
| **RustFS (`rustfs/rustfs`)** | Active Docker Hub (`1.1.0`, `sha256:2b7ab5...`) | **Apache-2.0** | Broad (buckets, multipart, versioning, IAM, WORM) | Active Rust project, no GC pauses | Medium | **Leading self-hosted candidate** (verify presigned URL & lifecycle parity with `boto3` before adoption) |
| **Garage (`dxflrs/garage`)** | Active Docker Hub (commit-tagged digests) | AGPL-3.0 | Minimalist (no versioning, no SSE, limited headers) | Active Rust project | Low–Medium | Acceptable only for simple dev/edge setups (missing SSE/versioning) |
| **MinIO Official / AIStor** | `quay.io/minio/aistor/minio` (commercial) or build from source | AGPL-3.0 / Commercial | Reference standard | Vendor-controlled | High (license or source-build burden) | Not recommended for open-source CI/dev without commercial license |
| **Local FS (`STORAGE_BACKEND=local`)** | Built-in adapter (no container) | Apache-2.0 | N/A (local dev/CI tests only) | Maintained in-repo | Minimal | **Active Dev/CI Fallback only** (not multi-node production storage) |

**Decision:** Retain `minio` as an **explicit staging/production S3 container deployment blocker** until the owner approves either Managed S3/R2 (production) or a verified Apache-2.0 self-hosted replacement such as `rustfs/rustfs` (local/staging Compose).

---

## 7. Verification & Regression Summary

| Check | Result Summary | Exit Code |
| --- | --- | --- |
| `ruff check app tests` (`services/api`) | `All checks passed!` | `0` |
| `mypy app` (`services/api`) | `Success: no issues found in 73 source files` | `0` |
| `pytest -q tests` (`services/api`) | **`82 passed, 1 warning`** (incl. 2 new TIFF/`ImageMath` tests) | `0` |
| `scripts/security_audit.py` | **`SECURITY_AUDIT_SCANNED_FILES=212 FINDINGS=0`** (incl. `PY_PIL_IMAGEMATH`) | `0` |
| `pip-audit` (all 4 hash-pinned lockfiles, gated) | `0` fixable vulns (`1` ignored unfixed Pillow; `geo` zero ignores) | `0` |
| OSV batch (all 4 lockfiles, `171` normalized entries) | `0` fixable vulns (`1` unfixed `GHSA-rr9w-vmjp-9cg9`) | `0` |
| `pnpm install --frozen-lockfile` | Up to date (`1.1s`, `pnpm v12.30.1`) | `0` |
| `pnpm audit --prod` & `pnpm audit` | **`No known vulnerabilities found`** (both) | `0` |
| `pnpm typecheck` & `pnpm lint` | 8/8 typecheck, lint clean | `0` |
| `pnpm test` (`vitest@4.1.12` standalone)* | **`6 passed (6)` files, `18 passed (18)` tests** (`24.85s`) | `0` |
| `pnpm -r --filter "./apps/*" build` | All 4 Next.js `15.5.31` apps built cleanly (`102 kB` shared JS) | `0` |
| Docker builds / Hadolint / Trivy image scans | **Not executed locally** (`docker`/`hadolint`/`trivy` not installed; fixed in CI, pending push) | N/A |
| Live PostgreSQL 16 / PostGIS 3.4 migrations | **PASSED in CI Run `51267581843`** (`0bd1645`; not running locally) | `0` (CI) |

*\*An initial `pnpm test` invocation timed out in fork-worker startup while running concurrently with `pytest` and all four Next.js production builds; standalone re-run passed 18/18 cleanly.*

---

## 8. Remaining Risks & Production Go/No-Go

1. **Unexecuted CI `supply-chain-security` run:** Fixed locally (`trivy-action@v0.36.0`), pending approved push to execute Hadolint, Docker builds, Trivy image scans, and Linux `cropvision`/`geo` native import tests.
2. **Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940`:** Unfixed upstream; mitigated and guarded.
3. **MinIO Docker Hub `HTTP 404`:** Open staging/production S3 storage blocker awaiting owner approval.
4. **Node 20 Action deprecation warnings:** CI annotations note `actions/checkout@v4`, `actions/setup-python@v5`, `actions/setup-node@v4`, and `pnpm/action-setup@v4` target Node 20 (forced onto Node 24 on GitHub runners); future upgrade to `v6`/`v7` recommended separately.
5. **Production `v1.0.0 GA`:** Remains **`NO-GO`** pending CI `supply-chain-security` green run, S3 storage decision, CropVision dataset training/external evaluation, expert agronomic review, pilot validation, staging load/backup drills, and legal sign-offs.
