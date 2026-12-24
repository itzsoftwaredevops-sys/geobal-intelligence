# CI VERIFICATION REPORT

**Project:** GEOBAL INTELLIGENCE
**Phase:** 21.3.1 (Reconciled in Phase 21.3.2)
**Date:** 2026-12-24
**Verified Commit SHA:** `dad3916ccd762dea51bffd603f6ce112cd65c941` (`main == origin/main`)
**GitHub Actions Run:** [`#32` / `51574741109`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51574741109) (`success`, `2026-12-24T11:23:51Z` – `2026-12-24T11:27:55Z`)
**Artifacts Uploaded:** `geobal-supply-chain-sboms`

## 1. Six Independent Jobs ([ci.yml](../../.github/workflows/ci.yml))

| Job Name | Job ID | Baseline Run `51567424989` | Run `#32` (`51574741109`) Duration | Run `#32` Result |
| --- | --- | --- | --- | --- |
| `PostgreSQL/PostGIS Migration Lifecycle` | `159401829572` | `PASS` (`39s`) | `43s` | `PASS` |
| `Backend Static Checks & Unit Tests` | `159401830058` | `PASS` (`59s`) | `57s` | `PASS` |
| `Supply-Chain Security (pip-audit, Hadolint, Trivy, SBOM)` | `159401830137` | `PASS` (`3m42s`) | `3m57s` | `PASS` |
| `Live Redis 7 Worker Reliability` | `159401830153` | `PASS` (`35s`) | `41s` | `PASS` |
| `PostgreSQL/PostGIS Encrypted Backup & Restore Drill` | `159401830185` | `FAIL` (`45s`, exit `2`) | `51s` | `PASS` |
| `Frontend (Typecheck, Lint, Test, Build)` | `159401830230` | `PASS` (`1m13s`) | `1m35s` | `PASS` |

## 2. Observed Warnings & Non-Blocking Annotations

- **Node.js 20 deprecation:** GitHub Actions forced `actions/checkout@v4`, `actions/setup-node@v4`, `actions/setup-python@v5`, `pnpm/action-setup@v4`, and `actions/upload-artifact@v4` onto Node.js 24.
- **Advisory Python audit annotation (`Supply-Chain Security`):** `Process completed with exit code 1` from the unwaived advisory `pip-audit` visibility step reflecting upstream-unfixed Pillow `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` (`pillow==13.0.0`).
- **Backend warning (local suite):** Pre-existing `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).

## 3. Required Controls & Governance Status

- Zero `continue-on-error` masking added to any required job; existing `timeout-minutes` preserved across all 6 jobs.
- **Successful CI is NOT production or pilot authorization.** All 16 Phase 19 owner decisions remain `PENDING_OWNER_DECISION`; Controlled Pilot remains **`BLOCKED`**; `v1.0.0 GA` remains **`NO-GO`**.

## 4. Phase 22.1 Follow-On Reconciliation Note (Run `#34` / `51591942311`)

*(Historical Run `#32` record above is preserved unchanged.)* Subsequent Phase 22 Track A commit `3e008c63d9b87b146cb19433eb7a68843d48a708` passed `6/6` jobs in Run [`#34` / `51591942311`](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51591942311) with Node 24 actions (`0` Node.js 20 deprecation warnings). See [PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md](../phase22/PHASE_22_1_CI_EVIDENCE_RECONCILIATION.md). Governance status remains unchanged (Pilot **`BLOCKED`**, `v1.0.0 GA` **`NO-GO`**).
