# Phase 17 — Python & Container Supply-Chain Security Hardening

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 17 — Python & Container Supply-Chain Security Hardening
**Date:** 2026-12-23
**Branch:** `main`
**Baseline Commit:** `6c0f17f5b761956ad8d48ed4917c2077ceebbc02`
**Verdict:** **B — CONDITIONALLY VERIFIED** *(Core Python remediation, lockfiles, CycloneDX SBOMs, Dockerfile/Compose hardening, static checks, CI supply-chain job, and full frontend/backend regressions passed. Infrastructure-dependent Docker build/Hadolint/Trivy/live-PostGIS execution is delegated to GitHub Actions CI; 1 unfixed unreachable upstream Pillow `MODERATE` advisory and the MinIO Docker Hub `404` removal risk remain explicitly disclosed.)*

> **Phase 17.1 Update (2026-12-23):** Hash-pinned Python 3.12 Linux lockfiles & CycloneDX 1.6 SBOMs were completed for all 4 groups (adding `requirements-geo.lock` and CPU-only `ml/requirements-train.lock`), `ml/inference/quality.py` was hardened against TIFFs, CI Run `51267581843` confirmed live PostGIS `Backend` & `Frontend` passed while exposing the invalid `trivy-action@0.30.0` tag (fixed locally to `v0.36.0`), and the MinIO vs RustFS/Garage/Managed S3 decision matrix was documented. See [PHASE_17_1_VERIFICATION_CLOSURE.md](PHASE_17_1_VERIFICATION_CLOSURE.md).

---

## 1. Initial Audit Baseline

- **Local Python runtime:** `Python 3.14.5`, `pip 26.1.1` (upgraded to `26.3.1`) inside `services/api/.venv` (61 packages; `pip check` clean).
- **Local tool availability:** `docker`, `trivy`, `hadolint`, `syft`, `pip-audit`, `cyclonedx-py`, `uv`, and `poetry` were **not** installed locally. `pip-audit==2.10.1` and `cyclonedx-bom==9.0.2` were installed in an isolated scratch venv outside the repository.
- **Disk free (`C:\`):** `2,938,200,064` bytes (~2.74 GB).
- **Extraneous `.venv` packages noted (excluded from all repo lockfiles & SBOMs):** `docforum-escrow==0.4.0`, `stellar-sdk==17.0.2`, `mnemonic==0.21`, `PyNaCl==1.6.2`, `xdrlib3==0.1.1`, `requests-sse==0.5.3`, `ast_serialize==0.13.1`, and `redis==8.2.1` (repo specifies `redis<6.0.0`).
- **Baseline `pip-audit` (`services/api/.venv`, exit `1`):** **`50` known vulnerabilities in `2` packages** (`cryptography==46.0.7` and `pillow==12.3.0`; `docforum-escrow` skipped as unpinned URL requirement).
- **Baseline OSV query (`services/api/.venv`, 61 packages):** `4` hits — `cryptography==46.0.7` (4 GHSAs / 7 entries), `pillow==12.3.0` (44 GHSAs / 63 entries), `pip==26.1.1` (2 entries reported twice due to dual dist metadata, 2 unique GHSAs).
- **Baseline OSV query on declared manifest lower bounds (29 packages across API/geo/ML):** **`8` vulnerable lower bounds**: `PyJWT>=2.10.0`, `cryptography>=44.0.0`, `python-multipart>=0.0.18`, `pillow>=11.0.0`, `geopandas>=1.0.1`, `torch>=2.4.0`, `onnx>=1.16.0`, `mlflow>=2.17.0`.

---

## 2. Python Dependency Inventory

| Manifest | Role | Dependencies | Lockfile / Target |
| --- | --- | --- | --- |
| `services/api/pyproject.toml` & `services/api/requirements.txt` | Production API & worker direct deps | 17 packages (`fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `alembic`, `psycopg`, `geoalchemy2`, `redis`, `httpx`, `argon2-cffi`, `PyJWT`, `pyotp`, `cryptography`, `email-validator`, `python-multipart`, `pillow`) | `services/api/requirements.lock` (40 resolved, Python 3.12 Linux Bookworm) |
| `services/api/requirements-docker.txt` | Container-only API/worker extra | Includes `requirements.txt` + `psycopg-binary` | `services/api/requirements.lock` |
| `services/api/pyproject.toml` (`[project.optional-dependencies].dev`) | Dev/test tools | `pytest>=8.3.0`, `ruff>=0.8.0`, `mypy>=1.13.0` | Installed in CI/dev only (not runtime images) |
| `services/cropvision/requirements.txt` *(new)* | Production CropVision inference service | 5 packages (`fastapi`, `uvicorn`, `httpx`, `pillow`, `python-multipart`) | `services/cropvision/requirements.lock` (19 resolved, Python 3.12 Linux Bookworm) |
| `infrastructure/docker/requirements-geo.txt` | Optional GeoAgro container raster deps | `rasterio`, `shapely`, `geopandas`, `pyproj`, `numpy` | Evaluated via OSV (not installed in Windows Py3.14 `.venv`) |
| `ml/requirements-train.txt` | Optional ML training/export deps | `torch`, `torchvision`, `onnx`, `onnxruntime`, `scikit-learn`, `mlflow`, `numpy`, `pillow` | Evaluated via OSV (not installed in CPU-only local env) |

