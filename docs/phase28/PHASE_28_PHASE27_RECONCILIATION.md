# GEOBAL INTELLIGENCE — Phase 27 Gate & Evidence Reconciliation (`28A`)

## 1. Historical Phase 27 Baseline

- Commit: `b8ba5f36a727416577c8b9bce05bde63867b196c` (`main`, `0/0` divergence).
- Historical CI Run: `#62` (`52077641137`), `6/6` `success`, `338` backend passed (`3` live-Redis skips), `30` frontend passed, `4/4` builds passed, `267` static-audit files / `0` findings.
- Historical Phase 27 CI is preserved verbatim as historical evidence and is not misrepresented as newly executed Phase 28 tests.

## 2. Reconciled Identifier Discrepancies

The original Phase 27 directive defined specific meanings for `G48`, `G54`, `UX-08`, and `E2E-07` that were reassigned in the Phase 27 closure table. Phase 28 restores and reconciles each original identifier explicitly without overwriting history:

| Original ID | Original Phase 27 Requirement | Reported in Phase 27 Closure | Phase 28 Reconciliation & Actual Verification |
| --- | --- | --- | --- |
| `G48` | Server-side RBAC preservation verified | Reassigned to automated browser E2E (`INCOMPLETE`) | Original RBAC requirement **VERIFIED** via `test_phase27_product_workflows.py` and `test_phase28_system_integration_and_reliability.py` (cross-tenant rejection on farms/observations/diagnoses/alerts/ML promotion). New browser verification is tracked separately under `P28-G42` / `BROWSER-01`–`BROWSER-12`. |
| `G54` | Non-destructive Alembic metadata check passed | Reassigned to formal WCAG/native linguistic review (`INCOMPLETE`) | Original Alembic requirement **VERIFIED** (`heads=['20261226_0003']`, `bases=['20261222_0001']`, `tables=43`, `ml_attempts=0`). Formal WCAG and native linguistic review remain tracked separately under `RR-INT-11` / `RR-INT-12`. |
| `UX-08` | Loading, success, and error messages remain distinguishable | Reassigned to real assistive-technology/native speaker review | Original UI-state requirement **VERIFIED** via `offlineUi.test.tsx` (`UX-08/P28-REC-04`) and `verify_phase28_browser_acceptance.mjs` (`BROWSER-09`). |
| `E2E-07` | Connectivity failure and safe recovery journey | Reassigned to live headless browser E2E | Original connectivity requirement **VERIFIED** via `offlineUi.test.tsx` (`E2E-07/P28-REC-05`), `offline.test.ts` (401/account-switch halt), and `BROWSER-10`. |

## 3. Corrective Gaps Closed in Phase 28A

- Connected `OfflineProvider`, Farmer `/farms` & `/more`, and Operations `/` & `/surveillance` to the real shared `GeobalApiClient` + `InMemorySessionStore`.
- Fixed `GeobalApiClient.reviewDiagnosis()` path mismatch (`/review` -> `/expert-reviews`) and added `listReviewQueue()`.
- Added `redirect: "error"` on authenticated client requests, `assertNoSensitivePayloadKeys()` in offline mutation queueing, owner-account/tenant binding (`ownerAccountId`/`ownerTenantId`), and `skippedForeignAccount` replay prevention.
- Hardened `apps/farmer-web/public/sw.js` (`v2`, scoped `geobal-farmer-` legacy cleanup, `isCacheablePublicResponse()`, `GEOBAL_LOGOUT` runtime cache clearing).
- Removed remaining stale `"Phase 1/5/8/12"` copy from `institutional-console` and `research-workspace`.
