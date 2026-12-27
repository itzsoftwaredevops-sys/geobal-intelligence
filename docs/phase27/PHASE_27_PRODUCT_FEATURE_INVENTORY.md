# GEOBAL INTELLIGENCE — Phase 27 Product Feature Inventory

| Feature | Application | Backend API | Status | Priority |
| --- | --- | --- | --- | --- |
| Auth / MFA / Logout | Farmer & Shared Client | `/api/v1/auth/*` | `IMPLEMENTED_AND_VERIFIED` (API + unit; browser E2E not executed) | `P0` |
| Farm CRUD & Ownership | Farmer / Ops / API | `/api/v1/farms/*`, `/api/v1/fields/*` | `IMPLEMENTED_AND_VERIFIED` (synthetic API + offline draft) | `P1` |
| Observation & Upload | Farmer / API | `/api/v1/crop-health/*` | `IMPLEMENTED_AND_VERIFIED` (synthetic API + storage tamper) | `P0` |
| CropVision Analysis | Farmer / Ops / API | `/api/v1/crop-health/.../analyze`, `/api/v1/ml/status` | `INTENTIONALLY_DISABLED` (`NOT_TRAINED` preserved) | `P0` |
| Operations Triage | Operations Dashboard | `/api/v1/diagnoses/*` | `PARTIALLY_IMPLEMENTED` (API verified; UI uses simulated preview offline) | `P1` |
| Weather / Satellite | Operations / Geo API | `/api/v1/climate/*`, `/api/v1/geo/*` | `DEFERRED_BY_AUTHORIZATION` (providers inactive; zero-spend) | `P2` |
| Reports / Exports | Operations Dashboard | `/api/v1/reports/*` | `INTENTIONALLY_DISABLED` in offline preview UI (requires auth) | `P2` |
| Alerts & Notifications | Farmer / Ops / API | `/api/v1/alerts/*` (`IN_APP` only) | `IMPLEMENTED_AND_VERIFIED` (synthetic `IN_APP`; zero external delivery) | `P1` |
| Account Export / Deletion | Farmer / API | `/api/v1/users/me*` | `IMPLEMENTED_AND_VERIFIED` (no-store export; explicit confirmation token) | `P0` |
| Offline Sync & SW | Farmer Web | `sw.js`, `syncEngine.ts` | `IMPLEMENTED_AND_VERIFIED` (unit + static audit; P0 `/api/` cache fix) | `P0` |
| Localization (`en`/`ha`/`yo`/`ig`/`fr`) | Shared Package | — | `IMPLEMENTED_NOT_FULLY_VERIFIED` (non-English drafts pending native review) | `P2` |
| Browser E2E (Playwright/Cypress) | Frontend Apps | — | `DEFERRED_BY_AUTHORIZATION` (not installed; zero new deps) | `P2` |