---

## 3. Findings & Remediation Decisions

### Confirmed Installed & Manifest Vulnerabilities

| Package | Representative Advisory IDs | Severity | Before | After | Resolution / Reachability |
| --- | --- | --- | --- | --- | --- |
| `cryptography` | `GHSA-537c-gmf6-5ccf` (fixed `48.0.1`), `GHSA-jwv3-5hgf-82ww` (`49.0.0`), `GHSA-m2h6-j472-rp4c` (`49.0.0`), `GHSA-g6cj-pr64-35w5` (`50.0.0`), `PYSEC-2026-3552..3554` | **HIGH / MODERATE** | `46.0.7` (`>=44.0.0,<47.0.0`) | **`51.0.1`** (`>=51.0.1,<52.0.0`) | **RESOLVED** (`0` OSV vulns; upgraded in `.venv`, manifests & lockfile) |
| `pillow` | 43 GHSAs incl. `GHSA-22hg-r758-rrw9`, `GHSA-78g4-xqwv-q3g8`, `CVE-2026-112895`, `CVE-2026-128066..67` | **HIGH / MODERATE** | `12.3.0` (`>=11.0.0,<13.0.0`) | **`13.0.0`** (`>=13.0.0,<14.0.0`) | **43/44 GHSAs RESOLVED** (upgraded in `.venv`, manifests & both lockfiles) |
| `pillow` | `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` | **MODERATE** | `12.3.0` | `13.0.0` (unfixed upstream) | **UNFIXED UPSTREAM — MITIGATED / NOT REACHABLE**: Affects `PIL.ImageMath` integer divide/modulo on crafted mode-`I` TIFFs. Repo grep confirms `0` `ImageMath` usages, and upload gate strictly allows JPEG/PNG/WEBP only. Advisory explicitly ignored **only** in the CI gated step (still printed unwaived in advisory step). Owner: Backend/Security; review upon Pillow `13.0.1+`/`13.1.0` release. |
| `pip` | `GHSA-qwm4-qh6w-59xr` (`26.2.0`), `GHSA-wf93-45jw-7689` (`26.1.2`) | **MODERATE** | `26.1.1` | **`26.3.1`** | **RESOLVED** (`0` OSV vulns; upgraded in `.venv`, pinned in all 3 Dockerfiles & CI) |
| `PyJWT` | `GHSA-ffc3-869f-jxw9` et al. (lower bound) | **HIGH / MODERATE** | `>=2.10.0` | `>=2.15.1,<3.0.0` | **RESOLVED** (already `2.15.1` in `.venv` & lockfile; `0` OSV vulns) |
| `python-multipart` | `GHSA-5rvq-cxj2-64vf` et al. (lower bound) | **HIGH / MODERATE** | `>=0.0.18` | `>=0.0.37,<1.0.0` | **RESOLVED** (already `0.0.37` in `.venv` & lockfile; `0` OSV vulns) |
| `redis` | Lower bound tightened | Maintenance | `>=5.2.0,<6.0.0` | `>=5.3.1,<6.0.0` | `0` OSV vulns at `5.3.1` (resolved in `services/api/requirements.lock`) |
| `geopandas` | `GHSA-6497-prx7-gpmq` (`to_postgis()` SQLi, fixed `1.1.2`) | **HIGH** | `>=1.0.1,<2.0.0` | `>=1.2.1,<2.0.0` | **RESOLVED** (`0` OSV vulns at lower bound `1.2.1`) |
| `torch` / `torchvision` | Multiple CVEs at `2.4.0` lower bound | **HIGH / MODERATE** | `torch>=2.4.0`, `torchvision>=0.19.0` | `torch>=2.16.0,<3.0.0`, `torchvision>=0.29.2,<1.0.0` | **RESOLVED** (`0` OSV vulns at lower bounds; optional GPU manifest) |
| `onnx` / `onnxruntime` | Multiple CVEs at `1.16.0` lower bound | **HIGH / MODERATE** | `onnx>=1.16.0`, `onnxruntime>=1.19.0` | `onnx>=1.24.0,<2.0.0`, `onnxruntime>=1.32.0,<2.0.0` | **RESOLVED** (`0` OSV vulns at lower bounds; optional ML manifest) |
| `mlflow` | Multiple CVEs at `2.17.0` lower bound | **HIGH / MODERATE** | `mlflow>=2.17.0,<3.0.0` | `mlflow>=3.19.0,<4.0.0` | **RESOLVED** (`0` OSV vulns at lower bounds; optional ML manifest) |

