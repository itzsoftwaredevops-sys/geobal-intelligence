# GEOBAL INTELLIGENCE — Product Acceptance Matrix (`28H`)

| Capability | Classification | Evidence & Honest Caveat |
| --- | --- | --- |
| Authentication (MFA, Logout, Memory Session) | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | API E2E + Vitest + `BROWSER-02`/`07` (loopback mock for browser) |
| Farmer Workflows (`/`, `/farms`, `/scan`, `/advisor`, `/more`) | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | Vitest + `offlineUi.test.tsx` + `BROWSER-01`/`03`/`04`/`05` |
| Farm Management & Ownership | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | API E2E + cross-tenant IDOR checks |
| Geospatial Validation (`Point`/`Polygon`, GiST) | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | Client validators + API + CI PostGIS `EXPLAIN ANALYZE` (`n=1`) |
| Agricultural Observations & Image Uploads | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | API E2E + idempotency + storage integrity tamper rejection |
| Crop-Health Analysis (`CropVision`) | `INTENTIONALLY_DISABLED` | Honest `NOT_TRAINED` baseline preserved; no fabricated diagnoses |
| Operations Dashboard (`/`, `/surveillance`, `/monitoring`, `/reports`) | `PARTIALLY_VERIFIED` | Shared client connected for review queue & `expert-reviews`; weather/satellite inactive; report export auth-gated |
| Notifications (`IN_APP` only) | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | Synthetic `IN_APP` ack verified; zero real SMS/email/WhatsApp delivery |
| Account Export / Deletion Request | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | `no-store` export + explicit `CONFIRM_DELETE_ACCOUNT` guard |
| Connectivity & Offline Sync | `PARTIALLY_VERIFIED` | SW cache isolation + owner-bound queue verified; full cross-device CRDT sync not claimed |
| Cross-Tenant Restrictions | `FULLY_VERIFIED_WITH_SYNTHETIC_DATA` | Verified across farms, observations, diagnoses, alerts, ML promotion |
| Institutional Console (`GEOBAL COMMAND`) | `PARTIALLY_VERIFIED` | Builds cleanly; stale copy removed; live MapLibre/PostGIS aggregates inactive |
| Research Workspace (`GEOBAL RESEARCH`) | `PARTIALLY_VERIFIED` | Builds cleanly; stale copy removed; honest `0` trained models / `0 B` datasets |
| External Weather / Satellite / Maps | `DEFERRED_BY_AUTHORIZATION` | Inactive adapters (`0` calls; zero-spend) |
| Formal WCAG 2.1 AA / Native Linguistic Review | `IMPLEMENTED_NOT_VERIFIED` | Automated jsdom/ARIA/contrast checks + draft flags only |
