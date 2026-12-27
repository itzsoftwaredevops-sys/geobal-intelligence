# Phase 29 — Historical Evidence Reconciliation

This document reconciles the verified Git ancestry and historical CI evidence leading into Phase 29. Historical CI results are **baseline evidence only** and do not substitute for the final Phase 29 exact-commit CI run.

---

## 1. Verified Ancestor Chain (`HEAD` Base)

| Milestone | Commit SHA | Historical CI Run | Historical Result | Ancestor Verified |
| --- | --- | --- | --- | --- |
| **Phase 24F** | `da2ef79cd43d44592a48bd57cb6c66fe6fcaef82` | `52010324624` | Verified baseline | Yes (`git merge-base --is-ancestor`) |
| **Phase 25** | `43943b80da1c7939611131d075aed600e853bfd8` | `52023260411` | Verified baseline | Yes |
| **Phase 26** | `828169bbb25beb07ec5c0d437293281a49d98708` | `52073921636` | Verified baseline | Yes |
| **Phase 27** | `b8ba5f36a727416577c8b9bce05bde63867b196c` | `#62` / `52077641137` | `6/6` `success` | Yes |
| **Phase 28.1** | `dc56cd326676c495b89e0440952dc243782659f9` | `#66` / `52090180968` | `6/6` `success` | Yes (`origin/main` start) |

## 2. Historical Run `#66` (`52090180968`) Verified Markers

| CI Job | Historical Key Evidence |
| --- | --- |
| **Frontend** (`161066883917`) | `8` files / `37/37` tests, `4/4` Next.js 15 builds (`103 kB` shared JS), `12/12` `BROWSER-01`–`12` `PASS`, `reviews_submitted: 0`, `PHASE28_BROWSER_ACCEPTANCE_VERIFIED=true`. |
| **Backend** (`161066884124`) | Ruff clean, MyPy `79` files clean, `SECURITY_AUDIT_SCANNED_FILES=270 FINDINGS=0`, `341 passed, 3 skipped, 1 warning in 52.91s`, `PHASE28_BENCHMARK_VERIFIED=true` (`420/420`). |
| **Migrations** (`161066883814`) | `40 -> 42 -> 43 -> 40 -> 43` app tables, `8` GiST indexes, `PHASE28_PG_QUERY_ASSESSMENT_VERIFIED=true` (`tenant_farms_paginated` `0.021ms`, `tenant_observations_joined` `0.039ms`, `postgis_farms_bbox` `Index Scan 0.047ms`, `review_queue_diagnoses` `0.027ms`). |
| **Backup & Restore DR** (`161066883911`) | `schema_version=20261226_0003`, `restore_seconds=1`, `DR_MANIFEST_VERSION=2.0`, HMAC/wrong-key/tamper/unsafe-target checks all `true`. |
| **Live Redis 7** (`161066883953`) | `LIVE_INFERENCE_REDIS_VERSION=7.4.12`, `32/32`, atomicity/reconciliation/AOF graceful restart all `true`. |
| **Supply-Chain** (`161066884016`) | `ML_CPU_SMOKE_OK` (`torch=2.16.0+cpu`, `pillow=13.0.0`), `PHASE26_TORCH_ONNX_MAX_ABS_DIFF=3e-08`, `NOT_TRAINED`, `AUDIT_SUMMARY expected=4 visited=4 attempted=4 zero_exit=1 nonzero_exit=3 incomplete=0 aggregate_exit_code=1`, `CROPVISION_ISOLATED_ISO_28_VERIFIED=true`, `CV_R=10/10`, `IRP=12/12`, `INFRA_PROXY_CI_VERIFIED=true`, SBOM `geobal-supply-chain-sboms` (`232,888` bytes, `expired=false`). |

## 3. Prior Resolved Defects Retained

- Phase 28 browser `fetch` receiver-binding defect (`this.fetchImpl = options.fetchImpl ?? fetch` → `(input, init) => globalThis.fetch(input, init)`) verified with receiver-sensitive unit test and live Chrome CDP.
- Phase 28.1 ESLint `@typescript-eslint/no-this-alias` fix in `apiClient.test.ts` verified in Run `#66`.
- Phase 28 PostGIS `ST_MakeEnvelope` geometry-type fix and FK flush ordering fix in `verify_phase28_pg_query_plans.py`.
- Phase 29 status: **all historical checks above will be re-verified on the final Phase 29 commit via GitHub Actions CI.**
