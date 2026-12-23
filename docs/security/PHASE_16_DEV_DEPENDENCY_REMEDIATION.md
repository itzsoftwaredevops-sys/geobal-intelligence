# Phase 16 — Development Dependency Security Remediation Report

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 16 — Development Dependency Security Remediation
**Date:** 2026-12-23
**Branch:** `main`
**Initial Verified Commit:** `c04fe00d94425145899413262fa4142723578918`
**Status:** **VERIFIED** (`pnpm audit --prod`: `0` vulnerabilities, exit `0`; `pnpm audit` full: `0` vulnerabilities, exit `0`).

---

## 1. Summary

Phase 16 resolves all **6 remaining development-dependency advisories** (`2 critical | 1 high | 3 moderate`) from the `c04fe00d94425145899413262fa4142723578918` baseline without destabilizing the platform, weakening tests, or altering production dependencies, backend code, or the prior `pnpm@12.30.1` / `postcss@8.5.35` security remediation:

1. Upgraded `vitest` from `^3.2.7` to `^4.1.12` (resolving `vitest@4.1.12`, `@vitest/mocker@4.1.12`, and eliminating `tinypool` entirely).
2. Upgraded `jsdom` from `^26.1.0` to `^29.1.1` (natively resolving `parse5@8.1.1` and eliminating deprecated `whatwg-encoding@3.1.1`).

---

## 2. Baseline Vulnerabilities & Resolution Status

| Package | Advisory ID | Severity | Vulnerable Range | Patched Version | Baseline Path | Resolution | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `tinypool` | `GHSA-5gmw-xhrv-c9v3` | **CRITICAL** | `<=2.1.0` | `>=2.1.1` | `.>vitest>tinypool` (`1.1.1`) | Removed by `vitest@4.1.12` | **RESOLVED** |
| `tinypool` | `GHSA-85c8-ppgw-ccpr` | **CRITICAL** | `<2.1.2` | `>=2.1.2` | `.>vitest>tinypool` (`1.1.1`) | Removed by `vitest@4.1.12` | **RESOLVED** |
| `parse5` | `GHSA-wp8c-jm64-5g84` | **HIGH** | `>=7.0.0 <8.1.1` | `>=8.1.1` | `.>jsdom>parse5`, `.>vitest>jsdom>parse5` (`7.3.0`) | `parse5@8.1.1` via `jsdom@29.1.1` | **RESOLVED** |
| `vitest` | `GHSA-82fw-gwwq-j7x9` | **MODERATE** | `>=2.1.0 <4.1.11` | `>=4.1.11` | `.>vitest` (`3.2.7`) | `vitest@4.1.12` | **RESOLVED** |
| `@vitest/mocker` | `GHSA-82fw-gwwq-j7x9` | **MODERATE** | `>=2.1.0 <4.1.11` | `>=4.1.11` | `.>vitest>@vitest/mocker` (`3.2.7`) | `@vitest/mocker@4.1.12` | **RESOLVED** |
| `@vitest/mocker` | `GHSA-qxg6-89mg-rqv8` | **MODERATE** | `>=2.1.0-beta.7 <4.1.12` | `>=4.1.12` | `.>vitest>@vitest/mocker` (`3.2.7`) | `@vitest/mocker@4.1.12` | **RESOLVED** |

---

## 3. Compatibility Research & Design Decisions

