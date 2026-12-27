# Phase 29 — Supply-Chain Assurance

**Package Manager:** `pnpm@12.30.1` (exact pin across `package.json`, `pnpm-lock.yaml`, and CI)  
**Dependency Edits in Phase 29:** `0` (`package.json`, `pnpm-lock.yaml`, and all 4 `requirements*.lock` files untouched)

---

## 1. Committed CycloneDX SBOM Artifacts

Four committed Python CycloneDX SBOM manifests exist under `docs/security/sbom/`:

| Artifact | Ecosystem | Location |
| --- | --- | --- |
| `api-python-sbom.cdx.json` | Core API Python lockfile | `docs/security/sbom/api-python-sbom.cdx.json` |
| `cropvision-python-sbom.cdx.json` | CropVision inference Python lockfile | `docs/security/sbom/cropvision-python-sbom.cdx.json` |
| `geo-python-sbom.cdx.json` | Geospatial Python lockfile | `docs/security/sbom/geo-python-sbom.cdx.json` |
| `ml-train-python-sbom.cdx.json` | ML training Python lockfile | `docs/security/sbom/ml-train-python-sbom.cdx.json` |

Historical CI Run `#66` (`52090180968`) also produced and retained the workflow artifact `geobal-supply-chain-sboms` (`232,888` bytes, `expired=false`).

## 2. Unwaived Audit Coverage (`SC-01`)

Historical CI Run `#66` reported complete, fail-closed, unwaived coverage across all 4 Python lockfiles:

```text
AUDIT_SUMMARY expected=4 visited=4 attempted=4 zero_exit=1 nonzero_exit=3 incomplete=0 aggregate_exit_code=1
```

- **Interpretation:** `4/4` lockfiles were visited and audited with zero silent waivers or skipped targets. Three lockfiles returned non-zero audit exit codes (tracked under `SEC-001` — operational hold **`ACTIVE`**).
- **Important Honesty Note:** Passing the Supply-Chain CI **orchestration** job means every audit ran, SBOMs built, Hadolint/Docker/Trivy executed, and `aggregate_exit_code=1` was honestly recorded — it does **NOT** mean zero upstream vulnerabilities exist.

## 3. Container & ML Runtime Pinning

- Dockerfiles (`api.Dockerfile`, `worker.Dockerfile`, `cropvision.Dockerfile`) and Nginx proxy config remain unchanged in Phase 29.
- Historical ML CPU smoke check: `torch=2.16.0+cpu`, `pillow=13.0.0`, `ML_CPU_SMOKE_OK`, `PHASE26_TORCH_ONNX_MAX_ABS_DIFF=3e-08`.
- **Re-verification:** All supply-chain checks, SBOM generation, Hadolint, Docker builds, and Trivy scans run automatically on the final Phase 29 commit via GitHub Actions CI.
