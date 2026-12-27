# GEOBAL INTELLIGENCE — System Security Regression (`28G`)

## Verified Integrated Security Controls

| Domain | Verified Control | Evidence |
| --- | --- | --- |
| Auth & RBAC (`P28-SEC-01`/`02`) | `401` on missing/invalid tokens; `403` when `ORGANIZATION_ADMIN` lacks `AGRONOMIST` (`expert_reviews:write`); cross-tenant IDOR rejected on farms, observations, diagnoses review-queue, alerts, and ML promotion | `test_phase27_product_workflows.py`, `test_phase28_system_integration_and_reliability.py` |
| Frontend Trust Boundary (`P28-SEC-06`) | Zero `X-CropVision-Service-Token` / `CROPVISION_SERVICE_TOKEN` strings or `localStorage`/`sessionStorage` token writes; `validateApiBaseUrl()` blocks `:8001` & `/v1/infer`; `redirect: "error"` on authenticated requests; loopback-only `resolveRuntimeApiBaseUrl()` | `apiClient.ts`, `apiClient.test.ts`, `productRoutesAndHonesty.test.ts` |
| Cache & Queue Isolation (`P28-SEC-03`/`04`/`05`) | `sw.js` `v2` bypasses `/api/` and `Authorization`, guards `isCacheablePublicResponse()` (`no-store`/`private`/`authorization`/`set-cookie`), cleans only `geobal-farmer-` legacy caches, handles `GEOBAL_LOGOUT`; offline queue binds `ownerAccountId`/`ownerTenantId`, rejects credential keys, skips foreign-account mutations without discarding drafts | `sw.js`, `syncEngine.ts`, `offline.test.ts`, `verify_phase28_browser_acceptance.mjs` |
| Image & Storage (`P28-G53`/`54`) | `MAX_DIM_PX = 8192`, magic-byte check, SVG/text rejected (`400`/`415`), tampered object bytes return `503 STORAGE_INTEGRITY_ERROR` without invoking CropVision | `test_phase28_system_integration_and_reliability.py` |
| Admission & Quotas (`P28-G55`) | Atomic Redis outage fails closed (`503`, zero memory fallback, zero CropVision call); synthetic quota hit returns `429` with `Retry-After` | `test_phase28_system_integration_and_reliability.py`, CI `redis-worker-reliability` |
| AI/ML & Supply Chain (`P28-SEC-08`) | `NOT_TRAINED` preserved; synthetic promotion rejected; `4/4` unwaived Python lockfile audits preserved (`GHSA-rr9w-vmjp-9cg9` unfixed in `pillow==13.0.0`, `SEC-001` hold `ACTIVE`) | CI `supply-chain-security` |

## Static Security Audit

- `scripts/security_audit.py`: `SECURITY_AUDIT_SCANNED_FILES=270 FINDINGS=0`.