### Runtime & Baseline Versions
- **Local Node.js:** `v24.19.0` (CI workflow uses Node `22`; `package.json` declares `engines.node: ">=20.0.0"`).
- **Package Manager:** `pnpm@12.30.1` (preserved exactly in `package.json` and `.github/workflows/ci.yml`).
- **Disk Free Space (`C:\`):** `2,991,161,344` bytes (~2.79 GB) prior to regeneration.

### Vitest Upgrade Evaluation (`^3.2.7` → `^4.1.12`)
- **Patched Vitest 3.x check:** npm dist-tag `V3` stops at `3.2.7`; no patched `3.x` release exists for `GHSA-82fw-gwwq-j7x9` / `GHSA-qxg6-89mg-rqv8` / `tinypool`. A major upgrade is therefore mandatory.
- **Why `4.1.12` instead of `5.x` (`latest: 5.1.2`):**
  - `vitest@4.1.12` (`V4` dist-tag, published `2026-10-15`) supports Node `^20.0.0 || ^22.0.0 || >=24.0.0`, preserving `package.json` `engines.node >=20.0.0`. `vitest@5.1.2` drops Node 20 (`^22.12.0 || ^24.0.0 || >=26.0.0`).
  - `vitest@4.1.12` declares `vite: "^6.0.0 || ^7.0.0 || ^8.0.0"`, remaining directly compatible with existing `vite@7.3.8` and `@vitejs/plugin-react@4.7.0` (`vite` peer up to `^7.0.0`) with zero Vite major upgrade required.
  - `vitest@4.1.12` pins `@vitest/mocker@4.1.12` and removes `tinypool` from its dependency tree entirely.
- **Vitest 4 breaking-changes review against repository:**
  - No `vitest.workspace.ts` / `vitest.projects.ts` files exist.
  - No Browser Mode (`@vitest/browser`) or coverage provider packages (`@vitest/coverage-*`) are installed.
  - `vitest.config.ts`, `vitest.setup.ts`, and all 6 test files use standard `defineConfig`, `environment: "jsdom"`, `globals: true`, `@testing-library/jest-dom/vitest`, and `vi.fn()` / `vi.mock()` APIs. Zero test or config changes were needed.

### `jsdom` / `parse5` Evaluation (`jsdom ^26.1.0` → `^29.1.1`)
- **Why NOT override `parse5` to `^8.1.1` under `jsdom@26.1.0`:** Crossing a `parse5` major version (`7.x` → `8.x`) via a forced override risks subtle HTML parsing breakage inside `jsdom@26.1.0`.
- **Why `jsdom@29.1.1` instead of `30.x` / `31.x` (`latest: 31.3.0`):**
  - `jsdom@29.1.1` (published `2026-04-30`) supports Node `^20.19.0 || ^22.13.0 || >=24.0.0`, remaining compatible with Node 20/22/24. `jsdom@30+` drops Node 20 and requires `^22.22.2 || ^24.15.0 || >=26.0.0`.
  - `jsdom@29.1.1` natively declares `parse5: "^8.0.1"`, resolving cleanly to **`parse5@8.1.1`** (published `2026-11-07`) with zero extra overrides.
  - Also removes the deprecated `whatwg-encoding@3.1.1` transitive dependency.

---

## 4. Dependency Versions Before and After

| Package | Before (`c04fe00`) | After (Phase 16) | Notes |
| --- | --- | --- | --- |
| `vitest` | `3.2.7` | **`4.1.12`** | Direct `devDependency` |
| `@vitest/mocker` | `3.2.7` | **`4.1.12`** | Transitive via `vitest` |
| `tinypool` | `1.1.1` | **Removed** | No longer a dependency of `vitest@4.1.12` |
| `jsdom` | `26.1.0` | **`29.1.1`** | Direct `devDependency` |
| `parse5` | `7.3.0` | **`8.1.1`** | Transitive via `jsdom@29.1.1` |
| `postcss` | `8.5.35` | `8.5.35` | Preserved via `pnpm-workspace.yaml` override |
| `pnpm` | `12.30.1` | `12.30.1` | Preserved in `package.json` & CI |
| `vite` | `7.3.8` | `7.3.8` | Unchanged |
| `typescript` | `5.9.3` | `5.9.3` | Unchanged |
| `next` | `15.5.31` | `15.5.31` | Unchanged |

---

## 5. Lockfile Diff Summary

- `pnpm-lock.yaml`: `679` lines changed (`308 insertions(+), 371 deletions(-)` — net `-63` lines).
- `pnpm install --frozen-lockfile`: `Packages: +45 -52 (55% downloaded)`, `devDependencies: ↑ jsdom 26.1.0 → 29.1.1, ↑ vitest 3.2.7 → 4.1.12`, `✓ Lockfile passes supply-chain policies`.
- Regenerated strictly via `pnpm@12.30.1` with zero manual resolution/integrity edits and zero ignored pnpm configuration warnings.

---

## 6. Verification Commands & Results

| Command | Result Summary | Exit Code |
| --- | --- | --- |
| `pnpm install --lockfile-only` | `✓ Lockfile passes supply-chain policies` (4.3s, 1 deprecation notice: `eslint@9.39.5`) | `0` |
| `pnpm install --frozen-lockfile` | `Packages: +45 -52`, lockfile up to date (11.4s) | `0` |
| `pnpm why tinypool` | Empty output — completely removed from dependency tree | `0` |
| `pnpm why parse5` | `Found 1 version of parse5` (`parse5@8.1.1`) | `0` |
| `pnpm why vitest` | `Found 1 version of vitest` (`vitest@4.1.12`) | `0` |
| `pnpm why @vitest/mocker` | `Found 1 version of @vitest/mocker` (`@vitest/mocker@4.1.12`) | `0` |
| `pnpm why postcss` | `Found 1 version of postcss` (`postcss@8.5.35`) | `0` |
| `pnpm audit --prod` | **`No known vulnerabilities found`** | `0` |
| `pnpm audit` | **`No known vulnerabilities found`** (down from 6 dev-only advisories) | `0` |
| `pnpm typecheck` | All 8 workspace packages/apps passed `tsc --noEmit` | `0` |
| `pnpm lint` | `eslint packages apps` clean | `0` |
| `pnpm test` | `RUN v4.1.12` — `6 passed (6)` test files, `18 passed (18)` tests (13.08s) | `0` |
| `pnpm -r --filter "./apps/*" build` | All 4 Next.js `15.5.31` apps built cleanly (identical bundle sizes) | `0` |
| `ruff check app tests` (`services/api`) | `All checks passed!` | `0` |
| `mypy app` (`services/api`) | `Success: no issues found in 73 source files` | `0` |
| `pytest -q tests` (`services/api`) | `80 passed, 1 warning in 68.27s` (baseline Starlette `httpx2` warning) | `0` |
| `python scripts/security_audit.py` | `SECURITY_AUDIT_SCANNED_FILES=209 FINDINGS=0` | `0` |

### Next.js Production Build Results (`Next.js 15.5.31`, `postcss@8.5.35`)

- `@geobal/institutional-console`: compiled in `13.3s`, `4/4` static pages, shared JS `102 kB` (`Done`).
- `@geobal/research-workspace`: compiled in `15.6s`, `6/6` static pages, shared JS `102 kB` (`Done`).
- `@geobal/operations-dashboard`: compiled in `16.7s`, `8/8` static pages, shared JS `102 kB` (`Done`).
- `@geobal/farmer-web`: compiled in `16.9s`, `8/8` static pages, shared JS `102 kB` (`Done`).

*(Pre-existing Next.js ESLint plugin notice printed during `next build` because ESLint flat config runs at workspace root via `pnpm lint`.)*

---

## 7. Remaining Risks and Limitations

- **Live PostgreSQL/PostGIS migration execution:** No local PostgreSQL/PostGIS daemon is running in this Windows environment. `services/api/tests/test_migrations.py` verified SQLite migration round-trips and the 4 GeoAlchemy2 PostgreSQL DDL hooks (`before_create`/`after_create`/`before_drop`/`after_drop`); live PostGIS `upgrade`/`downgrade`/`upgrade` verification runs in GitHub Actions CI.
- **Pre-existing deprecation notice:** `eslint@9.39.5` remains flagged as deprecated during `pnpm install --lockfile-only` (ESLint major upgrade is out of scope for Phase 16).
- **Python supply-chain scanning:** `pip-audit` and container image vulnerability scanning remain open before `v1.0.0 GA`.
- **`v1.0.0 GA` status:** Remains **`NO-GO`** pending external pilot field data, CropVision dataset training/evaluation, expert agronomic validation, live staging/Redis/PostGIS drills, and legal/privacy reviews documented in `docs/releases/V1_GO_NO_GO_CHECKLIST.md`.
