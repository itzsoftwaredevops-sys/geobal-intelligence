# GEOBAL INTELLIGENCE — Farmer Application Contract (`27B`)

**Routes Verified:** `/`, `/farms`, `/scan`, `/advisor`, `/more` (`apps/farmer-web/src/app/`).

- **Authentication & Session:** `InMemorySessionStore` holds bearer tokens strictly in closure memory (zero `localStorage`, `sessionStorage`, or readable cookie writes). `401` clears session immediately and triggers `onSessionExpired`.
- **Farms & Observations:** Offline-first draft creation queues mutations with `Idempotency-Key`; server-side API enforces RBAC, farm ownership, and idempotent duplicate protection (`test_phase27_product_workflows.py`).
- **CropVision Scan (`/scan`):** Explicitly preserves `NOT_TRAINED`, `MODEL_UNAVAILABLE`, and `UNCERTAIN_HUMAN_REVIEW_REQUIRED` with `aria-live="polite"`, `aria-pressed`, and clear `429`/`503` fail-closed messaging. Never fabricates diagnoses or pesticide advice.
- **Account & Privacy Lifecycle (`/more`):** Documents `GET/PATCH /api/v1/users/me`, `Cache-Control: no-store` export (`GET /api/v1/users/me/export`), and request-based deletion (`DELETE /api/v1/users/me` requiring `X-Confirm-Deletion: CONFIRM_DELETE_ACCOUNT`). Buttons stay honestly disabled while unauthenticated.
- **Verification Scope:** API workflows verified via FastAPI `TestClient`; frontend contracts verified via Vitest + static checks. Live browser E2E (`Playwright`/`Cypress`) was **not** executed.