Post-remediation OSV check across all 29 manifest lower bounds: **`1` hit** (solely unfixed `pillow==13.0.0` `GHSA-rr9w-vmjp-9cg9`).

---

## 4. Container Configuration Security Audit & Hardening

### Remediated Controls
- **Added root `.dockerignore`:** Excludes `.git`, `.env*`, secrets, `.venv`, `node_modules`, `.next`, caches, tests, docs, local SQLite DBs, and raw ML/geospatial artifacts.
- **Hardened all 3 Dockerfiles** (`api.Dockerfile`, `worker.Dockerfile`, `cropvision.Dockerfile`):
  - Multi-stage builds across all three (converted `cropvision.Dockerfile` from single-stage inline `pip install`).
  - Pinned base image by multi-arch digest: `python:3.12.16-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`.
  - Pinned builder `pip==26.3.1` with `PIP_DISABLE_PIP_VERSION_CHECK=1`, installing `--no-deps` from `requirements.lock`.
  - Explicit non-root UID/GID `10001:10001` (`--no-create-home --shell /usr/sbin/nologin`), `--chown=10001:10001` copies.
  - Added `HEALTHCHECK` to `worker.Dockerfile` (all 3 Dockerfiles now define `HEALTHCHECK`).
- **Hardened `docker-compose.yml`:**
  - Digest-pinned `postgres` (`postgis/postgis:16-3.4@sha256:44126d872ac91993766c341e369c539e8196614321765d36a6f1bab0419a5fa5`), `redis` (`redis:7.4.12-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe`), and `nginx` (`nginx:1.30-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682`).
  - Added `security_opt: ["no-new-privileges:true"]` across all services; `cap_drop: ["ALL"]`, `read_only: true`, and `tmpfs` (`noexec,nosuid`) on `api`, `worker`, `cropvision`, and `nginx` (with minimal `cap_add` on `nginx`).
  - Bound all published local dev ports to `127.0.0.1:`.
  - Added Compose `healthcheck` entries for `api` and `cropvision`.
- **Extended `scripts/security_audit.py`:** Validates `.dockerignore` presence, no `:latest` tags in `infrastructure/docker/*.Dockerfile`, non-root `USER`, and `HEALTHCHECK` (`212` files scanned, `0` findings).

### Open Container Supply-Chain Findings
- **MinIO (`minio/minio:latest`, `minio/mc:latest`) — HIGH Supply-Chain / Availability Risk:** Docker Hub returns `HTTP 404` because MinIO removed community Docker Hub images. No unapproved fork was substituted. Before enabling local/staging S3 Compose profiles, owner approval is required to select a licensed S3-compatible alternative (AWS S3, Cloudflare R2, Garage, or RustFS).
- **Local Docker image builds & Trivy scans:** Not executed locally because `docker`, `hadolint`, and `trivy` are not installed on this Windows host. This Dockerfile text review is **not** represented as an image vulnerability scan; actual image builds, Hadolint linting, and Trivy scanning are configured in `.github/workflows/ci.yml` (`supply-chain-security` job).

---

## 5. SBOM Artifacts & Regeneration

Generated using `cyclonedx-bom==9.0.2` (`CycloneDX 1.6` JSON, `--output-reproducible`):
- `docs/security/sbom/api-python-sbom.cdx.json` — `40` components (`23,249` bytes)
- `docs/security/sbom/cropvision-python-sbom.cdx.json` — `19` components (`12,999` bytes)

Regenerate lockfiles and SBOMs:
```bash
python -m pip install --dry-run --ignore-installed --only-binary=:all: \
  --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --abi none \
  --platform manylinux_2_28_x86_64 --platform manylinux_2_27_x86_64 \
  --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 --platform any \
  --report report.json -r services/api/requirements-docker.txt

cyclonedx-py requirements services/api/requirements.lock --of JSON --output-reproducible -o docs/security/sbom/api-python-sbom.cdx.json
cyclonedx-py requirements services/cropvision/requirements.lock --of JSON --output-reproducible -o docs/security/sbom/cropvision-python-sbom.cdx.json
```

