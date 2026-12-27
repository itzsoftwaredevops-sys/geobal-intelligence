# GEOBAL INTELLIGENCE — Operations Dashboard Contract (`27C`)

**Routes Verified:** `/`, `/farms`, `/monitoring`, `/reports`, `/surveillance` (`apps/operations-dashboard/src/app/`).

## Honesty & Functional Fixes Applied

- **Overview (`/`):** Replaced stale `"Phase 2"` message with honest offline/unauthenticated error message; added `aria-pressed` on view-mode toggles.
- **Monitoring (`/monitoring`):** Replaced stale `"Phase 7 / Phase 8"` text with explicit notice that external Open-Meteo and Copernicus providers are inactive under zero-spend authorization; simulated preview series remains clearly badged.
- **Surveillance (`/surveillance`):** Updated quality gate label to `Pillow`, replaced stale `"Phase 6"` text with honest statement that persisted audit reviews require an authenticated `/api/v1/diagnoses` session, and added `aria-pressed` to queue buttons.
- **Reports (`/reports`):** Replaced stale `"Phase 12"` labels with `"Export Unavailable (Sign In Required)"` and `aria-describedby` notes explaining server-side RBAC, tenant isolation, and `audit_logs`.

## Security & Tenant Isolation

- All real data access requires server-side RBAC and organization scoping (`test_phase27_product_workflows.py` verifies cross-tenant `farms`, `observations`, `alerts`, and `GLOBAL_ADMIN+MFA` ML dataset license rejection).
- No fabricated live statistics or bypass controls are rendered.