---

## 6. CI Supply-Chain Security Changes (`.github/workflows/ci.yml`)

- **`frontend` job:** Preserved untouched (`pnpm/action-setup@v4` `version: 12.30.1`, frozen lockfile, typecheck, lint, test, 4-app build).
- **`backend` job:** Pinned `pip==26.3.1` and `--no-deps -r requirements.lock` (all Ruff/MyPy/static audit/Alembic PostGIS/Pytest checks preserved).
- **`supply-chain-security` job *(new)*:**
  - **Required gates:** `pip-audit==2.10.1` (`--ignore-vuln GHSA-rr9w-vmjp-9cg9` on both lockfiles), `hadolint/hadolint-action@v3.1.0` on all 3 Dockerfiles, `docker build` for all 3 images, `aquasecurity/trivy-action@0.30.0` scanning all 3 images (`CRITICAL,HIGH`, `ignore-unfixed: true`, `exit-code: "1"`).
  - **Advisory / reporting steps (`continue-on-error: true`):** Unwaived `pip-audit` visibility output, Trivy image CycloneDX SBOM generation (`aquasec/trivy:0.60.0`), and `actions/upload-artifact@v4` upload of Python + container SBOMs (30-day retention).

---

## 7. Verification Evidence

| Check | Result Summary | Exit Code |
| --- | --- | --- |
| `pip-audit` baseline (`services/api/.venv`) | `50` vulns in `2` packages (`cryptography`, `pillow`) | `1` |
| `pip-audit` `services/api/requirements.lock` (unwaived) | `1` vuln (`pillow==13.0.0` `CVE-2026-137940`) | `1` |
| `pip-audit` `services/api/requirements.lock` (gated) | **`No known vulnerabilities found, 1 ignored`** | `0` |
| `pip-audit` `services/cropvision/requirements.lock` (unwaived) | `1` vuln (`pillow==13.0.0` `CVE-2026-137940`) | `1` |
| `pip-audit` `services/cropvision/requirements.lock` (gated) | **`No known vulnerabilities found, 1 ignored`** | `0` |
| `pip-audit` post-upgrade `.venv` (unwaived) | `1` vuln (`pillow==13.0.0` `CVE-2026-137940`) | `1` |
| `ruff check app tests` (`services/api`) | `All checks passed!` | `0` |
| `mypy app` (`services/api`) | `Success: no issues found in 73 source files` | `0` |
| `pytest -q tests` (`services/api`) | `80 passed, 1 warning in 133.09s` | `0` |
| `python scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=212 FINDINGS=0` | `0` |
| `pnpm install --frozen-lockfile` | Up to date (`558ms`, `pnpm v12.30.1`) | `0` |
| `pnpm audit --prod` / `pnpm audit` | **`No known vulnerabilities found`** (both) | `0` |
| `pnpm typecheck` / `pnpm lint` / `pnpm test` | 8/8 typecheck, lint clean, `6/6` files / `18/18` tests (`vitest@4.1.12`) | `0` |
| `pnpm -r --filter "./apps/*" build` | All 4 Next.js `15.5.31` apps built cleanly (`102 kB` shared JS) | `0` |

---

## 8. Outstanding Risks & Production-Readiness Impact

1. **`GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (MODERATE, `pillow==13.0.0`):** Unfixed upstream; `PIL.ImageMath` not reachable. Remove `--ignore-vuln` once Pillow publishes a fix.
2. **MinIO Docker Hub removal (`HTTP 404`):** Owner decision needed for local/staging S3-compatible object storage replacement.
3. **CI-delegated container & live PostGIS gates:** First push to GitHub Actions will execute Hadolint, `docker build`, Trivy OS/app image scans, image SBOM generation, and live PostgreSQL 16 + PostGIS 3.4 `alembic upgrade/downgrade/upgrade`.
4. **Hash-pinned Python lockfiles (`--require-hashes`):** Current lockfiles pin exact versions for Python 3.12 Bookworm; adding per-wheel SHA-256 hashes (e.g., via `pip-compile --generate-hashes` in Linux CI) is a recommended future hardening follow-up.
5. **Pre-existing `eslint@9.39.5` deprecation & `v1.0.0 GA` gates:** `v1.0.0 GA` remains **`NO-GO`** pending external pilot, ML evaluation, expert agronomic review, staging drills, and legal sign-offs.
